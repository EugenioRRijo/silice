"""Caracterización de `escritor/copia.py`: fija la salida de `copiar_hoja`, `_validaciones`,
`_condicionales`, `_impresion` y `_tamano_de_la_cabecera` antes de partirlas en piezas.

Todo con libros construidos en memoria; los valores esperados están escritos a mano.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import openpyxl
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule, Rule
from openpyxl.styles import Font, PatternFill
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.datavalidation import DataValidation

from adapters.hoja_empresa.escritor.copia import (
    _impresion,
    _tamano_de_la_cabecera,
    aspecto_de_hoja,
    copiar_hoja,
    tamano_imagen,
)
from adapters.hoja_empresa.escritor.estilos import Estilo, LectorEstilos
from adapters.hoja_empresa.escritor.hoja import HojaSalida


def _copiar(ws, guardados=None):
    avisos: list = []
    h = copiar_hoja(ws, LectorEstilos(None), guardados or {}, avisos=avisos)
    return h, avisos


def _hoja():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Obra"
    return ws


# --- copiar_hoja ---------------------------------------------------------------------------------


def test_copiar_hoja_valores_formulas_comentarios_y_celdas_vacias():
    ws = _hoja()
    ws["A1"] = "texto"
    ws["A2"] = 3
    ws["A3"] = 2.5
    ws["B1"] = "=A2*2"
    ws["B2"] = '=HYPERLINK("http://x","y")'
    ws["C1"].comment = Comment("nota", "autor")
    ws["D1"] = None  # sin valor, sin estilo, sin comentario: se omite
    ws["E1"].font = Font(bold=True)  # sin valor pero con estilo: se conserva
    h, avisos = _copiar(ws, {"Obra!B1": Decimal("6"), "Obra!B2": "guardado"})
    assert h.nombre == "Obra"
    assert h.celdas[(1, 1)].valor == "texto"
    assert h.celdas[(2, 1)].valor == Decimal("3")
    assert h.celdas[(3, 1)].valor == Decimal("2.5")
    assert h.celdas[(1, 2)].formula == "=A2*2"
    assert h.celdas[(1, 2)].respaldo == Decimal("6")
    assert h.celdas[(1, 2)].valor is None
    assert h.celdas[(2, 2)].formula is None
    assert h.celdas[(2, 2)].valor == "guardado"
    assert h.celdas[(1, 3)].comentario == "nota"
    assert (1, 4) not in h.celdas
    assert (1, 5) in h.celdas and h.celdas[(1, 5)].estilo is not None
    assert len(avisos) == 1
    assert avisos[0][0] == "Fórmula peligrosa pasada a valor"
    assert avisos[0][1] == "Obra!B2"
    assert avisos[0][2].startswith("=HYPERLINK(")


def test_copiar_hoja_nombre_explicito_combinadas_y_dimensiones():
    ws = _hoja()
    ws["A1"] = "x"
    ws.merge_cells("A1:C2")
    ws.column_dimensions["B"].width = 20
    ws.row_dimensions[3].height = 30
    wb_h, _ = _copiar(ws)
    assert wb_h.combinadas == [(1, 1, 2, 3)]
    assert wb_h.anchos[2] == (20.0, False)
    assert wb_h.altos[3] == (30.0, False)
    h = copiar_hoja(ws, LectorEstilos(None), {}, nombre="Otra")
    assert h.nombre == "Otra"


def test_copiar_hoja_paneles_visibilidad_pestana_zoom_y_cuadricula():
    ws = _hoja()
    ws["A1"] = 1
    ws.freeze_panes = "C4"
    ws.sheet_state = "hidden"
    ws.sheet_properties.tabColor = "FF0000"
    ws.sheet_view.zoomScale = 85
    ws.sheet_view.showGridLines = False
    h, avisos = _copiar(ws)
    assert h.paneles == (3, 2)
    assert h.oculta is True
    assert h.color_pestana == "FF0000"
    assert h.zoom == 85
    assert h.sin_cuadricula is True
    assert avisos == []


def test_copiar_hoja_por_defecto_sin_paneles_ni_ajustes():
    ws = _hoja()
    ws["A1"] = 1
    h, avisos = _copiar(ws)
    assert h.paneles is None
    assert h.oculta is False
    assert h.color_pestana is None
    assert h.zoom is None
    assert h.sin_cuadricula is False
    assert avisos == []


def test_copiar_hoja_paneles_con_referencia_invalida_se_omiten_con_aviso():
    ws = _hoja()
    ws["A1"] = 1
    ws.sheet_view.pane = openpyxl.worksheet.views.Pane(
        topLeftCell="ZZZZ1", state="frozen", xSplit=1, ySplit=1
    )
    h, avisos = _copiar(ws)
    assert h.paneles is None
    assert avisos == [
        (
            "Paneles inmovilizados omitidos",
            "Obra",
            "ZZZZ1",
            "la celda de los paneles inmovilizados no es una referencia válida",
        )
    ]


# --- _validaciones -------------------------------------------------------------------------------


def _con_validacion(**kw):
    ws = _hoja()
    ws["A1"] = 1
    kw_sqref = kw.pop("sqref", "A1")
    kw.setdefault("showErrorMessage", True)
    dv = DataValidation(**kw)
    for rango in kw_sqref.split():
        dv.add(rango)
    ws.add_data_validation(dv)
    return _copiar(ws)


def test_validacion_lista_literal_con_mensajes_y_titulos_truncados():
    h, avisos = _con_validacion(
        type="list",
        formula1='"si,no"',
        allow_blank=True,
        error="e" * 300,
        errorTitle="t" * 40,
        prompt="p" * 300,
        promptTitle="q" * 40,
    )
    assert avisos == []
    assert h.validaciones == [
        (
            "A1",
            {
                "validate": "list",
                "source": ["si", "no"],
                "ignore_blank": True,
                "error_message": "e" * 255,
                "error_title": "t" * 32,
                "input_message": "p" * 255,
                "input_title": "q" * 32,
            },
        )
    ]


def test_validacion_lista_por_rango_y_varios_rangos_sin_error():
    h, _ = _con_validacion(
        type="list", formula1="$Z$1:$Z$3", showErrorMessage=False, sqref="A1 B2:B4"
    )
    esperado = {
        "validate": "list",
        "source": "=$Z$1:$Z$3",
        "ignore_blank": False,
        "show_error": False,
    }
    assert h.validaciones == [("A1", esperado), ("B2:B4", esperado)]
    assert h.validaciones[0][1] is not h.validaciones[1][1]


def test_validacion_lista_y_custom_sin_formula_se_omiten_y_tipo_desconocido_tambien():
    for tipo in ("list", "custom"):
        h, avisos = _con_validacion(type=tipo)
        assert h.validaciones == [] and avisos == []
    h, avisos = _con_validacion(type=None, formula1="1")
    assert h.validaciones == [] and avisos == []


def test_validacion_custom_con_formula():
    h, _ = _con_validacion(type="custom", formula1="=A1>0")
    assert h.validaciones[0][1]["validate"] == "custom"
    assert h.validaciones[0][1]["value"] == "=A1>0"


def test_validacion_numerica_entre_y_comparativa():
    h, _ = _con_validacion(type="whole", operator="between", formula1="1", formula2="=$A$9")
    assert h.validaciones[0][1] == {
        "validate": "integer",
        "criteria": "between",
        "minimum": 1.0,
        "maximum": "=$A$9",
        "ignore_blank": False,
    }
    h, _ = _con_validacion(type="decimal", operator="greaterThan", formula1="2.5")
    assert h.validaciones[0][1] == {
        "validate": "decimal",
        "criteria": ">",
        "value": 2.5,
        "ignore_blank": False,
    }
    h, _ = _con_validacion(type="date", operator="notBetween", formula1=None, formula2=None)
    assert h.validaciones[0][1]["criteria"] == "not between"
    assert h.validaciones[0][1]["minimum"] == 0
    assert h.validaciones[0][1]["maximum"] == 0


def test_validacion_con_formula_peligrosa_se_omite_con_un_aviso_por_rango():
    h, avisos = _con_validacion(
        type="custom", formula1='HYPERLINK("http://x","y")', sqref="A1 C3:C5"
    )
    assert h.validaciones == []
    assert [a[:2] for a in avisos] == [
        ("Validación omitida", "Obra!A1"),
        ("Validación omitida", "Obra!C3:C5"),
    ]
    assert avisos[0][2] == '=HYPERLINK("http://x","y")'
    assert avisos[0][3] == avisos[1][3] and avisos[0][3]


# --- _condicionales ------------------------------------------------------------------------------


def _con_regla(regla, sqref="A1"):
    ws = _hoja()
    ws["A1"] = 1
    ws.conditional_formatting.add(sqref, regla)
    return _copiar(ws)


def test_condicional_valor_de_celda_con_estilo():
    regla = CellIsRule(
        operator="greaterThan",
        formula=["5"],
        font=Font(bold=True, italic=True),
        fill=PatternFill(bgColor="FFFF00", fill_type="solid"),
        stopIfTrue=True,
    )
    h, avisos = _con_regla(regla, "A1 B2:B3")
    assert avisos == []
    assert [c[0] for c in h.condicionales] == ["A1", "B2:B3"]
    assert h.condicionales[0][1] == {
        "type": "cell",
        "criteria": ">",
        "value": "=5",
        "stop_if_true": True,
    }
    estilo = h.condicionales[0][2]
    assert estilo.negrita is True and estilo.cursiva is True
    assert estilo.fondo == "FFFF00"
    assert h.condicionales[0][1] is not h.condicionales[1][1]


def test_condicional_entre_con_dos_formulas_y_con_una_sola_se_omite():
    h, _ = _con_regla(CellIsRule(operator="between", formula=["1", "9"]))
    assert h.condicionales[0][1] == {
        "type": "cell",
        "criteria": "between",
        "minimum": "=1",
        "maximum": "=9",
    }
    assert h.condicionales[0][2] == Estilo()
    h, avisos = _con_regla(CellIsRule(operator="notBetween", formula=["1"]))
    assert h.condicionales == [] and avisos == []


def test_condicional_expresion():
    h, _ = _con_regla(FormulaRule(formula=["$A1>3"]))
    assert h.condicionales[0][1] == {"type": "formula", "criteria": "=$A1>3"}


def test_condicional_de_otro_tipo_o_sin_formula_se_omite():
    h, avisos = _con_regla(ColorScaleRule(start_type="min", end_type="max"))
    assert h.condicionales == [] and avisos == []
    h, avisos = _con_regla(Rule(type="expression", dxf=DifferentialStyle()))
    assert h.condicionales == [] and avisos == []
    h, avisos = _con_regla(Rule(type="cellIs", operator="between", formula=[]))
    assert h.condicionales == [] and avisos == []


def test_condicional_con_formula_peligrosa_se_omite_con_aviso_por_rango():
    h, avisos = _con_regla(FormulaRule(formula=['HYPERLINK("http://x","y")']), "A1 D4")
    assert h.condicionales == []
    assert [a[:2] for a in avisos] == [
        ("Formato condicional omitido", "Obra!A1"),
        ("Formato condicional omitido", "Obra!D4"),
    ]
    assert avisos[0][2] == '=HYPERLINK("http://x","y")'


# --- _impresion y aspecto_de_hoja ----------------------------------------------------------------


def test_impresion_completa_con_ajuste_a_pagina():
    ws = _hoja()
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = 9
    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(
        fitToPage=True
    )
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_area = "A1:F20"
    ws.page_margins.left = 0.5
    ws.page_margins.right = 0.6
    ws.page_margins.top = 0.7
    ws.page_margins.bottom = 0.8
    ws.print_options.horizontalCentered = True
    ws.print_title_rows = "1:2"
    h, _ = _copiar(ws)
    assert h.impresion == {
        "orientacion": "landscape",
        "papel": 9,
        "ajuste": (1, 0),
        "area": "'Obra'!$A$1:$F$20",
        "margenes": (0.5, 0.6, 0.7, 0.8),
        "centrar": True,
        "titulos": "$1:$2",
    }


def test_impresion_con_escala_y_valores_por_defecto():
    ws = _hoja()
    ws.page_setup.scale = 80
    h, _ = _copiar(ws)
    assert h.impresion["escala"] == 80
    assert "ajuste" not in h.impresion
    assert "orientacion" not in h.impresion
    assert "papel" not in h.impresion
    assert "area" not in h.impresion
    assert "centrar" not in h.impresion
    assert "titulos" not in h.impresion
    assert h.impresion["margenes"] == (0.75, 0.75, 1.0, 1.0)


def test_impresion_con_papel_o_escala_no_numericos_se_ignoran():
    ws = SimpleNamespace(
        page_setup=SimpleNamespace(
            orientation="raro", paperSize="abc", scale="xyz", fitToWidth=None, fitToHeight=None
        ),
        sheet_properties=SimpleNamespace(pageSetUpPr=None),
        print_area=None,
        page_margins=None,
        print_options=None,
        print_title_rows=None,
    )
    h = HojaSalida("X")
    _impresion(ws, h)
    assert h.impresion == {}
    assert "papel" not in h.impresion
    assert "escala" not in h.impresion
    assert "orientacion" not in h.impresion


def test_aspecto_de_hoja_devuelve_anchos_e_impresion():
    ws = _hoja()
    ws.column_dimensions["C"].width = 25
    ws.page_setup.orientation = "portrait"
    anchos, impresion = aspecto_de_hoja(ws)
    assert anchos == {3: (25.0, False)}
    assert impresion["orientacion"] == "portrait"


# --- _tamano_de_la_cabecera ----------------------------------------------------------------------

_PNG = (
    b"\x89PNG\r\n\x1a\n"
    + b"\x00\x00\x00\r"
    + b"IHDR"
    + (7).to_bytes(4, "big")
    + (5).to_bytes(4, "big")
)


def test_tamano_de_la_cabecera_png_gif_y_formatos_ajenos():
    assert _tamano_de_la_cabecera(_PNG) == (7, 5)
    assert _tamano_de_la_cabecera(_PNG[:23]) is None  # PNG corto
    assert _tamano_de_la_cabecera(_PNG.replace(b"IHDR", b"tEXt")) is None
    assert _tamano_de_la_cabecera(
        b"GIF89a" + (9).to_bytes(2, "little") + (4).to_bytes(2, "little")
    ) == (9, 4)
    assert _tamano_de_la_cabecera(b"GIF87a" + b"\x01\x00\x02\x00") == (1, 2)
    assert _tamano_de_la_cabecera(b"GIF89a\x01\x00\x02") is None  # GIF corto
    assert _tamano_de_la_cabecera(b"") is None
    assert _tamano_de_la_cabecera(b"BM" + b"\x00" * 30) is None


def _segmento(codigo: int, cuerpo: bytes) -> bytes:
    return b"\xff" + bytes([codigo]) + (len(cuerpo) + 2).to_bytes(2, "big") + cuerpo


def _sof(codigo: int, ancho: int, alto: int) -> bytes:
    return _segmento(codigo, b"\x08" + alto.to_bytes(2, "big") + ancho.to_bytes(2, "big") + b"\x03")


def test_tamano_de_la_cabecera_jpeg_salta_segmentos_y_lee_cada_tipo_de_sof():
    app0 = _segmento(0xE0, b"JFIF\x00" + b"\x00" * 9)
    dht = _segmento(0xC4, b"\x00" * 4)  # 0xC4 (DHT) no es un SOF
    for codigo in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
        datos = b"\xff\xd8" + app0 + dht + _sof(codigo, 64, 48) + b"\x00" * 4
        assert _tamano_de_la_cabecera(datos) == (64, 48), hex(codigo)


def test_tamano_de_la_cabecera_jpeg_con_relleno_ff_y_cortes():
    sof = _sof(0xC0, 10, 20)
    assert _tamano_de_la_cabecera(b"\xff\xd8\xff\xff\xff" + sof[1:] + b"\x00" * 4) == (10, 20)
    assert _tamano_de_la_cabecera(b"\xff\xd8") is None  # sin segmentos
    assert _tamano_de_la_cabecera(b"\xff\xd8\x00\x00") is None  # no empieza con 0xFF
    assert _tamano_de_la_cabecera(b"\xff\xd8\xff") is None  # marca sin código
    assert _tamano_de_la_cabecera(b"\xff\xd8" + b"\xff" * 80) is None  # relleno sin fin
    assert _tamano_de_la_cabecera(b"\xff\xd8\xff\xe0\x00") is None  # largo incompleto
    assert _tamano_de_la_cabecera(b"\xff\xd8\xff\xe0\x00\x01") is None  # largo menor que 2
    assert _tamano_de_la_cabecera(b"\xff\xd8" + _sof(0xC0, 1, 1)[:-3]) is None  # SOF truncado


def test_tamano_imagen_descarta_lados_en_cero_o_formato_desconocido():
    assert tamano_imagen(_PNG) == (7, 5)
    assert tamano_imagen(b"GIF89a\x00\x00\x02\x00") is None
    assert tamano_imagen(b"GIF89a\x02\x00\x00\x00") is None
    assert tamano_imagen(b"nada") is None
