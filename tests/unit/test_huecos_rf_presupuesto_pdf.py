"""Huecos de la ronda 3 en el PDF del presupuesto (RF-213): el resumen de la auditoría en el
encabezado, el tamaño carta, la letra Vera incrustada y la fecha de emisión distinta de la del
presupuesto.

Dos capas, como `test_presupuesto_pdf.py`: un `DocumentoPdf` FICTICIO construido aquí (la forma del
dibujo) y el de OF-001 (la obra de las pruebas: presupuesto del 05/10/2026, 30 partidas). El PDF se
lee con pdfplumber, otra biblioteca que la que lo escribe. Oráculos a mano:

- carta vertical: 8,5 × 11 pulgadas = 612 × 792 puntos (72 por pulgada);
- Vera: la fuente que trae reportlab se llama por dentro «Bitstream Vera Sans» (Roman y Bold);
  una fuente base de la norma PDF (Helvetica) no dibujaría las tildes ni «m³»;
- OF-001, auditado por Sílice: 82 advertencias y 1 aviso informativo y presupuesto del 05/10/2026
  emitido el 09/12/2026. Esas dos cifras NO están derivadas a mano: se observaron y se cruzan con el
  recuento del informe de la auditoría (la prueba comprueba el cableado y el formato; el formato
  de cada severidad sí está escrito a mano con documentos construidos).
"""

from __future__ import annotations

import io
import shutil
from collections import Counter
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytest

from aplicacion import hoja
from aplicacion.hoja_borradores import Registro
from aplicacion.presupuesto_pdf import _auditoria, documento_de_la_hoja, pdf_en_bytes
from core.catalog import Catalogo, abrir_sesion, crear_motor
from tests.fixtures.hoja_en_base import NOMBRE_OF001, plantilla_of001

EMISION = date(2026, 12, 9)
CARTA = (612, 792)
VERA = {"BitstreamVeraSans-Roman", "BitstreamVeraSans-Bold"}


def _paginas(contenido: bytes) -> list[pdfplumber.page.Page]:
    pdf = pdfplumber.open(io.BytesIO(contenido))
    return list(pdf.pages)


@pytest.fixture(scope="module")
def of001(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("huecos_pdf")
    copia = carpeta / "copia.db"
    shutil.copyfile(plantilla_of001(carpeta / "of001.db"), copia)
    motor = crear_motor(f"sqlite:///{Path(copia).as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            abierta = hoja.abrir_version(
                sesion, Catalogo(sesion), NOMBRE_OF001, "001", fecha_evaluacion=EMISION
            )
    finally:
        motor.dispose()
    vivo = Registro().crear("f", "caso", NOMBRE_OF001, "001", abierta.borrador, abierta)
    documento = documento_de_la_hoja(vivo, EMISION)
    return SimpleNamespace(
        abierta=abierta, vivo=vivo, documento=documento, pdf=pdf_en_bytes(documento)
    )


# --- el resumen de la auditoría en el encabezado -------------------------------------------------


@pytest.mark.parametrize(
    ("hallazgos", "texto"),
    [
        ((), "Auditoría de Sílice: sin hallazgos."),
        ((("ADVERTENCIA", 1),), "Auditoría de Sílice: 1 advertencia."),
        (
            (("ERROR", 1), ("ADVERTENCIA", 2), ("INFO", 3)),
            "Auditoría de Sílice: 1 error, 2 advertencias y 3 avisos informativos.",
        ),
        (
            (("CRITICO", 2), ("INFO", 1)),
            "Auditoría de Sílice: 2 críticos y 1 aviso informativo.",
        ),
    ],
)
def test_el_resumen_de_la_auditoria_dice_cada_severidad_con_su_numero(hallazgos, texto) -> None:
    resumen = SimpleNamespace(
        hallazgos=tuple(SimpleNamespace(severidad=s, total=n) for s, n in hallazgos)
    )
    assert _auditoria(resumen) == texto


def test_el_resumen_va_en_el_encabezado_antes_de_la_tabla_y_con_las_cifras_de_la_hoja(
    of001,
) -> None:
    # Las mismas cifras que cuenta el informe de la auditoría del borrador, severidad por severidad.
    informe = hoja.elaborar_borrador(of001.abierta.borrador).elaboracion.informe
    assert Counter(h.severidad.name for h in informe.hallazgos) == {"ADVERTENCIA": 82, "INFO": 1}
    nota = "Auditoría de Sílice: 82 advertencias y 1 aviso informativo."
    assert of001.documento.encabezado.notas == (nota,)
    primera = _paginas(of001.pdf)[0].extract_text()
    assert nota in primera
    assert primera.index("Moneda: USD") < primera.index(nota) < primera.index("AF-CODO-1/2")


# --- tamaño carta y letra Vera incrustada --------------------------------------------------------


def test_todas_las_paginas_son_carta_vertical(of001) -> None:
    paginas = _paginas(of001.pdf)
    assert len(paginas) == 32  # el presupuesto, tres páginas de partidas y un APU por página
    assert {(p.width, p.height) for p in paginas} == {CARTA}


def test_el_pdf_de_un_solo_apu_tambien_es_carta(of001) -> None:
    documento = documento_de_la_hoja(of001.vivo, EMISION, partida="AF-LLAVE")
    assert {(p.width, p.height) for p in _paginas(pdf_en_bytes(documento))} == {CARTA}


def test_todo_el_texto_va_en_vera_incrustada(of001) -> None:
    nombres = {c["fontname"].split("+")[-1] for p in _paginas(of001.pdf) for c in p.chars}
    assert nombres == VERA
    # La fuente va DENTRO del archivo (un subconjunto TrueType), no se pide al lector de PDF.
    assert b"/FontFile2" in of001.pdf


# --- la fecha de emisión no es la del presupuesto ------------------------------------------------


def test_la_fecha_de_emision_es_la_de_hoy_y_no_la_del_presupuesto(of001) -> None:
    encabezado = of001.documento.encabezado
    assert (encabezado.fecha, encabezado.emitido) == ("05/10/2026", "09/12/2026")
    texto = _paginas(of001.pdf)[0].extract_text().splitlines()
    assert "Fecha del presupuesto: 05/10/2026" in texto
    assert "Emitido el 09/12/2026" in texto
    assert "Emitido el 05/10/2026" not in texto


def test_otro_dia_de_emision_cambia_solo_el_emitido(of001) -> None:
    otra = Registro().crear(
        "f2", "caso", NOMBRE_OF001, "001", of001.abierta.borrador, of001.abierta
    )
    documento = documento_de_la_hoja(otra, date(2027, 1, 31))
    assert (documento.encabezado.fecha, documento.encabezado.emitido) == (
        "05/10/2026",
        "31/01/2027",
    )
