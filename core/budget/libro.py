"""El libro descrito por el nucleo y el puerto de su escritor (AUD-E6, H15, rebanada 1).

El nucleo decide QUE lleva cada celda (valor, formato de numero, negrita, si es una formula del
sistema o un texto que Excel no debe interpretar); un escritor, que vive en `aplicacion/`, lo
guarda en el formato de archivo. Solo biblioteca estandar: el nucleo no importa `openpyxl`.

`exportar_excel` y `exportar_hoja` conservan su firma pública; por eso el escritor no se pasa como
argumento sino que se registra una vez (`usar_escritor`), en el arranque de la API y en la suite.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Protocol

__all__ = [
    "CeldaLibro",
    "EscritorLibro",
    "HojaLibro",
    "LibroDescrito",
    "escritor_actual",
    "usar_escritor",
]

#: Lo que una celda puede llevar: tipos puros, sin nada de la biblioteca que escribe el archivo.
ValorCelda = str | int | float | Decimal | date | None


@dataclass(frozen=True, slots=True)
class CeldaLibro:
    """Una celda: posición desde 1, valor y presentación.

    `es_formula`: el texto es una fórmula escrita por el sistema (empieza por `=`); `texto_literal`:
    el texto empieza por `= + - @`, tabulador o retorno de carro y debe guardarse como cadena, nunca
    como fórmula (M‑1, RNF‑12).
    """

    fila: int
    columna: int
    valor: ValorCelda
    formato: str | None = None
    negrita: bool = False
    es_formula: bool = False
    texto_literal: bool = False


@dataclass(frozen=True, slots=True)
class HojaLibro:
    """Una pestaña: su título y sus celdas, en el orden en que se escribieron."""

    titulo: str
    celdas: tuple[CeldaLibro, ...]


@dataclass(frozen=True, slots=True)
class LibroDescrito:
    """El libro entero: sus hojas, en el orden de las pestañas."""

    hojas: tuple[HojaLibro, ...]


class EscritorLibro(Protocol):
    """Guarda un libro descrito en `ruta`."""

    def escribir(self, libro: LibroDescrito, ruta: Path) -> None: ...


_escritor: EscritorLibro | None = None


def usar_escritor(escritor: EscritorLibro) -> None:
    """Registra el escritor que usan `exportar_excel` y `exportar_hoja`."""
    global _escritor  # noqa: PLW0603 (el registro es un único punto, como el reloj)
    _escritor = escritor


def escritor_actual() -> EscritorLibro:
    """El escritor registrado; `RuntimeError` claro si nadie lo registró."""
    if _escritor is None:
        raise RuntimeError(
            "no hay escritor de libros registrado: llama a `aplicacion.escritor_xlsx.registrar()` "
            "al arrancar (la API lo hace; un guion o una prueba debe hacerlo antes de exportar)"
        )
    return _escritor
