"""Caracterización de `presupuesto.py`, `Contexto.preparar_nombres` y `_fuera_de_comillas`.

Casos CONSTRUIDOS (ficticios) con valores esperados escritos a mano:

- `_fuera_de_comillas` (analizador léxico): comillas dobles escapadas (`""`), nombres de hoja entre
  comillas simples (`''` escapada) y cadenas sin cerrar.
- `preparar_nombres`: cada salida temprana (`_xlnm`, vacío, peligro, `#REF!`, hoja que no sale, hoja
  de APU regenerado, nombre con hoja) con un `Contexto` armado a mano.
- `regenerar_presupuesto`: la hoja PRESUPUESTO devuelta (partida con y sin APU, cantidad con
  fórmula conservada / sustituida, subtotal, columna S sin SUBSINIVA) con aserciones literales.
"""

from __future__ import annotations

import io
from decimal import Decimal
from types import SimpleNamespace

import openpyxl
import pytest

from adapters.hoja_empresa.escritor import escribir_devolucion
from adapters.hoja_empresa.escritor.contexto import Contexto
from adapters.hoja_empresa.escritor.formulas import _fuera_de_comillas
from adapters.hoja_empresa.lector import leer_libro
from adapters.hoja_empresa.modelo import ApuCalculado, DatosDevolucion
from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    D,
    PartidaSinApu,
    Siembra,
    construir_libro,
)

# --- _fuera_de_comillas --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "sin_literales", "sin_citas"),
    [
        ("", "", ""),
        ("A1+B2", "A1+B2", "A1+B2"),
        ('"abc"', '""', '""'),
        ('1&"a""b"&2', '1&""&2', '1&""&2'),
        ('""', '""', '""'),
        ('""""', '""', '""'),
        ("'Hoja 1'!A1", "'Hoja 1'!A1", "''!A1"),
        ("'It''s'!A1", "'It''s'!A1", "''!A1"),
        ("'a|b'!A1+\"x'y\"", "'a|b'!A1+\"\"", "''!A1+\"\""),
        ('1+"sin cerrar', '1+"sin cerrar', '1+"sin cerrar'),
        ("1+'sin cerrar", "1+'sin cerrar", "1+'sin cerrar"),
        ('"a""', '"a""', '"a""'),
        ("'a''", "'a''", "'a''"),
        ('"x"+\'H\'!A1+"y"', '""+\'H\'!A1+""', '""+\'\'!A1+""'),
        ('"x" tras', '"" tras', '"" tras'),
        ("'H'+z", "'H'+z", "''+z"),
    ],
)
def test_fuera_de_comillas(texto: str, sin_literales: str, sin_citas: str) -> None:
    assert _fuera_de_comillas(texto) == (sin_literales, sin_citas)


# --- preparar_nombres ----------------------------------------------------------------------------


def _ctx(nombres: dict, hojas: list[str], quitadas=(), unidos=()) -> Contexto:
    libro = SimpleNamespace(nombres=nombres)
    wb = SimpleNamespace(sheetnames=hojas)
    ctx = Contexto(SimpleNamespace(libro=libro), None, wb, None)  # type: ignore[arg-type]
    ctx.quitadas = set(quitadas)
    ctx.unidos = {h: None for h in unidos}  # type: ignore[misc]
    ctx.idents = {h: f"A{i}" for i, h in enumerate(unidos)}
    ctx.maqueta = SimpleNamespace(celda=lambda r: (10 + len(r.value), 7))  # type: ignore[assignment]
    return ctx


