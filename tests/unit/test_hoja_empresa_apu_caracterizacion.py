"""Caracterización de la hoja APU regenerada (`escritor/apu.py`: `extraer_kit`, `generar_apu`).

Fija, con libros CONSTRUIDOS (`tests/fixtures/libros_empresa.py`, ficticios), todo lo que las hojas
APU de la devolución llevan: cada celda (valor o fórmula, fuente, relleno, formato, bordes),
las combinadas, los anchos, los altos, las listas desplegables, el área de impresión y la vista. El
volcado se lee con openpyxl desde el `.xlsx` ya escrito y se resume en una huella; además hay
aserciones literales (escritas a mano) sobre las celdas que más importan. Un refactor sin cambio de
conducta no mueve ninguna huella.

Los casos recorren las ramas de `generar_apu` (con y sin transporte, destajo, divisor de equipos,
factores, utilidad a mano, parámetros ausentes, código fuera de INSUMOS) y de `extraer_kit`
(cabecera en otras filas, libro sin APU con transporte).
"""

from __future__ import annotations

import hashlib
import io
import json
from decimal import Decimal

import openpyxl
import pytest

from adapters.hoja_empresa.escritor import escribir_devolucion
from adapters.hoja_empresa.lector import leer_libro
from adapters.hoja_empresa.modelo import ApuCalculado, DatosDevolucion
from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    D,
    Siembra,
    con,
    construir_libro,
)

A1, A2, A3 = APUS_LIMPIOS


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


def _color(c) -> str | None:
    return None if c is None else (c.rgb if isinstance(c.rgb, str) else f"tema{c.theme}")


def _celda(c) -> list:
    b = c.border
    return [
        c.coordinate,
        None if c.value is None else str(c.value),
        c.font.name,
        c.font.sz,
        c.font.b,
        c.font.i,
        _color(c.font.color),
        c.fill.fill_type,
        _color(c.fill.fgColor) if c.fill.fill_type else None,
        c.number_format,
        c.alignment.horizontal,
        c.alignment.vertical,
        c.alignment.wrap_text,
        [b.left.style, b.right.style, b.top.style, b.bottom.style],
    ]


def _volcado(ws) -> dict:
    celdas = [
        _celda(c) for fila in ws.iter_rows() for c in fila if c.value is not None or c.has_style
    ]
    return {
        "celdas": celdas,
        "combinadas": sorted(str(r) for r in ws.merged_cells.ranges),
        "anchos": {k: [d.width, d.hidden] for k, d in sorted(ws.column_dimensions.items())},
        "altos": {k: d.height for k, d in sorted(ws.row_dimensions.items()) if d.height},
        "listas": sorted(
            [str(v.sqref), v.type, v.formula1] for v in ws.data_validations.dataValidation
        ),
        "area": str(ws.print_area),
        "cuadricula": ws.sheet_view.showGridLines,
        "zoom": ws.sheet_view.zoomScale,
    }


