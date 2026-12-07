"""Caracterización de `extender_semanas` (CRONOGRAMA con más semanas que el bloque de la plantilla).

Caso construido, sin datos reales. Fija el estado completo de la salida (celdas, anchos, combinadas,
condicionales, área de impresión, fórmulas de otras hojas, gráficos y notas) y cada salida temprana.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from adapters.hoja_empresa.escritor.calculos import Evaluador
from adapters.hoja_empresa.escritor.hoja import CeldaSalida, HojaSalida, LibroSalida
from adapters.hoja_empresa.escritor.programacion import extender_semanas

D = Decimal


def _armar(
    *, fin: int = 30, dsem: str | int = 2, nombre_dsem: bool = True, encabezado: bool = True
):
    libro = LibroSalida()
    h = libro.agregar(HojaSalida("CRONOGRAMA"))
    h.celdas[(1, 1)] = CeldaSalida(valor=D(dsem) if isinstance(dsem, int) else dsem)
    if encabezado:
        for i in range(1, 5):
            h.celdas[(3, 2 + i)] = CeldaSalida(valor=D(i))
    h.celdas[(3, 2)] = CeldaSalida(valor="Fin")
    h.celdas[(4, 2)] = CeldaSalida(valor=D(fin))
    h.celdas[(5, 2)] = CeldaSalida(valor=D(7))
    h.celdas[(4, 3)] = CeldaSalida(valor=D(1))
    h.celdas[(4, 4)] = CeldaSalida(formula="=C4+1")
    h.celdas[(4, 5)] = CeldaSalida(formula="=D4+1")
    h.celdas[(4, 6)] = CeldaSalida(formula="=E4+$A$1")
    h.celdas[(5, 6)] = CeldaSalida(valor="x")
    h.anchos[6] = (4.5, False)
    h.combinadas = [(1, 3, 1, 6), (2, 1, 2, 2)]
    h.condicionales = [("$C$4:$Q$4 A1", {"t": 1}, None)]
    h.impresion = {"area": "CRONOGRAMA!$A$1:$F$10"}
    otra = libro.agregar(HojaSalida("CURVA"))
    otra.celdas[(1, 1)] = CeldaSalida(formula="=SUM(CRONOGRAMA!$C$3:$F$3)")
    otra.celdas[(2, 1)] = CeldaSalida(formula="=SUM(MIN(N($C$4),4))")
    otra.celdas[(3, 1)] = CeldaSalida(formula="=SUM(CRONOGRAMA!C3:E3)")
    otra.celdas[(4, 1)] = CeldaSalida(valor="texto")
    otra.graficos = [
        SimpleNamespace(series=[{"name": "=CRONOGRAMA!$C$3:$F$3", "values": "=A1:B2"}])
    ]
    nombres = {"DSEM": "=CRONOGRAMA!$A$1"} if nombre_dsem else {}
    ctx = SimpleNamespace(
        salida=libro,
        nombres=nombres,
        es=lambda hoja, logica: hoja == logica,
    )
    return ctx, Evaluador(libro, nombres), h, otra


def _foto(h: HojaSalida) -> dict:
    return {
        "celdas": {k: (c.valor, c.formula) for k, c in sorted(h.celdas.items())},
        "anchos": h.anchos,
        "combinadas": h.combinadas,
        "condicionales": h.condicionales,
        "impresion": h.impresion,
    }


def test_extiende_el_bloque_y_reescribe_los_rangos() -> None:
    ctx, ev, h, otra = _armar()
    assert extender_semanas(ctx, ev) == 11
    foto = _foto(h)
    assert foto["celdas"][(3, 7)] == (D(5), None)
    assert foto["celdas"][(3, 17)] == (D(15), None)
    assert foto["celdas"][(4, 7)] == (None, "=F4+$A$1")
    assert foto["celdas"][(4, 17)] == (None, "=P4+$A$1")
    assert foto["celdas"][(5, 12)] == ("x", None)
    assert (3, 18) not in foto["celdas"]
    assert len(foto["celdas"]) == 13 + 11 * 3
    assert sorted(foto["anchos"]) == [6, *range(7, 18)]
    assert set(foto["anchos"].values()) == {(4.5, False)}
    assert foto["combinadas"] == [(1, 3, 1, 17), (2, 1, 2, 2)]
    assert foto["condicionales"] == [("$C$4:$Q$4 A1", {"t": 1}, None)]
    assert foto["impresion"] == {"area": "CRONOGRAMA!$A$1:$Q$10"}
    assert otra.celdas[(1, 1)].formula == "=SUM(CRONOGRAMA!$C$3:$Q$3)"
    assert otra.celdas[(2, 1)].formula == "=SUM(MIN(N($C$4),4))"
    assert otra.celdas[(3, 1)].formula == "=SUM(CRONOGRAMA!C3:E3)"
    assert otra.graficos[0].series == [{"name": "=CRONOGRAMA!$C$3:$Q$3", "values": "=A1:B2"}]
    assert [(n.dato, n.valor, n.origen, n.nota) for n in ctx.salida.notas] == [
        (
            "Semanas del cronograma",
            "15",
            "CRONOGRAMA!C3",
            "la obra dura más de 4 semanas: se añadieron 11 columnas al Gantt y a la curva S",
        )
    ]


def test_sin_hoja_cronograma() -> None:
    ctx, ev, _h, _o = _armar()
    ctx.es = lambda hoja, logica: False
    assert extender_semanas(ctx, ev) == 0
    assert ctx.salida.notas == []


def test_sin_encabezado_de_semanas() -> None:
    ctx, ev, h, _o = _armar(encabezado=False)
    antes = _foto(h)
    assert extender_semanas(ctx, ev) == 0
    assert _foto(h) == antes


def test_sin_nombre_dsem_o_dsem_no_positivo() -> None:
    for kw in ({"nombre_dsem": False}, {"dsem": 0}, {"dsem": "abc"}):
        ctx, ev, h, _o = _armar(**kw)
        antes = _foto(h)
        assert extender_semanas(ctx, ev) == 0
        assert _foto(h) == antes
        assert ctx.salida.notas == []


def test_no_extiende_si_cabe_en_el_bloque() -> None:
    ctx, ev, h, _o = _armar(fin=4)
    for i in range(5, 13):  # el bloque ya trae las 12 semanas del mínimo
        h.celdas[(3, 2 + i)] = CeldaSalida(valor=D(i))
    assert extender_semanas(ctx, ev) == 0
    assert ctx.salida.notas == []


def test_no_extiende_si_pasa_de_xfd_y_lo_anota() -> None:
    ctx, ev, h, _o = _armar(fin=40000, dsem=1)
    n_celdas = len(h.celdas)
    assert extender_semanas(ctx, ev) == 0
    assert len(h.celdas) == n_celdas
    assert [(n.dato, n.valor, n.origen, n.nota) for n in ctx.salida.notas] == [
        (
            "Semanas del cronograma no añadidas",
            "",
            "CRONOGRAMA!C3",
            "la obra necesitaría más semanas de las que caben hasta la columna XFD (la última de "
            "Excel); el bloque se dejó con sus 4 semanas",
        )
    ]


def test_el_tope_de_min_sube_con_el_bloque_solo_si_es_el_numero_de_semanas() -> None:
    # Bloque de 4 semanas (C3:F3), obra de 30 días con semanas de 2 días: 15 semanas, 11 añadidas.
    ctx, ev, _h, otra = _armar()
    otra.celdas[(5, 1)] = CeldaSalida(formula="=SUM(CRONOGRAMA!$C$3:$F$3)+MIN(N($C$4),4)")
    otra.celdas[(6, 1)] = CeldaSalida(formula="=SUM(CRONOGRAMA!$C$3:$F$3)+MIN(N($C$4),5)")
    assert extender_semanas(ctx, ev) == 11
    # el rango pasa de F a Q (4 + 11 = 15 semanas) y el tope 4 pasa a 15
    assert otra.celdas[(5, 1)].formula == "=SUM(CRONOGRAMA!$C$3:$Q$3)+MIN(N($C$4),15)"
    # un tope que no es el número de semanas no se toca
    assert otra.celdas[(6, 1)].formula == "=SUM(CRONOGRAMA!$C$3:$Q$3)+MIN(N($C$4),5)"


def test_cociente_que_desborda_el_contexto_decimal_no_extiende_y_lo_anota() -> None:
    # 1E+999990 / 1E-999990 = 1E+1999980 supera Emax: Decimal lanza Overflow (ArithmeticError).
    ctx, ev, h, _o = _armar(fin=0, dsem=0)
    h.celdas[(1, 1)] = CeldaSalida(valor=D("1E-999990"))
    h.celdas[(4, 2)] = CeldaSalida(valor=D("1E+999990"))
    n_celdas = len(h.celdas)
    assert extender_semanas(ctx, ev) == 0
    assert len(h.celdas) == n_celdas
    assert [n.dato for n in ctx.salida.notas] == ["Semanas del cronograma no añadidas"]


def test_cociente_no_finito_no_extiende_y_lo_anota() -> None:
    ctx, ev, h, _o = _armar()
    h.celdas[(4, 2)] = CeldaSalida(valor=D("Infinity"))
    n_celdas = len(h.celdas)
    assert extender_semanas(ctx, ev) == 0
    assert len(h.celdas) == n_celdas
    assert [n.dato for n in ctx.salida.notas] == ["Semanas del cronograma no añadidas"]
