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

from decimal import Decimal

from aplicacion import hoja_borradores
from core.catalog import Catalogo, abrir_sesion, crear_motor
from core.contracts import OrigenTipo
from core.contracts.apu import (
    ComposicionAPU,
    LineaEquipo,
    LineaManoObra,
    LineaMaterial,
    ParametrosCosto,
)
from operacion import config
from tests.integration import test_api_hoja_libro as base

D = Decimal
_plantillas = base._plantillas  # los mismos fixtures: la carpeta de la vía, sin versiones
_entorno = base._entorno
ana = base.ana


def _vivo(id_: str):
    return hoja_borradores.REGISTRO._vivos[id_]


def test_cada_renglon_llevado_es_tabular_con_el_origen_de_la_celda_de_su_cantidad(ana) -> None:
    id_ = base._llevar(ana).json()["borrador_id"]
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
    id_ = base._llevar(ana).json()["borrador_id"]
    assert _vivo(id_).borrador.parametros == ParametrosCosto(
        fcas=D("2.50"), bono_alimentacion=D("0"), administracion=D("0.15"), utilidad=D("0.10")
    )


def test_la_composicion_del_catalogo_es_la_del_apu_del_libro(ana) -> None:
    base._llevar(ana)
    motor = crear_motor(f"sqlite:///{(config.carpeta_casos() / 'via.db').as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            hallada = Catalogo(sesion).composicion("VF-001", fecha=base.HOY)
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
