"""La clave de API con alcance y con nombre en la bitácora (R5, H09; tarea 22 del plan D-1).

Hasta aquí `exigir_clave_o_sesion` aceptaba la clave sin mirar el rol: una clave podía todo. El
alcance de una clave es ahora un rol (o varios), resuelto con la misma matriz de
`seguridad/permisos.py` que las cuentas. Las claves que ya existían conservan lo que podían: tras
`ins_0017` tienen los tres roles, y con los tres toda acción está permitida.

Oráculos a mano: las rutas y su acción (`POST /v1/simulador` pide editar la hoja; `GET
/v1/auditorias-libro`, leer el proyecto; el 409 del simulador sin lista vigente dice que la clave
pasó la puerta), la etiqueta `api:<identificador>` y los roles por omisión escritos aquí como
literales. FICTICIO.
"""

from __future__ import annotations

import copy
import logging
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from api.main import app
from api.rutas.auditorias import servicios_de_la_api
from auditoria.reauditoria import Servicios
from operacion.base_datos import Destino, aplicar_revisiones, deshacer_revisiones
from operacion.instalacion import sesion_de_instalacion
from seguridad import claves_api, eventos
from seguridad.modelo import EventoAcceso
from seguridad.permisos import Rol
from tests.fixtures.canonico.ejemplo_v1 import EJEMPLO_V1
from tests.fixtures.claves_api import ANFITRION, CABECERA, IP_LOCAL
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

