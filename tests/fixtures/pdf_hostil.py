"""PDF hostiles armados a mano, sin reportlab: flujos de contenido que se inflan al leerse (T9, H1).

Un PDF de una página cuyo `/Contents` son los `flujos` dados, cada uno comprimido con la
codificación del filtro indicado (por omisión `FlateDecode`), y, si se pide, un objeto de formulario
(`/Subtype /Form`) invocado por la página con `/Fm1 Do`. Los espacios comprimen unas mil veces: unos
40 KiB de PDF se inflan a decenas de MiB.
"""

from __future__ import annotations

import zlib
from collections.abc import Sequence

_TEXTO = b"BT /F1 12 Tf 10 10 Td (Cemento 100,00 Bs) Tj ET\n"


def inflado(largo: int, *, texto: bytes = _TEXTO) -> bytes:
    """Un contenido de `texto` seguido de espacios hasta tener exactamente `largo` bytes."""
    return texto + b" " * (largo - len(texto))


def _flujo(contenido: bytes, filtro: bytes) -> bytes:
    if filtro == b"FlateDecode":
        crudo = zlib.compress(contenido, 9)
    elif filtro == b"RunLengthDecode":
        crudo = _run_length(contenido)
    else:  # sin filtro
        crudo = contenido
    cabecera = b"<< /Length %d" % len(crudo)
    if filtro:
        cabecera += b" /Filter /" + filtro
    return cabecera + b" >>\nstream\n" + crudo + b"\nendstream"


def _run_length(contenido: bytes) -> bytes:
    """RunLength de un contenido de un valor repetido tras un texto: 2 bytes por cada 128."""
    salida = bytearray()
    for i in range(0, len(contenido), 128):
        trozo = contenido[i : i + 128]
        if len(set(trozo)) == 1 and len(trozo) > 1:
            salida += bytes((257 - len(trozo), trozo[0]))
        else:
            salida += bytes((len(trozo) - 1,)) + trozo
    return bytes(salida) + b"\x80"


def pdf_con_flujos(
    flujos: Sequence[bytes],
    *,
    formulario: bytes | None = None,
    filtro: bytes = b"FlateDecode",
) -> bytes:
    """El PDF de una página con `flujos` como contenido y `formulario` como XObject, si lo hay."""
    n = len(flujos)
    contenidos = " ".join(f"{6 + i} 0 R" for i in range(n)).encode()
    recursos = b"/Font << /F1 5 0 R >>"
    primeros = list(flujos)
    if formulario is not None:
        recursos += b" /XObject << /Fm1 %d 0 R >>" % (6 + n)
        primeros[-1:] = [primeros[-1] + b"\n/Fm1 Do\n"] if primeros else [b"/Fm1 Do\n"]
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents [" + contenidos
        + b"] /Resources << " + recursos + b" >> >>",
        b"<< /Type /Pages /Count 0 /Kids [] >>",  # el 4 queda sin uso: mantiene la numeración
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        *[_flujo(f, filtro) for f in primeros],
    ]  # fmt: skip
    if formulario is not None:
        cuerpo = _flujo(formulario, filtro)
        tipo = b"<< /Type /XObject /Subtype /Form /BBox [0 0 9 9] /Length"
        objetos.append(cuerpo.replace(b"<< /Length", tipo, 1))
    salida = bytearray(b"%PDF-1.4\n")
    posiciones = []
    for i, objeto in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n" % i + objeto + b"\nendobj\n"
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for posicion in posiciones:
        salida += b"%010d 00000 n \n" % posicion
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objetos) + 1,
        xref,
    )
    return bytes(salida)
