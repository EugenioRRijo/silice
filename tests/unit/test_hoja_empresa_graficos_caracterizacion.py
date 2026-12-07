"""Caracterización de `escritor/graficos.py`: fija la salida de `_grafico`, `_de_dibujo` y
`leer_graficos` antes de partirlas en piezas.

El XML de cada gráfico y de cada dibujo está escrito a mano en la prueba; los valores esperados
también. Nada es de una empresa real.
"""

from __future__ import annotations

import io
import zipfile

from adapters.hoja_empresa.escritor.graficos import (
    TOPE_PX,
    Grafico,
    _de_dibujo,
    _grafico,
    leer_graficos,
)

C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def _chart(plot_interior: str, extra: str = "", plot: bool = True, chart: bool = True) -> bytes:
    cuerpo = f"<c:plotArea>{plot_interior}</c:plotArea>" if plot else ""
    cuerpo = f"<c:chart>{extra}{cuerpo}</c:chart>" if chart else ""
    return f'<c:chartSpace xmlns:c="{C}" xmlns:a="{A}">{cuerpo}</c:chartSpace>'.encode()


def _ser(nombre=None, cat=None, val=None, color=None) -> str:
    s = "<c:ser>"
    if nombre:
        s += f"<c:tx><c:strRef><c:f>{nombre}</c:f></c:strRef></c:tx>"
    if color:
        s += f'<c:spPr><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></c:spPr>'
    if cat:
        s += f"<c:cat><c:strRef><c:f>{cat}</c:f></c:strRef></c:cat>"
    if val:
        s += f"<c:val><c:numRef><c:f>{val}</c:f></c:numRef></c:val>"
    return s + "</c:ser>"


def _titulo(texto: str) -> str:
    return (
        f"<c:title><c:tx><c:rich><a:p><a:r><a:t>{texto}</a:t></a:r></a:p></c:rich></c:tx></c:title>"
    )


# --- _grafico ----------------------------------------------------------------------------------


def test_grafico_columnas_completo():
    xml = _chart(
        '<c:barChart><c:barDir val="col"/><c:grouping val="stacked"/>'
        + _ser("RESUMEN!$B$1", "RESUMEN!$A$2:$A$4", "RESUMEN!$B$2:$B$4", "1f77b4")
        + _ser("'Mi hoja'!$C$1", None, "'Mi hoja'!$C$2:$C$4")
        + "</c:barChart>"
        + "<c:catAx>"
        + _titulo("Rubro")
        + "</c:catAx><c:valAx>"
        + _titulo("Bs")
        + "</c:valAx>",
        extra=_titulo("Gasto") + '<c:legend><c:legendPos val="b"/></c:legend>',
    )
    assert _grafico(xml) == {
        "tipo": "column",
        "subtipo": "stacked",
        "series": [
            {
                "name": "=RESUMEN!$B$1",
                "categories": "=RESUMEN!$A$2:$A$4",
                "values": "=RESUMEN!$B$2:$B$4",
                "fill": {"color": "#1F77B4"},
            },
            {"name": "='Mi hoja'!$C$1", "values": "='Mi hoja'!$C$2:$C$4"},
        ],
        "titulo": "Gasto",
        "eje_x": "Rubro",
        "eje_y": "Bs",
        "leyenda": "bottom",
        "hojas": {"RESUMEN", "Mi hoja"},
    }


def test_grafico_barras_horizontales_lineas_y_color_de_linea():
    barras = _grafico(
        _chart('<c:barChart><c:barDir val="bar"/>' + _ser(val="X!$A$1") + "</c:barChart>")
    )
    assert barras is not None and barras["tipo"] == "bar" and barras["subtipo"] is None
    lineas = _grafico(
        _chart("<c:lineChart>" + _ser(val="X!$A$1", color="ff0000") + "</c:lineChart>")
    )
    assert lineas is not None and lineas["tipo"] == "line"
    assert lineas["series"] == [{"values": "=X!$A$1", "line": {"color": "#FF0000"}}]


