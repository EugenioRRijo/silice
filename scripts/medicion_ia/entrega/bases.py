"""Los libros con errores, comparados con los libros base de los que salieron.

La medición busca cada error en la partida que nombra la clave. Si nombra otra, el sistema queda
como que no lo vio y, en la que sí lo tiene, como que dio una falsa alarma: el libro base dice
cuáles cambiaron, y cuáles en los datos de su trabajo.
"""

from __future__ import annotations

import io
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from core.verification.texto import normalizar_texto
from scripts.medicion_ia import PartidaVista
from scripts.medicion_ia.banco_sentido import vista_de_bytes

__all__ = ["Cambios", "las_que_cambiaron"]


@dataclass(frozen=True)
class Cambios:
    """Las filas de las partidas de un libro que no son como en su libro base."""

    #: En cualquier celda: las de su renglón del PRESUPUESTO y las de la hoja de su APU.
    en_algo: frozenset[int]
    #: En su descripción, su unidad, su rendimiento o sus insumos.
    en_sus_datos: frozenset[int]


#: Las celdas de una partida, por su fila y su columna: lo que tienen escrito y lo que valen.
_Celdas = Mapping[tuple[int, int], tuple[object, object]]
_VACIA = (None, None)


def las_que_cambiaron(
    datos: bytes, partidas: Mapping[int, PartidaVista], base: bytes | None
) -> Cambios | None:
    """Cuáles de las `partidas` del libro no son como en su libro `base`; `None` si no hay libro
    base o no se puede leer."""
    if base is None:
        return None
    try:
        las_de_la_base = {p.fila: p for p in vista_de_bytes(base, "base.xlsx", "base")}
    except ValueError:  # `BancoInvalido`
        return None
    antes = _lo_que_trae(base, las_de_la_base.values())
    ahora = _lo_que_trae(datos, partidas.values())
    return Cambios(
        frozenset(f for f, trae in ahora.items() if not _iguales(trae, antes.get(f, {}))),
        frozenset(f for f, p in partidas.items() if _datos(p) != _datos(las_de_la_base.get(f))),
    )


def _datos(partida: PartidaVista | None) -> tuple[object, ...]:
    """Lo que la partida dice de su trabajo, sin mirar en qué celdas ni los precios."""
    if partida is None:
        return ()
    insumos = [(c.codigo, c.descripcion, c.unidad, c.cantidad) for c in partida.componentes]
    return partida.descripcion, partida.unidad, partida.rendimiento, insumos


def _lo_que_trae(datos: bytes, partidas: Iterable[PartidaVista]) -> dict[int, _Celdas]:
    """Las celdas de cada partida, por su fila: las de su renglón del PRESUPUESTO (en la fila 0) y
    las de la hoja de su APU.

    De la hoja del APU solo cuenta lo que valen: lo que cambió en INSUMOS les llega por una fórmula
    que sigue igual."""
    import openpyxl

    escrito, calculado = (
        openpyxl.load_workbook(io.BytesIO(datos), data_only=solo, keep_links=False)
        for solo in (False, True)
    )
    presupuesto = next(
        hoja.title for hoja in escrito.worksheets if normalizar_texto(hoja.title) == "presupuesto"
    )
    traen: dict[int, _Celdas] = {}
    for p in partidas:
        renglon = zip(escrito[presupuesto][p.fila], calculado[presupuesto][p.fila], strict=True)
        celdas = {(0, una.column): (una.value, valor.value) for una, valor in renglon}
        if p.hoja is not None:
            for fila in calculado[p.hoja].iter_rows():
                celdas |= {(una.row, una.column): (una.value, una.value) for una in fila}
        traen[p.fila] = celdas
    return traen


def _iguales(unas: _Celdas, otras: _Celdas) -> bool:
    return all(
        _la_misma(unas.get(c, _VACIA), otras.get(c, _VACIA)) for c in unas.keys() | otras.keys()
    )


def _la_misma(una: tuple[object, object], otra: tuple[object, object]) -> bool:
    """Si las dos celdas tienen escrito lo mismo o valen lo mismo. El peso de una partida cambia con
    cualquier otra, y su fórmula no; y cada programa escribe las fórmulas a su manera."""
    (escrita, valor), (la_otra, su_valor) = una, otra
    return _el_mismo(escrita, la_otra) or (valor is not None and _el_mismo(valor, su_valor))


def _el_mismo(uno: object, otro: object) -> bool:
    """Si dicen lo mismo: Excel guarda un cálculo con otro último decimal."""
    if isinstance(uno, int | float) and isinstance(otro, int | float):
        return math.isclose(uno, otro, rel_tol=1e-9, abs_tol=1e-9)
    return uno == otro
