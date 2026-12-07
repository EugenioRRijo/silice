"""Volcado fiel de un .xlsx para comparar libros celda a celda (AUD-E6, rebanada 1).

Por hoja, en el orden de las pestanas: coordenada, valor, tipo de dato, formato de numero, negrita
y `quotePrefix`. El valor va como texto (un `Decimal` y una fecha se leen de vuelta como numero y
fecha: aqui ambos pasan por `str`), de modo que el volcado sea JSON y legible en un diff.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook


def volcar(ruta: Path) -> list[dict]:
    libro = load_workbook(ruta)
    salida = []
    for hoja in libro.worksheets:
        celdas = []
        for fila in hoja.iter_rows():
            for celda in fila:
                if celda.value is None and not celda.has_style:
                    continue
                celdas.append(
                    {
                        "celda": celda.coordinate,
                        "valor": None if celda.value is None else str(celda.value),
                        "tipo": celda.data_type,
                        "formato": celda.number_format,
                        "negrita": bool(celda.font.b),
                        "quote_prefix": bool(celda.quotePrefix),
                    }
                )
        salida.append({"hoja": hoja.title, "celdas": celdas})
    return salida
