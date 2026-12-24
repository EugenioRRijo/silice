"""Huecos de la ronda 3 en `api/rutas/admin_empresa.py` (RF-209).

- El 409 de «Reemplazar» cuando en la carpeta de perfiles hay, con el mismo nombre, un JSON de OTRO
  tipo de perfil: ni con «Reemplazar» se pisa, por HTTP, con el texto fijo y el archivo intacto.
- La acción `administrar_empresa` (con la que la pestaña Empresa muestra los perfiles) la da la
  sesión solo a quien administra: `POST /v1/sesion` y `GET /v1/sesion` la listan para el
  administrador y no para quien arma ni para quien revisa. La condición de pintar el componente
  está en `frontend-desktop/src/paginas/administracion/index.tsx` y no tiene prueba de Vitest.

Cuentas de `tests/fixtures/sesion_web.py` (admin, ana que arma y rita que revisa). Perfiles
FICTICIOS.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from api.main import app
from operacion import config
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

RUTA_PONER = "/v1/admin/empresa/perfiles-libros"
PAQUETE = Path(__file__).resolve().parents[2] / "adapters/hoja_empresa/perfiles/apu_por_hoja.json"
OTRO_TIPO = {"nombre": "obra_local", "tipo": "plantilla", "hojas": ["MATERIALES"]}
MENSAJE_OTRO_TIPO = (
    "En esta instalación ya hay un archivo «obra_local.json» que no es un perfil de un libro con "
    "un APU por hoja (otro tipo de perfil): Sílice no lo pisa. Ponga a este perfil otro nombre."
)


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("huecos_admin_empresa"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> Iterator[None]:
    copiar_instalacion(_plantilla)
    yield


def _perfil_de_apu_por_hoja() -> bytes:
    crudo = json.loads(PAQUETE.read_text(encoding="utf-8"))
    return json.dumps({**crudo, "nombre": "obra_local"}, ensure_ascii=False).encode("utf-8")


def _poner(cliente, ficha: str, reemplazar: bool):
    return cliente.post(
        RUTA_PONER,
        files={"perfil": ("obra_local.json", _perfil_de_apu_por_hoja(), "application/json")},
        data={"reemplazar": "true" if reemplazar else "false"},
        headers=protegida(ficha),
    )


@pytest.mark.parametrize("reemplazar", [False, True])
def test_un_json_de_otro_tipo_con_ese_nombre_es_409_aun_con_reemplazar(reemplazar: bool) -> None:
    carpeta = config.carpeta_perfiles_libros()
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / "obra_local.json"
    destino.write_text(json.dumps(OTRO_TIPO), encoding="utf-8")
    cliente, ficha = con_cuenta(app, "admin")
    r = _poner(cliente, ficha, reemplazar)
    assert (r.status_code, r.json()["detalle"]) == (409, MENSAJE_OTRO_TIPO)
    assert json.loads(destino.read_text(encoding="utf-8")) == OTRO_TIPO  # intacto
    assert [p.name for p in carpeta.iterdir()] == ["obra_local.json"]  # ni un archivo más


def test_contraste_un_perfil_del_mismo_tipo_si_se_reemplaza_con_reemplazar() -> None:
    carpeta = config.carpeta_perfiles_libros()
    carpeta.mkdir(parents=True, exist_ok=True)
    cliente, ficha = con_cuenta(app, "admin")
    assert _poner(cliente, ficha, False).status_code == 201
    assert _poner(cliente, ficha, False).status_code == 409  # ya está
    assert _poner(cliente, ficha, True).status_code == 200  # el mismo tipo sí se reemplaza


@pytest.mark.parametrize(
    ("login", "tiene"), [("admin", True), ("ana", False), ("rita", False)], ids=lambda v: str(v)
)
def test_solo_quien_administra_recibe_la_accion_que_muestra_los_perfiles(
    login: str, tiene: bool
) -> None:
    cliente, _ = con_cuenta(app, login)
    sesion = cliente.get("/v1/sesion")
    assert sesion.status_code == 200, sesion.text
    assert ("administrar_empresa" in sesion.json()["acciones"]) is tiene