def test_preparar_nombres_cada_rama() -> None:
    nombres = {
        "_xlnm.Print_Area": "=Hoja1!$A$1:$B$2",
        "Hoja1!_xlnm.Print_Titles": "=Hoja1!$1:$1",
        "Vacio": None,
        "SoloIgual": " = ",
        "Peligro": '=WEBSERVICE("http://x")',
        "Roto": "=Hoja1!#REF!",
        "FueraDeLibro": "=Quitada!$A$1",
        "AHojaDeApu": "=APU-01!$A$1",
        "IVA": "=Hoja1!$E$20",
        "Constante": "=0.16",
        "Dos": "=Hoja1!A1,Quitada!A1",
        "Hoja1!Local": "=Hoja1!$A$1",
        "Mi Hoja!Local2": "='Mi Hoja'!$B$2",
        "Quitada!Local3": "=Hoja1!$A$1",
        "Nueva!Local4": "=Hoja1!$A$1",
    }
    ctx = _ctx(
        nombres, ["Hoja1", "Mi Hoja", "Quitada", "APU-01"], quitadas={"Quitada"}, unidos=["APU-01"]
    )
    ctx.preparar_nombres()

    esperado = {
        "IVA": "=Hoja1!$E$20",
        "Constante": "=0.16",
        "Hoja1!Local": "=Hoja1!$A$1",
        "'Mi Hoja'!Local2": "='Mi Hoja'!$B$2",
    }
    publicados = {k: v for k, v in ctx.nombres.items() if k.startswith("A0_")}
    assert {k: v for k, v in ctx.nombres.items() if not k.startswith("A0_")} == esperado
    assert publicados["A0_MAT"] == "='APU-01'!$G$13"
    assert publicados["A0_MO"] == "='APU-01'!$G$12"
    assert all(v.startswith("='APU-01'!$G$") for v in publicados.values())
    assert len(publicados) == len(ctx.nombres) - len(esperado) >= 6
    assert [(n.dato, n.valor, n.origen) for n in ctx.salida.notas] == [
        ("Nombre definido omitido", "", "Peligro")
    ]
    assert ctx.salida.notas[0].nota.startswith("no sale como fórmula, ")
    assert ctx.salida.notas[0].nota.endswith(': =WEBSERVICE("http://x")')


def test_preparar_nombres_recorta_el_texto_peligroso_a_255() -> None:
    largo = '=HYPERLINK("' + "x" * 400 + '")'
    ctx = _ctx({"Largo": largo}, ["Hoja1"])
    ctx.preparar_nombres()
    assert ctx.nombres == {}
    assert ctx.salida.notas[0].nota.endswith(largo[1:256])


def test_preparar_nombres_sin_maqueta_es_un_error() -> None:
    ctx = _ctx({}, ["Hoja1"])
    ctx.maqueta = None
    with pytest.raises(AssertionError):
        ctx.preparar_nombres()


# --- regenerar_presupuesto -----------------------------------------------------------------------


def _calculado(hoja: str, n: int) -> ApuCalculado:
    """Componentes inventados (no circulares con el cálculo): lo que se siembra se lee tal cual."""
    base = Decimal(n)
    return ApuCalculado(
        hoja=hoja,
        materiales=base + D("0.1"),
        mano_obra=base + D("0.2"),
        equipos=base + D("0.3"),
        transporte=base + D("0.4"),
        costo_directo=base + D("0.5"),
        administracion=base + D("0.6"),
        subtotal=base + D("0.7"),
        utilidad=base + D("0.8"),
        precio_unitario=base + D("0.9"),
        base_mo_dia=base + D("10"),
        equipos_dia=base + D("20"),
        herramientas=base + D("30"),
    )


def _devolver(apus, siembra: Siembra | None = None) -> bytes:
    c = construir_libro(apus, siembra)
    libro = leer_libro(c.datos, "recibido.xlsx")
    datos = DatosDevolucion(
        libro=libro,
        apus={a.nombre_hoja: _calculado(a.nombre_hoja, i + 1) for i, a in enumerate(apus)},
        precios_unitarios={},
        totales={},
        metadatos={
            "sha256_origen": libro.sha256,
            "version": "9.9.9-prueba",
            "fecha": "2026-10-13",
            "producido_por": "Silice",
        },
    )
    return escribir_devolucion(c.datos, datos)


def _hoja(siembra: Siembra | None = None):
    b = _devolver(APUS_LIMPIOS, siembra)
    return openpyxl.load_workbook(io.BytesIO(b)), openpyxl.load_workbook(
        io.BytesIO(b), data_only=True
    )


def _notas(wv) -> list[tuple]:
    return [tuple(c.value for c in fila[:4]) for fila in wv["TRAZABILIDAD"].iter_rows(min_row=1)]


