"""Caracterización del volcado a XlsxWriter (`salida.escribir_xlsx`, `Estilo.a_xlsxwriter`).

Fija, con un caso CONSTRUIDO, la salida completa antes de partir las funciones largas: el xlsx se
reabre parte por parte (huella de cada archivo del zip) y los diccionarios de estilo se comparan
literalmente. Un refactor sin cambio de conducta no mueve ninguna huella.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from datetime import date, datetime
from decimal import Decimal

from adapters.hoja_empresa.escritor.calculos import Err
from adapters.hoja_empresa.escritor.estilos import Estilo
from adapters.hoja_empresa.escritor.graficos import Grafico
from adapters.hoja_empresa.escritor.hoja import NADA, HojaSalida, Imagen, LibroSalida
from adapters.hoja_empresa.escritor.salida import escribir_xlsx, tamano_grafico


def _imagen(formato: str) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (4, 3), (200, 30, 30)).save(buf, formato)
    return buf.getvalue()


_PNG = _imagen("PNG")
_JPG = _imagen("JPEG")
_FECHA = datetime(2026, 1, 2, 3, 4, 5)

ESTILO_COMPLETO = Estilo(
    fuente="Arial",
    tamano=11.0,
    negrita=True,
    cursiva=True,
    subrayado=2,
    tachado=True,
    color="1F2328",
    indice=1,
    patron=4,
    fondo="FFF6DD",
    fondo2="E9C1C1",
    bordes=((1, "000000"), (2, None), (0, "FF0000"), (5, "00FF00")),
    horizontal="center",
    vertical="vcenter",
    ajuste=True,
    sangria=2,
    rotacion=135,
    reducir=True,
    formato="#,##0.00",
    bloqueada=False,
    oculta=True,
)


def _libro() -> LibroSalida:
    libro = LibroSalida()
    h = libro.agregar(HojaSalida("Datos"))
    s_solido = Estilo(patron=1, fondo="7F2D2D", negrita=True)
    s_borde = Estilo(bordes=((1, "000000"), (1, "000000"), (1, "000000"), (1, "000000")))
    h.poner(1, 1, "Título", estilo=ESTILO_COMPLETO)
    h.poner(1, 2, "", estilo=s_solido)
    h.poner(1, 3, Decimal("12.5"), estilo=s_borde)
    h.poner(1, 4, True)
    h.poner(1, 5, _FECHA)
    h.poner(1, 6, date(2026, 5, 6))
    h.poner(1, 7, None)
    h.poner(1, 8, 7)
    h.poner(1, 9, b"bytes")
    h.poner(2, 1, formula="=C1*2", fijo=Decimal("25"))
    h.poner(2, 2, formula="=C1+1").calculado = Decimal("13.5")
    h.poner(2, 3, formula='=HYPERLINK("http://x")', fijo=NADA)
    c = h.poner(2, 4, formula="=[1]Hoja!A1", fijo=NADA)
    c.respaldo = "respaldo"
    h.poner(2, 5, formula="=[1]Hoja!A1", fijo=Err("#DIV/0!"))
    h.poner(2, 6, formula="=[1]Hoja!A1", fijo=NADA).respaldo = Decimal("3")
    h.poner(3, 1, "con nota").comentario = "Nota " + "x" * 40000
    h.anchos = {1: (20.0, False), 2: (0.5, False), 3: (None, True), 4: (2.0, False)}
    h.altos = {1: (30.0, False), 2: (None, True)}
    h.alto_defecto = 18.0
    h.combinadas = [(1, 1, 1, 2), (3, 3, 3, 3), (1, 2, 1, 3), (5, 1, 6, 2)]
    h.validaciones = [
        ("Datos!$A$1:$A$3", {"validate": "list", "source": ["a", "b"]}),
        ("Datos!$B$1", {"validate": "list", "source": "=[1]Hoja!A1"}),
    ]
    h.condicionales = [
        (
            "Datos!$A$1:$A$3",
            {"type": "cell", "criteria": ">", "value": 3},
            Estilo(negrita=True, color="FF0000"),
        ),
        ("Datos!$B$1", {"type": "cell", "criteria": "==", "value": "=[1]Hoja!A1"}, None),
        ("B2:B3", {"type": "no_blanks"}, None),
    ]
    h.impresion = {
        "orientacion": "landscape",
        "papel": 9,
        "ajuste": (1, 0),
        "area": "Datos!$A$1:$H$20",
        "margenes": (0.5, 0.5, 0.75, 0.75),
        "centrar": True,
        "titulos": "Datos!$1:$2",
    }
    h.paneles = (1, 1)
    h.color_pestana = "501C1C"
    h.zoom = 85
    h.sin_cuadricula = True
    h.imagenes = [Imagen(4, 2, _PNG), Imagen(5, 2, _JPG)]
    serie = {"name": "S", "categories": "=Datos!$A$1:$A$3", "values": "=Datos!$C$1:$C$3"}
    mala = {"name": "M", "categories": "=Datos!$A$1:$A$3", "values": "=[1]Hoja!$C$1:$C$3"}
    h.graficos = [
        Grafico("column", "stacked", [serie], "Barras", "X", "Y", "right", 8, 1),
        Grafico("pie", None, [serie], "Pastel", "X", "Y", "none", 8, 6, 3, 4, tamano=(300, 200)),
        Grafico("line", "stacked", [serie], None, None, None, None, 20, 1, hasta=(30, 5, 2, 2)),
        Grafico("bar", None, [mala], "Peligro", None, None, "top", 40, 1),
        Grafico("area", None, [serie], "Diminuto", None, None, "bottom", 50, 1, tamano=(10, 10)),
    ]
    o = libro.agregar(HojaSalida("Oculta"))
    o.oculta = True
    o.poner(1, 1, "x")
    o.paneles = (0, 0)
    o.impresion = {"orientacion": "portrait", "escala": 80, "area": "no es un rango"}
    v = libro.agregar(HojaSalida("Visible"))
    v.poner(1, 1, 1)
    v.impresion = {"ajuste": (2, 3), "titulos": "sin filas"}
    libro.nombres = {"Bueno": "=Datos!$A$1", "Malo": "=[1]Hoja!A1", "Alfa": "=Datos!$B$1"}
    libro.propiedades = {"author": "Silice", "company": "Silice", "created": _FECHA}  # type: ignore[dict-item]
    libro.propiedades_extra = {"silice_version": "1"}
    return libro


def _huellas(datos: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(datos)) as zf:
        return {
            n: hashlib.sha256(zf.read(n)).hexdigest()[:16]
            for n in sorted(zf.namelist())
            if not n.startswith("xl/media")
        }


HUELLAS: dict[str, str] = {
    "[Content_Types].xml": "40a8cef60e6e7aaf",
    "_rels/.rels": "5169475455627365",
    "docProps/app.xml": "bdd453df9a5d5046",
    "docProps/core.xml": "95f35a1fa256e8bb",
    "docProps/custom.xml": "c5c28aa7463c7b5f",
    "xl/_rels/workbook.xml.rels": "ba2fcc557a7bfa6c",
    "xl/charts/chart1.xml": "ae3605445354dd13",
    "xl/charts/chart2.xml": "5598225d3753fa4d",
    "xl/charts/chart3.xml": "71cc6a518ec2ee03",
    "xl/charts/chart4.xml": "87965e5e3e7e71e2",
    "xl/comments1.xml": "483a52999f69f524",
    "xl/drawings/_rels/drawing1.xml.rels": "e815a6f7ad6f1269",
    "xl/drawings/drawing1.xml": "0c811969a45208d1",
    "xl/drawings/vmlDrawing1.vml": "162e68d035a1a1aa",
    "xl/sharedStrings.xml": "0fc37c25140a8534",
    "xl/styles.xml": "d7af5c3ef62b557f",
    "xl/theme/theme1.xml": "75104b2164c20dab",
    "xl/workbook.xml": "a7472436a7ba1131",
    "xl/worksheets/_rels/sheet1.xml.rels": "26e418a1e55f0981",
    "xl/worksheets/sheet1.xml": "f1bd7ef602fa0a05",
    "xl/worksheets/sheet2.xml": "ae0559a217d54bc6",
    "xl/worksheets/sheet3.xml": "3453949546ccb408",
}


def test_xlsx_completo_no_cambia():
    datos = escribir_xlsx(_libro())
    assert _huellas(datos) == HUELLAS
    assert escribir_xlsx(_libro()) == datos


def test_tamano_grafico_acotado():
    h = _libro().hojas["Datos"]
    medidas = [tamano_grafico(h, g) for g in h.graficos]
    assert medidas == MEDIDAS


MEDIDAS: list[tuple[int, int]] = [(480, 288), (300, 200), (172, 242), (480, 288), (10, 10)]

ESTILO_PATRON_1 = {"pattern": 1, "bg_color": "#7F2D2D", "bold": True}


def test_estilo_por_defecto_es_vacio():
    assert Estilo().a_xlsxwriter() == {}


def test_estilo_completo():
    assert ESTILO_COMPLETO.a_xlsxwriter() == COMPLETO


COMPLETO: dict[str, object] = {
    "font_name": "Arial",
    "font_size": 11.0,
    "bold": True,
    "italic": True,
    "underline": 2,
    "font_strikeout": True,
    "font_color": "#1F2328",
    "font_script": 1,
    "pattern": 4,
    "fg_color": "#FFF6DD",
    "bg_color": "#E9C1C1",
    "left": 1,
    "left_color": "#000000",
    "right": 2,
    "bottom": 5,
    "bottom_color": "#00FF00",
    "align": "center",
    "valign": "vcenter",
    "text_wrap": True,
    "indent": 2,
    "rotation": -45,
    "shrink": True,
    "num_format": "#,##0.00",
    "locked": False,
    "hidden": True,
}


def test_estilo_patron_solido_y_rotacion_y_general():
    e = Estilo(patron=1, fondo="7F2D2D", negrita=True, rotacion=45, formato="General")
    assert e.a_xlsxwriter() == {**ESTILO_PATRON_1, "rotation": 45}
    assert Estilo(patron=1, fondo=None).a_xlsxwriter() == {}
    assert Estilo(patron=3, fondo="AA0000").a_xlsxwriter() == {"pattern": 3, "fg_color": "#AA0000"}
    assert Estilo(patron=3, fondo2="00AA00").a_xlsxwriter() == {"pattern": 3, "bg_color": "#00AA00"}
    assert Estilo(rotacion=90).a_xlsxwriter() == {"rotation": 90}
    assert Estilo(rotacion=91).a_xlsxwriter() == {"rotation": -1}
    assert Estilo(bordes=((0, "FF0000"),) * 4).a_xlsxwriter() == {}
