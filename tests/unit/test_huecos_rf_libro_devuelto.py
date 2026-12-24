"""Huecos de la ronda 3 en el libro devuelto: RF-107 (calcado celda a celda) y RF-108 (la sección
«REGLAS EVALUADAS» de la hoja AUDITORÍA).

El libro de origen es el libro limpio ficticio (`tests/fixtures/libros_empresa.py`) al que se le
inyectan, en el XML de cada hoja, celdas combinadas y un alto de fila a mano: el generador no los
trae. Lo que se espera de la devolución está escrito aquí, no calculado con el escritor.
"""

from __future__ import annotations

import io
import zipfile

import openpyxl
import pytest

from adapters.hoja_empresa.escritor import escribir_devolucion
from adapters.hoja_empresa.lector import leer_libro
from adapters.hoja_empresa.modelo import ApuCalculado, DatosDevolucion, FilaHallazgo
from tests.fixtures.libros_empresa import MEMORIA, D, libro_limpio

TOL = 1e-9
#: Hojas del calcado y su pieza XML en el libro de origen (orden de `libro_limpio`).
PIEZAS = {
    "PORTADA": "xl/worksheets/sheet1.xml",
    "MEDICIONES": "xl/worksheets/sheet2.xml",
    "INSUMOS": "xl/worksheets/sheet3.xml",
    "PRESUPUESTO": "xl/worksheets/sheet7.xml",
}
#: Lo que se inyecta a mano por hoja: (celdas combinadas, fila de alto fijo, su alto en puntos).
INYECCION = {
    "PORTADA": ("A2:B2", 2, 31.0),
    "MEDICIONES": ("A2:D2", 1, 22.0),
    "INSUMOS": ("B2:F2", 1, 27.0),
    "PRESUPUESTO": ("B2:S2", 1, 33.0),
}
#: Anchos de columna del libro de origen, leídos del XML que escribe xlsxwriter (ver `_escribir`).
ANCHOS_DE_ORIGEN = {
    "PORTADA": {"A": 28.7109375, "B": 50.7109375},
    "MEDICIONES": {"A": 30.7109375, "B": 10.7109375, "D": 12.7109375},
    "INSUMOS": {"B": 10.7109375, "C": 40.7109375, "D": 8.7109375, "E": 12.7109375, "F": 30.7109375},
    "PRESUPUESTO": {
        "B": 5.7109375,
        "C": 15.7109375,
        "D": 40.7109375,
        "E": 6.7109375,
        "F": 8.7109375,
        "G": 10.7109375,
    },
}
#: El libro limpio no trae bordes, alineación ni celdas en blanco con relleno: se le inyectan a mano
#: en `styles.xml` (un borde de cuatro lados distintos y un estilo con fuente cursiva, relleno
#: E9C1C1, centrado y ajuste de texto) y en PORTADA se estrena con él la celda B1 (en blanco) y la
#: B9 (con valor). Índice del estilo nuevo: había 15 (0 a 14).
ESTILO_INYECTADO = 15
BORDES_INYECTADOS = ("thin", "medium", "dashed", "double")  # izquierdo, derecho, superior, inferior
BORDE_XML = (
    '<border><left style="thin"><color auto="1"/></left><right style="medium"><color auto="1"/>'
    '</right><top style="dashed"><color auto="1"/></top><bottom style="double"><color auto="1"/>'
    "</bottom><diagonal/></border>"
)
ESTILO_XML = (
    '<xf numFmtId="0" fontId="6" fillId="6" borderId="1" xfId="0" applyFont="1" applyFill="1" '
    'applyBorder="1" applyAlignment="1"><alignment horizontal="center" wrapText="1"/></xf>'
)
EXTRA = {
    "APU-01": (D("35"), D("15"), D("0.3325")),
    "APU-02": (D("50"), D("8"), D("0.59375")),
    "APU-03": (D("30"), D("0"), D("0.1425")),
}


def _calculado(hoja: str) -> ApuCalculado:
    m = MEMORIA["componentes"][hoja]
    base, eq_dia, herr = EXTRA[hoja]
    return ApuCalculado(
        hoja=hoja,
        materiales=m["MAT"],
        mano_obra=m["MO"],
        equipos=m["EQ"],
        transporte=m["TR"],
        costo_directo=m["CD"],
        administracion=m["ADM"],
        subtotal=m["SUB"],
        utilidad=m["UTI"],
        precio_unitario=m["PU"],
        base_mo_dia=base,
        equipos_dia=eq_dia,
        herramientas=herr,
    )