def test_presupuesto_limpio_celda_a_celda() -> None:
    wb, wv = _hoja()
    ws, wsv = wb["PRESUPUESTO"], wv["PRESUPUESTO"]
    for fila, n in ((5, "01"), (6, "02"), (7, "03")):
        assert ws[f"F{fila}"].value == f"=APU_{n}_REND"
        for col, rot in zip(
            "HIJKLMNOP",
            ("MAT", "MO", "EQ", "TR", "CD", "ADM", "SUB", "UTI", "PU"),
            strict=True,
        ):
            assert ws[f"{col}{fila}"].value == f"=APU_{n}_{rot}"
        assert ws[f"Q{fila}"].value == f"=G{fila}*P{fila}"
        assert ws[f"R{fila}"].value == f"=ROUND(P{fila}-(N{fila}+O{fila}),2)"
        assert ws[f"S{fila}"].value == f"=IF(SUBSINIVA=0,0,Q{fila}/SUBSINIVA)"
    # Valores de Silice (los que sembró `_calculado`: 1.9, 2.9, 3.9) y cantidades.
    assert [wsv[f"P{f}"].value for f in (5, 6, 7)] == pytest.approx([1.9, 2.9, 3.9])
    assert [wsv[f"G{f}"].value for f in (5, 6, 7)] == [120, 80, 50]
    assert [ws[f"G{f}"].value for f in (5, 6, 7)] == [120, 80, 50]
    assert ws["Q8"].value == "=SUM(Q5:Q7)"
    assert ws["Q10"].value == "=Q8"
    assert ws["Q11"].value == "=Q10*IVA"
    assert ws["Q12"].value == "=Q10+Q11"
    assert wsv["Q8"].value == pytest.approx(655.0)


def test_presupuesto_partida_sin_apu_conserva_guardados_y_anota() -> None:
    sin = PartidaSinApu(4, "X.1", "Sin apu", "m2", D("3"), D("7"))
    wb, wv = _hoja(Siembra(partidas_sin_apu=(sin,)))
    ws, wsv = wb["PRESUPUESTO"], wv["PRESUPUESTO"]
    assert ws["F8"].value is None
    assert ws["H8"].value is None and ws["N8"].value is None
    assert ws["G8"].value == 3
    assert ws["P8"].value == 7
    assert ws["Q8"].value == "=G8*P8"
    assert wsv["Q8"].value == 21
    assert ws["R8"].value == "=ROUND(P8-(N8+O8),2)"
    assert wsv["R8"].value == 7
    assert ws["Q9"].value == "=SUM(Q5:Q8)"
    assert wsv["Q9"].value == 676
    assert ("Partida sin APU unido", "4", "PRESUPUESTO!B8") == _notas(wv)[16][:3]


def test_presupuesto_cantidades_con_formula_conservada_y_sustituida() -> None:
    siembra = Siembra(
        parches={
            "PRESUPUESTO!G5": (D("9"), '=INDIRECT("A1")'),
            "PRESUPUESTO!G6": (D("8"), "=MEDICIONES!B3*2"),
            "PRESUPUESTO!G7": (D("7"), "=[1]Hoja1!A1"),
        },
        nombres_externos=("MEDP1",),
        nombres_rotos=("ROTO",),
        sin_parametros=("HERR",),
    )
    wb, wv = _hoja(siembra)
    ws, wsv = wb["PRESUPUESTO"], wv["PRESUPUESTO"]
    assert (ws["G5"].value, wsv["G5"].value) == (9, 9)  # INDIRECT: pasa a valor
    assert ws["G6"].value == "=MEDICIONES!B3*2"  # se conserva con el valor guardado
    assert wsv["G6"].value == 8
    assert (ws["G7"].value, wsv["G7"].value) == (7, 7)  # otro libro: valor
    assert wsv["Q5"].value == pytest.approx(17.1)
    assert wsv["Q8"].value == pytest.approx(67.6)
    notas = _notas(wv)
    assert (
        "Fórmula sustituida por su valor",
        "9.0",
        "PRESUPUESTO!G5",
        'la cantidad leía una referencia que no sale en la devolución: =INDIRECT("A1")',
    ) in notas
    assert (
        "Nombre definido omitido",
        None,
        "MEDP1",
        "no sale como fórmula, lee otro libro (vínculo externo): ='[1]Mediciones'!$A$1",
    ) in notas
    nombres = set(wb.defined_names.keys())
    assert {"MEDP1", "ROTO", "HERR"}.isdisjoint(nombres)
    assert {"FCAS", "IVA", "SUBSINIVA", "APU_01_PU"} <= nombres


def test_presupuesto_sin_nombre_subsiniva_deja_el_peso_original(monkeypatch) -> None:
    original = Contexto.existe_nombre
    monkeypatch.setattr(
        Contexto, "existe_nombre", lambda self, n: False if n == "SUBSINIVA" else original(self, n)
    )
    wb, _ = _hoja()
    ws = wb["PRESUPUESTO"]
    # No reescribe S: queda la fórmula copiada del libro recibido, no `IF(SUBSINIVA=0,…)`.
    assert [ws[f"S{f}"].value for f in (5, 6, 7)] == [
        "=Q5/SUBSINIVA",
        "=Q6/SUBSINIVA",
        "=Q7/SUBSINIVA",
    ]
    assert ws["R5"].value == "=ROUND(P5-(N5+O5),2)"