REVISION = "ins_0017_clave_api_roles"
ANTERIOR = "ins_0016_solicitud_resuelta_por"
TODOS = "arma,revisa,administrador"
EDITAR = "/v1/simulador"  # EDITAR_HOJA (solo arma)
LEER = "/v1/auditorias-libro"  # LEER_PROYECTO (arma o revisa)
AUDITAR = "/v1/auditorias"  # REVISAR_PAQUETE; responde 200 sin escribir en la base
MENSAJE_SIN_ALCANCE = "Esta clave de API no tiene permiso para esta acción."
AHORA = datetime(2026, 12, 17, 9, 0, 0)


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("alcance"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> None:
    copiar_instalacion(_plantilla)


def _clave(*roles: Rol) -> tuple[str, str]:
    """`(clave en claro, etiqueta)` de una clave nueva con esos roles (sin roles: la de siempre)."""
    with sesion_de_instalacion() as sesion:
        if roles:
            clave, fila = claves_api.crear(sesion, "plugin", "admin", AHORA, roles=roles)
        else:
            clave, fila = claves_api.crear(sesion, "plugin", "admin", AHORA)
        return clave, claves_api.etiqueta(fila)


def _auditoria() -> dict:
    return {"documento": copy.deepcopy(EJEMPLO_V1), "fecha_evaluacion": "2026-11-10"}


def _cliente(clave: str) -> TestClient:
    return TestClient(
        app,
        base_url=ANFITRION,
        client=IP_LOCAL,
        headers={CABECERA: clave},
        raise_server_exceptions=False,
    )


# --- (a) la clave respeta su alcance ----------------------------------------------------------


def test_una_clave_de_lectura_no_edita() -> None:
    clave, _ = _clave(Rol.REVISA)
    respuesta = _cliente(clave).post(EDITAR, json={})
    assert respuesta.status_code == 403
    assert respuesta.json() == {"detalle": MENSAJE_SIN_ALCANCE}


def test_una_clave_de_lectura_lee() -> None:
    clave, _ = _clave(Rol.REVISA)
    assert _cliente(clave).get(LEER).status_code == 200


def test_una_clave_de_arma_edita() -> None:
    clave, _ = _clave(Rol.ARMA)
    assert _cliente(clave).post(EDITAR, json={}).status_code == 409  # pasó: falta la lista vigente


def test_una_clave_creada_sin_alcance_puede_lo_de_siempre() -> None:
    clave, _ = _clave()
    with sesion_de_instalacion() as sesion:
        assert [f.roles for f in claves_api.claves(sesion)] == [TODOS]
    assert _cliente(clave).post(EDITAR, json={}).status_code == 409  # pasó la puerta


@pytest.mark.parametrize(
    "cuerpo,roles",
    [({"nombre": "lector"}, TODOS), ({"nombre": "lector", "roles": ["revisa"]}, "revisa")],
)
def test_el_administrador_elige_el_alcance_al_crearla(cuerpo: dict, roles: str) -> None:
    navegador, ficha = con_cuenta(app, "admin")
    creada = navegador.post("/v1/admin/claves-api", json=cuerpo, headers=protegida(ficha))
    assert creada.status_code == 200, creada.text
    # la respuesta de siempre y el alcance (H09: el administrador ve qué puede la clave)
    assert set(creada.json()) == {"id", "etiqueta", "secreto", "roles"}
    with sesion_de_instalacion() as sesion:
        assert [f.roles for f in claves_api.claves(sesion)] == [roles]


def test_una_clave_sin_ningun_rol_no_se_crea() -> None:
    navegador, ficha = con_cuenta(app, "admin")
    cuerpo = {"nombre": "lector", "roles": []}
    assert (
        navegador.post("/v1/admin/claves-api", json=cuerpo, headers=protegida(ficha)).status_code
        == 422
    )


# --- (b) lo hecho con una clave queda a su nombre ---------------------------------------------


def _acciones_con_clave() -> list[tuple[str, str, str]]:
    with sesion_de_instalacion() as sesion:
        filas = sesion.execute(
            select(EventoAcceso.tipo, EventoAcceso.login_intentado, EventoAcceso.detalle).where(
                EventoAcceso.tipo == "accion con clave de api"
            )
        ).all()
    return [tuple(f) for f in filas]


def test_lo_que_hace_una_clave_queda_en_la_bitacora_con_su_etiqueta() -> None:
    clave, etiqueta = _clave()
    app.dependency_overrides[servicios_de_la_api] = lambda: Servicios()
    try:
        hecha = _cliente(clave).post(AUDITAR, json=_auditoria())
    finally:
        app.dependency_overrides.clear()
    assert hecha.status_code == 200, hecha.text
    _cliente(clave).get(LEER)  # leer no deja rastro
    assert _acciones_con_clave() == [("accion con clave de api", etiqueta, "POST /v1/auditorias")]


def test_lo_que_una_clave_no_llega_a_hacer_no_queda_a_su_nombre() -> None:
    clave, _ = _clave()
    assert _cliente(clave).post(EDITAR, json={}).status_code == 409  # pasó la puerta y falló
    lectora, _ = _clave(Rol.REVISA)
    assert _cliente(lectora).post(EDITAR, json={}).status_code == 403  # su alcance no basta
    solo_sesion = "/v1/cuentas/1/desbloquear"  # la puerta del router deja pasar la clave
    assert _cliente(clave).post(solo_sesion, json={}).status_code == 403  # la de la ruta, no
    assert _acciones_con_clave() == []


def test_si_la_firma_no_se_escribe_la_accion_hecha_responde_igual_y_queda_el_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """La firma es de mejor esfuerzo: la acción ya se confirmó y un 500 haría que la persona la
    repitiera. El fallo queda en `silice.api` como ERROR con su traza."""
    clave, etiqueta = _clave()
    registrar = eventos.registrar

    def registrar_salvo_la_firma(sesion, tipo, *args, **kwargs):
        if tipo == "accion con clave de api":
            raise OperationalError("INSERT INTO evento_acceso", {}, Exception("database is locked"))
        return registrar(sesion, tipo, *args, **kwargs)

    monkeypatch.setattr(eventos, "registrar", registrar_salvo_la_firma)
    app.dependency_overrides[servicios_de_la_api] = lambda: Servicios()
    try:
        with caplog.at_level(logging.ERROR, logger="silice.api"):
            hecha = _cliente(clave).post(AUDITAR, json=_auditoria())
    finally:
        app.dependency_overrides.clear()
    assert hecha.status_code == 200, hecha.text
    [linea] = [r for r in caplog.records if r.name == "silice.api"]
    assert linea.levelno == logging.ERROR
    assert linea.exc_info is not None and linea.exc_info[0] is OperationalError
    assert etiqueta in linea.getMessage() and "POST /v1/auditorias" in linea.getMessage()
    assert _acciones_con_clave() == []


# --- (c) la migración: las claves de antes pueden lo mismo que hoy ----------------------------


def _base_en_0016_con_una_clave(tmp_path: Path) -> Path:
    base = tmp_path / "instalacion.db"
    aplicar_revisiones(base, Destino.INSTALACION, ANTERIOR)
    with closing(sqlite3.connect(base)) as c:
        c.execute(
            "INSERT INTO clave_api (nombre, identificador, huella_secreto, creada, creada_por, "
            "revocada) VALUES ('plugin', 'ABCDEFGH', 'h', '2026-12-01 08:00:00', 'admin', 0)"
        )
        c.commit()
    return base


def _roles_de_las_claves(base: Path) -> list[str]:
    with closing(sqlite3.connect(base)) as c:
        return [r for (r,) in c.execute("SELECT roles FROM clave_api ORDER BY id")]


def _columnas(base: Path) -> list[str]:
    with closing(sqlite3.connect(base)) as c:
        return [f[1] for f in c.execute("PRAGMA table_info(clave_api)")]


def test_tras_la_migracion_la_clave_que_existia_tiene_los_tres_roles(tmp_path: Path) -> None:
    base = _base_en_0016_con_una_clave(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    assert _roles_de_las_claves(base) == [TODOS]


def test_subir_bajar_y_subir(tmp_path: Path) -> None:
    base = _base_en_0016_con_una_clave(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    deshacer_revisiones(base, Destino.INSTALACION, ANTERIOR)
    assert "roles" not in _columnas(base)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    assert _roles_de_las_claves(base) == [TODOS]
