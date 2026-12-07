"""L9 Cuadre interno: en PRESUPUESTO, que los componentes de cada partida sumen su costo directo,
su subtotal y su precio unitario; las filas de verificación («Dif.», «Verificación») que deberían
valer 0, y el resumen. En PROCURA no se informa «Dif. vs Costo Directo» si alguna «Dif. vs
componente» ya dio hallazgo.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from decimal import Decimal

from adapters.hoja_empresa.guardia import MAX_FILAS_HOJA
from adapters.hoja_empresa.modelo import Celda, Rotulo
from adapters.hoja_empresa.perfil import normalizar
from adapters.hoja_empresa.reglas_contexto import (
    _CERO,
    _NOMBRE_ROTULO,
    _ORDEN_DESGLOSE,
    _TOL_CENTAVO,
    _TOL_CUADRE,
    _centavos,
    _Contexto,
    _fmt,
    _fu,
    _num,
    _partir,
)
from core.contracts.verificacion import Hallazgo, Severidad

# --- L9 Cuadre interno ----------------------------------------------------------------------------


def _l9_presupuesto(ctx: _Contexto) -> list[Hallazgo]:
    letra = dict(zip(_ORDEN_DESGLOSE, ctx.perfil.columnas_desglose, strict=False))
    col_ver = ctx.perfil.columnas_presupuesto["verificacion"]
    reglas = (
        ((Rotulo.MAT, Rotulo.MO, Rotulo.EQ, Rotulo.TR), Rotulo.CD),
        ((Rotulo.CD, Rotulo.ADM), Rotulo.SUB),
        ((Rotulo.SUB, Rotulo.UTI), Rotulo.PU),
    )
    out: list[Hallazgo] = []
    for p in ctx.libro.partidas:
        g = p.guardados
        cuadro_pu = True
        for sumandos, total in reglas:
            lt = letra[total]
            if lt not in g or not any(letra[s] in g for s in sumandos):
                continue
            suma = sum((g.get(letra[s], _CERO) for s in sumandos), _CERO)
            dif = suma - g[lt]
            if abs(dif) <= _TOL_CUADRE:
                continue
            if total is Rotulo.PU:
                cuadro_pu = False
            cols = "+".join(letra[s] for s in sumandos)
            impacto = _centavos(dif * p.cantidad)
            out.append(
                Hallazgo(
                    regla="L9",
                    severidad=Severidad.ERROR,
                    descripcion=(
                        f"Desglose de la partida {p.numero} (fila {p.fila} de {ctx.h_pres}): "
                        f"{cols} = {_fu(suma)} USD/u, pero {lt}{p.fila} "
                        f"({_NOMBRE_ROTULO[total]}) = {_fu(g[lt])}; diferencia {_fu(dif)} USD/u. "
                        f"Efecto: con la cantidad {_fu(p.cantidad)}, {_fmt(impacto)} USD que el "
                        "desglose muestra y el total no cobra (o al revés)."
                    ),
                    impacto=impacto,
                    origen_ids=tuple(f"{ctx.h_pres}!{letra[s]}{p.fila}" for s in sumandos)
                    + (f"{ctx.h_pres}!{lt}{p.fila}",),
                    valor_observado=g[lt],
                    valor_esperado=suma,
                )
            )
        celda_r = Celda(ctx.h_pres, f"{col_ver}{p.fila}")
        r = _num(ctx.an.valor(celda_r))
        if cuadro_pu and r is not None and abs(r) >= _TOL_CENTAVO:
            out.append(
                Hallazgo(
                    regla="L9",
                    severidad=Severidad.ERROR,
                    descripcion=(
                        f"La verificación {celda_r} de la partida {p.numero} vale {_fu(r)} "
                        "(debería ser 0)."
                    ),
                    impacto=_centavos(r * p.cantidad),
                    origen_ids=(str(celda_r),),
                    valor_observado=r,
                    valor_esperado=_CERO,
                )
            )
    return out


def _celdas_con_formula(ctx: _Contexto, hoja: str) -> Iterator[tuple[str, int, Decimal]]:
    for k in ctx.formulas_de.get(hoja, ()):
        v = _num(ctx.libro.valores.get(k))
        if v is not None:
            yield k, _partir(k.split("!", 1)[1])[1], v


#: Fila de PROCURA que compara el Costo Directo; las otras "Dif." son por componente.
_PROCURA_DIF_CD = "Dif. vs Costo Directo"


def _l9_dif(
    ctx: _Contexto,
    logica: str,
    prefijos: tuple[str, ...],
    que: str,
    prefijo_total: str | None = None,
) -> list[Hallazgo]:
    """Filas de verificación ("Dif.", "Verificación") que deberían valer 0.

    `prefijo_total` marca una fila que es la suma de las demás (en PROCURA, "Dif. vs Costo
    Directo" = materiales + mano de obra + equipos + transporte). Si alguna de las otras ya dio
    hallazgo, la del total repetiría la misma diferencia (doble conteo) y no se emite; si solo la
    del total difiere, sí se emite, porque es lo único que delata el descuadre.
    """
    hoja = ctx.an.hoja(ctx.perfil.hoja(logica))
    if hoja is None:
        return []
    out: list[Hallazgo] = []
    del_total: list[Hallazgo] = []
    for k, fila, v in _celdas_con_formula(ctx, hoja):
        etiqueta = ctx.etiqueta(hoja, fila)
        if not any(normalizar(etiqueta).startswith(normalizar(x)) for x in prefijos):
            continue
        if abs(v) < _TOL_CENTAVO:
            continue
        es_total = prefijo_total is not None and normalizar(etiqueta).startswith(
            normalizar(prefijo_total)
        )
        (del_total if es_total else out).append(
            Hallazgo(
                regla="L9",
                severidad=Severidad.ERROR,
                descripcion=(
                    f"{k} «{etiqueta[:70]}» vale {_fmt(v)} USD (debería ser 0). Efecto: {que}"
                ),
                impacto=_centavos(v),
                origen_ids=(k,),
                valor_observado=v,
                valor_esperado=_CERO,
            )
        )
    if del_total and not out:
        return del_total
    return out


def _l9_resumen(ctx: _Contexto) -> list[Hallazgo]:
    hoja = ctx.an.hoja(ctx.perfil.hoja("RESUMEN"))
    nombre_sub = ctx.perfil.nombres_totales[0]
    celda_sub = ctx.an.nombre_a_celda(nombre_sub)
    sub = ctx.libro.totales.get(nombre_sub)
    if hoja is None or sub is None:
        return []
    out: list[Hallazgo] = []
    for k, fila, v in _celdas_con_formula(ctx, hoja):
        f = ctx.libro.formulas[k]
        m = re.fullmatch(
            r"=\s*SUM\(\s*\$?([A-Z]{1,3})\$?(\d+)\s*:\s*\$?([A-Z]{1,3})\$?(\d+)\s*\)", f
        )
        etiqueta = normalizar(ctx.etiqueta(hoja, fila))
        es_composicion = es_costo = False
        if m is not None and m.group(1) == m.group(3):
            # Hasta el tope de filas del lector: más allá la hoja está vacía (guardia).
            fs = [
                ctx.libro.formulas.get(f"{hoja}!{m.group(1)}{x}", "").upper()
                for x in range(int(m.group(2)), min(int(m.group(4)), MAX_FILAS_HOJA) + 1)
            ]
            es_composicion = sum("SUMPRODUCT(" in x for x in fs) >= 2
            # El costo de la obra suma montos que leen PRESUPUESTO, no pesos en %.
            es_costo = etiqueta.startswith("costo de la obra") and any(
                normalizar(ctx.h_pres) in normalizar(x) for x in fs
            )
        if not (es_composicion or es_costo):
            continue
        dif = v - sub
        if abs(dif) < _TOL_CENTAVO:
            continue
        que = "el total de la composición del costo" if es_composicion else "el costo de la obra"
        out.append(
            Hallazgo(
                regla="L9",
                severidad=Severidad.ERROR,
                descripcion=(
                    f"{k} ({que}) suma {_fmt(v)} USD, pero el subtotal sin IVA del presupuesto "
                    f"({nombre_sub}"
                    + (f", {celda_sub}" if celda_sub else "")
                    + f") es {_fmt(sub)} USD: la hoja no cuadra por {_fmt(dif)} USD. Efecto: algún "
                    "componente que el desglose muestra no está en el total (o al revés)."
                ),
                impacto=_centavos(dif),
                origen_ids=(k,) + ((str(celda_sub),) if celda_sub else ()),
                valor_observado=v,
                valor_esperado=sub,
            )
        )
    return out


def _l9(ctx: _Contexto) -> list[Hallazgo]:
    return (
        _l9_presupuesto(ctx)
        + _l9_resumen(ctx)
        + _l9_dif(
            ctx,
            "PROCURA",
            ("Dif.",),
            "la lista de compras no corresponde al presupuesto (se compraría de más o de menos).",
            prefijo_total=_PROCURA_DIF_CD,
        )
        + _l9_dif(
            ctx,
            "PLAN DE PAGOS",
            ("Verificación",),
            "el plan de pagos no suma el total del presupuesto.",
        )
    )
