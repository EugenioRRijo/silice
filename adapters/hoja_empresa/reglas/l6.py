"""L6 Parámetro global sobrescrito: en un APU unido a una partida, el porcentaje de
administración o de utilidad que no lee el parámetro global, y los rendimientos distintos dentro de
un mismo APU. Los impactos son informativos: suponen que el resto del APU no cambia.
"""

from __future__ import annotations

import re
from collections import defaultdict
from decimal import Decimal

from adapters.hoja_empresa.modelo import ApuLeido, Celda, PartidaLeida, Rotulo
from adapters.hoja_empresa.reglas_contexto import (
    _RX_DIVISOR_LITERAL,
    _centavos,
    _Contexto,
    _fmt,
    _fu,
    _num,
    _partir,
    _sin_textos,
)
from core.contracts.verificacion import Hallazgo, Severidad

# --- L6 Parámetro global sobrescrito --------------------------------------------------------------


def _usa_nombre(formula: str | None, nombre: str, celda_param: Celda | None) -> bool:
    if not formula:
        return False
    sin = _sin_textos(formula)
    if re.search(rf"(?<![\w.]){re.escape(nombre)}(?![\w.(])", sin, re.I):
        return True
    if celda_param is not None:
        hoja, ref = celda_param.hoja, celda_param.ref
        letras, fila = _partir(ref)
        patron = rf"{re.escape(hoja)}'?!\$?{letras}\$?{fila}(?!\d)"
        return re.search(patron, sin) is not None
    return False


def _l6_porcentajes(ctx: _Contexto, apu: ApuLeido, p: PartidaLeida) -> list[Hallazgo]:
    out: list[Hallazgo] = []
    params = ctx.libro.parametros
    col_pct = ctx.perfil.columna_porcentaje_apu
    casos = (
        (Rotulo.ADM, "ADMON", params.administracion, Rotulo.CD, "administración"),
        (Rotulo.UTI, "UTIL", params.utilidad, Rotulo.SUB, "utilidad"),
    )
    for r, nombre, global_, base_r, texto in casos:
        celda_g = apu.rotulos.get(r)
        if celda_g is None or nombre not in params.celdas:
            continue
        fila = _partir(celda_g.ref)[1]
        celda_f = Celda(apu.hoja, f"{col_pct}{fila}")
        f_g = ctx.an.formula(celda_g)
        f_f = ctx.an.formula(celda_f)
        param = params.celdas.get(nombre)
        if _usa_nombre(f_g, nombre, param):
            continue
        usa_f = bool(f_g) and re.search(
            rf"(?<![A-Z$]){col_pct}\$?{fila}(?!\d)", _sin_textos(f_g or "").replace("$", "")
        )
        if usa_f and _usa_nombre(f_f, nombre, param):
            continue
        local: Decimal | None
        if usa_f:
            local = _num(ctx.an.valor(celda_f))
            donde = celda_f
        else:
            m = re.search(r"\*\s*(\d*\.?\d+)\s*$", f_g or "")
            local = Decimal(m.group(1)) if m else _num(ctx.an.valor(celda_f))
            donde = celda_g if m else celda_f
        if local is None or local == global_:
            continue
        base = apu.guardados.get(base_r)
        impacto = _centavos((global_ - local) * base * p.cantidad) if base is not None else None
        out.append(
            Hallazgo(
                regla="L6",
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"A confirmar: la {texto} de {apu.hoja} (partida {p.numero}) está escrita a "
                    f"mano en {donde} = {_fu(local)}, en lugar de leer el parámetro global "
                    f"{nombre} ({_fu(global_)}). "
                    + (
                        f"Con el parámetro global la partida cambiaría en {_fmt(impacto)} USD sin "
                        "IVA (informativo). "
                        if impacto is not None
                        else ""
                    )
                    + "Puede ser intencional: la devolución conserva el valor escrito."
                ),
                impacto=impacto,
                origen_ids=tuple(dict.fromkeys((str(donde), str(celda_g)))),
                valor_observado=local,
                valor_esperado=global_,
            )
        )
    return out


def _l6_rendimiento(ctx: _Contexto, apu: ApuLeido, p: PartidaLeida) -> list[Hallazgo]:
    rend = apu.guardados.get(Rotulo.REND)
    celda_rend = apu.rotulos.get(Rotulo.REND)
    celda_mat = apu.rotulos.get(Rotulo.MAT)
    filas_mo_eq = [_partir(ln.celda_codigo.ref)[1] for ln in apu.lineas if ln.tipo.value != "MT"]
    if rend is None or celda_rend is None or not filas_mo_eq:
        return []
    desde = min(filas_mo_eq)
    hasta = _partir(celda_mat.ref)[1] if celda_mat is not None else 10**6
    distintos: dict[Decimal, list[str]] = defaultdict(list)
    for k in ctx.formulas_de.get(apu.hoja, ()):
        if not desde <= _partir(k.split("!", 1)[1])[1] < hasta:
            continue
        for m in _RX_DIVISOR_LITERAL.finditer(_sin_textos(ctx.libro.formulas[k])):
            distintos[Decimal(m.group(1))].append(k)
    out: list[Hallazgo] = []
    for literal in sorted(distintos):
        celdas = list(dict.fromkeys(distintos[literal]))
        if literal == rend:
            sev, intro = Severidad.INFO, "Rendimiento escrito dentro de fórmulas, igual al del APU"
            efecto = "Hoy da lo mismo, pero si cambia el rendimiento esas celdas no lo siguen."
        else:
            sev, intro = (
                Severidad.ADVERTENCIA,
                "A confirmar: rendimiento escrito dentro de fórmulas",
            )
            efecto = (
                f"Esas celdas dividen entre {_fu(literal)} y no entre el rendimiento del APU "
                f"({celda_rend} = {_fu(rend)}): el costo por unidad de equipos o consumo no sigue "
                "al rendimiento."
            )
        out.append(
            Hallazgo(
                regla="L6",
                severidad=sev,
                descripcion=(
                    f"{intro} en {apu.hoja} (partida {p.numero}): "
                    f"{', '.join(c.split('!', 1)[1] for c in celdas)} usan «/{_fu(literal)}». "
                    + efecto
                ),
                origen_ids=(*celdas, str(celda_rend)),
                valor_observado=literal,
                valor_esperado=rend,
            )
        )
    return out


def _l6(ctx: _Contexto) -> list[Hallazgo]:
    out: list[Hallazgo] = []
    for apu in ctx.libro.apus:
        p = ctx.partida_de_apu.get(apu.hoja)
        if p is None:
            continue
        out.extend(_l6_porcentajes(ctx, apu, p))
        out.extend(_l6_rendimiento(ctx, apu, p))
    return out
