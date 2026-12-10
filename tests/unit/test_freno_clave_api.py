"""Los fallos de la clave de API tienen freno (lote 16, A1; auditoria ub-mode del 2026-12-09).

Antes cada solicitud con una clave falsa, tambien las GET (que no pasan por el tope de
escrituras), escribia un evento `fallo` en `evento_acceso` y hacia commit, sin tope: un equipo de
la red local podia llenar la bitacora de seguridad. Ahora los fallos de la clave cuentan en
`limites.FALLOS`, como los de la contrasena: pasado el tope, 429 con `Retry-After` y ninguna fila
mas. Cuentan juntos en todas las rutas, para que cambiar de ruta no abra otro cupo.

Oraculos a mano: el tope es `limites.TOPE_FALLOS` (20), el mensaje es el literal del freno de
acceso y las filas se cuentan en la base, no en la respuesta. FICTICIO.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

from api.main import app
from operacion.instalacion import sesion_de_instalacion
from seguridad import limites
from seguridad.modelo import EventoAcceso
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import cliente, copiar_instalacion, plantilla_con_cuentas

EQUIPO_DE_LA_RED = "192.168.1.50"
OTRO_EQUIPO = "192.168.1.51"
CLAVE_FALSA = "ZZZZ.clave-falsa-123"
MENSAJE_FRENO = (
    "Demasiados intentos fallidos en este equipo. Espere unos segundos y vuelva a probar."
)
LECTURA = "/v1/casos"
OTRA_LECTURA = "/v1/notificaciones"


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("freno_clave"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> None:
    copiar_instalacion(_plantilla)


def _filas_de_fallo() -> int:
    with sesion_de_instalacion() as sesion:
        return sesion.scalar(
            select(func.count())
            .select_from(EventoAcceso)
            .where(EventoAcceso.tipo == "fallo", EventoAcceso.detalle == "clave de api")
        )


def test_pasado_el_tope_las_get_con_clave_falsa_dan_429_y_no_escriben_mas() -> None:
    equipo = cliente(app, EQUIPO_DE_LA_RED)
    tope = limites.TOPE_FALLOS
    codigos = [
        equipo.get(LECTURA, headers={CABECERA: CLAVE_FALSA}).status_code for _ in range(tope)
    ]
    assert codigos == [401] * tope
    for _ in range(10):
        frenada = equipo.get(LECTURA, headers={CABECERA: CLAVE_FALSA})
        assert frenada.status_code == 429
    assert frenada.json() == {"detalle": MENSAJE_FRENO}
    assert 1 <= int(frenada.headers["retry-after"]) <= 600
    assert _filas_de_fallo() == tope


def test_cambiar_de_ruta_no_abre_otro_cupo_de_fallos() -> None:
    equipo = cliente(app, EQUIPO_DE_LA_RED)
    for _ in range(limites.TOPE_FALLOS):
        assert equipo.get(LECTURA, headers={CABECERA: CLAVE_FALSA}).status_code == 401
    assert equipo.get(OTRA_LECTURA, headers={CABECERA: CLAVE_FALSA}).status_code == 429


def test_los_fallos_de_un_equipo_no_frenan_la_clave_valida_de_otro() -> None:
    equipo = cliente(app, EQUIPO_DE_LA_RED)
    for _ in range(limites.TOPE_FALLOS):
        equipo.get(LECTURA, headers={CABECERA: CLAVE_FALSA})
    clave = crear_clave_de_prueba()
    assert cliente(app, OTRO_EQUIPO).get(LECTURA, headers={CABECERA: clave}).status_code == 200
