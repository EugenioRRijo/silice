"""L7 Dato dentro de fórmula: las fórmulas de MEDICIONES con medidas o factores escritos dentro,
agrupadas por sección.
"""

from __future__ import annotations

from adapters.hoja_empresa.reglas_contexto import (
    _RX_ARIT_LITERALES,
    _RX_FACTOR_DECIMAL,
    _RX_SECCION,
    _Contexto,
    _partir,
    _sin_textos,
)
from core.contracts.verificacion import Hallazgo, Severidad

# --- L7 Dato dentro de fórmula --------------------------------------------------------------------


def _l7(ctx: _Contexto) -> list[Hallazgo]:
    hoja = ctx.an.hoja(ctx.perfil.hoja("MEDICIONES"))
    if hoja is None:
        return []
    secciones: dict[str, list[str]] = {}
    for k in ctx.formulas_de.get(hoja, ()):
        f = _sin_textos(ctx.libro.formulas[k])
        if not (_RX_ARIT_LITERALES.search(f) or _RX_FACTOR_DECIMAL.search(f)):
            continue
        fila = _partir(k.split("!", 1)[1])[1]
        seccion = next(
            (
                t
                for x in range(fila, 0, -1)
                if _RX_SECCION.match(t := ctx.etiqueta(hoja, x, hasta_col=1))
            ),
            hoja,
        )
        secciones.setdefault(seccion, []).append(k)
    out: list[Hallazgo] = []
    for seccion, celdas in secciones.items():
        ejemplos = "; ".join(
            f"{c.split('!', 1)[1]} {ctx.libro.formulas[c]}" for c in celdas[:4]
        ) + ("; …" if len(celdas) > 4 else "")
        out.append(
            Hallazgo(
                regla="L7",
                severidad=Severidad.INFO,
                descripcion=(
                    f"{hoja}, sección «{seccion[:60]}»: {len(celdas)} fórmula(s) con medidas o "
                    f"factores escritos dentro ({ejemplos}). Efecto: esos datos no tienen celda "
                    "propia ni fuente, y no se pueden revisar ni rastrear."
                ),
                origen_ids=tuple(celdas),
            )
        )
    return out
