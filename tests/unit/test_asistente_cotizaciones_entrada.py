"""El `Documento` de lo que subió la persona (capacidad A, §3.6 L-IMG y §3.11; diferidos de T6 y T7
a T9).

El tipo real del archivo se decide por sus bytes iniciales, no por su nombre ni por el tipo que
declara el navegador: PDF (`%PDF-`), PNG (su firma de 8 bytes) o JPEG (`FF D8 FF`). Un archivo de
más de 10 MB no se abre: el servicio lo niega por su tamaño. Un PDF se abre con las defensas del
lector de PDF de la empresa (`adapters.hoja_empresa.pdf`) y su capa de texto se extrae en el
equipo; si no tiene, viaja como adjunto (L-IMG). Con más de 5 páginas no se lee ninguna. PDF
ficticios hechos con reportlab.
"""

from __future__ import annotations

import io

import pytest
from reportlab.pdfgen import canvas

from asistente.cotizaciones.entrada import (
    MENSAJE_FORMATO,
    MENSAJE_PDF,
    ArchivoNoAdmitido,
    documento_de_archivo,
)
from asistente.cotizaciones.servicio import Documento, Formato, TopesDeLectura

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
JPEG = b"\xff\xd8\xff\xdb" + b"\x00" * 16


def _pdf(*lineas: str, paginas: int = 1) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for numero in range(paginas):
        for i, linea in enumerate(lineas if numero == 0 else ()):
            c.drawString(40, 750 - 20 * i, linea)
        c.showPage()
    c.save()
    return buf.getvalue()


@pytest.mark.parametrize(
    ("datos", "formato"), [(PNG, Formato.PNG), (JPEG, Formato.JPEG)], ids=["png", "jpeg"]
)
def test_una_imagen_se_reconoce_por_su_firma_y_viaja_entera(datos: bytes, formato: Formato):
    assert documento_de_archivo(datos) == Documento(formato, datos)


@pytest.mark.parametrize(
    "datos",
    [
        b"",
        b"GIF89a" + b"\x00" * 16,
        b"PK\x03\x04",  # un .docx o un .xlsx
        b"%PDF",  # la firma a medias
        b" %PDF-1.4",  # la firma no está al principio
        b"\x89PNG\r\n",  # la firma de PNG a medias
        b"\xff\xd8",
        "Cemento gris USD 10,00".encode(),
    ],
)
def test_lo_que_no_empieza_con_una_firma_admitida_se_rechaza(datos: bytes):
    with pytest.raises(ArchivoNoAdmitido) as error:
        documento_de_archivo(datos)
    assert str(error.value) == MENSAJE_FORMATO


def test_un_pdf_con_capa_de_texto_trae_su_texto_y_sus_paginas():
    datos = _pdf("Cemento gris: USD 10,00 el saco", "Arena lavada: precio a convenir", paginas=2)
    documento = documento_de_archivo(datos)
    assert (documento.formato, documento.datos, documento.paginas) == (Formato.PDF, datos, 2)
    assert documento.texto is not None
    assert documento.texto.splitlines() == [
        "Cemento gris: USD 10,00 el saco",
        "Arena lavada: precio a convenir",
    ]


def test_un_pdf_sin_capa_de_texto_viaja_como_adjunto():
    """Un PDF escaneado: sin texto propio (`texto=None`), como una imagen (L-IMG)."""
    datos = _pdf(paginas=3)
    assert documento_de_archivo(datos) == Documento(Formato.PDF, datos, None, 3)


def test_con_mas_paginas_que_el_tope_no_se_lee_ninguna():
    datos = _pdf("Cemento gris: USD 10,00 el saco", paginas=6)
    assert documento_de_archivo(datos) == Documento(Formato.PDF, datos, None, 6)


def test_un_archivo_por_encima_del_tope_no_se_abre(monkeypatch):
    """El servicio lo niega por su tamaño; aquí ni se intenta leer la capa de texto."""
    from asistente.cotizaciones import entrada

    def no_debe_abrirse(*_args, **_kwargs):
        raise AssertionError("un archivo de más de 10 MB no se abre")

    monkeypatch.setattr(entrada, "capa_de_texto", no_debe_abrirse)
    datos = _pdf("Cemento gris: USD 10,00 el saco")
    topes = TopesDeLectura(bytes=len(datos) - 1)
    assert documento_de_archivo(datos, topes) == Documento(Formato.PDF, datos)


@pytest.mark.parametrize(
    "datos",
    [
        b"%PDF-1.4\nesto no es un pdf",
        b"%PDF-1.4\n/Encrypt 1 0 R\n",
        b"%PDF-1.4\n/JavaScript (app.alert(1))\n",
    ],
    ids=["danado", "cifrado", "javascript"],
)
def test_un_pdf_danado_cifrado_o_con_javascript_se_rechaza_con_un_mensaje_fijo(datos: bytes):
    with pytest.raises(ArchivoNoAdmitido) as error:
        documento_de_archivo(datos)
    assert str(error.value) == MENSAJE_PDF
    assert "pdfminer" not in str(error.value)