def _datos(origen: bytes, **extra) -> DatosDevolucion:
    libro = leer_libro(origen, "recibido.xlsx")
    base = {
        "libro": libro,
        "apus": {h: _calculado(h) for h in ("APU-01", "APU-02", "APU-03")},
        "precios_unitarios": {
            5: MEMORIA["componentes"]["APU-01"]["PU"],
            6: MEMORIA["componentes"]["APU-02"]["PU"],
            7: MEMORIA["componentes"]["APU-03"]["PU"],
        },
        "totales": {k: MEMORIA[k] for k in ("SUBSINIVA", "IVATOT", "TOTALGEN")},
        "metadatos": {
            "sha256_origen": libro.sha256,
            "version": "9.9.9-prueba",
            "fecha": "2026-10-13",
            "producido_por": "Silice",
        },
    }
    base.update(extra)
    return DatosDevolucion(**base)


def _con_el_estilo_inyectado(xml: str) -> str:
    """`styles.xml` con el borde y el estilo nuevos al final de sus listas (índices 1 y 15)."""
    for viejo, nuevo in (
        ('<borders count="1">', '<borders count="2">'),
        ("</borders>", BORDE_XML + "</borders>"),
        ('<cellXfs count="15">', f'<cellXfs count="{ESTILO_INYECTADO + 1}">'),
        ("</cellXfs>", ESTILO_XML + "</cellXfs>"),
    ):
        assert xml.count(viejo) == 1, viejo
        xml = xml.replace(viejo, nuevo)
    return xml


def _con_el_estilo_en_portada(xml: str) -> str:
    """PORTADA con B1 en blanco y B9 con valor, las dos con el estilo inyectado."""
    e = ESTILO_INYECTADO
    for viejo, nuevo in (
        ("<v>0</v></c></row>", f'<v>0</v></c><c r="B1" s="{e}"/></row>'),
        ('<c r="B9" s="2"', f'<c r="B9" s="{e}"'),
    ):
        assert xml.count(viejo) == 1, viejo
        xml = xml.replace(viejo, nuevo)
    return xml


def _con_combinadas_y_alto(datos: bytes) -> bytes:
    """El mismo libro con una celda combinada y un alto de fila fijo en cada hoja del calcado, y con
    el estilo inyectado (bordes, centrado, ajuste, relleno) en dos celdas de PORTADA."""
    entrada = zipfile.ZipFile(io.BytesIO(datos))
    salida = io.BytesIO()
    por_pieza = {PIEZAS[h]: (h, *INYECCION[h]) for h in PIEZAS}
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for item in entrada.infolist():
            contenido = entrada.read(item.filename)
            if item.filename == "xl/styles.xml":
                contenido = _con_el_estilo_inyectado(contenido.decode("utf-8")).encode("utf-8")
            if item.filename == PIEZAS["PORTADA"]:
                contenido = _con_el_estilo_en_portada(contenido.decode("utf-8")).encode("utf-8")
            if item.filename in por_pieza:
                _, rango, fila, alto = por_pieza[item.filename]
                xml = contenido.decode("utf-8")
                marca = f'<row r="{fila}" '
                assert marca in xml, f"{item.filename}: no hay fila {fila} para darle alto"
                xml = xml.replace(marca, f'{marca}ht="{alto}" customHeight="1" ', 1)
                assert "<mergeCells" not in xml
                xml = xml.replace(
                    "</sheetData>",
                    f'</sheetData><mergeCells count="1"><mergeCell ref="{rango}"/></mergeCells>',
                    1,
                )
                contenido = xml.encode("utf-8")
            z.writestr(item, contenido)
    return salida.getvalue()


def _abrir(datos: bytes):
    return (
        openpyxl.load_workbook(io.BytesIO(datos)),
        openpyxl.load_workbook(io.BytesIO(datos), data_only=True),
    )


def _rgb(c) -> str | None:
    return c.fill.fgColor.rgb[-6:] if c.fill and c.fill.fill_type else None


def _color(c) -> tuple | None:
    """El color de la fuente tal como lo guarda el libro: tipo y su valor (rgb, tema o índice)."""
    if c is None:
        return None
    valor = {"rgb": c.rgb, "theme": c.theme, "indexed": c.indexed}.get(c.type)
    return (c.type, valor, c.tint)


def _estilo(c) -> dict:
    """Todo lo visible del estilo de una celda: fuente (nombre, tamaño, negrita, cursiva, color),
    relleno (color), alineación (horizontal y ajuste de texto), los cuatro bordes y el formato."""
    return {
        "fuente": c.font.name,
        "tamano": c.font.sz,
        "negrita": c.font.b,
        "cursiva": c.font.i,
        "color": _color(c.font.color),
        "relleno": _rgb(c),
        "horizontal": c.alignment.horizontal,
        "ajuste": c.alignment.wrap_text,
        "borde_izquierdo": c.border.left.style,
        "borde_derecho": c.border.right.style,
        "borde_superior": c.border.top.style,
        "borde_inferior": c.border.bottom.style,
        "formato": c.number_format,
    }