def test_grafico_tipos_y_agrupaciones():
    esperado = {
        "bar3DChart": "column",
        "line3DChart": "line",
        "areaChart": "area",
        "pieChart": "pie",
        "pie3DChart": "pie",
        "doughnutChart": "doughnut",
    }
    for nodo, tipo in esperado.items():
        g = _grafico(_chart(f"<c:{nodo}>" + _ser(val="X!$A$1") + f"</c:{nodo}>"))
        assert g is not None and g["tipo"] == tipo, nodo
    pct = _grafico(
        _chart(
            '<c:areaChart><c:grouping val="percentStacked"/>'
            + _ser(val="X!$A$1")
            + "</c:areaChart>"
        )
    )
    assert pct is not None and pct["subtipo"] == "percent_stacked"
    normal = _grafico(
        _chart('<c:areaChart><c:grouping val="standard"/>' + _ser(val="X!$A$1") + "</c:areaChart>")
    )
    assert normal is not None and normal["subtipo"] is None


def test_grafico_sin_titulo_ejes_ni_leyenda_y_posiciones_de_leyenda():
    g = _grafico(_chart("<c:pieChart>" + _ser(val="X!$A$1") + "</c:pieChart>"))
    assert g is not None
    assert g["titulo"] is None and g["eje_x"] is None and g["eje_y"] is None
    assert g["leyenda"] == "none"
    for pos, esperado in (("r", "right"), ("l", "left"), ("t", "top"), ("tr", "top_right")):
        g = _grafico(
            _chart(
                "<c:pieChart>" + _ser(val="X!$A$1") + "</c:pieChart>",
                extra=f'<c:legend><c:legendPos val="{pos}"/></c:legend>',
            )
        )
        assert g is not None and g["leyenda"] == esperado
    sin_pos = _grafico(
        _chart("<c:pieChart>" + _ser(val="X!$A$1") + "</c:pieChart>", extra="<c:legend/>")
    )
    assert sin_pos is not None and sin_pos["leyenda"] == "right"
    rara = _grafico(
        _chart(
            "<c:pieChart>" + _ser(val="X!$A$1") + "</c:pieChart>",
            extra='<c:legend><c:legendPos val="zz"/></c:legend>',
        )
    )
    assert rara is not None and rara["leyenda"] == "right"


def test_grafico_titulo_vacio_y_ejes_sin_titulo():
    g = _grafico(
        _chart(
            "<c:barChart>" + _ser(val="X!$A$1") + "</c:barChart><c:catAx/><c:valAx/>",
            extra="<c:title/>",
        )
    )
    assert g is not None
    assert g["titulo"] is None and g["eje_x"] is None and g["eje_y"] is None


def test_grafico_series_sin_valores_se_omiten_y_sin_series_es_none():
    g = _grafico(
        _chart(
            "<c:barChart>"
            + _ser("X!$A$1", "X!$A$2:$A$3", None)
            + _ser(None, None, "X!$B$2:$B$3")
            + "</c:barChart>"
        )
    )
    assert g is not None and g["series"] == [{"values": "=X!$B$2:$B$3"}]
    assert _grafico(_chart("<c:barChart>" + _ser("X!$A$1") + "</c:barChart>")) is None
    assert _grafico(_chart("<c:barChart/>")) is None


def test_grafico_sin_chart_sin_plot_o_sin_tipo_conocido_es_none():
    assert _grafico(_chart("", chart=False)) is None
    assert _grafico(_chart("", plot=False)) is None
    assert _grafico(_chart("<c:scatterChart>" + _ser(val="X!$A$1") + "</c:scatterChart>")) is None


def test_grafico_referencia_literal_y_sin_hoja():
    xml = _chart(
        "<c:barChart><c:ser><c:tx><c:strRef><c:strCache><c:v>Serie A</c:v></c:strCache>"
        "</c:strRef></c:tx><c:val><c:numRef><c:f>$A$1:$A$3</c:f></c:numRef></c:val></c:ser>"
        "</c:barChart>"
    )
    g = _grafico(xml)
    assert g is not None
    assert g["series"] == [{"name": "Serie A", "values": "=$A$1:$A$3"}]
    assert g["hojas"] == set()


# --- _de_dibujo y leer_graficos ------------------------------------------------------------------


def _ancla(
    tipo: str, desde: str | None, hasta: str | None, ext: str | None, rid: str | None
) -> str:
    cuerpo = f"<xdr:from>{desde}</xdr:from>" if desde is not None else ""
    cuerpo += f"<xdr:to>{hasta}</xdr:to>" if hasta is not None else ""
    cuerpo += ext or ""
    if rid is not None:
        cuerpo += (
            f'<xdr:graphicFrame><a:graphic><a:graphicData><c:chart xmlns:c="{C}" '
            f'xmlns:r="{R}" r:id="{rid}"/></a:graphicData></a:graphic></xdr:graphicFrame>'
        )
    else:
        cuerpo += "<xdr:graphicFrame/>"
    return f"<xdr:{tipo}>{cuerpo}</xdr:{tipo}>"


