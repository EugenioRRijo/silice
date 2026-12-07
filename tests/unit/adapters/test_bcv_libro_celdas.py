"""Caracterizacion de la conversion de celdas de `_xls` y `_xlsx` (tipo por tipo)."""

import sys
from datetime import date, datetime
from decimal import Decimal
from types import ModuleType

import openpyxl

from adapters.bcv import libro as modulo

D = Decimal


class _Celda:
    def __init__(self, ctype, value):
        self.ctype, self.value = ctype, value


class _Hoja:
    name = "01072026"

    def __init__(self, filas):
        self._f = filas
        self.nrows, self.ncols = len(filas), len(filas[0])

    def cell(self, r, c):
        return self._f[r][c]


class _Libro:
    datemode = 0

    def __init__(self, hoja):
        self._h = hoja

    def sheet_names(self):
        return [self._h.name]

    def sheet_by_index(self, i):
        return self._h

    def unload_sheet(self, i):
        pass

    def release_resources(self):
        pass


def test_xls_convierte_cada_tipo_de_celda(monkeypatch):
    falso = ModuleType("xlrd")
    falso.XL_CELL_EMPTY, falso.XL_CELL_TEXT, falso.XL_CELL_NUMBER = 0, 1, 2
    falso.XL_CELL_DATE, falso.XL_CELL_BLANK = 3, 6
    falso.xldate_as_datetime = lambda v, m: datetime(2026, 7, 1)
    fila = [
        _Celda(0, ""),
        _Celda(6, ""),
        _Celda(1, "  USD  "),
        _Celda(1, "   "),
        _Celda(2, 858.02),
        _Celda(2, float("inf")),
        _Celda(3, 46000.0),
        _Celda(5, 7),
    ]
    falso.open_workbook = lambda **k: _Libro(_Hoja([fila]))
    monkeypatch.setitem(sys.modules, "xlrd", falso)
    hojas, floats, avisos = modulo._xls(b"x", "a.xls")
    assert hojas[0].filas == ((None, None, "USD", None, D("858.02"), "inf", date(2026, 7, 1), "7"),)
    assert (floats, avisos) == (1, ())


def test_xls_que_no_abre_dice_por_que(monkeypatch):
    falso = ModuleType("xlrd")

    def abrir(**k):
        raise RuntimeError("roto")

    falso.open_workbook = abrir
    monkeypatch.setitem(sys.modules, "xlrd", falso)
    try:
        modulo._xls(b"x", "a.xls")
    except modulo.FormatoNoReconocido as e:
        assert str(e) == "a.xls: no se pudo abrir (roto)"
    else:
        raise AssertionError("debia rechazar")


def test_xlsx_convierte_cada_tipo_de_celda(tmp_path):
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "01072026"
    hoja.append([1.5, 3, True, datetime(2026, 7, 1, 8), "  hola ", "   ", None, "x"])
    ruta = tmp_path / "t.xlsx"
    libro.save(ruta)
    hojas, floats, _ = modulo._xlsx(ruta)
    assert hojas[0].filas == ((D("1.5"), D(3), "True", date(2026, 7, 1), "hola", None, None, "x"),)
    assert floats == 1
