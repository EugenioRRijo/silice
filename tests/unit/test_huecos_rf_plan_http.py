"""Huecos de la ronda 3 en el plan por rendimientos por HTTP: RF-198 (el 422 de un plan que no cabe)
y RF-193 («ni en meses cabe» por el guardado y el 422; un plan ya elegido se guarda sin aviso).

Se parte de la obra y las rutas de la vivienda ficticia de `tests/fixtures/obra_vivienda.py` en Bs
(`navegador` entra como Ana, como en `test_plan_rendimientos.py`). Oráculos a mano con la
partida OBRA-01 de 4,5 por día:

- 2.250 ÷ 4,5 = 500 días: cabe en la matriz de 500 períodos por días (frontera); 2.254,5 ÷ 4,5 = 501
  días no cabe (501 períodos) y por semanas son 501 ÷ 5 = 100,2 → 101 semanas.
- 45.000 ÷ 4,5 = 10.000 días = 500 meses de 20 días: cabe por meses (frontera);
  45.004,5 ÷ 4,5 = 10.001 días = 500,05 → 501 meses: ni en meses cabe.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from api import caso_web, dependencias
from api.main import app
from api.rutas import hoja as rutas_hoja
from aplicacion import hoja, hoja_borradores
from aplicacion.listas_para_armar import declarar_moneda_de_la_carpeta
from core import models
from core.budget import crear_proyecto
from core.budget.moneda import declarar_moneda
from core.catalog import Catalogo, abrir_sesion, crear_motor
from core.contracts.dominio import Dominio
from operacion import config
from operacion.base_datos import preparar_base
from tests.fixtures.obra_vivienda import sembrar_catalogo
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

OBRA = "Vivienda Demo 80 m2"
ANA = "Ana <ana>"
HOY = date(2026, 11, 2)
DEMASIADO_LARGO = (
    "El plan desde los rendimientos tendría 501 períodos y la matriz admite 500: elija semanas o "
    "meses, o más cuadrillas."
)


@pytest.fixture
def navegador(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, str]]:
    """La instalación con cuentas y la vivienda ficticia en Bs como caso por defecto; Ana entra."""
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    monkeypatch.setattr(rutas_hoja, "_hoy", lambda: HOY)
    copiar_instalacion(plantilla_con_cuentas(tmp_path / "instalacion"))
    ruta = config.ruta_caso_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            sembrar_catalogo(sesion)
            declarar_moneda_de_la_carpeta(
                sesion, "Bs", responsable=ANA, ahora=datetime(2026, 11, 2, 8, 0)
            )
            proyecto = crear_proyecto(sesion, OBRA, dominio=Dominio.CIVIL)
            declarar_moneda(sesion, proyecto, "Bs", responsable=ANA)
            sesion.commit()
    finally:
        motor.dispose()
    caso_web.olvidar_todo()
    hoja_borradores.olvidar_todo()
    yield con_cuenta(app, "ana")
    caso_web.olvidar_todo()
    hoja_borradores.olvidar_todo()
    dependencias.cerrar_motores()


def _borrador_con_la_vivienda(navegador: TestClient, ficha: str, cantidades: dict[str, str]):
    """Abre un borrador en blanco de la vivienda y le agrega cada partida con su cantidad."""
    respuesta = navegador.post(
        "/v1/hoja/borradores", json={"proyecto": OBRA, "version": None}, headers=protegida(ficha)
    )
    assert respuesta.status_code == 201, respuesta.text
    id_, rev = respuesta.json()["id"], 0
    for codigo, cantidad in cantidades.items():
        agregada = navegador.post(
            f"/v1/hoja/borradores/{id_}/partidas",
            json={"rev": rev, "codigo": codigo, "cantidad": cantidad, "calculo": "", "nota": ""},
            headers=protegida(ficha),
        )
        assert agregada.status_code == 200, agregada.text
        rev = agregada.json()["rev"]
    return id_, rev


def _rendimientos(navegador: TestClient, ficha: str, id_: str, cuerpo: dict):
    return navegador.post(
        f"/v1/hoja/borradores/{id_}/plan/rendimientos", json=cuerpo, headers=protegida(ficha)
    )


SIN_PLAN_EN_MESES = (
    "El plan desde los rendimientos tendría 501 períodos y la matriz admite 500: asigne más "
    "cuadrillas a las partidas largas."
)
NI_EN_MESES = (
    "El plan desde los rendimientos tendría 501 meses y la matriz admite 500 períodos: en «Plan y "
    "equilibrio» asigne más cuadrillas a las partidas largas, haga el plan desde los rendimientos "
    "por meses y vuelva a guardar."
)
POR_MESES = (
    "El plan por días tendría 10.000 períodos y la matriz admite 500: se armó por meses de 20 días "
    "hábiles (500 períodos). Puede rehacerlo con cuadrillas en «Plan y equilibrio»."
)
CUERPO_DIA = {"cuadrillas": {}, "paralelas": [], "unidad": "dia"}


def _guardar(cliente, ficha: str, id_: str, rev: int):
    return cliente.post(
        f"/v1/hoja/borradores/{id_}/guardar",
        json={"rev": rev, "fuente": "Medición en sitio"},
        headers=protegida(ficha),
    )


def _versiones_guardadas() -> list[str]:
    motor = crear_motor(f"sqlite:///{config.ruta_caso_por_defecto().as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            return list(sesion.scalars(select(models.Presupuesto.codigo)))
    finally:
        motor.dispose()


# --- RF-198: el 422 de un plan que no cabe ----------


def test_un_plan_de_501_dias_es_422_con_la_salida_y_de_500_cabe(navegador) -> None:
    cliente, ficha = navegador
    id_, rev = _borrador_con_la_vivienda(cliente, ficha, {"OBRA-01": "2.254,5"})
    r = _rendimientos(cliente, ficha, id_, {"rev": rev, **CUERPO_DIA})
    assert (r.status_code, r.json()["detalle"]) == (422, DEMASIADO_LARGO)
    # El borrador queda como estaba: el mismo `rev`, sin plan.
    assert cliente.get(f"/v1/hoja/borradores/{id_}").json()["resumen"]["rev"] == rev
    # En semanas sí cabe: 501 ÷ 5 = 100,2 → 101 semanas.
    r = _rendimientos(cliente, ficha, id_, {"rev": rev, **CUERPO_DIA, "unidad": "semana"})
    assert r.status_code == 200, r.text
    assert len(r.json()["plan"]["etiquetas"]) == 101


def test_un_plan_de_exactamente_500_dias_cabe(navegador) -> None:
    cliente, ficha = navegador
    id_, rev = _borrador_con_la_vivienda(cliente, ficha, {"OBRA-01": "2.250"})
    r = _rendimientos(cliente, ficha, id_, {"rev": rev, **CUERPO_DIA})
    assert r.status_code == 200, r.text
    assert len(r.json()["plan"]["etiquetas"]) == 500


def test_en_meses_demasiado_largo_el_422_dice_que_solo_queda_asignar_cuadrillas(navegador) -> None:
    cliente, ficha = navegador
    # 45.090 ÷ 4,5 = 10.020 días = 501 meses de 20 días hábiles
    id_, rev = _borrador_con_la_vivienda(cliente, ficha, {"OBRA-01": "45.090"})
    r = _rendimientos(cliente, ficha, id_, {"rev": rev, **CUERPO_DIA, "unidad": "mes"})
    assert (r.status_code, r.json()["detalle"]) == (422, SIN_PLAN_EN_MESES)


# --- RF-193: la primera versión que ni en meses cabe, por HTTP ----------


def test_guardar_la_primera_version_que_ni_en_meses_cabe_es_422_y_no_guarda_nada(navegador) -> None:
    cliente, ficha = navegador
    id_, rev = _borrador_con_la_vivienda(cliente, ficha, {"OBRA-01": "45.004,5"})
    r = _guardar(cliente, ficha, id_, rev)
    assert (r.status_code, r.json()["detalle"]) == (422, NI_EN_MESES)
    assert _versiones_guardadas() == []
    # El borrador sigue abierto, con su `rev`: se puede crear el plan y volver a guardar.
    assert cliente.get(f"/v1/hoja/borradores/{id_}").json()["resumen"]["rev"] == rev


def test_el_ultimo_tamano_que_cabe_en_meses_se_guarda_y_lo_dice(navegador) -> None:
    cliente, ficha = navegador
    id_, rev = _borrador_con_la_vivienda(cliente, ficha, {"OBRA-01": "45.000"})
    r = _guardar(cliente, ficha, id_, rev)
    assert r.status_code == 200, r.text
    assert r.json()["codigo"] == "001" and r.json()["mensaje"].endswith(POR_MESES)


def test_un_plan_ya_elegido_se_guarda_sin_aviso_y_tal_cual(navegador) -> None:
    cliente, ficha = navegador
    id_, rev = _borrador_con_la_vivienda(cliente, ficha, {"OBRA-01": "2.254,5"})
    elegido = _rendimientos(cliente, ficha, id_, {"rev": rev, **CUERPO_DIA, "unidad": "semana"})
    assert elegido.status_code == 200, elegido.text
    r = _guardar(cliente, ficha, id_, elegido.json()["rev"])
    assert r.status_code == 200, r.text
    mensaje = r.json()["mensaje"]
    # Sin el aviso de «se armó por…»: la persona ya había elegido su plan.
    assert "matriz admite" not in mensaje and "se armó por" not in mensaje
    # Y la versión quedó con ese plan, por semanas: 101 (501 ÷ 5 = 100,2).
    motor = crear_motor(f"sqlite:///{config.ruta_caso_por_defecto().as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            abierta = hoja.abrir_version(sesion, Catalogo(sesion), OBRA, "001")
    finally:
        motor.dispose()
    etiquetas = [e for e, _ in abierta.borrador.plan]
    assert (etiquetas[0], etiquetas[-1], len(etiquetas)) == ("Semana 1", "Semana 101", 101)
