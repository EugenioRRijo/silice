"""L8 Número de partida duplicado: dos partidas del presupuesto con el mismo número."""

from __future__ import annotations

import re
from collections import defaultdict

from adapters.hoja_empresa.modelo import PartidaLeida
from adapters.hoja_empresa.reglas_contexto import _Contexto, _fu
from core.contracts.verificacion import Hallazgo, Severidad

# --- L8 Número de partida duplicado ---------------------------------------------------------------


def _l8(ctx: _Contexto) -> list[Hallazgo]:
    por_numero: dict[int, list[PartidaLeida]] = defaultdict(list)
    for p in ctx.libro.partidas:
        por_numero[p.numero].append(p)
    duplicados = {n: ps for n, ps in por_numero.items() if len(ps) > 1}
    if not duplicados:
        return []
    col_num = ctx.perfil.columnas_presupuesto["numero"]
    rx_pres = re.compile(
        rf"(?:'{re.escape(ctx.h_pres)}'|{re.escape(ctx.h_pres)})!\$?{col_num}\$?\d", re.I
    )
    con_match: set[str] = set()
    con_suma: set[str] = set()
    for k, f in ctx.libro.formulas.items():
        hoja = k.split("!", 1)[0]
        if hoja == ctx.h_pres or not rx_pres.search(f):
            continue
        fu = f.upper()
        if "MATCH(" in fu or "VLOOKUP(" in fu or "LOOKUP(" in fu:
            con_match.add(hoja)
        if "SUMIF" in fu:
            con_suma.add(hoja)
    orden = ctx.libro.hojas.index
    efectos: list[str] = []
    if con_match:
        efectos.append(
            f"{', '.join(sorted(con_match, key=orden))} buscan la partida por número (MATCH) y "
            "toman siempre la primera fila"
        )
    if con_suma:
        efectos.append(
            f"{', '.join(sorted(con_suma, key=orden))} suman por número (SUMIF) y mezclan las "
            "filas repetidas"
        )
    efecto = (
        "; ".join(efectos) + "."
        if efectos
        else "Ninguna hoja derivada busca por número en este libro, pero el número repetido "
        "confunde la lectura del presupuesto y de cualquier hoja que se agregue."
    )
    out: list[Hallazgo] = []
    for n in sorted(duplicados):
        ps = duplicados[n]
        filas = ", ".join(
            f"fila {p.fila} («{p.descripcion[:40]}», cantidad {_fu(p.cantidad)})" for p in ps
        )
        out.append(
            Hallazgo(
                regla="L8",
                severidad=Severidad.ADVERTENCIA,
                descripcion=f"El número de partida {n} se repite en {ctx.h_pres}: {filas}. "
                + efecto,
                origen_ids=tuple(f"{ctx.h_pres}!{col_num}{p.fila}" for p in ps),
            )
        )
    return out
