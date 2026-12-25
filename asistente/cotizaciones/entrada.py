"""El `Documento` de lo que subió la persona (capacidad A, §3.6 L-IMG y §3.11; diferidos de T6 y T7,
construidos en T9).

`documento_de_archivo` decide el tipo REAL del archivo por sus bytes iniciales, no por su nombre ni
por el tipo que declara el navegador (que vienen de fuera y se pueden falsear): PDF (`%PDF-`), PNG
(su firma de 8 bytes) o JPEG (`FF D8 FF`). Cualquier otro es `ArchivoNoAdmitido` (422).

Un archivo de más de 10 MB no se abre: va tal cual y el servicio lo niega por su tamaño
(`documento_grande`), así que el tope vive en un solo sitio (`TopesDeLectura.bytes`). Un PDF se abre
con las defensas del lector de PDF de la empresa (`adapters.hoja_empresa.pdf.capa_de_texto`: la
cabecera, `/Encrypt`, `/JavaScript` y el número de páginas antes de leer ninguna) y su capa de texto
se extrae EN EL EQUIPO: entonces el texto fuente que se valida es el extraído, no el del modelo
(§3.6). Si no tiene capa de texto (un escaneo), viaja como adjunto, igual que una imagen (L-IMG).
Con más de 5 páginas no se lee ninguna y el servicio lo niega (`demasiadas_paginas`). Un PDF
dañado, cifrado o con JavaScript es `ArchivoNoAdmitido` con un mensaje fijo, sin el texto técnico
de pdfminer. Lo que falla en el equipo (sin el lector de PDF, sin memoria) sube tal cual: el archivo
puede estar bien, y la medición contaría su rechazo como un fallo de la IA.
"""

from __future__ import annotations

from typing import Final

from adapters.hoja_empresa.guardia import ArchivoRechazado
from adapters.hoja_empresa.pdf import FaltaElLector, capa_de_texto
from asistente.cotizaciones.servicio import TOPES, Documento, Formato, TopesDeLectura
from asistente.proveedores.base import FIRMAS

__all__ = [
    "FIRMAS",
    "MENSAJE_FORMATO",
    "MENSAJE_PDF",
    "ArchivoNoAdmitido",
    "documento_de_archivo",
    "formato_por_firma",
]

MENSAJE_FORMATO: Final = (
    "El archivo no es un PDF, PNG ni JPEG; pegue el texto de la cotización o tecléela."
)
MENSAJE_PDF: Final = (
    "El PDF no se pudo leer: está dañado, protegido o es demasiado largo. Pegue el texto de la "
    "cotización o tecléela."
)
#: Las firmas de los formatos admitidos (§3.2), al principio del archivo: la tabla de la cota
#: (`asistente.proveedores.base.FIRMAS`), una sola para los dos.
_FORMATO_DEL_TIPO: Final = {
    "application/pdf": Formato.PDF,
    "image/png": Formato.PNG,
    "image/jpeg": Formato.JPEG,
}
_FIRMAS: Final = tuple((FIRMAS[tipo], formato) for tipo, formato in _FORMATO_DEL_TIPO.items())


class ArchivoNoAdmitido(ValueError):  # noqa: N818 (identificadores en español, NORMAS.md §3)
    """El archivo no es de un formato admitido o el PDF no se puede leer (422); el mensaje es el
    que ve la persona."""


def formato_por_firma(datos: bytes) -> Formato | None:
    """El formato que dicen los bytes iniciales; `None` si no son de un formato admitido. La usa
    también la medición con casos construidos (`CasoConstruido.documento`, B1 de F9)."""
    return next((formato for firma, formato in _FIRMAS if datos.startswith(firma)), None)


def _formato(datos: bytes) -> Formato:
    formato = formato_por_firma(datos)
    if formato is None:
        raise ArchivoNoAdmitido(MENSAJE_FORMATO)
    return formato


def documento_de_archivo(datos: bytes, topes: TopesDeLectura = TOPES) -> Documento:
    """El `Documento` de un archivo subido (ver el módulo)."""
    formato = _formato(datos)
    if formato is not Formato.PDF or len(datos) > topes.bytes:
        return Documento(formato, datos)
    try:
        texto, paginas = capa_de_texto(datos, "cotización", paginas_maximas=topes.paginas)
    except FaltaElLector:
        raise
    except ArchivoRechazado:
        raise ArchivoNoAdmitido(MENSAJE_PDF) from None
    propio = texto if texto is not None and texto.strip() else None
    return Documento(Formato.PDF, datos, propio, paginas)
