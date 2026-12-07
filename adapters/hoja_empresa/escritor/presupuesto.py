"""PRESUPUESTO regenerado en las mismas filas y columnas del original (spec 1.5, F-D4 y F-D5).

La hoja se copia celda a celda (cabeceras, capítulos, totales y estilos en su sitio) y en cada fila
de partida se reescriben las columnas calculadas:

- F = `=<ident>_REND`; H…P = `=<ident>_MAT` … `=<ident>_PU` (nombres del APU uniforme, nunca
  `INDIRECT` con texto: causa C1/C2);
- G conserva su fórmula de cantidad (SUMIF a MEDICIONES u otra) con el valor que usó Silice;
- Q = `=G*P`, R = `=ROUND(P-(N+O),2)`, S = `=IF(SUBSINIVA=0,0,Q/SUBSINIVA)`.

Una partida sin APU unido conserva sus valores guardados como literales (Silice tampoco la
recalcula). Los subtotales de capítulo suman su rango de partidas; los totales conservan su fórmula
y llevan los valores de Silice en las celdas de SUBSINIVA, IVATOT y TOTALGEN.
"""

from __future__ import annotations

from dataclasses import dataclass

from adapters.hoja_empresa.escritor.contexto import Contexto
from adapters.hoja_empresa.escritor.formulas import col_num, letra, reescribir
from adapters.hoja_empresa.escritor.hoja import HojaSalida
from adapters.hoja_empresa.modelo import PartidaLeida, Rotulo, TipoFilaEspecial, clave

__all__ = ["regenerar_presupuesto", "sembrar_totales"]

_DESGLOSE = (
    Rotulo.MAT,
    Rotulo.MO,
    Rotulo.EQ,
    Rotulo.TR,
    Rotulo.CD,
    Rotulo.ADM,
    Rotulo.SUB,
    Rotulo.UTI,
    Rotulo.PU,
)


@dataclass(frozen=True, slots=True)
class _Plan:
    """Columnas y letras que la regeneración usa en todas las filas."""

    cp: dict[str, int]
    desglose: list[int]
    col_de: dict[Rotulo, int]
    g: str
    p_: str
    q: str
    n_: str
    o_: str
    subsin: str | None


def _plan(ctx: Contexto) -> _Plan:
    perfil = ctx.perfil
    cp = {k: col_num(v) for k, v in perfil.columnas_presupuesto.items()}
    desglose = [col_num(c) for c in perfil.columnas_desglose]
    col_de = dict(zip(_DESGLOSE, desglose, strict=False))
    return _Plan(
        cp=cp,
        desglose=desglose,
        col_de=col_de,
        g=letra(cp["cantidad"]),
        p_=letra(cp["precio_unitario"]),
        q=letra(cp["monto"]),
        n_=letra(col_de[Rotulo.SUB]),
        o_=letra(col_de[Rotulo.UTI]),
        subsin="SUBSINIVA" if ctx.existe_nombre("SUBSINIVA") else None,
    )


def _hoja_apu_unida(ctx: Contexto, p: PartidaLeida) -> str | None:
    """La hoja APU de la partida si está unida a ella (y no a otra partida)."""
    if p.hoja_apu in ctx.unidos and ctx.unidos[p.hoja_apu] is p:
        return p.hoja_apu
    return None


def _rendimiento_y_desglose(
    ctx: Contexto, h: HojaSalida, p: PartidaLeida, hoja_apu: str | None, plan: _Plan
) -> None:
    """F y H…P por nombre del APU; sin APU unido, los valores guardados como literales."""
    r = p.fila
    if hoja_apu is not None:
        h.poner(r, plan.cp["rendimiento"], formula=f"={ctx.nombre_rotulo(hoja_apu, Rotulo.REND)}")
        for rot, col in plan.col_de.items():
            h.poner(r, col, formula=f"={ctx.nombre_rotulo(hoja_apu, rot)}")
        return
    for letra_col in ("F", *(letra(c) for c in plan.desglose)):
        h.poner(r, col_num(letra_col), p.guardados.get(letra_col))
    ctx.salida.anotar(
        "Partida sin APU unido",
        p.numero,
        clave(h.nombre, f"B{r}"),
        "rendimiento y desglose quedan con sus valores guardados (Silice no la recalcula)",
    )


