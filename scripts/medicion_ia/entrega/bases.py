"""Los libros con errores, comparados con los libros base de los que salieron.

La medición busca cada error en la partida que nombra la clave. Si nombra otra, el sistema queda
como que no lo vio y, en la que sí lo tiene, como que dio una falsa alarma: el libro base dice
cuáles cambiaron.
"""

from __future__ import annotations

import io
import math
from collections.abc import Iterable, Mapping

from core.verification.texto import normalizar_texto
from scripts.medicion_ia import PartidaVista
from scripts.medicion_ia.banco_sentido import vista_de_bytes

__all__ = ["las_que_cambiaron"]


def las_que_cambiaron(
    datos: bytes, partidas: Mapping[int, PartidaVista], base: bytes | None
) -> set[int] | None:
    """Las filas de las `partidas` del libro que no son como en su libro `base`; `None` si no hay
    libro base o no se puede leer."""
    if base is None:
        return None
    try:
        las_de_la_base = vista_de_bytes(base, "base.xlsx", "base")
    except ValueError:  # `BancoInvalido`
        return None
    antes = _lo_que_trae(base, las_de_la_base)
    ahora = _lo_que_trae(datos, partidas.values())
    return {fila for fila, trae in ahora.items() if not _iguales(trae, antes.get(fila, {}))}


def _lo_que_trae(
    datos: bytes, partidas: Iterable[PartidaVista]
) -> dict[int, dict[tuple[int, int], object]]:
    """Las celdas de cada partida, por su fila: las de su renglón del PRESUPUESTO (en la fila 0) y
    las de la hoja de su APU.

    Del renglón se miran las fórmulas: trae el peso en el total, que cambia con cualquier partida.
    De la hoja del APU, los valores: traen lo que cambió en INSUMOS y no dependen de cómo escribe
    una fórmula el programa que guardó el libro."""
    import openpyxl

    escrito, calculado = (
        openpyxl.load_workbook(io.BytesIO(datos), data_only=solo, keep_links=False)
        for solo in (False, True)
    )
    presupuesto = next(
        hoja for hoja in escrito.worksheets if normalizar_texto(hoja.title) == "presupuesto"
    )
    traen = {}
    for p in partidas:
        celdas = {(0, celda.column): celda.value for celda in presupuesto[p.fila]}
        if p.hoja is not None:
            for fila in calculado[p.hoja].iter_rows():
                celdas |= {(celda.row, celda.column): celda.value for celda in fila}
        traen[p.fila] = celdas
    return traen


def _iguales(
    unas: Mapping[tuple[int, int], object], otras: Mapping[tuple[int, int], object]
) -> bool:
    return all(_el_mismo(unas.get(c), otras.get(c)) for c in unas.keys() | otras.keys())


def _el_mismo(uno: object, otro: object) -> bool:
    """Si las dos celdas dicen lo mismo: Excel guarda un cálculo con otro último decimal."""
    if isinstance(uno, int | float) and isinstance(otro, int | float):
        return math.isclose(uno, otro, rel_tol=1e-9, abs_tol=1e-9)
    return uno == otro
