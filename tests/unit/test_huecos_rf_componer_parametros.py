"""Huecos de la ronda 3 en los parámetros del precio unitario de Componer (RF-200).

1. Guardar con parámetros de ensayo NO los escribe ni en la obra ni en la partida: la misma
   composición guardada con y sin parámetros deja la base idéntica, fila por fila (volcado con
   `sqlite3` directo), y la partida guardada se vuelve a evaluar con los de omisión (10,19, el
   precio de la línea base).
2. Lectura REAL de los parámetros de una obra abierta: se abre la versión 001 de OF-001 (con
   `tests/fixtures/caso_ti001.PARAMETROS`: FCAS 6,00, bono 5,8100, administración 0,15 y utilidad
   0,10, declarados en la fixture) y la Hoja los lee de la base; no son los de omisión (bono 1,00).
   Esos mismos textos, mandados a Componer, cambian el precio como lo cambia el bono: la tubería
   de la línea base tiene 3 obreros (maestro, ayudante y chofer) y rinde 100 por día, así que un
   bono mayor en 5,81 − 1,00 = 4,81 sube el costo directo en 3 × 4,81 ÷ 100 = 0,1443 y el precio
   en 0,1443 × 1,15 × 1,10 = 0,18254 (±0,011 por el redondeo de cada precio a dos decimales).
"""

from __future__ import annotations

import re
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import caso_web, dependencias
from api.main import app
from core.catalog import abrir_sesion, crear_motor
from operacion import config
from operacion.base_datos import preparar_base
from scripts.seed import sembrar
from tests.fixtures.apu_linea_base import APU_TUBERIA
from tests.fixtures.claves_api import cliente_de_prueba
from tests.fixtures.filas_composicion import filas_equipos, filas_mano_obra, filas_materiales
from tests.fixtures.hoja_en_base import NOMBRE_OF001, plantilla_of001
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

NUEVA = "PRUEBA-01-NUEVA"
CONDICIONES = "condiciones de prueba de la ola 3: no provienen de una ejecucion medida"
PARAMETROS_DE_OBRA = {
    "fcas": "5,5",
    "bono_alimentacion": "2",
    "administracion": "0,12",
    "utilidad": "0,15",
}


def _cuerpo(codigo: str = NUEVA) -> dict:
    """La composición de la tubería de la línea base (10,19 con los parámetros de omisión)."""
    return {
        "codigo": codigo,
        "descripcion": "Partida de prueba",
        "unidad": APU_TUBERIA.unidad,
        "dominio": "civil",
        "rendimiento": "100",
        "materiales": filas_materiales(APU_TUBERIA),
        "equipos": filas_equipos(APU_TUBERIA),
        "mano_obra": filas_mano_obra(APU_TUBERIA),
    }


def _guardar_cuerpo(**extra) -> dict:
    return {**_cuerpo(), "fecha": "2026-05-01", "condiciones": CONDICIONES, **extra}


def _caso(ruta: Path) -> Path:
    """Una base del caso con la línea base sembrada, hecha con las migraciones."""
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            sembrar(sesion)
            sesion.commit()
    finally:
        motor.dispose()
    return ruta


OMISION = ["6,00", "1,00", "0,15", "0,10"]
DE_TI001 = ["6,00", "5,8100", "0,15", "0,10"]
CLAVES = ["fcas", "bono_alimentacion", "administracion", "utilidad"]


HORA = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\.\d+)?$")


def _sin_hora(fila: tuple) -> tuple:
    """La hora de guardado cambia de un segundo a otro (la misma fila en dos corridas)."""
    return tuple("<hora>" if isinstance(v, str) and HORA.match(v) else v for v in fila)