def _precio_unitario(
    ctx: Contexto, h: HojaSalida, p: PartidaLeida, hoja_apu: str | None, plan: _Plan
) -> None:
    datos = ctx.datos
    r = p.fila
    pu = datos.precios_unitarios.get(r)
    if pu is None and hoja_apu is not None and hoja_apu in datos.apus:
        pu = datos.apus[hoja_apu].precio_unitario
    celda_p = h.celda(r, plan.cp["precio_unitario"])
    if pu is None:
        return
    if celda_p.formula:
        celda_p.fijo = pu
    else:
        celda_p.valor = pu


def _cantidad(ctx: Contexto, h: HojaSalida, p: PartidaLeida, plan: _Plan) -> None:
    """G conserva su fórmula (con el valor de Silice) o, si no sale, pasa a valor."""
    r = p.fila
    celda_g = h.celda(r, plan.cp["cantidad"])
    if not celda_g.formula:
        celda_g.valor = p.cantidad
        return
    nueva = reescribir(celda_g.formula, lambda t: ctx.rango(t, h.nombre))
    if nueva is None or "INDIRECT(" in nueva.upper():
        ctx.salida.anotar(
            "Fórmula sustituida por su valor",
            p.cantidad,
            clave(h.nombre, f"{plan.g}{r}"),
            f"la cantidad leía una referencia que no sale en la devolución: {celda_g.formula}",
        )
        celda_g.formula = None
        celda_g.valor = p.cantidad
    else:
        celda_g.formula = nueva
        celda_g.fijo = p.cantidad


def _monto_verificacion_peso(h: HojaSalida, r: int, plan: _Plan) -> None:
    cp, g, p_, q = plan.cp, plan.g, plan.p_, plan.q
    h.poner(r, cp["monto"], formula=f"={g}{r}*{p_}{r}")
    h.poner(r, cp["verificacion"], formula=f"=ROUND({p_}{r}-({plan.n_}{r}+{plan.o_}{r}),2)")
    if plan.subsin:
        h.poner(r, cp["peso"], formula=f"=IF({plan.subsin}=0,0,{q}{r}/{plan.subsin})")


def _regenerar_partida(
    ctx: Contexto, h: HojaSalida, p: PartidaLeida, plan: _Plan
) -> set[tuple[int, int]]:
    r = p.fila
    hoja_apu = _hoja_apu_unida(ctx, p)
    _rendimiento_y_desglose(ctx, h, p, hoja_apu, plan)
    _precio_unitario(ctx, h, p, hoja_apu, plan)
    _cantidad(ctx, h, p, plan)
    _monto_verificacion_peso(h, r, plan)
    cp = plan.cp
    return {
        (r, c)
        for c in (
            cp["rendimiento"],
            cp["cantidad"],
            cp["monto"],
            cp["verificacion"],
            cp["peso"],
            *plan.desglose,
        )
    }


def _subtotales(ctx: Contexto, h: HojaSalida, plan: _Plan) -> set[tuple[int, int]]:
    """Cada subtotal suma las partidas entre la frontera anterior y su fila."""
    hechas: set[tuple[int, int]] = set()
    filas_partida = sorted(p.fila for p in ctx.libro.partidas)
    frontera = 0
    for e in sorted(ctx.libro.filas_especiales, key=lambda x: x.fila):
        if e.tipo in (TipoFilaEspecial.SUBTOTAL, TipoFilaEspecial.SUMA):
            filas = [f for f in filas_partida if frontera < f < e.fila]
            if filas:
                col = plan.cp["monto"]
                h.poner(e.fila, col, formula=f"=SUM({plan.q}{filas[0]}:{plan.q}{filas[-1]})")
                hechas.add((e.fila, col))
            frontera = e.fila
        elif e.tipo is TipoFilaEspecial.CAPITULO:
            frontera = e.fila
    return hechas


def regenerar_presupuesto(ctx: Contexto, h: HojaSalida) -> set[tuple[int, int]]:
    """Reescribe las filas de partida y de subtotal; devuelve las celdas ya resueltas."""
    plan = _plan(ctx)
    hechas: set[tuple[int, int]] = set()
    for p in ctx.libro.partidas:
        hechas |= _regenerar_partida(ctx, h, p, plan)
    return hechas | _subtotales(ctx, h, plan)


def sembrar_totales(ctx: Contexto) -> None:
    """Las celdas de SUBSINIVA, IVATOT y TOTALGEN llevan los totales de Silice."""
    for nombre, valor in ctx.datos.totales.items():
        lugar = ctx.celda_nombre(nombre)
        if lugar is None:
            continue
        hoja, f, c = lugar
        h = ctx.salida.hojas.get(hoja)
        if h is None:
            continue
        cel = h.celda(f, c)
        if cel.formula:
            cel.fijo = valor
        else:
            cel.valor = valor