def _pos(col: int, coff: int, row: int, roff: int) -> str:
    return (
        f"<xdr:col>{col}</xdr:col><xdr:colOff>{coff}</xdr:colOff>"
        f"<xdr:row>{row}</xdr:row><xdr:rowOff>{roff}</xdr:rowOff>"
    )


def _zip(dibujo: str, rels: dict[str, str], graficos: dict[str, bytes]) -> zipfile.ZipFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "xl/drawings/drawing1.xml",
            f'<xdr:wsDr xmlns:xdr="{XDR}" xmlns:a="{A}">{dibujo}</xdr:wsDr>',
        )
        if rels:
            items = "".join(
                f'<Relationship Id="{k}" Target="{v}" Type="t"/>' for k, v in rels.items()
            )
            z.writestr(
                "xl/drawings/_rels/drawing1.xml.rels",
                f'<Relationships xmlns="{REL}">{items}</Relationships>',
            )
        for ruta, datos in graficos.items():
            z.writestr(ruta, datos)
    return zipfile.ZipFile(io.BytesIO(buf.getvalue()))


_BUENO = _chart("<c:barChart>" + _ser("RESUMEN!$B$1", None, "RESUMEN!$B$2:$B$4") + "</c:barChart>")


def test_de_dibujo_ancla_de_dos_celdas_con_tamano():
    dibujo = _ancla(
        "twoCellAnchor",
        _pos(1, 9525, 2, 19050),
        _pos(6, 0, 12, 95250),
        '<xdr:ext cx="952500" cy="1905000"/>',
        "rId1",
    )
    z = _zip(dibujo, {"rId1": "../charts/chart1.xml"}, {"xl/charts/chart1.xml": _BUENO})
    assert _de_dibujo(z, "xl/drawings/drawing1.xml") == [
        Grafico(
            tipo="column",
            subtipo=None,
            series=[{"name": "=RESUMEN!$B$1", "values": "=RESUMEN!$B$2:$B$4"}],
            titulo=None,
            eje_x=None,
            eje_y=None,
            leyenda="none",
            fila=3,
            col=2,
            x_offset=1,
            y_offset=2,
            hasta=(13, 7, 0, 10),
            tamano=(100, 200),
            hojas={"RESUMEN"},
        )
    ]


def test_de_dibujo_otros_anclajes_sin_to_ni_ext_y_acotado():
    enorme = str(10**15)
    dibujo = (
        _ancla("oneCellAnchor", _pos(0, 0, 0, 0), None, None, "rId1")
        + _ancla("absoluteAnchor", _pos(-5, -7, 5_000_000, int(enorme)), None, None, "rId1")
        + _ancla("absoluteAnchor", "<xdr:col>x</xdr:col>"[:0], None, None, "rId1")
    )
    z = _zip(dibujo, {"rId1": "/xl/charts/chart1.xml"}, {"xl/charts/chart1.xml": _BUENO})
    primero, segundo, tercero = _de_dibujo(z, "xl/drawings/drawing1.xml")
    assert (primero.fila, primero.col, primero.hasta, primero.tamano) == (1, 1, None, None)
    # Negativos a 0 (fila/col 1) y los demás acotados a la hoja y a TOPE_PX.
    assert (segundo.fila, segundo.col, segundo.x_offset) == (1_048_576, 1, 0)
    assert segundo.y_offset == TOPE_PX
    # `from` presente pero vacío: todo vale 0 (fila 1, columna 1).
    assert (tercero.fila, tercero.col, tercero.x_offset, tercero.y_offset) == (1, 1, 0, 0)


def test_de_dibujo_columna_y_tamano_acotados_a_la_hoja():
    dibujo = _ancla(
        "twoCellAnchor",
        _pos(99_999, 0, 0, 0),
        None,
        f'<xdr:ext cx="{10**15}" cy="-4"/>',
        "rId1",
    )
    z = _zip(dibujo, {"rId1": "../charts/chart1.xml"}, {"xl/charts/chart1.xml": _BUENO})
    (g,) = _de_dibujo(z, "xl/drawings/drawing1.xml")
    assert g.col == 16_384
    assert g.tamano == (TOPE_PX, 0)