def _huella(ws) -> str:
    texto = json.dumps(_volcado(ws), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(texto.encode()).hexdigest()


def _abrir(datos: bytes):
    return openpyxl.load_workbook(io.BytesIO(datos))


def _apus(wb) -> list[str]:
    return [n for n in wb.sheetnames if n.startswith("APU")]


# --- Casos construidos ---------------------------------------------------------------------------

CASOS = {
    "limpio": lambda: _devolver(APUS_LIMPIOS),
    "variado": lambda: _devolver(
        (
            con(
                A1,
                mano_obra_destajo=(("MO-03", D("0.5")),),
                factores={"MT-01": "*1.1"},
                utilidad_literal=D("0.15"),
            ),
            con(A2, divisor_equipos=D("12"), cd_sin_equipos=True),
            A3,
        )
    ),
    "sin_parametros": lambda: _devolver(
        APUS_LIMPIOS,
        Siembra(sin_parametros=("FCAS", "HERR", "ADMON", "UTIL", "FLETE", "CAMION", "VERT")),
    ),
    "codigo_fuera_de_insumos": lambda: _devolver(
        APUS_LIMPIOS, Siembra(parches={"INSUMOS!B6": ("MT-99", None)})
    ),
    "cabecera_compacta": lambda: _devolver(APUS_LIMPIOS, Siembra(cabecera_compacta=True)),
    "sin_transporte": lambda: _devolver((A2,)),
}

#: Huellas del volcado de cada hoja APU, tomadas del código previo al refactor.
HUELLAS: dict[str, dict[str, str]] = {
    "limpio": {
        "APU-01": "1da7e9b1e717b93bd36e3edc172baa562bbf7af7ad38e0c2bd5b5a16630055e0",
        "APU-02": "272b4bfb1bba3024693740b5d18ad36f6f53ee16903add1891fa359b8c93ee85",
        "APU-03": "de52e386b705102a37138996ccd88c61d4bccac7facd8f5293324f3847f2487f",
    },
    "variado": {
        "APU-01": "b40a9facb0a76f668372481b3a733f9b18585a55b20f4137252dcaffaa11853b",
        "APU-02": "13ad1fa64ea9feae9898a94d0d469e4ef3995a3a017f94f20b9ac21d2ded3cda",
        "APU-03": "de52e386b705102a37138996ccd88c61d4bccac7facd8f5293324f3847f2487f",
    },
    "sin_parametros": {
        "APU-01": "d82dfce1bda159a40e53ae863732d27306c6bd9141c378693b702dffbc263227",
        "APU-02": "06d2619f8dd7ee5c22778cc41608ad113e064ec3687dbb6d036e44d4b2aba470",
        "APU-03": "860b3dc40e4e81879b551c53993382dd3210b4de2b4513f9d72998f9e5bfe2c0",
    },
    "codigo_fuera_de_insumos": {
        "APU-01": "4b216137fd8a4ca3e77607951946d4e99043f4f81bdb5036668e75314cda9ca7",
        "APU-02": "f1c003e993a373de6c96211a0223f20dfc64e9dec524d5375c768d473e9a89e7",
        "APU-03": "de52e386b705102a37138996ccd88c61d4bccac7facd8f5293324f3847f2487f",
    },
    "cabecera_compacta": {
        "APU-01": "c372d34f2c99e66d6d66ea465860e6a548f25e957622da7520bb121296b6a73f",
        "APU-02": "8b27007226760b0d80aa6c95845b9946fdca64f0cc88a9a2f0f05b4c9143e321",
        "APU-03": "6498f7576b30308ef67e7393d02ed1e91e6eae90478c6f921d40f03a761c4619",
    },
    "sin_transporte": {
        "APU-02": "2da4b586fc0a2fc765163cd5ff0607749d4bd9e93ff9d13a679d380fff02448c",
    },
}


@pytest.fixture(scope="module")
def libros():
    return {nombre: _abrir(f()) for nombre, f in CASOS.items()}


@pytest.mark.parametrize(("caso", "hoja"), [(c, h) for c, d in HUELLAS.items() for h in d])
def test_la_hoja_apu_no_cambia_celda_por_celda(libros, caso, hoja):
    assert _huella(libros[caso][hoja]) == HUELLAS[caso][hoja]


def test_cada_caso_tiene_sus_hojas_apu(libros):
    assert {n: len(_apus(wb)) for n, wb in libros.items()} == {
        "limpio": 3,
        "variado": 3,
        "sin_parametros": 3,
        "codigo_fuera_de_insumos": 3,
        "cabecera_compacta": 3,
        "sin_transporte": 1,
    }


def _fila(ws, fila: int) -> list:
    return [ws.cell(fila, c).value for c in range(1, 9)]


def test_cabecera_pie_y_nombres_del_libro_limpio(libros):
    ws = libros["limpio"]["APU-01"]
    assert ws["A1"].value == "ANÁLISIS DE PRECIO UNITARIO (APU)"
    assert ws["A2"].value == "=+PRESUPUESTO!D5"
    assert (ws["B4"].value, ws["B5"].value, ws["B6"].value) == (
        "=+PRESUPUESTO!C5",
        "=+PRESUPUESTO!E5",
        "USD ($)",
    )
    assert (ws["E4"].value, ws["E5"].value, ws["E6"].value) == (
        "Norma de referencia:",
        "Cliente:",
        "Fecha:",
    )
    assert "A1:G1" in {str(r) for r in ws.merged_cells.ranges}
    assert ws.print_area == "'APU-01'!$A$1:$G$54"


def test_totales_y_resumen_del_libro_variado(libros):
    ws = libros["variado"]["APU-01"]
    assert ws["G10"].value == '=IF($B10="",0,N($E10)*N($F10)*1.1)'  # factor de la plantilla
    assert ws["H10"].value == "=N($E10)*1.1"
    assert ws["G22"].value == "=SUM(G18:G21)-G20"  # base sin el destajo
    assert ws["G24"].value == "=IF(N($F$23)=0,0,G22*FCAS/$F$23)+G20"
    assert ws["H20"].value == "=N($E20)"  # la línea a destajo no se divide por el rendimiento
    assert ws["G34"].value == "=HERR*G25"
    assert ws["G39"].value == "=IF(OR(N($G$38)=0,N(CAMION)=0),0,FLETE*$G$38/CAMION)"
    assert ws["G48"].value == "=G44+G45+G46+G47"
    assert (ws["F49"].value, ws["F51"].value) == ("=ADMON", 0.15)  # utilidad a mano: literal
    assert ws["G52"].value == "=G50+G51"


def test_sin_parametros_las_formulas_llevan_los_literales(libros):
    ws = libros["sin_parametros"]["APU-01"]
    assert ws["G24"].value == "=IF(N($F$23)=0,0,G22*$E$23/$F$23)"
    assert ws["G39"].value == "=IF(OR(N($G$38)=0,N(0)=0),0,0*$G$38/0)"
    assert ws["G40"].value == "=IF(N($G$38)=0,0,$G$38*0)"
    assert ws["F49"].value == 0.1
    assert ws["F51"].value == 0.1


def test_codigo_fuera_de_insumos_lleva_lo_que_muestra_el_apu(libros):
    ws = libros["codigo_fuera_de_insumos"]["APU-01"]
    assert _fila(ws, 11)[:6] == [2, "MT-02", "Arena lavada (ficticia)", "m3", 0.05, 25]
    assert "VLOOKUP($B10,PRECIOS,2,0)" in ws["C10"].value


def test_cabecera_en_otras_filas_deja_el_rotulo_con_su_valor(libros):
    ws = libros["cabecera_compacta"]["APU-01"]
    assert _fila(ws, 4)[:2] == ["Código de partida:", "=+PRESUPUESTO!C5"]
    assert _fila(ws, 5)[:2] == ["Unidad:", "=+PRESUPUESTO!E5"]
