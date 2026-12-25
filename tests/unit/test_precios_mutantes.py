"""Pruebas para matar los mutantes sobrevivientes de `core/verification/precios.py` (pasada 2).

Cada «Mata N» cita la línea del mutante en `precios.py` desde NUC-E2 (pasada 3, 2026-12-23).

R11 y R12 comparan el conjunto exacto de hallazgos. Los montos se calculan a mano en la prueba
(la cuenta va en el comentario) y no con `calcular_apu`. Casos construidos y ficticios.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from core.contracts import (
    ComposicionAPU,
    Hallazgo,
    LineaEquipo,
    LineaManoObra,
    LineaMaterial,
    Severidad,
)
from core.verification.precios import PartidaPrecios, reglas_precios
from tests.fixtures.mutantes_nucleo import instantanea_precios, precio_auditado

D = Decimal
VENCIDO = date(2026, 8, 1)  # al 01/10/2026: 31 (agosto) + 30 (septiembre) = 61 días


def _regla(inst, codigo):
    return [h for regla in reglas_precios(inst) for h in regla.evaluar(None) if h.regla == codigo]


# --- R11: conversión de monedas, delta e impacto de la lista sola -----------------------------


def test_r11_convierte_con_las_dos_tasas_y_cuantifica_por_unidad():
    """Mata 135 (`* -> /`), 155 (`* -> /`, `/ -> *`, `- -> +`).

    Lista en Bs a 4 Bs/USD con precio 600; referencia 100 Bs a 2 Bs/USD.
    Desvío = (600 x 2) / (100 x 4) - 1 = 1200 / 400 - 1 = 2 -> +200,00 %.
    Delta = 100 x 4 / 2 - 600 = 200 - 600 = -400 -> impacto 400 (sin partidas: por unidad).
    """
    inst = instantanea_precios(precio_auditado(precio="600", tasa="4", referencia="100"))
    assert _regla(inst, "R11") == [
        Hallazgo(
            regla="R11",
            severidad=Severidad.ADVERTENCIA,
            descripcion=(
                "CODO: +200.00 % frente a MaPreX PLO035 "
                "(precio del 20/09/2026; evaluado al 01/10/2026)"
            ),
            impacto=D("400"),
            valor_observado=D("2"),
        )
    ]


def test_r11_un_precio_en_usd_usa_la_tasa_uno():
    """Mata 146 (`1 -> 0`). Lista en USD (150) contra una referencia de 400 Bs a 4 Bs/USD:
    desvío = (150 x 4) / (400 x 1) - 1 = 0,5 -> +50,00 %; delta = 400 x 1 / 4 - 150 = -50 -> 50.
    Con tasa 0 la división sería por cero."""
    inst = instantanea_precios(
        precio_auditado(
            precio="150",
            moneda="USD",
            tasa=None,
            referencia="400",
            moneda_referencia="Bs",
            tasa_referencia="4",
        )
    )
    assert _regla(inst, "R11") == [
        Hallazgo(
            regla="R11",
            severidad=Severidad.ADVERTENCIA,
            descripcion=(
                "CODO: +50.00 % frente a MaPreX PLO035 "
                "(precio del 20/09/2026; evaluado al 01/10/2026)"
            ),
            impacto=D("50"),
            valor_observado=D("0.5"),
        )
    ]


def test_r11_una_referencia_en_usd_usa_la_tasa_uno():
    """Mata 147 (`1 -> 0`). Lista de 800 Bs a 4 Bs/USD contra 100 USD: desvío =
    (800 x 1) / (100 x 4) - 1 = 1 -> +100,00 %; delta = 100 x 4 / 1 - 800 = -400 -> 400.
    Con tasa 0 en la referencia el desvío sería -1 (-100,00 %)."""
    inst = instantanea_precios(
        precio_auditado(
            precio="800", tasa="4", referencia="100", moneda_referencia="USD", tasa_referencia=None
        )
    )
    assert _regla(inst, "R11") == [
        Hallazgo(
            regla="R11",
            severidad=Severidad.ADVERTENCIA,
            descripcion=(
                "CODO: +100.00 % frente a MaPreX PLO035 "
                "(precio del 20/09/2026; evaluado al 01/10/2026)"
            ),
            impacto=D("400"),
            valor_observado=D("1"),
        )
    ]


def test_r11_cuenta_los_insumos_sin_referencia_y_sin_tasa():
    """Mata 172 (`+ -> -`). Un insumo sin referencia (A) y uno sin tasa (B): n = 1 + 1 = 2
    (con `-` sería 0)."""
    sin_referencia = precio_auditado(descripcion="A", referencia=None)
    sin_tasa = precio_auditado(descripcion="B", tasa=None, tasa_referencia="2")
    assert _regla(instantanea_precios(sin_referencia, sin_tasa), "R11") == [
        Hallazgo(
            regla="R11",
            severidad=Severidad.INFO,
            descripcion=(
                "2 insumos no contrastables: 1 sin referencia MaPreX (A), 1 sin tasa a su fecha (B)"
            ),
            valor_observado=D("2"),
        )
    ]


# --- R12: impacto de la lista sola y de la versión ---------------------------------------------


def test_r12_sin_partidas_el_impacto_es_la_erosion_por_unidad_en_valor_absoluto():
    """Mata 123 (`delete not`). Erosión -12,5 por unidad y lista sola: impacto |-12,5| = 12,5
    (con la mutación entraría al bucle sin partidas y daría 0)."""
    inst = instantanea_precios(precio_auditado(fecha_precio=VENCIDO, erosion="-12.5"))
    assert _regla(inst, "R12") == [
        Hallazgo(
            regla="R12",
            severidad=Severidad.ADVERTENCIA,
            descripcion="CODO: precio del 01/08/2026 con 61 días al 01/10/2026 (plazo 30)",
            impacto=D("12.5"),
            valor_observado=D("61"),
            valor_esperado=D("30"),
        )
    ]


def _composicion_de_tres_lineas() -> ComposicionAPU:
    return ComposicionAPU(
        codigo_partida="X",
        descripcion="Muro",
        unidad="m2",
        rendimiento=D("2"),
        materiales=(LineaMaterial("Cemento", "saco", D("3"), D("10")),),
        equipos=(LineaEquipo("Mezcladora", D("1"), D("100"), D("0.5")),),
        mano_obra=(LineaManoObra("Obrero", D("2"), D("20")),),
    )


def _una_linea(insumo: int) -> PartidaPrecios:
    composicion = ComposicionAPU(
        "C", "Aparte", "m2", D("1"), (LineaMaterial("Arena", "m3", D(1), D(1)),)
    )
    return PartidaPrecios("C", D("7"), composicion, (insumo,))


def _version() -> tuple[PartidaPrecios, ...]:
    composicion = _composicion_de_tres_lineas()
    return (
        PartidaPrecios("A", D("4"), composicion, (10, 20, 30)),
        PartidaPrecios("B", D("1"), composicion, (10, 20, 30)),
        _una_linea(99),  # no usa ninguno de los tres insumos: no suma ni se cita
    )


def test_r12_con_version_el_impacto_es_la_variacion_del_total_por_insumo():
    """Mata 125 (`0 -> 1`), 101, 105 y 109 (`== -> !=`), 101 y 109 (`+ -> -`: la R11 del mismo
    caso suma 100 y restarlo deja negativos el cemento y el obrero), 106 y 110 (`+ -> -` en los
    tramos de `insumos`) y 130 (`* -> /`, `- -> +`).

    APU X (rendimiento 2): 3 sacos a 10; 1 mezcladora a 100 con depreciación 0,5; 2 obreros a 20.
    Administración y utilidad en cascada: 1,15 x 1,10 = 1,265. Erosión de 10 por unidad en cada
    insumo, partidas A (cantidad 4) y B (cantidad 1) que lo usan: 5 en total.
      Material: la variación del costo directo es 3 x 10 = 30 (no se divide) -> PU +37,95;
                impacto = 5 x 37,95 = 189,75.
      Equipo:   1 x 10 x 0,5 / 2 = 2,5 -> PU +3,1625; impacto = 5 x 3,1625 = 15,8125.
      Mano de obra: 2 x 10 x (1 + 6) / 2 = 70 (el bono no cambia) -> PU +88,55; impacto = 5 x
                88,55 = 442,75.
    """
    precios = [
        precio_auditado(insumo_id=10, descripcion="CEMENTO", fecha_precio=VENCIDO, erosion="10"),
        precio_auditado(insumo_id=20, descripcion="MEZCLADORA", fecha_precio=VENCIDO, erosion="10"),
        precio_auditado(insumo_id=30, descripcion="OBRERO", fecha_precio=VENCIDO, erosion="10"),
    ]
    inst = instantanea_precios(*precios, partidas=_version())
    esperados = [("CEMENTO", D("189.75")), ("MEZCLADORA", D("15.8125")), ("OBRERO", D("442.75"))]
    assert _regla(inst, "R12") == [
        Hallazgo(
            regla="R12",
            severidad=Severidad.ADVERTENCIA,
            descripcion=(f"{nombre}: precio del 01/08/2026 con 61 días al 01/10/2026 (plazo 30)"),
            impacto=impacto,
            origen_ids=("A", "B"),
            valor_observado=D("61"),
            valor_esperado=D("30"),
        )
        for nombre, impacto in esperados
    ]


def test_las_lineas_de_la_partida_y_sus_insumos_van_alineadas():
    """Una partida con tres líneas y solo un insumo declarado es un dato inconsistente:
    `zip(..., strict=True)` lo rechaza en vez de truncar en silencio. En la pasada 2 mataba el
    único `strict`; desde NUC-E2 cada grupo tiene el suyo y los mata la prueba siguiente."""
    desalineada = PartidaPrecios("A", D("4"), _composicion_de_tres_lineas(), (10,))
    inst = instantanea_precios(
        precio_auditado(insumo_id=10, fecha_precio=VENCIDO, erosion="10"), partidas=(desalineada,)
    )
    with pytest.raises(ValueError, match="zip"):
        _regla(inst, "R12")


# --- Pasada 3 (NUC-E2): cada grupo de líneas con su tramo de insumos ---------------------------

_CEMENTO = LineaMaterial("Cemento", "saco", D("3"), D("10"))
_ARENA = LineaMaterial("Arena", "m3", D("1"), D("5"))
_MEZCLADORA = LineaEquipo("Mezcladora", D("1"), D("100"), D("0.5"))
_VIBRADOR = LineaEquipo("Vibrador", D("1"), D("40"), D("0.5"))


@pytest.mark.parametrize(
    ("composicion", "insumos"),
    [
        pytest.param(
            ComposicionAPU("A", "Muro", "m2", D("2"), materiales=(_CEMENTO, _ARENA)),
            (10,),
            id="un-material-sin-insumo",
        ),
        pytest.param(
            ComposicionAPU(
                "A", "Muro", "m2", D("2"), materiales=(_CEMENTO,), equipos=(_MEZCLADORA, _VIBRADOR)
            ),
            (10, 20),
            id="un-equipo-sin-insumo",
        ),
        pytest.param(_composicion_de_tres_lineas(), (10, 20, 30, 40), id="un-insumo-de-mas"),
    ],
)
def test_cada_grupo_de_lineas_va_alineado_con_su_tramo_de_insumos(composicion, insumos):
    """Mata 102, 106 y 110 (`strict=True -> False`), uno por caso. `insumos` va alineado con
    (*materiales, *equipos, *mano_obra) y cada grupo toma su tramo: si el de materiales, el de
    equipos o el de mano de obra no casa con su grupo, `zip(..., strict=True)` lo rechaza en vez de
    recortar el grupo en silencio. Sin desalineación no hay a quién recortar: los tres casos
    dejan sin pareja una línea o un insumo de un solo grupo."""
    partida = PartidaPrecios("A", D("4"), composicion, insumos)
    inst = instantanea_precios(
        precio_auditado(insumo_id=10, fecha_precio=VENCIDO, erosion="10"), partidas=(partida,)
    )
    with pytest.raises(ValueError, match="zip"):
        _regla(inst, "R12")


def test_r12_la_erosion_se_suma_al_precio_de_un_equipo_mas_barato_que_ella():
    """Mata 105 (`+ -> -`). La erosión se SUMA al precio del equipo: con un vibrador de 40 y una
    erosión de 50, restarla daría un precio negativo, que el contrato rechaza.

    APU E (rendimiento 1): el vibrador a 40 con depreciación 0,5, sin materiales ni obreros.
      Costo directo antes = 1 x 40 x 0,5 / 1 = 20; después (40 + 50 = 90) = 1 x 90 x 0,5 = 45.
      Variación = 25 -> PU +25 x 1,15 x 1,10 = +31,625; la partida E tiene cantidad 2:
      impacto = 2 x 31,625 = 63,25.
    """
    composicion = ComposicionAPU("E", "Vibrado", "m3", D("1"), equipos=(_VIBRADOR,))
    inst = instantanea_precios(
        precio_auditado(insumo_id=20, descripcion="VIBRADOR", fecha_precio=VENCIDO, erosion="50"),
        partidas=(PartidaPrecios("E", D("2"), composicion, (20,)),),
    )
    assert _regla(inst, "R12") == [
        Hallazgo(
            regla="R12",
            severidad=Severidad.ADVERTENCIA,
            descripcion="VIBRADOR: precio del 01/08/2026 con 61 días al 01/10/2026 (plazo 30)",
            impacto=D("63.25"),
            origen_ids=("E",),
            valor_observado=D("61"),
            valor_esperado=D("30"),
        )
    ]


def test_r12_cada_equipo_y_cada_obrero_toma_su_insumo_en_orden():
    """Mata 106 y 110 (`[::-1]` en el tramo de equipos y en el de mano de obra). Dos equipos y dos
    obreros de cantidades distintas: si el tramo se invierte, la erosión cae en la otra línea.

    APU O (rendimiento 1, partida de cantidad 1), sin materiales; insumos (20, 21, 30, 31):
      equipos: 1 x 100 con depreciación 0,5 (insumo 20) y 3 x 40 con depreciación 0,5 (21);
      obreros: 2 x 20 (insumo 30) y 5 x 30 (31). Erosión de 10 en los insumos 20 y 30.
      Insumo 20: 1 x 10 x 0,5 / 1 = 5 -> PU +5 x 1,265 = 6,325 (invertido: 3 x 10 x 0,5 = 15).
      Insumo 30: 2 x 10 x (1 + 6) / 1 = 140 -> PU +140 x 1,265 = 177,1 (invertido: 5 x 10 x 7).
    """
    composicion = ComposicionAPU(
        "O",
        "Obra",
        "m3",
        D("1"),
        equipos=(_MEZCLADORA, LineaEquipo("Vibrador", D("3"), D("40"), D("0.5"))),
        mano_obra=(
            LineaManoObra("Obrero", D("2"), D("20")),
            LineaManoObra("Ayudante", D("5"), D("30")),
        ),
    )
    inst = instantanea_precios(
        precio_auditado(insumo_id=20, descripcion="MEZCLADORA", fecha_precio=VENCIDO, erosion="10"),
        precio_auditado(insumo_id=30, descripcion="OBRERO", fecha_precio=VENCIDO, erosion="10"),
        partidas=(PartidaPrecios("O", D("1"), composicion, (20, 21, 30, 31)),),
    )
    assert [h.impacto for h in _regla(inst, "R12")] == [D("6.325"), D("177.1")]
