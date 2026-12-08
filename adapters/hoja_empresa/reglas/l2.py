"""L2 Enlace partida ↔ APU roto: dos APU que dicen ser la misma partida, un título que apunta a
otra fila, una partida sin APU, un título `#REF!` y las hojas de plantilla sin partida.
"""

from __future__ import annotations

from collections import defaultdict

from adapters.hoja_empresa.modelo import ApuLeido
from adapters.hoja_empresa.reglas_contexto import _Contexto
from core.contracts.verificacion import Hallazgo, Severidad

# --- L2 Enlace partida ↔ APU roto -----------------------------------------------------------------


def _l2(ctx: _Contexto) -> list[Hallazgo]:
    out: list[Hallazgo] = []
    libro = ctx.libro
    titulo = ctx.perfil.celda_titulo_apu
    reclamos: dict[int, list[ApuLeido]] = defaultdict(list)
    for a in libro.apus:
        if a.fila_presupuesto is not None:
            reclamos[a.fila_presupuesto].append(a)
    for fila in sorted(reclamos):
        apus = reclamos[fila]
        if len(apus) < 2:
            continue
        p = ctx.partida_por_fila.get(fila)
        ganador = p.hoja_apu if p is not None else None
        nombres = " y ".join(a.hoja for a in apus)
        quien = f"la fila {fila} de {ctx.h_pres}" + (f" (partida {p.numero})" if p else "")
        desc = (
            f"Las hojas {nombres} tienen el mismo título {titulo} = +{ctx.h_pres}!D{fila}: las dos "
            f"dicen ser {quien}. "
        )
        desc += (
            f"Silice la unió a {ganador} (coincide por número o por P.U. guardado). "
            if ganador
            else "Ninguna se pudo unir. "
        )
        desc += (
            "Efecto: el título del otro APU no corresponde a su partida y cualquier fórmula que "
            "dependa del nombre de la hoja (parche manual, causa C2) puede leer el APU equivocado."
        )
        out.append(
            Hallazgo(
                regla="L2",
                severidad=Severidad.ERROR,
                descripcion=desc,
                origen_ids=tuple(f"{a.hoja}!{titulo}" for a in apus) + (f"{ctx.h_pres}!D{fila}",),
            )
        )
    for a in libro.apus:
        p = ctx.partida_de_apu.get(a.hoja)
        if p is None or a.fila_presupuesto is None or a.fila_presupuesto == p.fila:
            continue
        nombrada = ctx.partida_por_fila.get(a.fila_presupuesto)
        out.append(
            Hallazgo(
                regla="L2",
                severidad=Severidad.ERROR,
                descripcion=(
                    f"{a.hoja} está unido a la fila {p.fila} de {ctx.h_pres} (partida {p.numero}, "
                    f"«{p.descripcion[:60]}»), pero su título {titulo} apunta a la fila "
                    f"{a.fila_presupuesto}"
                    + (f" («{nombrada.descripcion[:60]}»)" if nombrada else "")
                    + ". Efecto: el APU impreso lleva el nombre de otra partida."
                ),
                origen_ids=(f"{a.hoja}!{titulo}", f"{ctx.h_pres}!D{p.fila}"),
            )
        )
    for p in libro.partidas:
        if p.hoja_apu is None:
            out.append(
                Hallazgo(
                    regla="L2",
                    severidad=Severidad.ERROR,
                    descripcion=(
                        f"La partida {p.numero} (fila {p.fila} de {ctx.h_pres}, "
                        f"«{p.descripcion[:60]}») no tiene APU: ningún título la nombra y no hay "
                        f"una hoja libre con su número o con su P.U. Efecto: su precio no se puede "
                        f"recalcular ni rastrear."
                    ),
                    origen_ids=(f"{ctx.h_pres}!B{p.fila}",),
                )
            )
    usados = set(ctx.partida_de_apu)
    plantillas = [a for a in libro.apus if a.hoja not in usados]
    for a in libro.apus:
        if a.hoja in usados and "#REF!" in (a.titulo or ""):
            out.append(
                Hallazgo(
                    regla="L2",
                    severidad=Severidad.ERROR,
                    descripcion=(
                        f"El título de {a.hoja} ({titulo}) es #REF!: la partida que nombraba se "
                        f"borró. Efecto: el APU impreso no dice a qué partida pertenece."
                    ),
                    origen_ids=(f"{a.hoja}!{titulo}",),
                )
            )
    if plantillas:
        rotos = [a.hoja for a in plantillas if "#REF!" in (a.titulo or "")]
        out.append(
            Hallazgo(
                regla="L2",
                severidad=Severidad.INFO,
                descripcion=(
                    f"Hojas de plantilla sin partida: {', '.join(a.hoja for a in plantillas)}. "
                    "Ninguna fila del presupuesto las usa; no se copian a la devolución"
                    + (f" (título #REF! en {', '.join(rotos)})" if rotos else "")
                    + "."
                ),
                origen_ids=tuple(f"{a.hoja}!{titulo}" for a in plantillas),
            )
        )
    return out
