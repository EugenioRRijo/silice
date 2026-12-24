"""Valores, errores y conversiones del calculador de fórmulas del libro devuelto.

Es la base de `calculos`: los topes contra un libro hostil (`MAX_VISITAS`, `MAX_SEGUNDOS`,
`MAX_PROFUNDIDAD`), el error de Excel como valor (`Err`), el rango (`Rango`) y las conversiones con
la semántica de Excel (número, texto, lógico, comparación, redondeo). Toda la aritmética es
`Decimal` (NORMAS §2.3). No evalúa fórmulas: eso lo hacen `calculos` y `calculos_funciones`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_CERO = Decimal(0)
_UNO = Decimal(1)
_EPOCA = datetime(1899, 12, 30)

#: Celdas que un `Evaluador` visita como máximo en todo el libro (cada lectura de una celda cuenta,
#: también las que ya estaban calculadas). SUPUESTO_DECLARADO (revisión de seguridad 1.5): la
#: devolución del libro real más grande visita del orden de cien mil celdas; cinco millones dejan
#: un margen de decenas de veces y se recorren en pocos segundos.
MAX_VISITAS = 5_000_000
#: Segundos de cálculo por libro (`time.monotonic`, desde la primera celda visitada).
#: SUPUESTO_DECLARADO (revisión de seguridad 1.5): un libro real se calcula en menos de un segundo;
#: 30 s es lo más que se hace esperar al usuario antes de conservar los valores guardados.
MAX_SEGUNDOS = 30.0
#: Celdas con fórmula anidadas como máximo (A1 usa A2, que usa A3...). SUPUESTO_DECLARADO (revisión
#: de seguridad 1.5): cada nivel ocupa entre 5 y 10 marcos de la pila de Python, cuyo límite es
#: 1 000; con 80 niveles el corte llega antes que el `RecursionError` y no depende de quién llame.
#: Los libros reales no pasan de unos pocos niveles porque se evalúan fila por fila y lo calculado
#: queda en memoria.
MAX_PROFUNDIDAD = 80
#: Exponente decimal máximo de un número de Excel (doble IEEE: 1,8E+308). Fuera de él, `#NUM!`; por
#: debajo de 1E-308, cero.
_MAX_EXPONENTE = 308
#: Caracteres máximos de un texto: el límite de una celda que Microsoft publica en "Especificaciones
#: y límites de Excel" (32 767). Pasarlo da `#VALUE!`, como en Excel; además impide que una cadena
#: A2=A1&A1, A3=A2&A2... duplique el texto en cada fila hasta agotar la memoria.
_MAX_TEXTO = 32767
_MOTIVO_PROFUNDO = f"cadena de referencias de más de {MAX_PROFUNDIDAD} niveles"


class NoSoportado(Exception):  # noqa: N818
    """La fórmula usa algo que el calculador no implementa."""


class _Corte(NoSoportado):
    """La fórmula no se calcula ENTERA: se agotó el presupuesto de celdas o de tiempo, o la cadena
    de referencias es demasiado profunda.

    A diferencia de un `NoSoportado` corriente, las celdas intermedias no lo atrapan (tomarían su
    valor guardado y la de arriba se calcularía a medias, con un número equivocado): sube hasta la
    celda más externa, que es la que conserva su valor guardado y queda anotada.
    """


@dataclass(frozen=True, slots=True)
class Err:
    codigo: str

    def __str__(self) -> str:
        return self.codigo


_DIV0 = Err("#DIV/0!")
_VALOR = Err("#VALUE!")
_NA = Err("#N/A")
_REF = Err("#REF!")
_NUM = Err("#NUM!")
_NOMBRE = Err("#NAME?")
#: Referencia circular: una celda o un nombre definido que se usa a sí mismo.
_CIRC = Err("#CIRC")


class _Propaga(Exception):  # noqa: N818
    def __init__(self, err: Err) -> None:
        self.err = err


@dataclass(frozen=True, slots=True)
class Rango:
    hoja: str
    f1: int
    c1: int
    f2: int
    c2: int

    @property
    def filas(self) -> int:
        return self.f2 - self.f1 + 1

    @property
    def cols(self) -> int:
        return self.c2 - self.c1 + 1


# --- Conversión ----------------------------------------------------------------------------------


def a_numero(v: object) -> Decimal:
    """Coerción aritmética de Excel; lanza _Propaga si no es posible."""
    if isinstance(v, Err):
        raise _Propaga(v)
    if v is None:
        return _CERO
    if isinstance(v, bool):
        return _UNO if v else _CERO
    if isinstance(v, Decimal):
        return v
    if isinstance(v, int | float):
        return Decimal(str(v))
    if isinstance(v, datetime | date):
        return _serial(v)
    if isinstance(v, str):
        n = _texto_a_numero(v)
        if n is None:
            raise _Propaga(_VALOR)
        return n
    raise _Propaga(_VALOR)


def _serial(v: datetime | date) -> Decimal:
    if not isinstance(v, datetime):
        v = datetime(v.year, v.month, v.day)
    delta = v - _EPOCA
    return Decimal(delta.days) + Decimal(delta.seconds) / Decimal(86400)


def _texto_a_numero(s: str) -> Decimal | None:
    t = s.strip().replace(",", "")
    if not t:
        return None
    pct = t.endswith("%")
    if pct:
        t = t[:-1]
    try:
        n = Decimal(t)
    except InvalidOperation:
        return None
    if not n.is_finite():
        return None
    if n and n.adjusted() > _MAX_EXPONENTE:
        return None  # VALUE("1E999") es #VALUE! en Excel
    if n and n.adjusted() < -_MAX_EXPONENTE:
        return _CERO
    return n / 100 if pct else n


def _acotar(n: Decimal) -> Decimal:
    """Un resultado numérico dentro del rango de Excel: `#NUM!` si se desborda, cero si es menor
    que el número positivo más pequeño."""
    if not n.is_finite():
        raise _Propaga(_NUM)
    if n:
        e = n.adjusted()
        if e > _MAX_EXPONENTE:
            raise _Propaga(_NUM)
        if e < -_MAX_EXPONENTE:
            return _CERO
    return n


def _texto_acotado(t: str) -> str:
    if len(t) > _MAX_TEXTO:
        raise _Propaga(_VALOR)
    return t


def _coincide(texto: str, patron: str) -> bool:
    """Comodines de Excel (`*` cualquier tira, `?` un carácter) sin expresiones regulares.

    Algoritmo de dos punteros con vuelta a la última estrella: a lo sumo len(texto) × len(patron)
    pasos, nunca el retroceso exponencial de `re` con varias `.*`. Ambos textos llegan ya en
    `casefold`.
    """
    t = p = 0
    estrella, marca = -1, 0
    while t < len(texto):
        if p < len(patron) and patron[p] == "*":
            estrella, marca = p, t
            p += 1
        elif p < len(patron) and (patron[p] == "?" or patron[p] == texto[t]):
            t += 1
            p += 1
        elif estrella >= 0:
            marca += 1
            t, p = marca, estrella + 1
        else:
            return False
    while p < len(patron) and patron[p] == "*":
        p += 1
    return p == len(patron)


def texto_general(v: object) -> str:
    """Un valor como lo concatena Excel con '&' (formato General, hasta 15 cifras)."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, Decimal):
        if v == v.to_integral_value():
            return str(int(v))
        d = v
        if d.adjusted() < 15:
            cifras = 15 - d.adjusted() - 1
            d = d.quantize(Decimal(1).scaleb(-max(cifras, 0)), rounding=ROUND_HALF_UP)
        t = format(d.normalize(), "f")
        return t
    if isinstance(v, datetime | date):
        return texto_general(_serial(v))
    return str(v)


