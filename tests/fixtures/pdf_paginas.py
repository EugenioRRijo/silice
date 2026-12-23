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


def _objeto(numero: int, cuerpo: bytes) -> bytes:
    return b"%d 0 obj\n" % numero + cuerpo + b"\nendobj\n"


def pdf_con_arbol_huerfano(validas: int = 1, huerfanas: int = 50) -> bytes:
    """Un PDF cuya tabla `xref` apunta a un árbol de `validas` páginas, con otro `2 0 obj` más
    abajo, que la tabla no nombra, con `huerfanas` hojas. pdfminer y PDFium siguen la tabla y ven
    `validas`; un lector que repara el archivo (pdfminer con `PDFXRefFallback`) ve `huerfanas`."""
    salida = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    posiciones: dict[int, int] = {}

    def agregar(numero: int, cuerpo: bytes, *, en_la_tabla: bool = True) -> None:
        if en_la_tabla:
            posiciones[numero] = len(salida)
        salida.extend(_objeto(numero, cuerpo))

    def arbol(hojas: list[int]) -> bytes:
        referencias = b" ".join(b"%d 0 R" % h for h in hojas)
        return b"<< /Type /Pages /Kids [" + referencias + b"] /Count %d >>" % len(hojas)

    def hojas_desde(primero: int, n: int, *, en_la_tabla: bool) -> list[int]:
        numeros = []
        for i in range(n):
            texto = b"BT /F1 24 Tf 72 700 Td (Pagina %d) Tj ET" % (i + 1)
            contenido, hoja = primero + 2 * i, primero + 2 * i + 1
            agregar(contenido, b"<< /Length %d >>\nstream\n" % len(texto) + texto + b"\nendstream",
                    en_la_tabla=en_la_tabla)  # fmt: skip
            agregar(hoja, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
                    b"<< /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % contenido,
                    en_la_tabla=en_la_tabla)  # fmt: skip
            numeros.append(hoja)
        return numeros

    agregar(1, b"<< /Type /Catalog /Pages 2 0 R >>")
    agregar(3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    validas_ = hojas_desde(4, validas, en_la_tabla=True)
    agregar(2, arbol(validas_))
    huerfanas_ = hojas_desde(4 + 2 * validas, huerfanas, en_la_tabla=False)
    agregar(2, arbol(huerfanas_), en_la_tabla=False)
    tamano = 4 + 2 * validas
    xref = len(salida)
    salida += b"xref\n0 1\n0000000000 65535 f \n"
    for numero in sorted(posiciones):
        salida += b"%d 1\n%010d 00000 n \n" % (numero, posiciones[numero])
    salida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (tamano, xref)
    return bytes(salida)


def pdf_con_flujo_de_objetos(relleno: int, *, relleno_xref: int = 0) -> bytes:
    """Un PDF 1.5 de 1 página cuyo catálogo y árbol de páginas viven en un flujo de objetos
    (`/Type /ObjStm`) con `relleno` espacios al final, y cuyas referencias cruzadas son un flujo
    (`/Type /XRef`, comprimido) con `relleno_xref` bytes en cero al final. Comprimidos con
    `FlateDecode`, los dos se inflan a lo que dicen sin que el PDF crudo crezca casi nada."""
    import struct
    import zlib

    salida = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    posiciones: dict[int, int] = {}

    def agregar(numero: int, cuerpo: bytes) -> None:
        posiciones[numero] = len(salida)
        salida.extend(_objeto(numero, cuerpo))

    texto = b"BT /F1 24 Tf 72 700 Td (Pagina 1) Tj ET"
    agregar(3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    agregar(4, b"<< /Length %d >>\nstream\n" % len(texto) + texto + b"\nendstream")
    agregar(6, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
            b"<< /Font << /F1 3 0 R >> >> /Contents 4 0 R >>")  # fmt: skip
    catalogo = b"<< /Type /Catalog /Pages 2 0 R >> "
    arbol = b"<< /Type /Pages /Kids [6 0 R] /Count 1 >> "
    cabecera = b"1 0 2 %d " % len(catalogo)
    comprimido = zlib.compress(cabecera + catalogo + arbol + b" " * relleno, 9)
    agregar(7, b"<< /Type /ObjStm /N 2 /First %d /Filter /FlateDecode /Length %d >>\nstream\n"
            % (len(cabecera), len(comprimido)) + comprimido + b"\nendstream")  # fmt: skip
    posiciones[8] = len(salida)
    filas = [
        (0, 0, 65535), (2, 7, 0), (2, 7, 1), (1, posiciones[3], 0), (1, posiciones[4], 0),
        (0, 0, 0), (1, posiciones[6], 0), (1, posiciones[7], 0), (1, posiciones[8], 0),
    ]  # fmt: skip
    datos = b"".join(struct.pack(">BIH", *f) for f in filas) + b"\x00" * relleno_xref
    xref = zlib.compress(datos, 9)
    salida += _objeto(8, b"<< /Type /XRef /Size 9 /W [1 4 2] /Root 1 0 R /Filter /FlateDecode "
                      b"/Length %d >>\nstream\n" % len(xref) + xref + b"\nendstream")  # fmt: skip
    salida += b"startxref\n%d\n%%%%EOF\n" % posiciones[8]
    return bytes(salida)
