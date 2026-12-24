"""Las formas de una fórmula de Excel que `scripts/fusion_verificar.py` necesita para saber qué
puede DEVOLVER: las ramas de IF/IFERROR/IFNA/CHOOSE/IFS/SWITCH, sin evaluar nada.

Se separó de `fusion_verificar.py` para que ese módulo no crezca (tope de líneas) y se pueda
probar solo.
"""

from __future__ import annotations

import re
from collections.abc import Callable


def _cierre_par(texto: str, abre: int) -> int | None:
    """Índice del `)` que cierra el `(` de `texto[abre]`, saltando textos `"…"` y hojas `'…'`."""
    nivel, k, comilla = 0, abre, ""
    while k < len(texto):
        ch = texto[k]
        if comilla:
            if ch == comilla:
                if k + 1 < len(texto) and texto[k + 1] == comilla:
                    k += 1  # comilla doblada
                else:
                    comilla = ""
        elif ch in "\"'":
            comilla = ch
        elif ch == "(":
            nivel += 1
        elif ch == ")":
            nivel -= 1
            if nivel == 0:
                return k
        k += 1
    return None


def _partir_args(texto: str) -> list[str]:
    """Argumentos de nivel superior de una llamada (separados por `,` o `;`)."""
    args, nivel, inicio, k, comilla = [], 0, 0, 0, ""
    while k < len(texto):
        ch = texto[k]
        if comilla:
            if ch == comilla:
                if k + 1 < len(texto) and texto[k + 1] == comilla:
                    k += 1
                else:
                    comilla = ""
        elif ch in "\"'":
            comilla = ch
        elif ch in "({":
            nivel += 1
        elif ch in ")}":
            nivel -= 1
        elif ch in ",;" and nivel == 0:
            args.append(texto[inicio:k].strip())
            inicio = k + 1
        k += 1
    args.append(texto[inicio:].strip())
    return args


def _ramas_if(a: list[str]) -> list[str]:
    return a[1:3] if len(a) >= 3 else [*a[1:2], "FALSE"]


def _ramas_switch(a: list[str]) -> list[str]:
    resto = a[1:]
    return [*resto[1::2], *([resto[-1]] if len(resto) % 2 == 1 else [])]


#: Funciones cuyo resultado es uno de sus argumentos (las "ramas"): IF(c, si, no), IFERROR(x, e),
#: IFNA(x, e), CHOOSE(i, a, b, …), IFS(c1, r1, c2, r2, …), SWITCH(x, v1, r1, …, [otro]).
_RAMAS: dict[str, Callable[[list[str]], list[str]]] = {
    "IF": _ramas_if,
    "IFERROR": lambda a: a[:2],
    "IFNA": lambda a: a[:2],
    "CHOOSE": lambda a: a[1:],
    "IFS": lambda a: a[1::2],
    "SWITCH": _ramas_switch,
}
_RE_LLAMADA = re.compile(r"^(?:_xlfn\.|_xlws\.)?([A-Za-z][A-Za-z0-9.]*)\(")


def _resultados_posibles(expr: str, profundidad: int = 0) -> list[str]:
    """Las expresiones que una fórmula puede DEVOLVER, por su forma: se baja por las ramas de
    IF/IFERROR/IFNA/CHOOSE/IFS/SWITCH y por los paréntesis que envuelven todo; lo que no es una
    de esas formas es una hoja del árbol. Un `""` que solo aparece en una condición (`$B12=""`)
    no es un resultado posible."""
    e = expr.strip()
    if e.startswith("="):
        e = e[1:].strip()
    while e.startswith("+"):
        e = e[1:].strip()
    if profundidad > 40 or not e:
        return [e]
    if e.startswith("(") and _cierre_par(e, 0) == len(e) - 1:
        return _resultados_posibles(e[1:-1], profundidad + 1)
    m = _RE_LLAMADA.match(e)
    if m is not None and _cierre_par(e, m.end() - 1) == len(e) - 1:
        ramas = _RAMAS.get(m.group(1).upper())
        if ramas is not None:
            args = _partir_args(e[m.end() : -1])
            return [r for a in ramas(args) for r in _resultados_posibles(a, profundidad + 1)]
    return [e]