def test_de_dibujo_omite_lo_que_no_es_un_grafico_utilizable():
    sin_cuerpo = _ancla("twoCellAnchor", _pos(0, 0, 0, 0), None, None, None)
    sin_from = _ancla("oneCellAnchor", None, None, None, "rId1")
    rid_ajeno = _ancla("oneCellAnchor", _pos(0, 0, 0, 0), None, None, "rId9")
    no_esta = _ancla("oneCellAnchor", _pos(0, 0, 0, 0), None, None, "rId2")
    sin_series = _ancla("oneCellAnchor", _pos(0, 0, 0, 0), None, None, "rId3")
    otro = "<xdr:pic><xdr:from><xdr:col>1</xdr:col></xdr:from></xdr:pic>"
    buena = _ancla("oneCellAnchor", _pos(4, 0, 7, 0), None, None, "rId1")
    z = _zip(
        sin_cuerpo + sin_from + rid_ajeno + no_esta + sin_series + otro + buena,
        {"rId1": "../charts/chart1.xml", "rId2": "../charts/falta.xml", "rId3": "../charts/v.xml"},
        {
            "xl/charts/chart1.xml": _BUENO,
            "xl/charts/v.xml": _chart("<c:barChart/>"),
        },
    )
    graficos = _de_dibujo(z, "xl/drawings/drawing1.xml")
    assert [(g.fila, g.col) for g in graficos] == [(8, 5)]
    assert _de_dibujo(_zip("", {}, {}), "xl/drawings/drawing1.xml") == []


def _libro_zip(hojas: str, rels_libro: str, extra: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            f'xmlns:r="{R}"><sheets>{hojas}</sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{REL}">{rels_libro}</Relationships>',
        )
        for ruta, datos in extra.items():
            z.writestr(ruta, datos)
    return buf.getvalue()


def test_leer_graficos_agrupa_por_hoja_y_omite_lo_ilegible():
    dibujo = (
        f'<xdr:wsDr xmlns:xdr="{XDR}" xmlns:a="{A}">'
        + _ancla("oneCellAnchor", _pos(0, 0, 0, 0), None, None, "rId1")
        + "</xdr:wsDr>"
    )
    rels_dibujo = (
        f'<Relationships xmlns="{REL}"><Relationship Id="rId1" Target="../charts/chart1.xml" '
        'Type="t"/></Relationships>'
    )
    rels_hoja = (
        f'<Relationships xmlns="{REL}">'
        '<Relationship Id="rId1" Target="../drawings/drawing1.xml" Type="t"/>'
        '<Relationship Id="rId2" Target="../drawings/drawing2.xml" Type="t"/>'
        '<Relationship Id="rId3" Target="../comments1.xml" Type="t"/>'
        '<Relationship Id="rId4" Target="https://x/drawings/drawing9.xml" TargetMode="External" '
        'Type="t"/></Relationships>'
    )
    datos = _libro_zip(
        '<sheet name="RESUMEN" r:id="rId1"/><sheet name="SinRel" r:id="rId9"/>'
        '<sheet name="SinDibujo" r:id="rId2"/>',
        '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="t"/>'
        '<Relationship Id="rId2" Target="worksheets/sheet2.xml" Type="t"/>',
        {
            "xl/worksheets/_rels/sheet1.xml.rels": rels_hoja.encode(),
            "xl/drawings/drawing1.xml": dibujo.encode(),
            "xl/drawings/_rels/drawing1.xml.rels": rels_dibujo.encode(),
            "xl/drawings/drawing2.xml": b"<roto",
            "xl/charts/chart1.xml": _BUENO,
        },
    )
    salida = leer_graficos(datos)
    assert list(salida) == ["RESUMEN"]
    assert len(salida["RESUMEN"]) == 1
    assert salida["RESUMEN"][0].hojas == {"RESUMEN"}


def test_leer_graficos_entradas_danadas_dan_vacio():
    assert leer_graficos(b"no es un zip") == {}
    assert leer_graficos(b"") == {}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("otra.txt", "x")
    assert leer_graficos(buf.getvalue()) == {}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", "<roto")
    assert leer_graficos(buf.getvalue()) == {}