def _volcado(ruta: Path) -> dict[str, list[tuple]]:
    with closing(sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)) as bd:
        tablas = [f[0] for f in bd.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {
            t: sorted(
                (_sin_hora(f) for f in bd.execute(f'SELECT * FROM "{t}"').fetchall()), key=repr
            )
            for t in tablas
        }


def _tablas_con(volcado: dict[str, list[tuple]], texto: str) -> list[str]:
    """Las tablas con alguna fila que lleva `texto` en una de sus columnas, en orden alfabético."""
    return sorted(t for t, filas in volcado.items() if any(texto in map(str, f) for f in filas))


# --- 1. guardar con parámetros de ensayo no los escribe ------------------------------------------


@pytest.fixture(autouse=True)
def _instalacion(tmp_path_factory, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    copiar_instalacion(plantilla_con_cuentas(tmp_path_factory.mktemp("huecos_componer")))
    dependencias.cerrar_motores()
    caso_web.olvidar_todo()
    yield
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def _guardar_en_una_copia(
    base: Path, copia: Path, monkeypatch: pytest.MonkeyPatch, **extra
) -> tuple[dict, dict[str, list[tuple]]]:
    shutil.copyfile(base, copia)
    dependencias.cerrar_motores()
    monkeypatch.setenv(dependencias.VARIABLE_BASE, f"sqlite:///{copia.as_posix()}")
    with cliente_de_prueba() as cliente:
        respuesta = cliente.post("/v1/composicion/guardar", json=_guardar_cuerpo(**extra))
        assert respuesta.status_code == 200, respuesta.text
        reevaluada = cliente.post("/v1/composicion/evaluar", json=_cuerpo(NUEVA))
    dependencias.cerrar_motores()
    return {"guardado": respuesta.json(), "reevaluada": reevaluada.json()}, _volcado(copia)


def test_guardar_con_parametros_de_ensayo_deja_la_base_como_sin_ellos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = _caso(tmp_path / "base.db")
    sin, volcado_sin = _guardar_en_una_copia(base, tmp_path / "sin.db", monkeypatch)
    con, volcado_con = _guardar_en_una_copia(
        base,
        tmp_path / "con.db",
        monkeypatch,
        parametros=PARAMETROS_DE_OBRA,
    )
    # Lo que ve la persona sí cambia: el precio del mensaje de guardado (10,19 y 10,34)...
    assert sin["guardado"]["precio_unitario"] == "10.19"
    assert con["guardado"]["precio_unitario"] == "10.34"
    # El guardado SÍ escribe (si no, la igualdad de abajo pasaría en vacío): la partida NUEVA no
    # estaba en la base de partida y está en las dos copias, y el volcado cambió respecto de antes.
    antes = _volcado(base)
    assert _tablas_con(antes, NUEVA) == []
    assert "partida" in _tablas_con(volcado_sin, NUEVA)
    assert "partida" in _tablas_con(volcado_con, NUEVA)
    assert volcado_sin != antes
    # ...pero la base queda idéntica, tabla por tabla: ni la obra ni la partida guardan el ensayo.
    assert volcado_con == volcado_sin
    # Y la partida guardada se vuelve a evaluar con los de omisión (la tubería de la línea base).
    assert con["reevaluada"]["desglose"]["precio_unitario"] == "10.19"
    assert con["reevaluada"]["desglose"] == sin["reevaluada"]["desglose"]


# --- 2. lectura real de los parámetros de una obra abierta ---------------------------------------


@pytest.fixture
def of001_abierta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, str, str]:
    ruta = config.ruta_caso_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(plantilla_of001(tmp_path / "of001.db"), ruta)
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    dependencias.cerrar_motores()
    cliente, ficha = con_cuenta(app, "ana")
    abierto = cliente.post(
        "/v1/hoja/borradores",
        json={"proyecto": NOMBRE_OF001, "version": "001"},
        headers=protegida(ficha),
    )
    assert abierto.status_code == 201, abierto.text
    return cliente, ficha, abierto.json()["id"]


def test_la_obra_abierta_dice_sus_parametros_y_no_son_los_de_omision(of001_abierta) -> None:
    cliente, _, id_ = of001_abierta
    vista = cliente.get(f"/v1/hoja/borradores/{id_}/vistas/parametros")
    assert vista.status_code == 200, vista.text
    campos = vista.json()["campos"]
    assert [c["clave"] for c in campos] == CLAVES
    assert [c["valor"] for c in campos] == DE_TI001
    omision = cliente.get("/v1/composicion/parametros").json()["campos"]
    assert [c["valor"] for c in omision] == OMISION
    assert DE_TI001 != OMISION


def test_los_parametros_de_la_obra_abierta_cambian_el_precio_de_componer_como_el_bono(
    of001_abierta,
) -> None:
    cliente, ficha, id_ = of001_abierta
    campos = cliente.get(f"/v1/hoja/borradores/{id_}/vistas/parametros").json()["campos"]
    de_la_obra = {c["clave"]: c["valor"] for c in campos}
    cuerpo = _cuerpo(NUEVA)
    sin = cliente.post("/v1/composicion/evaluar", json=cuerpo, headers=protegida(ficha)).json()
    con = cliente.post(
        "/v1/composicion/evaluar",
        json={**cuerpo, "parametros": de_la_obra},
        headers=protegida(ficha),
    ).json()
    assert sin["desglose"]["precio_unitario"] == "10.19"
    subida = Decimal(con["desglose"]["precio_unitario"]) - Decimal(
        sin["desglose"]["precio_unitario"]
    )
    assert abs(subida - Decimal("0.18254")) <= Decimal("0.011")
    assert subida > 0
