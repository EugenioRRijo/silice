"""El escritor de libros .xlsx (AUD-E6, H15, rebanada 1): guarda con `openpyxl` lo que describe el
nucleo (`core.budget.libro`).

Aplica cada celda en el orden recibido: valor, formato de numero y negrita. Un texto literal
(`texto_literal`) queda como cadena con `quotePrefix`, nunca como fórmula (M‑1, RNF‑12); una fórmula
del sistema se escribe como texto con `=` y openpyxl la reconoce. Vive en `aplicacion/` y no en
`adapters/` porque la matriz de dependencias no deja a `adapters` importar `core.budget`.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from core.budget.libro import LibroDescrito, usar_escritor

__all__ = ["EscritorXlsx", "registrar"]


class EscritorXlsx:
    def escribir(self, libro: LibroDescrito, ruta: Path) -> None:
        archivo = Workbook()
        for posicion, hoja in enumerate(libro.hojas):
            destino = archivo.active if posicion == 0 else archivo.create_sheet()
            destino.title = hoja.titulo
            for celda in hoja.celdas:
                escrita = destino.cell(row=celda.fila, column=celda.columna, value=celda.valor)
                if celda.texto_literal:
                    escrita.data_type = "s"
                    escrita.quotePrefix = True
                if celda.formato is not None:
                    escrita.number_format = celda.formato
                if celda.negrita:
                    escrita.font = Font(bold=True)
        archivo.save(ruta)


def registrar() -> None:
    """Deja a `EscritorXlsx` como el escritor de `exportar_excel` y `exportar_hoja`."""
    usar_escritor(EscritorXlsx())
