"""Funciones de hoja de cálculo del calculador, con la semántica de Excel.

Dos tablas que consulta `calculos.Evaluador`: `_PEREZOSAS` (IF, IFERROR, ISERROR, AND, OR: reciben
sus argumentos sin evaluar) y `_FUNCIONES` (el resto: reciben los argumentos ya evaluados). Cada
función recibe el evaluador para leer celdas y rangos. Toda la aritmética es `Decimal`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, Decimal
from typing import TYPE_CHECKING

from adapters.hoja_empresa.escritor.calculos_valores import (
    _CERO,
    _DIV0,
    _NA,
    _NUM,
    _REF,
    _UNO,
    _VALOR,
    Err,
    NoSoportado,
    Rango,
    _a_bool,
    _a_texto,
    _coincide,
    _comparar,
    _Propaga,
    _rango_tipo,
    _redondear,
    _serial,
    _texto_a_numero,
    a_numero,
)
from adapters.hoja_empresa.escritor.formulas import Ref, analizar_ref

if TYPE_CHECKING:
    from adapters.hoja_empresa.escritor.calculos import Evaluador

# --- Funciones perezosas -------------------------------------------------------------------------


def _f_if(ev: Evaluador, a: list[tuple | None]) -> object:
    cond = ev._val(a[0])
    if _a_bool(cond):
        return ev._ev(a[1]) if len(a) > 1 and a[1] is not None else (True if len(a) < 2 else _CERO)
    if len(a) > 2:
        return ev._ev(a[2]) if a[2] is not None else _CERO
    return False


def _f_iferror(ev: Evaluador, a: list[tuple | None]) -> object:
    try:
        v = ev._val(a[0])
    except _Propaga as p:
        v = p.err
    except ArithmeticError:
        v = _NUM
    if isinstance(v, Err):
        return ev._ev(a[1]) if len(a) > 1 and a[1] is not None else _CERO
    return v


def _f_iserror(ev: Evaluador, a: list[tuple | None]) -> object:
    try:
        v = ev._val(a[0])
    except (_Propaga, ArithmeticError):
        return True
    return isinstance(v, Err)


def _logicos(ev: Evaluador, a: list[tuple | None]) -> list[bool]:
    """Los valores lógicos de AND/OR: en un rango se ignoran textos y vacíos."""
    out: list[bool] = []
    for x in a:
        v = ev._ev(x) if x is not None else None
        if isinstance(v, Rango):
            out.extend(
                _a_bool(c) for c in ev._celdas(v) if c is not None and not isinstance(c, str)
            )
        else:
            out.append(_a_bool(v))
    return out


def _f_and(ev: Evaluador, a: list[tuple | None]) -> object:
    return all(_logicos(ev, a))


def _f_or(ev: Evaluador, a: list[tuple | None]) -> object:
    return any(_logicos(ev, a))


_PEREZOSAS: dict[str, Callable[[Evaluador, list[tuple | None]], object]] = {
    "IF": _f_if,
    "IFERROR": _f_iferror,
    "ISERROR": _f_iserror,
    "AND": _f_and,
    "OR": _f_or,
}


# --- Funciones con argumentos evaluados ----------------------------------------------------------


def _esc(ev: Evaluador, v: object) -> object:
    return ev._escalar(v)


def _num_arg(ev: Evaluador, v: object) -> Decimal:
    return a_numero(_esc(ev, v))


def _numeros(ev: Evaluador, args: list[object]) -> list[Decimal]:
    """Números para SUM/MIN/MAX: en rangos solo cuentan los números; los escalares se convierten."""
    out: list[Decimal] = []
    for v in args:
        if isinstance(v, Rango):
            for x in ev._celdas(v):
                if isinstance(x, Err):
                    raise _Propaga(x)
                if isinstance(x, Decimal) and not isinstance(x, bool):
                    out.append(x)
        elif v is not None:
            out.append(a_numero(v))
    return out


def _f_sum(ev: Evaluador, a: list[object]) -> object:
    return sum(_numeros(ev, a), _CERO)


def _f_min(ev: Evaluador, a: list[object]) -> object:
    n = _numeros(ev, a)
    return min(n) if n else _CERO


def _f_max(ev: Evaluador, a: list[object]) -> object:
    n = _numeros(ev, a)
    return max(n) if n else _CERO


def _f_average(ev: Evaluador, a: list[object]) -> object:
    n = _numeros(ev, a)
    if not n:
        raise _Propaga(_DIV0)
    return sum(n, _CERO) / len(n)


def _f_count(ev: Evaluador, a: list[object]) -> object:
    return Decimal(
        sum(
            1
            for v in a
            for x in ev._celdas(v)
            if isinstance(x, Decimal) and not isinstance(x, bool)
        )
    )


def _f_counta(ev: Evaluador, a: list[object]) -> object:
    return Decimal(sum(1 for v in a for x in ev._celdas(v) if x is not None and x != ""))


def _f_n(ev: Evaluador, a: list[object]) -> object:
    v = a[0]
    if isinstance(v, Rango):
        v = ev.celda(v.hoja, v.f1, v.c1)
    if isinstance(v, Err):
        raise _Propaga(v)
    if isinstance(v, bool):
        return _UNO if v else _CERO
    if isinstance(v, Decimal):
        return v
    if isinstance(v, datetime | date):
        return _serial(v)
    return _CERO


def _f_round(ev: Evaluador, a: list[object]) -> object:
    return _redondear(
        _num_arg(ev, a[0]), int(_num_arg(ev, a[1]) if len(a) > 1 else 0), ROUND_HALF_UP
    )


def _f_roundup(ev: Evaluador, a: list[object]) -> object:
    return _redondear(_num_arg(ev, a[0]), int(_num_arg(ev, a[1]) if len(a) > 1 else 0), ROUND_UP)


def _f_rounddown(ev: Evaluador, a: list[object]) -> object:
    return _redondear(_num_arg(ev, a[0]), int(_num_arg(ev, a[1]) if len(a) > 1 else 0), ROUND_DOWN)


def _f_int(ev: Evaluador, a: list[object]) -> object:
    from decimal import ROUND_FLOOR

    return _num_arg(ev, a[0]).quantize(_UNO, rounding=ROUND_FLOOR)


def _f_abs(ev: Evaluador, a: list[object]) -> object:
    return abs(_num_arg(ev, a[0]))


def _f_mod(ev: Evaluador, a: list[object]) -> object:
    x, y = _num_arg(ev, a[0]), _num_arg(ev, a[1])
    if y == 0:
        raise _Propaga(_DIV0)
    r = x % y
    if r != 0 and (r < 0) != (y < 0):
        r += y
    return r


def _f_pi(ev: Evaluador, a: list[object]) -> object:
    return Decimal(str(math.pi))


def _f_not(ev: Evaluador, a: list[object]) -> object:
    return not _a_bool(_esc(ev, a[0]))


def _f_true(ev: Evaluador, a: list[object]) -> object:
    return True


def _f_false(ev: Evaluador, a: list[object]) -> object:
    return False


def _f_isblank(ev: Evaluador, a: list[object]) -> object:
    return _esc(ev, a[0]) is None


def _f_isnumber(ev: Evaluador, a: list[object]) -> object:
    v = _esc(ev, a[0])
    return isinstance(v, Decimal) and not isinstance(v, bool)


def _f_istext(ev: Evaluador, a: list[object]) -> object:
    return isinstance(_esc(ev, a[0]), str)


def _f_value(ev: Evaluador, a: list[object]) -> object:
    v = _esc(ev, a[0])
    if isinstance(v, Err):
        raise _Propaga(v)
    if isinstance(v, Decimal):
        return v
    if v is None:
        return _CERO
    n = _texto_a_numero(str(v))
    if n is None:
        raise _Propaga(_VALOR)
    return n


def _f_text(ev: Evaluador, a: list[object]) -> object:
    v = _esc(ev, a[0])
    fmt = _a_texto(_esc(ev, a[1]))
    if isinstance(v, Err):
        raise _Propaga(v)
    es_numero = isinstance(v, str) and _texto_a_numero(v) is not None  # "0" también es número
    if not isinstance(v, Decimal | bool) and not es_numero:
        return _a_texto(v)
    n = a_numero(v)
    return _formatear(n, fmt)


def _formatear(n: Decimal, fmt: str) -> str:
    pct = fmt.endswith("%")
    f = fmt[:-1] if pct else fmt
    if pct:
        n = n * 100
    if not re.fullmatch(r"[#0,]*0(\.0+)?", f):
        raise NoSoportado(f"formato TEXT {fmt}")
    entero, _, dec = f.partition(".")
    nd = len(dec)
    r = _redondear(n, nd, ROUND_HALF_UP)
    signo = "-" if r < 0 else ""
    r = abs(r)
    cuerpo = f"{r:,.{nd}f}" if "," in entero else f"{r:.{nd}f}"
    ceros = entero.count("0")
    parte_entera, _, parte_dec = cuerpo.partition(".")
    digitos = parte_entera.replace(",", "")
    if len(digitos) < ceros:
        digitos = digitos.zfill(ceros)
        # Excel agrupa el número ya rellenado: TEXT(5;"0,000") da 0,005, no 0005.
        parte_entera = _agrupar_miles(digitos) if "," in entero else digitos
    out = parte_entera + ("." + parte_dec if nd else "")
    return signo + out + ("%" if pct else "")


def _agrupar_miles(digitos: str) -> str:
    """`000012` -> `000,012`: de tres en tres desde la derecha, con la coma de miles de Excel."""
    cabeza = len(digitos) % 3 or 3
    grupos = [digitos[:cabeza]] + [digitos[i : i + 3] for i in range(cabeza, len(digitos), 3)]
    return ",".join(grupos)


def _f_left(ev: Evaluador, a: list[object]) -> object:
    t = _a_texto(_esc(ev, a[0]))
    n = int(_num_arg(ev, a[1])) if len(a) > 1 and a[1] is not None else 1
    return t[: max(n, 0)]


def _f_right(ev: Evaluador, a: list[object]) -> object:
    t = _a_texto(_esc(ev, a[0]))
    n = int(_num_arg(ev, a[1])) if len(a) > 1 and a[1] is not None else 1
    return t[-n:] if n > 0 else ""


def _f_mid(ev: Evaluador, a: list[object]) -> object:
    t = _a_texto(_esc(ev, a[0]))
    i = int(_num_arg(ev, a[1]))
    n = int(_num_arg(ev, a[2]))
    if i < 1 or n < 0:
        raise _Propaga(_VALOR)
    return t[i - 1 : i - 1 + n]


def _f_len(ev: Evaluador, a: list[object]) -> object:
    return Decimal(len(_a_texto(_esc(ev, a[0]))))


def _f_trim(ev: Evaluador, a: list[object]) -> object:
    return " ".join(x for x in _a_texto(_esc(ev, a[0])).split(" ") if x)


def _f_upper(ev: Evaluador, a: list[object]) -> object:
    return _a_texto(_esc(ev, a[0])).upper()


def _f_lower(ev: Evaluador, a: list[object]) -> object:
    return _a_texto(_esc(ev, a[0])).lower()


def _f_find(ev: Evaluador, a: list[object]) -> object:
    sub = _a_texto(_esc(ev, a[0]))
    t = _a_texto(_esc(ev, a[1]))
    inicio = int(_num_arg(ev, a[2])) if len(a) > 2 and a[2] is not None else 1
    if inicio < 1 or inicio > len(t) + 1:  # Excel: el inicio cae dentro del texto o justo tras él
        raise _Propaga(_VALOR)
    i = t.find(sub, inicio - 1)
    if i < 0:
        raise _Propaga(_VALOR)
    return Decimal(i + 1)


def _f_concat(ev: Evaluador, a: list[object]) -> object:
    return "".join(_a_texto(_esc(ev, x)) for x in a)


_OPERADORES = ("<=", ">=", "<>", "<", ">", "=")


def _separar_operador(s: str) -> tuple[str, str]:
    """`"<=5"` → (`"<="`, `"5"`); sin operador, el criterio es una igualdad."""
    for p in _OPERADORES:
        if s.startswith(p):
            return p, s[len(p) :]
    return "=", s


def _criterio_igual_a(objetivo: Decimal | bool) -> Callable[[object], bool]:
    """Criterio dado como número, lógico o celda vacía (0): el número y el texto que lo escribe."""

    def igual(v: object) -> bool:
        if isinstance(v, str):
            n = _texto_a_numero(v)
            return n is not None and isinstance(objetivo, Decimal) and n == objetivo
        return isinstance(v, Decimal | bool) and _comparar(v, objetivo) == 0

    return igual


def _criterio_numerico(op: str, n: Decimal) -> Callable[[object], bool]:
    """Criterio de texto que se lee como número (`">=5"`): compara solo números."""

    def num(v: object) -> bool:
        if not isinstance(v, Decimal) or isinstance(v, bool):
            return op == "<>"
        k = _comparar(v, n)
        return {"=": k == 0, "<>": k != 0, "<": k < 0, ">": k > 0, "<=": k <= 0, ">=": k >= 0}[op]

    return num


def _criterio_textual(op: str, s: str) -> Callable[[object], bool]:
    """Criterio de texto (`"ab*"`, `"<abd"`): sin mayúsculas y con comodines en la igualdad."""
    patron = s.casefold()

    def texto(v: object) -> bool:
        if op in ("=", "<>"):
            if s == "" and op == "=":
                return v is None or v == ""
            ok = isinstance(v, str) and _coincide(v.casefold(), patron)
            return ok if op == "=" else not ok
        if not isinstance(v, str):
            return False
        k = _comparar(v, s)
        return {"<": k < 0, ">": k > 0, "<=": k <= 0, ">=": k >= 0}[op]

    return texto


def _criterio(ev: Evaluador, crit: object) -> Callable[[object], bool]:
    crit = _esc(ev, crit)
    if isinstance(crit, Err):
        raise _Propaga(crit)
    if isinstance(crit, Decimal | bool) or crit is None:
        return _criterio_igual_a(crit if crit is not None else _CERO)
    op, s = _separar_operador(str(crit))
    n = _texto_a_numero(s)
    if n is not None:
        return _criterio_numerico(op, n)
    return _criterio_textual(op, s)


def _como_rango(v: object) -> Rango:
    if not isinstance(v, Rango):
        raise NoSoportado("se esperaba un rango")
    return v


def _f_sumif(ev: Evaluador, a: list[object]) -> object:
    r = _como_rango(a[0])
    ok = _criterio(ev, a[1])
    s = _como_rango(a[2]) if len(a) > 2 and a[2] is not None else r
    # Solo la parte usada: una fila vacía del criterio cuenta solo si el criterio acepta el vacío,
    # y entonces suma lo que haya en la parte usada del rango de suma.
    nf, nc = ev._usado(r)
    if ok(None):
        sf, sc = ev._usado(s)
        nf, nc = max(nf, min(sf, r.filas)), max(nc, min(sc, r.cols))
    total = _CERO
    for i in range(nf):
        for j in range(nc):
            if ok(ev.celda(r.hoja, r.f1 + i, r.c1 + j)):
                v = ev.celda(s.hoja, s.f1 + i, s.c1 + j)
                if isinstance(v, Err):
                    raise _Propaga(v)
                if isinstance(v, Decimal) and not isinstance(v, bool):
                    total += v
    return total


def _f_countif(ev: Evaluador, a: list[object]) -> object:
    r = _como_rango(a[0])
    ok = _criterio(ev, a[1])
    n = sum(1 for v in ev._celdas(r) if ok(v))
    nf, nc = ev._usado(r)
    vacias = r.filas * r.cols - nf * nc  # las celdas fuera de lo usado, sin visitarlas
    if vacias and ok(None):
        n += vacias
    return Decimal(n)


def _f_sumproduct(ev: Evaluador, a: list[object]) -> object:
    if not a:
        return _CERO
    formas = [(x.filas, x.cols) if isinstance(x, Rango) else (1, 1) for x in a]
    if any(fc != formas[0] for fc in formas):
        raise _Propaga(_VALOR)
    filas, cols = formas[0]
    # Fuera de la parte usada de TODOS los rangos cada producto tiene un factor vacío (0) y no hay
    # errores que propagar: basta recorrer hasta la mayor parte usada.
    usadas = [ev._usado(x) for x in a if isinstance(x, Rango)]
    if usadas:
        filas = min(filas, max(nf for nf, _ in usadas))
        cols = min(cols, max(nc for _, nc in usadas))
    total = _CERO
    for i in range(filas):
        for j in range(cols):
            prod = _UNO
            for x in a:
                v = ev.celda(x.hoja, x.f1 + i, x.c1 + j) if isinstance(x, Rango) else x
                if isinstance(v, Err):
                    raise _Propaga(v)
                prod *= v if isinstance(v, Decimal) and not isinstance(v, bool) else _CERO
            total += prod
    return total


def _buscar_exacto(ev: Evaluador, x: object, valores: list[object]) -> int | None:
    if isinstance(x, str) and ("*" in x or "?" in x):
        patron = x.casefold()
        for i, v in enumerate(valores):
            if isinstance(v, str) and _coincide(v.casefold(), patron):
                return i
        return None
    for i, v in enumerate(valores):
        if v is None:
            continue
        if _rango_tipo(v) == _rango_tipo(x) and _comparar(v, x) == 0:
            return i
    return None


def _buscar_aprox(ev: Evaluador, x: object, valores: list[object], tipo: int) -> int | None:
    mejor = None
    for i, v in enumerate(valores):
        if v is None or isinstance(v, Err) or _rango_tipo(v) != _rango_tipo(x):
            continue
        k = _comparar(v, x)
        if (tipo > 0 and k <= 0) or (tipo < 0 and k >= 0):
            mejor = i
        elif tipo > 0:
            break
    return mejor


def _f_vlookup(ev: Evaluador, a: list[object]) -> object:
    x = _esc(ev, a[0])
    if isinstance(x, Err):
        raise _Propaga(x)
    r = _como_rango(a[1])
    col = int(_num_arg(ev, a[2]))
    exacto = len(a) > 3 and a[3] is not None and not _a_bool(_esc(ev, a[3]))
    if col < 1 or col > r.cols:
        raise _Propaga(_REF)
    filas, _ = ev._usado(r)  # más abajo todo está vacío y nunca coincide
    primera = [ev.celda(r.hoja, f, r.c1) for f in range(r.f1, r.f1 + filas)]
    i = _buscar_exacto(ev, x, primera) if exacto else _buscar_aprox(ev, x, primera, 1)
    if i is None:
        raise _Propaga(_NA)
    return ev.celda(r.hoja, r.f1 + i, r.c1 + col - 1)


def _f_match(ev: Evaluador, a: list[object]) -> object:
    x = _esc(ev, a[0])
    if isinstance(x, Err):
        raise _Propaga(x)
    r = _como_rango(a[1])
    tipo = int(_num_arg(ev, a[2])) if len(a) > 2 and a[2] is not None else 1
    valores = list(ev._celdas(r))
    i = _buscar_exacto(ev, x, valores) if tipo == 0 else _buscar_aprox(ev, x, valores, tipo)
    if i is None:
        raise _Propaga(_NA)
    return Decimal(i + 1)


def _f_index(ev: Evaluador, a: list[object]) -> object:
    r = a[0]
    if not isinstance(r, Rango):
        return r
    i = int(_num_arg(ev, a[1])) if len(a) > 1 and a[1] is not None else 0
    j = int(_num_arg(ev, a[2])) if len(a) > 2 and a[2] is not None else 0
    if len(a) <= 2 and r.filas == 1:
        i, j = 1, i
    if i == 0 and j == 0:
        return r
    if i < 0 or j < 0 or i > r.filas or j > r.cols:
        raise _Propaga(_REF)
    if i == 0:
        return Rango(r.hoja, r.f1, r.c1 + j - 1, r.f2, r.c1 + j - 1)
    if j == 0:
        if r.cols == 1:
            j = 1
        else:
            return Rango(r.hoja, r.f1 + i - 1, r.c1, r.f1 + i - 1, r.c2)
    return Rango(r.hoja, r.f1 + i - 1, r.c1 + j - 1, r.f1 + i - 1, r.c1 + j - 1)


def _f_indirect(ev: Evaluador, a: list[object]) -> object:
    texto = _a_texto(_esc(ev, a[0]))
    r = analizar_ref(texto)
    if isinstance(r, Ref):
        return ev._rango_de_ref(r)
    if isinstance(r, str):
        return ev._nombre(r)
    raise _Propaga(_REF)


_FUNCIONES: dict[str, Callable[[Evaluador, list[object]], object]] = {
    "SUM": _f_sum,
    "MIN": _f_min,
    "MAX": _f_max,
    "AVERAGE": _f_average,
    "COUNT": _f_count,
    "COUNTA": _f_counta,
    "N": _f_n,
    "ROUND": _f_round,
    "ROUNDUP": _f_roundup,
    "ROUNDDOWN": _f_rounddown,
    "INT": _f_int,
    "ABS": _f_abs,
    "MOD": _f_mod,
    "PI": _f_pi,
    "NOT": _f_not,
    "TRUE": _f_true,
    "FALSE": _f_false,
    "ISBLANK": _f_isblank,
    "ISNUMBER": _f_isnumber,
    "ISTEXT": _f_istext,
    "VALUE": _f_value,
    "TEXT": _f_text,
    "LEFT": _f_left,
    "RIGHT": _f_right,
    "MID": _f_mid,
    "LEN": _f_len,
    "TRIM": _f_trim,
    "UPPER": _f_upper,
    "LOWER": _f_lower,
    "FIND": _f_find,
    "CONCATENATE": _f_concat,
    "SUMIF": _f_sumif,
    "COUNTIF": _f_countif,
    "SUMPRODUCT": _f_sumproduct,
    "VLOOKUP": _f_vlookup,
    "MATCH": _f_match,
    "INDEX": _f_index,
    "INDIRECT": _f_indirect,
}
