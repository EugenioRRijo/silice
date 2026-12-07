"""Caracterización de los lectores del libro de la empresa antes de partir sus funciones largas.

Fija, con libros ficticios construidos y valores escritos a mano, las salidas tempranas y los
mensajes de `lector._leer_apu`, `lector._unir` y `lector_apu_por_hoja._leer_apu` que las demás
pruebas no tocan (rótulos ausentes, uniones con conflicto). Los oráculos salen de las celdas del
fixture (A4 descripción, A5 unidad, F5 rendimiento, A24/A25 porcentajes, G28 precio unitario).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from adapters.hoja_empresa.lector import leer_libro
from adapters.hoja_empresa.lector_apu_por_hoja import leer_libro_apu_por_hoja
from adapters.hoja_empresa.modelo import Celda, LibroNoInterpretable, Rotulo
from tests.fixtures.libro_apu_por_hoja import ApuFicticio, Material, con_celdas, libro_apu
from tests.fixtures.libros_empresa import APUS_LIMPIOS, con, construir_libro

D = Decimal


def _hoja() -> ApuFicticio:
    return ApuFicticio(
        9,
        "VF-009",
        "Partida ficticia",
        "m2",
        "1",
        materiales=(Material(1, "Cemento ficticio", "kg", "1", "0", "1"),),
        rendimiento="1",
    )


@pytest.mark.parametrize(
    ("celda", "mensaje"),
    [
        (
            "B4",
            "La hoja «APU 9» no dice la descripción (rótulo «Descripción:»): Sílice no la adivina.",
        ),
        (
            "F5",
            "La hoja «APU 9» no dice el rendimiento (rótulo «Rendimiento:»): Sílice no la adivina.",
        ),
        (
            "F24",
            "La hoja «APU 9» no dice el porcentaje de Administración: sin él no se recalcula el "
            "precio unitario.",
        ),
        (
            "F25",
            "La hoja «APU 9» no dice el porcentaje de Utilidad: sin él no se recalcula el "
            "precio unitario.",
        ),
        (
            "G28",
            "La hoja «APU 9» no tiene el PRECIO UNITARIO impreso: sin él no hay con qué comparar "
            "el recálculo.",
        ),
    ],
    ids=["descripcion", "rendimiento", "administracion", "utilidad", "precio_unitario"],
)
def test_por_hoja_lo_que_falta_dice_que_falta(celda: str, mensaje: str):
    datos = con_celdas(libro_apu((_hoja(),)), "APU 9", {celda: None})
    with pytest.raises(LibroNoInterpretable) as error:
        leer_libro_apu_por_hoja(datos, "falta.xlsx")
    assert str(error.value) == mensaje


def test_por_hoja_sin_financiamiento_ni_impuesto_valen_cero_y_sin_celda():
    datos = con_celdas(libro_apu((_hoja(),)), "APU 9", {"F26": None, "F27": None})
    a = leer_libro_apu_por_hoja(datos, "ceros.xlsx").apus[0]
    assert (a.financiamiento, a.impuesto, a.otros_impuestos) == (D(0), D(0), D(0))
    assert "financiamiento" not in a.celdas
    assert "impuesto" not in a.celdas
    assert (a.administracion, a.utilidad) == (D("0.15"), D("0.1"))
    assert a.celdas["administracion"] == Celda("APU 9", "F24")
    assert a.celdas["rendimiento"] == Celda("APU 9", "F5")
    assert a.rotulos == {Rotulo.PU: Celda("APU 9", "G28")}


def test_por_hoja_la_cabecera_de_una_hoja_completa_sale_celda_por_celda():
    a = leer_libro_apu_por_hoja(libro_apu((_hoja(),)), "completa.xlsx").apus[0]
    assert (a.hoja, a.titulo, a.unidad, a.codigo_partida) == (
        "APU 9",
        "Partida ficticia",
        "m2",
        "VF-009",
    )
    assert (a.numero, a.cantidad, a.rendimiento) == (9, D(1), D(1))
    assert a.fila_presupuesto is None
    assert (a.prestaciones, a.guardados[Rotulo.PU]) == (D("2.5"), D("1.27"))
    assert a.celdas["numero"] == Celda("APU 9", "B3")
    assert a.celdas["cantidad"] == Celda("APU 9", "D5")
    assert a.celdas["prestaciones"] == Celda("APU 9", "E20")


def _uniones(apus):
    libro = leer_libro(construir_libro(apus).datos, "union.xlsx")
    return [(p.fila, p.hoja_apu) for p in libro.partidas], [
        (a.hoja, a.fila_presupuesto) for a in libro.apus
    ]


def test_union_tres_apu_reclaman_la_fila_5_gana_el_de_pu_igual_al_de_la_fila():
    a, b, c = APUS_LIMPIOS
    apus = (
        con(a, hoja="APU-05", fila_titulo=5),
        con(b, hoja="APU-07", fila_titulo=5),
        con(c, hoja="APU-08", fila_titulo=5),
    )
    partidas, reclamos = _uniones(apus)
    assert partidas == [(5, "APU-05"), (6, "APU-07"), (7, "APU-08")]
    assert reclamos == [("APU-05", 5), ("APU-07", 5), ("APU-08", 5)]


def test_union_el_apu_que_pierde_la_fila_se_une_a_la_partida_de_su_pu_en_la_pasada_final():
    a, b, _ = APUS_LIMPIOS
    apus = (con(b, hoja="APU-07", fila_titulo=5), con(a, hoja="APU-05", fila_titulo=5))
    partidas, reclamos = _uniones(apus)
    assert partidas == [(5, "APU-07"), (6, "APU-05")]
    assert reclamos == [("APU-07", 5), ("APU-05", 5)]