#: Lo que dice el estilo inyectado, escrito a mano (fuente 6 y relleno 6 de `styles.xml`).
_ESTILO_ESPERADO = {
    "fuente": "Arial",
    "tamano": 9.0,
    "negrita": False,
    "cursiva": True,
    "color": ("rgb", "FF1F2328", 0.0),
    "relleno": "E9C1C1",
    "horizontal": "center",
    "ajuste": True,
    "borde_izquierdo": BORDES_INYECTADOS[0],
    "borde_derecho": BORDES_INYECTADOS[1],
    "borde_superior": BORDES_INYECTADOS[2],
    "borde_inferior": BORDES_INYECTADOS[3],
    "formato": "General",
}


def _en_blanco_con_relleno_o_borde(c) -> bool:
    lados = (c.border.left, c.border.right, c.border.top, c.border.bottom)
    return c.value is None and (bool(c.fill and c.fill.fill_type) or any(x.style for x in lados))


@pytest.fixture(scope="module")
def calcado():
    origen = _con_combinadas_y_alto(libro_limpio().datos)
    salida = escribir_devolucion(origen, _datos(origen))
    return _abrir(origen), _abrir(salida)


# --- RF-107: calcado celda a celda ---------------------------------------------------------------


def test_el_origen_inyectado_trae_lo_que_la_prueba_dice(calcado):
    """Guardia del oráculo: si la inyección no llegó al libro de origen, lo demás no prueba."""
    (wf, _), _ = calcado
    for hoja, (rango, fila, alto) in INYECCION.items():
        assert [str(r) for r in wf[hoja].merged_cells.ranges] == [rango]
        assert wf[hoja].row_dimensions[fila].height == alto
    # El estilo inyectado llegó: B1 (en blanco) y B9 (con valor) lo llevan entero.
    for ref in ("B1", "B9"):
        c = wf["PORTADA"][ref]
        assert _estilo(c) == _ESTILO_ESPERADO, ref
    assert wf["PORTADA"]["B1"].value is None
    assert _en_blanco_con_relleno_o_borde(wf["PORTADA"]["B1"])


@pytest.mark.parametrize("hoja", list(PIEZAS))
def test_las_combinadas_y_el_alto_de_fila_de_la_hoja_calcada_son_los_del_origen(calcado, hoja):
    _, (wf, _) = calcado
    rango, fila, alto = INYECCION[hoja]
    assert [str(r) for r in wf[hoja].merged_cells.ranges] == [rango]
    assert wf[hoja].row_dimensions[fila].height == alto


@pytest.mark.parametrize("hoja", list(PIEZAS))
def test_los_anchos_de_columna_son_los_del_origen(calcado, hoja):
    _, (wf, _) = calcado
    ws = wf[hoja]
    esperados = ANCHOS_DE_ORIGEN[hoja]
    obtenidos = {k: v.width for k, v in ws.column_dimensions.items() if v.width}
    # Hay columnas con la misma anchura agrupadas (min-max); se compara por letra de cada una.
    for letra, ancho in esperados.items():
        assert abs(obtenidos[letra] - ancho) <= 1e-6, (hoja, letra, obtenidos)


@pytest.mark.parametrize("hoja", list(PIEZAS))
def test_cada_celda_del_origen_esta_en_la_misma_posicion_con_su_valor_y_su_estilo(calcado, hoja):
    (of, ov), (wf, wv) = calcado
    celdas = en_blanco = 0
    for fila in of[hoja].iter_rows():
        for o in fila:
            ref = o.coordinate
            d = wf[hoja][ref]
            if o.value is None:
                # Una celda en blanco con relleno o borde se ve: su estilo también se calca.
                if _en_blanco_con_relleno_o_borde(o):
                    en_blanco += 1
                    assert _estilo(d) == _estilo(o), (hoja, ref, "en blanco")
                continue
            celdas += 1
            # El valor que se ve (guardado): el mismo, con la tolerancia de los decimales.
            visto_o, visto_d = ov[hoja][ref].value, wv[hoja][ref].value
            if isinstance(visto_o, (int, float)):
                assert abs(visto_d - visto_o) <= TOL, (hoja, ref, visto_o, visto_d)
            else:  # una cadena vacía y una celda sin valor se ven igual
                assert (visto_d or None) == (visto_o or None), (hoja, ref, visto_o, visto_d)
            # Un texto no es fórmula en ninguno de los dos libros.
            if not (isinstance(o.value, str) and o.value.startswith("=")):
                assert (d.value or None) == (o.value or None), (hoja, ref, o.value, d.value)
            assert _estilo(d) == _estilo(o), (hoja, ref)
    # Cuántas celdas se compararon (cuenta a mano del libro limpio): el recorrido no es vacío.
    minimo = {"PORTADA": 14, "MEDICIONES": 5, "INSUMOS": 20, "PRESUPUESTO": 40}[hoja]
    assert celdas >= minimo, (hoja, celdas)
    # Las celdas en blanco con relleno o borde que se compararon: solo B1 de PORTADA (inyectada).
    assert en_blanco == (1 if hoja == "PORTADA" else 0), (hoja, en_blanco)


