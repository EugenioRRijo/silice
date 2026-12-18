"""Los 503 de la base responden un texto fijo (lote 16, A6; auditoria ub-mode del 2026-12-09).

Antes varias rutas devolvian `detail=str(error)` de un `ErrorDeBase`: el cuerpo llevaba rutas del
equipo (la carpeta de datos, el nombre del caso) y el texto de SQLite. Ahora el cuerpo es
`MENSAJE_BASE` y el detalle queda en el registro `silice.api`. `BaseOcupada` conserva su mensaje,
que ya es fijo y le dice a la persona que reintente.

Oraculos a mano: la ruta y el texto de SQLite sembrados en el error, y el mensaje fijo literal.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import HTTPException

from api import dependencias, proteccion
from api.main import app
from api.rutas import admin_instalacion
from migraciones.comun import BaseNoAdoptable, ErrorDeBase
from operacion.base_datos import RespaldoFallido
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    cliente,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

RAIZ = Path(__file__).resolve().parents[2]
MENSAJE_BASE = "No se pudo leer o guardar en la carpeta de trabajo. Intente de nuevo."
RUTA_DEL_EQUIPO = r"C:\Users\persona\silice-datos\casos\obra-secreta.db"
MENSAJE_RESPALDO = (
    "No se pudo crear el respaldo. Revise el espacio libre y los permisos de la carpeta de datos."
)
MENSAJE_NO_ADOPTABLE = (
    "La base de la carpeta de trabajo no es de Sílice o está dañada. Restaure un respaldo."
)
DETALLE = f"La base {RUTA_DEL_EQUIPO} no abre: sqlite3.DatabaseError: database disk image is bad"


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("errores_503"))


@pytest.fixture(autouse=True)
def _entorno(_plantilla: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    copiar_instalacion(_plantilla)
    yield
    dependencias.cerrar_motores()


def _sin_detalles(texto: str) -> None:
    minusculas = texto.casefold()
    assert "obra-secreta" not in minusculas and "silice-datos" not in minusculas
    assert "sqlite" not in minusculas and "database" not in minusculas


def _falla(*_a, **_k):
    raise ErrorDeBase(DETALLE)


def test_el_motor_de_un_caso_que_no_se_prepara_da_503_fijo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(dependencias, "preparar_base", _falla)
    with pytest.raises(HTTPException) as error:
        dependencias.obtener_motor(f"sqlite:///{(tmp_path / 'obra.db').as_posix()}")
    assert (error.value.status_code, error.value.detail) == (503, MENSAJE_BASE)


def test_la_instalacion_que_no_se_prepara_da_503_fijo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dependencias, "motor_de_instalacion", _falla)
    with pytest.raises(HTTPException) as error:
        next(dependencias._transaccion_de_instalacion(escritura=False))
    assert (error.value.status_code, error.value.detail) == (503, MENSAJE_BASE)


def test_la_clave_de_api_con_la_base_rota_da_503_fijo(monkeypatch: pytest.MonkeyPatch) -> None:
    clave = crear_clave_de_prueba()
    monkeypatch.setattr(proteccion, "sesion_de_instalacion", _falla)
    respuesta = cliente(app).get("/v1/casos", headers={CABECERA: clave})
    assert (respuesta.status_code, respuesta.json()) == (503, {"detalle": MENSAJE_BASE})
    _sin_detalles(respuesta.text)


def test_un_respaldo_fallido_dice_que_revisar_sin_rutas(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Revision del lote 16: el administrador que respalda necesita saber que mirar. El texto es
    fijo y no interpola nada de la excepcion."""

    def falla() -> None:
        raise RespaldoFallido(DETALLE)

    monkeypatch.setattr(admin_instalacion.base_datos, "respaldar_todo", falla)
    navegador, ficha = con_cuenta(app, "admin")
    with caplog.at_level(logging.ERROR, logger="silice.api"):
        respuesta = navegador.post("/v1/admin/instalacion/respaldos", headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (503, {"detalle": MENSAJE_RESPALDO})
    _sin_detalles(respuesta.text)
    assert "obra-secreta" in caplog.text


def test_una_base_que_no_es_de_silice_pide_restaurar_un_respaldo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def falla(*_a, **_k):
        raise BaseNoAdoptable([DETALLE])

    monkeypatch.setattr(dependencias, "preparar_base", falla)
    with pytest.raises(HTTPException) as error:
        dependencias.obtener_motor(f"sqlite:///{(tmp_path / 'obra.db').as_posix()}")
    assert (error.value.status_code, error.value.detail) == (503, MENSAJE_NO_ADOPTABLE)


#: Unica excepcion: `PreparacionFallida` y `DemostracionFallida` ya llevan los mensajes fijos de
#: `aplicacion/casos.py` (`MENSAJE_PREPARACION`, `MENSAJE_DEMOSTRACION`), sin rutas ni SQL.
_CON_MENSAJE_FIJO = {"api/rutas/casos.py"}


def test_ninguna_ruta_devuelve_el_texto_de_un_error_en_un_503() -> None:
    patron = re.compile(r"status_code=503,\s*detail=str\(")
    con_texto = sorted(
        ruta.relative_to(RAIZ).as_posix()
        for ruta in (RAIZ / "api").rglob("*.py")
        if patron.search(ruta.read_text(encoding="utf-8"))
        and ruta.relative_to(RAIZ).as_posix() not in _CON_MENSAJE_FIJO
    )
    assert con_texto == [], "503 con el texto del error (usar api.errores.base_no_disponible)"
