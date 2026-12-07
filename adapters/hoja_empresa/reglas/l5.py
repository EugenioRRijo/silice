"""L5 Referencia rota o externa: fórmulas con `#REF!` (la celda u hoja que citaban se borró) o
que leen otro libro. El complemento de las celdas con error vive en `reglas_calculo.py`
(`l5_celdas_con_error`).
"""

from __future__ import annotations

import re
from collections import defaultdict

from adapters.hoja_empresa.modelo import VINCULO_ILEGIBLE
from adapters.hoja_empresa.reglas_contexto import _Contexto, _sin_textos
from core.contracts.verificacion import Hallazgo, Severidad

# --- L5 Referencia rota o externa -----------------------------------------------------------------


def _archivo(destino: str) -> str:
    """Solo el nombre del archivo de un vínculo (sin ruta de red ni de disco)."""
    from urllib.parse import unquote

    return unquote(re.split(r"[\\/]", destino.rstrip("/\\"))[-1]) or destino


def _l5(ctx: _Contexto) -> list[Hallazgo]:
    out: list[Hallazgo] = []
    por_hoja: dict[str, list[str]] = defaultdict(list)
    externas: dict[str, list[str]] = defaultdict(list)
    for k in ctx.orden:
        f = ctx.libro.formulas[k]
        hoja = k.split("!", 1)[0]
        if "#REF!" in f.upper():
            por_hoja[hoja].append(k)
        if re.search(r"\[\d+\]", _sin_textos(f)):
            externas[hoja].append(k)
    for hoja in sorted(por_hoja, key=ctx.libro.hojas.index):
        celdas = por_hoja[hoja]
        out.append(
            Hallazgo(
                regla="L5",
                severidad=Severidad.ERROR,
                descripcion=(
                    f"{len(celdas)} fórmula(s) de {hoja} con #REF! (la celda u hoja que citaban "
                    f"se borró): {', '.join(c.split('!', 1)[1] for c in celdas)}. Efecto: esas "
                    "celdas muestran #REF! o un valor que ya no se puede rastrear."
                ),
                origen_ids=tuple(celdas),
            )
        )
    for hoja in sorted(externas, key=ctx.libro.hojas.index):
        celdas = externas[hoja]
        out.append(
            Hallazgo(
                regla="L5",
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"{len(celdas)} fórmula(s) de {hoja} leen otro libro: "
                    f"{', '.join(c.split('!', 1)[1] for c in celdas)}. Efecto: fuera del equipo "
                    "que tiene ese libro el valor no se puede recalcular."
                ),
                origen_ids=tuple(celdas),
            )
        )
    rotos = sorted(n for n, t in ctx.libro.nombres.items() if "#REF!" in t.upper())
    if rotos:
        out.append(
            Hallazgo(
                regla="L5",
                severidad=Severidad.ERROR,
                descripcion=(
                    f"{len(rotos)} nombre(s) definido(s) apuntan a #REF!: {', '.join(rotos)}. "
                    "Efecto: una fórmula que los use da #REF!; quedan de una hoja copiada o de "
                    "celdas borradas."
                ),
                origen_ids=tuple(f"nombre:{n}" for n in rotos),
            )
        )
    con_libro = sorted(
        (n for n, t in ctx.libro.nombres.items() if re.search(r"\[\d+\]", t)),
        key=lambda n: (len(n), n),
    )
    if con_libro:
        out.append(
            Hallazgo(
                regla="L5",
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"{len(con_libro)} nombre(s) definido(s) apuntan a otro libro: "
                    f"{', '.join(con_libro)}. Efecto: fuera del equipo que tiene ese libro, "
                    "cualquier fórmula que los use da #REF! (la hoja se copió desde otro libro)."
                ),
                origen_ids=tuple(f"nombre:{n}" for n in con_libro),
            )
        )
    ilegibles = [v for v in ctx.libro.vinculos_externos if v.startswith(VINCULO_ILEGIBLE)]
    legibles = [v for v in ctx.libro.vinculos_externos if not v.startswith(VINCULO_ILEGIBLE)]
    for pieza in dict.fromkeys(v.removeprefix(VINCULO_ILEGIBLE) for v in ilegibles):
        out.append(
            Hallazgo(
                regla="L5",
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"El libro guarda un vínculo a otro libro cuya relación («{pieza}») no se "
                    "pudo leer (XML dañado o con entidades): no se sabe a qué archivo apunta. "
                    "Efecto: Excel puede pedir actualizarlo al abrir; la devolución lo quita."
                ),
                origen_ids=(f"vinculo:{pieza}",),
            )
        )
    for destino in dict.fromkeys(_archivo(v) for v in legibles):
        out.append(
            Hallazgo(
                regla="L5",
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"El libro guarda un vínculo a otro libro en una ruta de red: «{destino}». "
                    "Efecto: Excel pide actualizarlo al abrir; la devolución lo quita."
                ),
                origen_ids=(f"vinculo:{destino}",),
            )
        )
    return out
