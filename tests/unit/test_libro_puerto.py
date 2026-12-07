"""AUD-E6 (H15), rebanada 1: el puerto del libro. El nucleo describe; un escritor guarda.

El nucleo (`core/budget/libro.py`) define `LibroDescrito` y el registro del escritor; el adaptador
`aplicacion/escritor_xlsx.py` lo guarda con openpyxl. Casos construidos.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook

from core.budget import excel, libro
from core.budget.excel import TablaExportable, exportar_excel, exportar_hoja
from core.budget.libro import CeldaLibro, HojaLibro, LibroDescrito
from core.verification import auditar
from tests.fixtures.presupuesto_auditado import presupuesto_con_siete_inconsistencias

TIPOS_PUROS = (str, int, Decimal, date, type(None))


class EscritorFalso:
    def __init__(self) -> None:
        self.libro: LibroDescrito | None = None
        self.ruta: Path | None = None

    def escribir(self, libro_descrito: LibroDescrito, ruta: Path) -> None:
        self.libro, self.ruta = libro_descrito, ruta


@pytest.fixture
def sin_escritor(monkeypatch):
    monkeypatch.setattr(libro, "_escritor", None)


@pytest.fixture
def escritor_falso(monkeypatch):
    falso = EscritorFalso()
    monkeypatch.setattr(libro, "_escritor", falso)
    return falso


def test_sin_escritor_registrado_falla_con_un_mensaje_claro(sin_escritor, tmp_path):
    presupuesto = presupuesto_con_siete_inconsistencias()
    with pytest.raises(RuntimeError, match="escritor de libros"):
        exportar_excel(presupuesto, auditar(presupuesto), tmp_path / "x.xlsx")
    with pytest.raises(RuntimeError, match="escritor de libros"):
        libro.escritor_actual()


def test_usar_escritor_lo_registra(sin_escritor):
    falso = EscritorFalso()
    libro.usar_escritor(falso)
    assert libro.escritor_actual() is falso


def test_el_nucleo_no_importa_openpyxl_para_exportar():
    assert "openpyxl" not in vars(excel)
    assert "Workbook" not in vars(excel)


def test_un_escritor_falso_recibe_solo_tipos_puros(escritor_falso, tmp_path):
    presupuesto = presupuesto_con_siete_inconsistencias()
    informe = auditar(presupuesto)
    ruta = tmp_path / "x.xlsx"

    exportar_excel(presupuesto, informe, ruta)

    descrito = escritor_falso.libro
    assert escritor_falso.ruta == ruta
    assert [h.titulo for h in descrito.hojas] == ["Presupuesto", "APU", "Curva", "Auditoria"]
    celdas = [c for h in descrito.hojas for c in h.celdas]
    assert celdas and all(isinstance(c, CeldaLibro) for c in celdas)
    assert all(isinstance(c.valor, TIPOS_PUROS) for c in celdas)
    assert all(isinstance(h, HojaLibro) for h in descrito.hojas)
    assert not ruta.exists()  # el nucleo no escribe: lo hace el escritor


def test_el_libro_de_la_hoja_describe_formulas_y_texto_literal(escritor_falso, tmp_path):
    presupuesto = presupuesto_con_siete_inconsistencias()
    informe = auditar(presupuesto)
    from core.contracts.apu import ParametrosCosto

    tabla = TablaExportable("Extra", ("=col",), (("-x", Decimal("1.5"), date(2026, 1, 2)),))
    exportar_hoja(
        presupuesto, informe, tmp_path / "h.xlsx", ParametrosCosto(), hojas_extra=(tabla,)
    )

    celdas = {c.valor: c for h in escritor_falso.libro.hojas for c in h.celdas}
    assert celdas["-x"].texto_literal and not celdas["-x"].es_formula
    assert celdas["=col"].texto_literal
    assert any(
        c.es_formula and not c.texto_literal for h in escritor_falso.libro.hojas for c in h.celdas
    )
    assert all(
        isinstance(c.valor, TIPOS_PUROS) for h in escritor_falso.libro.hojas for c in h.celdas
    )


def test_el_escritor_xlsx_escribe_lo_que_describe_el_nucleo(tmp_path):
    from aplicacion import escritor_xlsx

    descrito = LibroDescrito(
        (
            HojaLibro(
                "Uno",
                (
                    CeldaLibro(1, 1, "Titulo", negrita=True),
                    CeldaLibro(2, 1, Decimal("1.5"), formato="#,##0.00"),
                    CeldaLibro(2, 2, "=SUM(A2:A2)", es_formula=True),
                    CeldaLibro(3, 1, "=cmd", texto_literal=True),
                    CeldaLibro(4, 3, date(2026, 1, 2)),
                ),
            ),
            HojaLibro("Dos", ()),
        )
    )
    ruta = tmp_path / "e.xlsx"

    escritor_xlsx.EscritorXlsx().escribir(descrito, ruta)

    libro_leido = load_workbook(ruta)
    assert libro_leido.sheetnames == ["Uno", "Dos"]
    hoja = libro_leido["Uno"]
    assert (hoja["A1"].value, hoja["A1"].font.b) == ("Titulo", True)
    assert (float(hoja["A2"].value), hoja["A2"].number_format) == (1.5, "#,##0.00")
    assert (hoja["B2"].value, hoja["B2"].data_type) == ("=SUM(A2:A2)", "f")
    assert (hoja["A3"].value, hoja["A3"].data_type, hoja["A3"].quotePrefix) == ("=cmd", "s", True)
    assert hoja["C4"].value.date() == date(2026, 1, 2)
