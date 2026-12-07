"""La frontera de errores a HTTP (`api/errores.py`; plan de la deuda D-1, tareas 6 y 7).

Un error del usuario es 422 con su mensaje; un defecto del programa es 500 con un mensaje fijo y su
traza en el registro (`silice.api`), nunca en el cuerpo. Casos construidos, sin datos reales.
"""

from __future__ import annotations

import logging
from decimal import InvalidOperation

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from api.errores import MENSAJE_BASE, instalar_manejadores, rechazo
from core.catalog import CatalogoIncompleto


class _DelUsuarioError(Exception):
    """Un error cuyo mensaje es para quien usa el programa."""


def test_un_error_del_usuario_es_422_con_su_mensaje(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR, logger="silice.api"):
        http = rechazo(
            _DelUsuarioError("hoja sin APU"),
            del_usuario=(_DelUsuarioError,),
            mensaje_fijo="El libro no se pudo interpretar.",
            que="POST /v1/prueba",
        )

    assert (http.status_code, http.detail) == (422, "hoja sin APU")
    assert [r for r in caplog.records if r.name == "silice.api"] == []


def test_un_defecto_es_500_con_el_mensaje_fijo_y_la_traza_al_registro(
    caplog: pytest.LogCaptureFixture,
) -> None:
    defecto = RuntimeError("tabla_interna rota")
    with caplog.at_level(logging.ERROR, logger="silice.api"):
        http = rechazo(
            defecto,
            del_usuario=(_DelUsuarioError,),
            mensaje_fijo="El libro no se pudo interpretar.",
            que="POST /v1/prueba",
        )

    assert (http.status_code, http.detail) == (500, "El libro no se pudo interpretar.")
    (registro,) = [r for r in caplog.records if r.name == "silice.api"]
    assert registro.levelno == logging.ERROR
    assert "POST /v1/prueba" in registro.getMessage()
    assert "RuntimeError" in registro.getMessage()
    assert registro.exc_info is not None and registro.exc_info[1] is defecto


# --- Tarea 7 (A4-a): los manejadores globales, instalados desde un solo lugar ---------------------


def _app_que_lanza(error: Exception) -> TestClient:
    app = FastAPI()
    instalar_manejadores(app)

    @app.get("/v1/prueba")
    def lanza() -> None:
        raise error

    return TestClient(app)


def _de_la_api(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "silice.api"]


def test_un_valueerror_es_422_con_su_mensaje_y_deja_traza(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="silice.api"):
        r = _app_que_lanza(ValueError("utilidad no puede ser negativo")).get("/v1/prueba")

    assert r.status_code == 422
    assert r.json() == {"detalle": "utilidad no puede ser negativo"}
    (registro,) = _de_la_api(caplog)
    assert registro.levelno == logging.WARNING
    assert "/v1/prueba" in registro.getMessage()
    assert registro.exc_info is not None and isinstance(registro.exc_info[1], ValueError)


def test_un_keyerror_es_404_y_deja_traza(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="silice.api"):
        r = _app_que_lanza(KeyError("partida inexistente")).get("/v1/prueba")

    assert r.status_code == 404
    assert r.json() == {"detalle": str(KeyError("partida inexistente"))}
    (registro,) = _de_la_api(caplog)
    assert registro.levelno == logging.WARNING
    assert "/v1/prueba" in registro.getMessage()
    assert registro.exc_info is not None and isinstance(registro.exc_info[1], KeyError)


def test_sqlalchemyerror_sigue_siendo_503_con_mensaje_fijo(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fallo = OperationalError("SELECT secreto FROM tabla_interna", {}, Exception("disco lleno"))
    with caplog.at_level(logging.ERROR, logger="silice.api"):
        r = _app_que_lanza(fallo).get("/v1/prueba")

    assert r.status_code == 503
    assert r.json() == {"detalle": MENSAJE_BASE}
    assert r.headers["cache-control"] == "no-store"
    assert "tabla_interna" not in r.text
    (registro,) = _de_la_api(caplog)
    assert registro.exc_info is not None and registro.exc_info[1] is fallo


def test_arithmeticerror_sigue_siendo_422_fijo() -> None:
    r = _app_que_lanza(InvalidOperation("1e999999999")).get("/v1/prueba")

    assert r.status_code == 422
    assert r.json() == {"detalle": "un importe esta mal formado o fuera de rango"}


def test_catalogo_incompleto_sigue_siendo_409_y_http_conserva_sus_cabeceras() -> None:
    falta = _app_que_lanza(CatalogoIncompleto("falta el precio de CEM-01")).get("/v1/prueba")
    espera = _app_que_lanza(
        HTTPException(429, "Demasiadas solicitudes", headers={"Retry-After": "7"})
    ).get("/v1/prueba")

    assert (falta.status_code, falta.json()) == (409, {"detalle": "falta el precio de CEM-01"})
    assert (espera.status_code, espera.json()) == (429, {"detalle": "Demasiadas solicitudes"})
    assert espera.headers["retry-after"] == "7"


@pytest.mark.parametrize(
    ("error", "estado"),
    [(ValueError("dato malo"), 422), (KeyError("falta"), 404), (InvalidOperation(), 422)],
)
def test_lo_que_traduce_el_manejador_global_no_se_guarda_en_cache(
    error: Exception, estado: int
) -> None:
    """Plan D-1, tareas 8 a 10: al borrar el `except ValueError` de una ruta con `RutaSinCache`,
    su 422 lo arma el manejador global y debe seguir llevando `no-store` (la ruta ya no lo pone)."""
    r = _app_que_lanza(error).get("/v1/prueba")
    assert r.status_code == estado
    assert r.headers.get("cache-control") == "no-store"
