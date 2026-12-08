"""Pruebas para matar los mutantes sobrevivientes de `core/verification/valuaciones.py` (pasada 2).

R13 y R14 comparan el conjunto exacto de hallazgos sobre instantáneas construidas y ficticias.
Las fronteras (`<=`, `>`) se prueban con el valor justo en el umbral y el siguiente. Los montos y
las fechas de cada caso se calculan a mano en el comentario.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from core.contracts import Hallazgo, Severidad
from core.verification.valuaciones import (
    FuenteYFechasDeValuacion,
    InstantaneaDeControl,
    LineaValuacion,
    PartidaBase,
    Valuacion,
    ValuacionDentroDelPresupuesto,
)

D = Decimal


def _dias_corridos(desde: date, hasta: date) -> int:
    """Calendario de prueba: todos los días cuentan como hábiles (4 a 9 de enero = 6 días)."""
    return (hasta - desde).days + 1


def _v(numero: str, desde: date, hasta: date, lineas: tuple[LineaValuacion, ...] = ()) -> Valuacion:
    return Valuacion(
        id=0,
        numero=numero,
        desde=desde,
        hasta=hasta,
        fecha=hasta,
        inspector="Ing. Ficticio",
        lineas=lineas,
    )


def _instantanea(*valuaciones: Valuacion, partidas: tuple[PartidaBase, ...] = ()):
    return InstantaneaDeControl(
        corte=date(2026, 1, 31),
        inicio=date(2026, 1, 1),
        partidas=partidas,
        valuaciones=valuaciones,
        habiles_entre=_dias_corridos,
    )


def _r14(*valuaciones: Valuacion) -> list[Hallazgo]:
    return FuenteYFechasDeValuacion(_instantanea(*valuaciones)).evaluar(None)


def _error(descripcion: str, clave: str) -> Hallazgo:
    return Hallazgo("R14", Severidad.ERROR, descripcion, origen_ids=(f"valuacion:{clave}",))


# --- LineaValuacion ---------------------------------------------------------------------------


@pytest.mark.parametrize("cantidad", [5, D("NaN"), D("Infinity"), D("-Infinity")])
def test_una_cantidad_que_no_es_un_decimal_finito_se_rechaza_con_value_error(cantidad):
    """Mata 69 (`or -> and`): un `int` y un `Decimal` no finito son ValueError (con `and`, el
    `int` lanzaría AttributeError, NaN un InvalidOperation e Infinity pasaría sin error)."""
    with pytest.raises(ValueError, match="Decimal finito"):
        LineaValuacion("P-1", cantidad)


def test_la_cantidad_cero_es_valida_y_la_negativa_no():
    """Mata 71 (`< -> <=`): 0 se acepta; -0,01 se rechaza como negativa."""
    assert LineaValuacion("P-1", D("0")).cantidad == D("0")
    with pytest.raises(ValueError, match="no puede ser negativa"):
        LineaValuacion("P-1", D("-0.01"))


# --- R13 --------------------------------------------------------------------------------------


def _r13(*cantidades_por_valuacion: str):
    base = (PartidaBase("P-1", D("100"), D("12.5"), "O-1"),)
    valuaciones = tuple(
        _v(f"V-{i}", date(2026, 1, 1 + i), date(2026, 1, 1 + i), (LineaValuacion("P-1", D(c)),))
        for i, c in enumerate(cantidades_por_valuacion, start=1)
    )
    return ValuacionDentroDelPresupuesto(_instantanea(*valuaciones, partidas=base)).evaluar(None)


def test_r13_lo_valuado_igual_a_lo_presupuestado_pasa():
    """Contraste de 195 (`<= -> <` y `< -> <=` en `antes <= cantidad < acumulado`): 60 + 40 = 100,
    igual a la cantidad de la línea base, no excede."""
    assert _r13("60", "40") == []


def test_r13_agregar_algo_a_una_partida_ya_completa_la_excede_desde_esa_valuacion():
    """Mata 195 (`<= -> <`). V-1 deja la partida en exactamente 100 y V-2 suma 5: acumulado 105,
    exceso 5 desde V-2, impacto 5 x 12,5 = 62,5. Con `<` el borde `antes == 100` no se vería."""
    assert _r13("100", "5") == [
        Hallazgo(
            regla="R13",
            severidad=Severidad.ERROR,
            descripcion=(
                "la partida P-1 lleva 105 valuados y la linea base presupuesta 100: "
                "exceso de 5 desde la valuacion V-2"
            ),
            impacto=D("62.5"),
            origen_ids=("valuacion:V-2:P-1", "O-1"),
            valor_observado=D("105"),
            valor_esperado=D("100"),
        )
    ]


def test_r13_solo_la_partida_que_el_plan_no_programa_es_advertencia():
    """Mata 214 (`delete not`): P-1 programada no se cita; P-2 sin programar si."""
    base = (
        PartidaBase("P-1", D("10"), D("1"), "O-1", programada=True),
        PartidaBase("P-2", D("10"), D("1"), "O-2", programada=False),
    )
    hallazgos = ValuacionDentroDelPresupuesto(_instantanea(partidas=base)).evaluar(None)
    assert hallazgos == [
        Hallazgo(
            regla="R13",
            severidad=Severidad.ADVERTENCIA,
            descripcion=(
                "la partida P-2 esta presupuestada y el plan de la linea base no la programa "
                "en ningun periodo"
            ),
            origen_ids=("O-2",),
        )
    ]


# --- R14 --------------------------------------------------------------------------------------


def test_r14_una_valuacion_de_un_solo_dia_es_coherente():
    """Mata 277 (`> -> >=`): desde = hasta = 5 de enero no «empieza después de su fin»."""
    assert _r14(_v("V-1", date(2026, 1, 5), date(2026, 1, 5))) == []


def test_r14_una_valuacion_de_un_dia_cuenta_para_los_solapes():
    """Mata 325 (`<= -> <`). V-1 (1 a 1 de enero) cae dentro de V-2 (1 a 10): se solapan. Si el
    día único no fuera «válido», el solape no se vería."""
    hallazgos = _r14(
        _v("V-1", date(2026, 1, 1), date(2026, 1, 1)),
        _v("V-2", date(2026, 1, 1), date(2026, 1, 10)),
    )
    assert hallazgos == [
        _error(
            "el periodo de la valuacion V-2 (2026-01-01 a 2026-01-10) se solapa con el de la "
            "V-1 (2026-01-01 a 2026-01-01)",
            "V-2",
        )
    ]


def test_r14_dos_periodos_que_comparten_solo_un_dia_se_solapan():
    """Mata 337 (`<= -> <`). V-1 (10 a 20 de enero) y V-2 (1 a 10): comparten el día 10."""
    hallazgos = _r14(
        _v("V-1", date(2026, 1, 10), date(2026, 1, 20)),
        _v("V-2", date(2026, 1, 1), date(2026, 1, 10)),
    )
    assert hallazgos == [
        _error(
            "el periodo de la valuacion V-2 (2026-01-01 a 2026-01-10) se solapa con el de la "
            "V-1 (2026-01-10 a 2026-01-20)",
            "V-2",
        )
    ]


def test_r14_un_hueco_de_exactamente_un_dia_se_informa():
    """Mata 382 (`> -> >=`). V-1 termina el 9 y V-2 empieza el 11: falta solo el día 10
    (primero = último = 10), 1 día hábil en el calendario de prueba. Es INFO."""
    hallazgos = _r14(
        _v("V-1", date(2026, 1, 1), date(2026, 1, 9)),
        _v("V-2", date(2026, 1, 11), date(2026, 1, 20)),
    )
    assert hallazgos == [
        Hallazgo(
            "R14",
            Severidad.INFO,
            "entre las valuaciones V-1 y V-2 hay 1 dia(s) habil(es) sin cubrir "
            "(2026-01-10 a 2026-01-10)",
            origen_ids=("valuacion:V-2",),
        )
    ]


def test_r14_los_huecos_cuentan_la_valuacion_de_un_dia():
    """Mata 375 (`<= -> <`). V-1 (1 a 5), V-2 (10 a 10, un día) y V-3 (11 a 15): el único hueco
    es del 6 al 9 (4 días); V-2 y V-3 son contiguas. Sin V-2 el hueco iría del 6 al 10 (5)."""
    hallazgos = _r14(
        _v("V-1", date(2026, 1, 1), date(2026, 1, 5)),
        _v("V-2", date(2026, 1, 10), date(2026, 1, 10)),
        _v("V-3", date(2026, 1, 11), date(2026, 1, 15)),
    )
    assert hallazgos == [
        Hallazgo(
            "R14",
            Severidad.INFO,
            "entre las valuaciones V-1 y V-2 hay 4 dia(s) habil(es) sin cubrir "
            "(2026-01-06 a 2026-01-09)",
            origen_ids=("valuacion:V-2",),
        )
    ]