def _a_texto(v: object) -> str:
    if isinstance(v, Err):
        raise _Propaga(v)
    return texto_general(v)


def _a_bool(v: object) -> bool:
    if isinstance(v, Err):
        raise _Propaga(v)
    if v is None:
        return False
    if isinstance(v, bool):
        return v
    if isinstance(v, Decimal | int | float):
        return v != 0
    if isinstance(v, str):
        u = v.strip().upper()
        if u == "TRUE":
            return True
        if u == "FALSE":
            return False
    raise _Propaga(_VALOR)


def _rango_tipo(v: object) -> int:
    if isinstance(v, bool):
        return 2
    if isinstance(v, str):
        return 1
    return 0


def _comparar(a: object, b: object) -> int:
    """-1, 0 o 1 con las reglas de Excel (vacío según el otro operando)."""
    if isinstance(a, Err):
        raise _Propaga(a)
    if isinstance(b, Err):
        raise _Propaga(b)
    if a is None:
        a = "" if isinstance(b, str) else False if isinstance(b, bool) else _CERO
    if b is None:
        b = "" if isinstance(a, str) else False if isinstance(a, bool) else _CERO
    if isinstance(a, datetime | date):
        a = _serial(a)
    if isinstance(b, datetime | date):
        b = _serial(b)
    ta, tb = _rango_tipo(a), _rango_tipo(b)
    if ta != tb:
        return -1 if ta < tb else 1
    if ta == 1:
        x, y = str(a).casefold(), str(b).casefold()
    else:
        x, y = a, b  # type: ignore[assignment]
    if x == y:
        return 0
    return -1 if x < y else 1  # type: ignore[operator]


def _redondear(n: Decimal, digitos: int, modo: str) -> Decimal:
    q = Decimal(1).scaleb(-digitos)
    try:
        return n.quantize(q, rounding=modo)
    except InvalidOperation as exc:
        raise _Propaga(_NUM) from exc
