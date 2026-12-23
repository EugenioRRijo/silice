"""PDF armados a mano cuyo número de páginas depende de quién lo cuente (F9, A1 de la revisión de
seguridad).

`pdf_de_paginas(n)` es un PDF de `n` páginas con una línea de texto cada una. Las variantes engañan
a `pdfminer` sin engañar a PDFium: páginas sin `/Type /Page` (`con_tipo=False`), páginas guardadas
como flujo (`como_flujo=True`) o un `/Count` del árbol que no es el número de hojas (`count`).
"""

from __future__ import annotations


def _pdf(objetos: list[bytes]) -> bytes:
    """El PDF con `objetos` numerados desde 1 (el 1 es el catálogo), su tabla `xref` y su cola."""
    salida = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    posiciones = []
    for numero, cuerpo in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n" % numero + cuerpo + b"\nendobj\n"
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for posicion in posiciones:
        salida += b"%010d 00000 n \n" % posicion
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objetos) + 1,
        xref,
    )
    return bytes(salida)


def pdf_de_paginas(
    n: int, *, con_tipo: bool = True, count: int | None = None, como_flujo: bool = False
) -> bytes:
    """Un PDF de `n` páginas; `count` es el `/Count` que declara (por omisión, `n`)."""
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",  # el árbol de páginas, cuando se sepa qué hojas tiene
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    hojas = []
    for pagina in range(1, n + 1):
        texto = b"BT /F1 24 Tf 72 700 Td (Pagina %d) Tj ET" % pagina
        objetos.append(b"<< /Length %d >>\nstream\n" % len(texto) + texto + b"\nendstream")
        tipo = b"/Type /Page " if con_tipo else b""
        cuerpo = (
            tipo
            + b"/Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
            + b"/Contents %d 0 R" % len(objetos)
        )
        if como_flujo:
            objetos.append(b"<< " + cuerpo + b" /Length 0 >>\nstream\n\nendstream")
        else:
            objetos.append(b"<< " + cuerpo + b" >>")
        hojas.append(len(objetos))
    referencias = b" ".join(b"%d 0 R" % h for h in hojas)
    declaradas = n if count is None else count
    objetos[1] = b"<< /Type /Pages /Kids [" + referencias + b"] /Count %d >>" % declaradas
    return _pdf(objetos)
