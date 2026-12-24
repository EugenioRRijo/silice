"""Piezas comunes de la lectura del PDF de la empresa: modelo, constantes y números.

Aquí vive lo que comparten el lector (`pdf`), la tabla por coordenadas (`pdf_tabla`) y las reglas
L10 y L11 (`pdf_reglas`): los tres tipos de dato (`RenglonPdf`, `PdfSimple`, `TotalesImpresos`),
los nombres de las reglas y sus subtipos, las expresiones regulares y la lectura de números en
formato impreso. No abre ningún PDF ni aplica ninguna regla. Todo número del presupuesto es
`Decimal` (NORMAS §2.3). Las importa `pdf`, que sigue siendo la puerta del adaptador.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

from adapters.hoja_empresa.umbrales import MEDIO_CENTAVO

#: Tolerancia de cuadre de montos (USD): medio céntimo, la mitad de la unidad impresa. Por debajo
#: de ella una diferencia es redondeo de la impresión, no un error del documento.
TOLERANCIA = MEDIO_CENTAVO

#: Similitud mínima (difflib, 0 a 1) para emparejar un renglón de cómputos con uno del presupuesto.
#: SUPUESTO_DECLARADO (spec 1.5, encargo de L10): las descripciones de la página de presupuesto
#: salen truncadas por el ancho de la celda; 0,8 empareja "Teipe Eléctrico Negro Cobra (Blister)"
#: con "Teipe Eléctrico Negro Cobra" sin emparejar dos productos distintos de la misma familia.
UMBRAL_SIMILITUD = Decimal("0.8")

_REGLA_PDF = "L10"
_REGLA_COTEJO = "L11"

# Subtipos de L10: van al principio de la descripción para que el informe los agrupe.
_SUB_UNIDADES = "suma de unidades distintas"
_SUB_INCOHERENTE = "unidad × cantidad × precio incoherente"
_SUB_ARITMETICA = "aritmética de fila"
_SUB_COMPUTOS = "cómputos ≠ presupuesto"
_SUB_PENDIENTE = "precio pendiente entregado como firme"
_SUB_NOTA = "nota que contradice el total"
_SUB_SUMA = "suma de renglones ≠ total impreso"

#: Unidades de longitud: si el precio está dado por pieza (rollo, tubo) y la cantidad en metros, el
#: total sale de otra cantidad (H13).
_UNIDADES_LONGITUD = frozenset(
    {"m", "ml", "mt", "mts", "metro", "metros", "metro lineal", "metros lineales"}
)

_COLUMNAS = ("item", "descripcion", "unidad", "cantidad", "precio", "total")
_COLUMNAS_NUMERICAS = frozenset({"cantidad", "precio", "total"})

_RE_FECHA = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}$")
_RE_EXPRESION = re.compile(r"^\s*(\d[\d.,]*)\s*[*xX×]\s*(\d[\d.,]*)\s*$")
_RE_PORCENTAJE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
_RE_MONTO = re.compile(r"\(?[-−]?\s*\$?\s*\d[\d.,]*\)?%?")


# --- Modelo ---------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RenglonPdf:
    """Una fila de la tabla de cómputos (página con Items/Descripción/Unidad/Cantidad) o de la de
    presupuesto (además Precio Unitario y Total).

    `precio_texto` es el precio tal como está impreso: puede ser una expresión (`3*99.75`) que no
    es un precio unitario, y entonces `precio` es None (no se elige un factor en silencio). En la
    tabla de cómputos `precio_texto` es "" y `precio`/`total` son None. `resaltado` es True si un
    rectángulo amarillo de relleno cubre la fila.
    """

    pagina: int
    item: str
    descripcion: str
    unidad: str
    cantidad: Decimal | None
    precio_texto: str
    precio: Decimal | None
    total: Decimal | None
    resaltado: bool


@dataclass(frozen=True, slots=True)
class PdfSimple:
    """Un PDF simple leído: sus dos tablas, los totales impresos y las notas.

    `total_computos` es el número de la fila "Total computos métricos"; `total_impreso`, el de
    "TOTAL PRESUPUESTO". `notas` va en el orden del documento y sin el `*` inicial; una nota
    repetida en el PDF se conserva repetida (las reglas la cuentan una vez). `numero` y `fecha`
    son los que el PDF imprime junto a "Fecha:" (texto, sin interpretar).
    """

    nombre: str
    sha256: str
    computos: tuple[RenglonPdf, ...]
    presupuesto: tuple[RenglonPdf, ...]
    total_computos: Decimal | None
    total_impreso: Decimal | None
    notas: tuple[str, ...]
    numero: str
    fecha: str


@dataclass(frozen=True, slots=True)
class TotalesImpresos:
    """El bloque de totales de un PDF impreso desde el libro.

    Si el PDF trae varios bloques distintos (por ejemplo "OPCIÓN B" y "OPCIÓN DEFINITIVA") se toma
    el ÚLTIMO, que es el que el documento presenta como definitivo; `bloques` cuenta los bloques
    distintos encontrados, `opcion` es el rótulo "OPCIÓN …" que precede al elegido y `nota` lo
    explica para el informe. `pagina` es la página del bloque elegido (1-indexada).
    """

    nombre: str
    subtotal: Decimal | None
    iva: Decimal | None
    total: Decimal | None
    paginas: int
    pagina: int | None = None
    bloques: int = 0
    opcion: str = ""
    nota: str = ""


# --- Texto y números ------------------------------------------------------------------------------


def _limpiar(texto: str) -> str:
    """Quita lo que la impresión mete en el texto: espacio duro, guion blando, espacios dobles."""
    texto = texto.replace("\xa0", " ").replace(" ", " ").replace("\xad", "-")
    return re.sub(r"\s+", " ", texto).strip()


def _normalizar(texto: str) -> str:
    """Minúsculas, sin acentos y sin espacios de más: la forma en que se comparan descripciones."""
    descompuesto = unicodedata.normalize("NFKD", _limpiar(texto).lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _numero(texto: str) -> Decimal | None:
    """Interpreta un número impreso con cualquiera de las dos convenciones (`24,311.92` o
    `24.311,92`).

    Decide por la posición del último separador: si aparecen los dos, el último es el decimal. Si
    aparece uno solo una vez, es de miles cuando lo siguen exactamente tres dígitos y la parte
    entera no es 0 (`1,109` = 1109); si no, es decimal (`99.75`, `0,125`). Devuelve None si el
    texto no es un número (una expresión, un rótulo, vacío).
    """
    t = _limpiar(texto).replace(" ", "").replace("$", "").replace("USD", "")
    negativo = False
    if t.startswith("(") and t.endswith(")"):
        negativo, t = True, t[1:-1]
    if t[:1] in ("-", "−"):
        negativo, t = True, t[1:]
    if not t or not re.fullmatch(r"[\d.,]+", t) or not re.search(r"\d", t):
        return None
    coma, punto = t.rfind(","), t.rfind(".")
    if coma >= 0 and punto >= 0:
        decimal_sep = "," if coma > punto else "."
        miles = "." if decimal_sep == "," else ","
        t = t.replace(miles, "").replace(decimal_sep, ".")
    elif coma >= 0 or punto >= 0:
        sep = "," if coma >= 0 else "."
        partes = t.split(sep)
        if len(partes) > 2:
            if not all(len(p) == 3 for p in partes[1:]):
                return None
            t = "".join(partes)
        else:
            entero, fraccion = partes
            if len(fraccion) == 3 and entero not in ("", "0"):
                t = entero + fraccion
            else:
                t = (entero or "0") + "." + fraccion
    try:
        valor = Decimal(t)
    except InvalidOperation:
        return None
    return -valor if negativo else valor


def _expresion(texto: str) -> tuple[Decimal, Decimal] | None:
    """`3*99.75` -> (3, 99.75). Un precio escrito como producto no es un precio unitario: dice
    cuántas unidades de precio se cobran (3 tubos) y a cuánto (99,75)."""
    m = _RE_EXPRESION.match(_limpiar(texto))
    if m is None:
        return None
    a, b = _numero(m.group(1)), _numero(m.group(2))
    if a is None or b is None:
        return None
    return a, b


def _fmt(valor: Decimal, signo: bool = False) -> str:
    """Cifra del informe (1.446,65): de 2 a 4 decimales al alza y sin signo si sale cero."""
    decimales = (  # el entero va primero: un infinito no tiene exponente entero y sale tal cual
        0 if valor == valor.to_integral_value() else min(4, max(2, -int(valor.as_tuple().exponent)))
    )
    with localcontext(rounding=ROUND_HALF_UP):  # el formato redondea con el modo del contexto
        texto = f"{valor:{'+' if signo else ''},.{decimales}f}"
    texto = texto.lstrip("+-") if Decimal(texto.replace(",", "")).is_zero() else texto
    return texto.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _es_longitud(unidad: str) -> bool:
    return _normalizar(unidad).rstrip(".") in _UNIDADES_LONGITUD


# --- Geometría de la página ----------------------------------------------------------------------
