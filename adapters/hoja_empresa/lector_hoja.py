"""Conversión de valores y hoja en memoria del lector del libro de la empresa (spec 1.5, F-D3).

Ayudas de `lector.py` sin lógica de negocio: pasan el valor guardado de openpyxl a `Decimal`/texto y
guardan las celdas no vacías de una hoja con su fórmula y su valor. `lector.py` las importa."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from openpyxl.utils.cell import get_column_letter as _letra

from adapters.hoja_empresa.modelo import Celda

# --- Conversión de valores -----------------------------------------------------------------------


def _convertir(v: Any) -> object:
    """Valor guardado de una celda → lo que va en `LibroLeido.valores`."""
    if v is None or isinstance(v, (bool, str, Decimal)):
        return v
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == time(0) else v.isoformat()
    if isinstance(v, (date, time)):
        return v.isoformat()
    return str(v)


def _num(v: object) -> Decimal | None:
    """Número de un valor ya convertido; `None` si no es un número finito (texto, error, vacío)."""
    if isinstance(v, Decimal) and v.is_finite():
        return v
    return None


def _entero(v: object) -> int | None:
    n = _num(v)
    if n is None or n != n.to_integral_value():
        return None
    return int(n)


def _texto(v: object) -> str:
    """Texto para mostrar de un valor convertido: '' si está vacío."""
    if v is None:
        return ""
    return v.strip() if isinstance(v, str) else str(v)


def _ref(fila: int, col: int) -> str:
    return f"{_letra(col)}{fila}"


# --- Una hoja en memoria -------------------------------------------------------------------------


class _Hoja:
    """Las celdas no vacías de una hoja: fórmula (si la hay) y valor guardado convertido."""

    __slots__ = ("formulas", "nombre", "por_fila", "valores")

    def __init__(self, nombre: str) -> None:
        self.nombre = nombre
        self.valores: dict[tuple[int, int], object] = {}
        self.formulas: dict[tuple[int, int], str] = {}
        self.por_fila: dict[int, list[int]] = {}

    def _indexar(self) -> None:
        por_fila: dict[int, list[int]] = {}
        for f, c in sorted(self.valores):
            por_fila.setdefault(f, []).append(c)
        self.por_fila = por_fila

    @property
    def filas(self) -> list[int]:
        return list(self.por_fila)

    def celdas(self) -> Iterator[tuple[int, int, object]]:
        """Recorre las celdas no vacías por filas y, dentro de cada fila, de izquierda a
        derecha."""
        for f, cols in self.por_fila.items():
            for c in cols:
                yield f, c, self.valores[(f, c)]

    def valor(self, fila: int, col: int) -> object:
        return self.valores.get((fila, col))

    def formula(self, fila: int, col: int) -> str | None:
        return self.formulas.get((fila, col))

    def numero(self, fila: int, col: int) -> Decimal | None:
        return _num(self.valores.get((fila, col)))

    def a_la_derecha(self, fila: int, col: int) -> object:
        """El primer valor no vacío a la derecha de (fila, col) en la misma fila, o `None`."""
        for c in self.por_fila.get(fila, ()):
            if c > col:
                v = self.valores[(fila, c)]
                if v is not None and v != "":
                    return v
        return None

    def celda(self, fila: int, col: int) -> Celda:
        return Celda(self.nombre, _ref(fila, col))
