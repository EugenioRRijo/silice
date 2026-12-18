"""Las marcas de moneda de una cotización (capacidad A, especificación §3.6): un solo lugar.

La capa 4 del validador pregunta qué monedas marca un fragmento citado. Las marcas se buscan sin
mayúsculas ni tildes («DÓLARES», «dolares» y «dólares» son la misma), porque en un chat la tilde se
omite. Una marca que empieza o acaba en letra tiene que estar separada de otras letras: «USDT» no es
«USD», «Bsf» no es «Bs» y «abs» no la trae; una cifra pegada sí vale («Bs.250», «$1,00»).

Se parece a `_MONTO` de `asistente/validacion.py`, que es la guarda de las notas de «armar» y no se
toca. La línea base congelada (`scripts/medicion_ia/linea_base_cotizaciones.py`) tiene su propia
tabla, sellada antes de medir (protocolo §3.7): no se unifica.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Final

from asistente.cotizaciones.esquema import Moneda

__all__ = ["MARCAS", "es_marca", "monedas_en"]

#: Cada marca de moneda y la moneda que marca (especificación §3.6).
MARCAS: Final[Mapping[str, Moneda]] = {
    "$": "USD",
    "US$": "USD",
    "USD": "USD",
    "dólar": "USD",
    "dólares": "USD",
    "Bs": "Bs",
    "Bs.": "Bs",
    "Bs.S": "Bs",
    "bolívar": "Bs",
    "bolívares": "Bs",
}


def _plegado(texto: str) -> str:
    """Sin mayúsculas ni tildes: «Dólares» y «dolares» se pliegan igual."""
    descompuesto = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _patron(marca: str) -> str:
    """La marca plegada; si empieza o acaba en letra, sin otra letra pegada de ese lado."""
    patron = re.escape(marca)
    if marca[0].isalpha():
        patron = r"(?<![^\W\d_])" + patron
    if marca[-1].isalpha():
        patron += r"(?![^\W\d_])"
    return patron


#: Cada marca, plegada y con sus bordes, y su moneda.
_PATRONES: Final = tuple(
    (re.compile(_patron(_plegado(marca))), moneda) for marca, moneda in MARCAS.items()
)


def monedas_en(texto: str) -> frozenset[Moneda]:
    """Las monedas que marca un texto: ninguna, una o las dos («a tasa 47,33 Bs/$»)."""
    plegado = _plegado(texto)
    return frozenset(moneda for patron, moneda in _PATRONES if patron.search(plegado))


_PLEGADAS: Final = frozenset(_plegado(marca) for marca in MARCAS)


def es_marca(palabra: str) -> bool:
    """La palabra es una marca de la tabla, sin mayúsculas ni tildes («USD», «Dólares»)."""
    return _plegado(palabra) in _PLEGADAS
