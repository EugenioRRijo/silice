"""RF-210 (hueco de la ronda 3): lo que `POST /v1/hoja/libro` deja en la Hoja, visto directo.

`tests/integration/test_api_hoja_libro.py` solo lo comprobaba de forma indirecta, por el P.U.
resultante. Aquí se mira lo llevado: el borrador vivo (sus renglones y sus parámetros) y el catálogo
de la carpeta, con los oráculos de la memoria de cálculo del libro ficticio
(`tests/fixtures/libro_apu_por_hoja.py`, a mano):

- cada renglón es TABULAR, con su origen «libro:HOJA!CELDA» (la celda de la cantidad: el encabezado
  de cada hoja del presupuesto está en la fila 3 y el renglón n en la fila 3 + n);
- los porcentajes del libro son los del borrador: «Prestaciones sociales (%)» 250 → FCAS 2,50;
  administración 15 → 0,15; utilidad 10 → 0,10; ningún APU trae bono de alimentación aparte → 0;
- la composición del catálogo es la del APU del libro: APU 1 (VF-001, m2, rendimiento 2.000):
  emulsión 0,50 con 4 % de desperdicio = 0,52 a 2,00 y arena 0,002 a 10,00; camión irrigador 1 a
  400,00 (coeficiente 1) y barredora 1 a 200,00 (coeficiente 0,5); operador 2 a 50,00 y ayudante
  3 a 30,00.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import caso_web, dependencias
from api.main import app
from api.rutas import hoja as rutas_hoja
from aplicacion import hoja_borradores
from core.budget.moneda import declarar_moneda
from core.budget.persistencia import crear_proyecto
from core.catalog import Catalogo, abrir_sesion, crear_motor
from core.contracts import Dominio, OrigenTipo
from core.contracts.apu import (
    ComposicionAPU,
    LineaEquipo,
    LineaManoObra,
    LineaMaterial,
    ParametrosCosto,
)
from operacion import config
from operacion.base_datos import preparar_base
from tests.fixtures.carpeta_aprobaciones import sembrar_vivienda
from tests.fixtures.libro_apu_por_hoja import libro_apu, libro_presupuesto_por_hojas
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

D = Decimal
HOY = date(2026, 10, 31)
VIA = "Vía ficticia por frentes"
FRENTES = ["FRENTE A", "FRENTE B"]


def _carpeta(ruta: Path) -> Path:
    """La carpeta en Bs de la vivienda, más una obra de la vía sin versiones."""
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as s:
            sembrar_vivienda(s)
            via = crear_proyecto(s, VIA, dominio=Dominio.CIVIL)
            declarar_moneda(s, via, "Bs", responsable="Ana <ana>")
            s.commit()
    finally:
        motor.dispose()
    return ruta


@pytest.fixture(scope="module")
def _plantillas(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("plantillas_huecos_hoja_libro")
    return {"instalacion": plantilla_con_cuentas(carpeta), "via.db": _carpeta(carpeta / "via.db")}


@pytest.fixture(autouse=True)
def _entorno(_plantillas: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    copiar_instalacion(_plantillas["instalacion"])
    casos = config.carpeta_casos()
    casos.mkdir(parents=True, exist_ok=True)
    (casos / "via.db").write_bytes(_plantillas["via.db"].read_bytes())
    dependencias.cerrar_motores()
    caso_web.olvidar_todo()
    hoja_borradores.olvidar_todo()
    monkeypatch.setattr(rutas_hoja, "_hoy", lambda: HOY)
    yield
    hoja_borradores.olvidar_todo()
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


@pytest.fixture
def ana() -> tuple[TestClient, str]:
    navegador, ficha = con_cuenta(app, "ana")
    elegida = navegador.post(
        "/v1/casos/actual", json={"nombre": "via.db"}, headers=protegida(ficha)
    )
    assert elegida.status_code == 200, elegida.text
    return navegador, ficha


def _llevar(cuenta):
    """Lleva el libro de APU y su presupuesto de dos frentes a la obra de la vía."""
    navegador, ficha = cuenta
    return navegador.post(
        "/v1/hoja/libro",
        files={
            "libro": ("obra_a.xlsx", libro_apu()),
            "presupuesto": ("frentes.xlsx", libro_presupuesto_por_hojas()),
        },
        data={"proyecto": VIA, "moneda": "Bs", "hoja_presupuesto": FRENTES},
        headers=protegida(ficha),
    )


def _vivo(id_: str):
    return hoja_borradores.REGISTRO._vivos[id_]


def test_cada_renglon_llevado_es_tabular_con_el_origen_de_la_celda_de_su_cantidad(ana) -> None:
    id_ = _llevar(ana).json()["borrador_id"]
    items = _vivo(id_).borrador.items_base
    assert len(items) == 10
    assert {i.origen_tipo for i in items} == {OrigenTipo.TABULAR}
    # Cinco renglones por hoja (los números 1 a 5; el 6 no tiene APU), cantidad en la columna E.
    esperado = [f"libro:{hoja}!E{3 + n}" for hoja in ("FRENTE A", "FRENTE B") for n in range(1, 6)]
    assert [i.origen_id for i in items] == esperado
    assert [i.codigo_partida for i in items[:5]] == [
        "VF-001",
        "VF-002",
        "VF-003",
        "VF-004",
        "VF-005",
    ]


def test_los_porcentajes_del_libro_son_los_del_borrador(ana) -> None:
    id_ = _llevar(ana).json()["borrador_id"]
    assert _vivo(id_).borrador.parametros == ParametrosCosto(
        fcas=D("2.50"), bono_alimentacion=D("0"), administracion=D("0.15"), utilidad=D("0.10")
    )


def test_la_composicion_del_catalogo_es_la_del_apu_del_libro(ana) -> None:
    _llevar(ana)
    motor = crear_motor(f"sqlite:///{(config.carpeta_casos() / 'via.db').as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            hallada = Catalogo(sesion).composicion("VF-001", fecha=HOY)
    finally:
        motor.dispose()
    assert hallada == ComposicionAPU(
        codigo_partida="VF-001",
        descripcion="Riego de adherencia ficticio",
        unidad="m2",
        rendimiento=D("2000"),
        materiales=(
            LineaMaterial("Emulsión asfáltica ficticia", "l", D("0.52"), D("2.00")),
            LineaMaterial("Arena de secado ficticia", "m3", D("0.002"), D("10.00")),
        ),
        equipos=(
            LineaEquipo("Camión irrigador ficticio", D("1"), D("400.00"), D("1")),
            LineaEquipo("Barredora ficticia", D("1"), D("200.00"), D("0.5")),
        ),
        mano_obra=(
            LineaManoObra("Operador ficticio", D("2"), D("50.00")),
            LineaManoObra("Ayudante ficticio", D("3"), D("30.00")),
        ),
    )
