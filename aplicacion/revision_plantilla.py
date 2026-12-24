"""La plantilla descargable del formato UC-05 (presupuesto externo en Excel, 23d).

Sale de `aplicacion/revision.py`, que la reexporta, para que aquel no pase de 1.000 líneas al
anotar sus tipos (lote 13A de validación). La conducta es la misma.
"""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path

from openpyxl import Workbook

from core.budget.importacion import (
    COLUMNAS_APU,
    COLUMNAS_CURVA,
    COLUMNAS_DATOS,
    COLUMNAS_INSUMOS,
    COLUMNAS_PRESUPUESTO,
    HOJA_APU,
    HOJA_CURVA,
    HOJA_DATOS,
    HOJA_INSUMOS,
    HOJA_PRESUPUESTO,
)

__all__ = ["plantilla_uc05"]


def plantilla_uc05() -> bytes:
    """La plantilla descargable del formato UC-05: las cinco hojas de `core.budget.importacion`
    (su fuente única) y una fila de ejemplo en cada una."""
    libro = Workbook()
    datos = libro.active
    datos.title = HOJA_DATOS
    filas: dict[str, list[Sequence[str]]] = {
        HOJA_DATOS: [
            COLUMNAS_DATOS,
            ("codigo", "EJ-001"),
            ("fecha", "2026-11-01"),
            ("moneda", "USD"),
            ("dominio", "civil"),
            ("fcas", "6.00"),
            ("bono_alimentacion", "1.00"),
            ("administracion", "0.15"),
            ("utilidad", "0.10"),
        ],
        HOJA_PRESUPUESTO: [
            COLUMNAS_PRESUPUESTO,
            (
                "EJ-P1",
                "Relleno de ejemplo",
                "m3",
                "20",
                "FILA-1",
                "largo * ancho * alto",
                '{"largo": 5, "ancho": 4, "alto": 1}',
                "{}",
            ),
        ],
        HOJA_APU: [COLUMNAS_APU, ("EJ-P1", "Relleno de ejemplo", "m3", "8")],
        HOJA_INSUMOS: [
            COLUMNAS_INSUMOS,
            ("EJ-P1", "material", "Arena", "m3", "1.00", "14.00", "", ""),
            ("EJ-P1", "equipo", "Compactadora", "", "1", "71.00", "0.10", ""),
            ("EJ-P1", "mano de obra", "Obrero", "", "2", "10.25", "", "jornal"),
        ],
        HOJA_CURVA: [COLUMNAS_CURVA, ("Día 1 [EJ-P1]", "836.7975", "836.7975")],
    }
    for nombre, lineas in filas.items():
        hoja = datos if nombre == HOJA_DATOS else libro.create_sheet(nombre)
        for linea in lineas:
            hoja.append(list(linea))
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "plantilla.xlsx"
        libro.save(ruta)
        return ruta.read_bytes()
