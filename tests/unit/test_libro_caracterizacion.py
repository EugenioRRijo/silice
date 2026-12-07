"""AUD-E6 (H15), rebanada 1: caracterizacion del libro Excel antes de separar el escritor.

Los volcados dorados se generaron con el codigo ANTERIOR al cambio (`openpyxl` dentro de
`core/budget/excel.py`). Cuando el nucleo solo describe el libro y un escritor de `aplicacion` lo
guarda, el archivo debe quedar celda a celda igual: valor, tipo, formato, negrita y `quotePrefix`.
Casos construidos; sin datos de la empresa. Para regenerar un dorado (solo con una decision
registrada): `uv run python -m tests.unit.test_libro_caracterizacion`.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from core.budget import elaborar, exportar_excel, plan_secuencial
from core.budget.excel import TablaExportable, exportar_hoja
from core.contracts.apu import (
    ComposicionAPU,
    LineaEquipo,
    LineaManoObra,
    LineaMaterial,
    ModalidadManoObra,
    ParametrosCosto,
)
from core.contracts.dominio import Dominio
from core.contracts.item_computo import ItemComputo, OrigenTipo
from core.verification import auditar
from tests.fixtures.presupuesto_auditado import presupuesto_con_siete_inconsistencias
from tests.fixtures.volcado_libro import volcar

DORADOS = Path(__file__).resolve().parents[1] / "fixtures" / "dorados_libro"
D = Decimal


def _caso_hoja():
    """Una partida con material, equipo, jornal y destajo; descripcion con formula, negativo."""
    apu = ComposicionAPU(
        codigo_partida="S-01",
        descripcion="=cmd|' /C calc'!A0",
        unidad="m2",
        rendimiento=D("12.5"),
        materiales=(LineaMaterial("Tornillo", "pieza", D("3.25"), D("0.4075")),),
        equipos=(LineaEquipo("Taladro", D("2"), D("85.50"), D("0.03")),),
        mano_obra=(
            LineaManoObra("Ayudante a jornal", D("2"), D("11.3")),
            LineaManoObra("Instalador a destajo", D("1"), D("1.15"), ModalidadManoObra.DESTAJO),
        ),
    )
    parametros = ParametrosCosto(
        fcas=D("4.5"), bono_alimentacion=D("2.75"), administracion=D("0.12"), utilidad=D("0.08")
    )
    item = ItemComputo(
        codigo_partida="S-01",
        descripcion="Partida sintetica",
        unidad="m2",
        cantidad=D("7.333"),
        origen_id="S-01-1",
        origen_tipo=OrigenTipo.MANUAL,
        dominio=Dominio.CIVIL,
    )
    resultado = elaborar(
        [item],
        {"S-01": apu},
        parametros,
        codigo="SIN",
        fecha=date(2026, 10, 5),
        plan=plan_secuencial,
    )
    trazabilidad = TablaExportable(
        "Trazabilidad",
        ("Version", "Objeto", "Fecha y hora", "Valor"),
        (("002", "=cmd", datetime(2026, 10, 5, 9, 30, 15), D("-12.345")),),
    )
    extras = (
        TablaExportable(
            "Espacio y metrajes",
            ("Concepto", "Cantidad", "Dia", "Entero", "Nota"),
            (
                ("-menos", D("1234.5"), date(2026, 10, 5), -7, "@arroba"),
                ("normal", D("0.001"), None, 3, "+mas\ty tab"),
            ),
        ),
        TablaExportable("Origen de precios", ("Insumo",), (("\rretorno",), ("sin riesgo",))),
    )
    return resultado, parametros, trazabilidad, extras


def _volcado_excel(ruta: Path) -> list[dict]:
    presupuesto = presupuesto_con_siete_inconsistencias()
    exportar_excel(presupuesto, auditar(presupuesto), ruta)
    return volcar(ruta)


def _volcado_hoja(ruta: Path) -> list[dict]:
    resultado, parametros, trazabilidad, extras = _caso_hoja()
    exportar_hoja(
        resultado.presupuesto,
        resultado.informe,
        ruta,
        parametros,
        trazabilidad=trazabilidad,
        hojas_extra=extras,
    )
    return volcar(ruta)


CASOS = {"exportar_excel.json": _volcado_excel, "exportar_hoja.json": _volcado_hoja}


def _dorado(nombre: str) -> list[dict]:
    return json.loads((DORADOS / nombre).read_text(encoding="utf-8"))


def test_exportar_excel_da_el_libro_dorado(tmp_path) -> None:
    assert _volcado_excel(tmp_path / "e.xlsx") == _dorado("exportar_excel.json")


def test_exportar_hoja_da_el_libro_dorado(tmp_path) -> None:
    assert _volcado_hoja(tmp_path / "h.xlsx") == _dorado("exportar_hoja.json")


def test_los_dorados_cubren_lo_que_importa(tmp_path) -> None:
    """Guarda contra un dorado vacio o sin los casos de estilo: negrita, formato, escape y formula."""
    celdas = [c for hoja in _dorado("exportar_hoja.json") for c in hoja["celdas"]]
    assert any(c["negrita"] for c in celdas)
    assert any(c["formato"] == "#,##0.00" for c in celdas)
    assert any(c["quote_prefix"] and c["tipo"] == "s" for c in celdas)
    assert any(c["tipo"] == "f" for c in celdas)
    assert len(_dorado("exportar_excel.json")) == 4


if __name__ == "__main__":  # regenerar dorados con el codigo vigente
    import tempfile

    with tempfile.TemporaryDirectory() as carpeta:
        for nombre, hacer in CASOS.items():
            volcado = hacer(Path(carpeta) / "x.xlsx")
            (DORADOS / nombre).write_text(
                json.dumps(volcado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
            )
