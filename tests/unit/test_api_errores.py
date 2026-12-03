"""La frontera de errores a HTTP (`api/errores.py`; plan de la deuda D-1, tareas 6 y 7).

Un error del usuario es 422 con su mensaje; un defecto del programa es 500 con un mensaje fijo y su
traza en el registro (`silice.api`), nunca en el cuerpo. Casos construidos, sin datos reales.
"""

from __future__ import annotations

import logging

import pytest

from api.errores import rechazo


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