def test_ejemplos_a_mano_de_posicion_estilo_y_valor(calcado):
    """Tres celdas con su valor literal: el título, un rótulo y una cantidad editable."""
    _, (wf, wv) = calcado
    assert wf["PORTADA"]["A1"].value == "PRESUPUESTO DE OBRA"
    assert (_rgb(wf["PORTADA"]["A1"]), wf["PORTADA"]["A1"].font.b) == ("501C1C", True)
    assert wf["PORTADA"]["A4"].value == "CLIENTE:"
    assert _rgb(wf["PORTADA"]["A4"]) == "7F2D2D"
    assert wf["PORTADA"]["B4"].value == "Condominio Ejemplo (ficticio)"
    assert wv["MEDICIONES"]["B4"].value == 9.73
    assert wf["MEDICIONES"]["D4"].value == "=B4*C4"
    assert abs(wv["MEDICIONES"]["D4"].value - 9.73 * 2.75) <= TOL  # 26,7575
    assert wv["INSUMOS"]["B5"].value == "MT-01"
    assert wv["INSUMOS"]["E5"].value == 10
    assert _rgb(wf["INSUMOS"]["E5"]) == "FFF6DD"


# --- RF-108: la sección «REGLAS EVALUADAS» de AUDITORÍA ------------------------------------------


def _auditoria(**extra):
    c = libro_limpio()
    salida = escribir_devolucion(c.datos, _datos(c.datos, **extra))
    return _abrir(salida)


def test_reglas_evaluadas_se_escriben_con_codigo_regla_y_conteo_de_hallazgos():
    # Tres hallazgos (filas 13 a 15): L4 dos veces y L6 una vez; L7 se evaluó y no halló nada.
    wf, wv = _auditoria(
        hallazgos=(
            FilaHallazgo("L4", "ERROR", "uno", "APU-02!G36", D("1"), "corregido"),
            FilaHallazgo("L6", "ADVERTENCIA", "dos", "APU-02!F39", None, "a confirmar"),
            FilaHallazgo("L4", "ERROR", "tres", "APU-03!G36", D("2"), "corregido"),
        ),
        reglas_evaluadas=(
            ("L4", "Componente fuera del total"),
            ("L6", "Parámetro global"),
            ("L7", "Precio unitario fuera de rango"),
        ),
    )
    ws, wsv = wf["AUDITORÍA"], wv["AUDITORÍA"]
    # Filas: hallazgos 13-15, nota 16, sección en la 18 (fin + 3), encabezado 19, reglas 20-22.
    assert ws["A18"].value == "REGLAS EVALUADAS"
    assert [ws.cell(19, c).value for c in (1, 2, 3)] == ["Código", "Regla", "Hallazgos"]
    assert [(ws.cell(f, 1).value, ws.cell(f, 2).value) for f in (20, 21, 22)] == [
        ("L4", "Componente fuera del total"),
        ("L6", "Parámetro global"),
        ("L7", "Precio unitario fuera de rango"),
    ]
    # El conteo es una fórmula sobre los códigos de la tabla y su valor guardado es el de la
    # cuenta a mano: L4 dos, L6 uno, L7 ninguno.
    assert ws["C20"].value == '=COUNTIF($A$13:$A$15,"L4")'
    assert [wsv.cell(f, 3).value for f in (20, 21, 22)] == [2, 1, 0]
    # La sección siguiente empieza dos filas después de la última regla.
    assert ws["A24"].value == "REGLAS NO EVALUADAS"


def test_sin_reglas_evaluadas_la_seccion_dice_raya():
    wf, _ = _auditoria()
    ws = wf["AUDITORÍA"]
    # Sin hallazgos: «Sin hallazgos.» en la 13, nota en la 14, sección en la 16, encabezado 17.
    assert ws["A16"].value == "REGLAS EVALUADAS"
    assert [ws.cell(17, c).value for c in (1, 2, 3)] == ["Código", "Regla", "Hallazgos"]
    assert ws["A18"].value == "—"
    assert ws["B18"].value is None
    assert ws["A20"].value == "REGLAS NO EVALUADAS"
