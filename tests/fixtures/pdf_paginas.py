"""PDF armados a mano cuyo número de páginas depende de quién lo cuente (F9, A1 de la revisión de
seguridad).

`pdf_de_paginas(n)` es un PDF de `n` páginas con una línea de texto cada una. Las variantes engañan
a `pdfminer` sin engañar a PDFium: páginas sin `/Type /Page` (`con_tipo=False`), páginas guardadas
como flujo (`como_flujo=True`) o un `/Count` del árbol que no es el número de hojas (`count`).

Los demás esconden una bomba de descompresión donde las defensas no miraban: en un flujo de
objetos o en las referencias cruzadas (`pdf_con_flujo_de_objetos`, C1 de la segunda revisión de
seguridad), en un flujo de objetos al que solo llega el `/Info`
(`pdf_con_info_en_flujos_de_objetos`, D1 de la tercera) o en el programa de una fuente
(`pdf_con_fuente_incrustada`, D2 de la tercera).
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


def pdf_con_info_en_flujos_de_objetos(*rellenos: int, huerfana: bool = False) -> bytes:
    """Un PDF 1.5 de 1 página cuyo `/Info` (un objeto suelto) nombra un objeto por cada relleno,
    cada uno guardado en su propio flujo de objetos (`/Type /ObjStm`, `FlateDecode`) con ese
    número de espacios al final (D1 de la tercera revisión de seguridad). El árbol de páginas no
    toca esos flujos: solo los infla quien resuelva los valores del `/Info`, como `pdfplumber.open`.

    Las referencias cruzadas son un flujo con dos tramos en `/Index`, y los valores del `/Info` van
    en el segundo. `PDFXRefStream.get_objids` de pdfminer relee cada tramo desde la primera entrada
    de los datos: para el primer valor mira la entrada 0, que está libre, y se lo salta. `get_pos`,
    el que usa pdfplumber al resolver, cuenta los tramos uno tras otro y sí lo encuentra. Con
    `huerfana`, el segundo tramo lleva además un objeto que nadie nombra, guardado en un flujo de
    objetos que no existe (el 99): un PDF descuidado, no hostil."""
    import struct
    import zlib

    salida = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    posiciones: dict[int, int] = {}

    def agregar(numero: int, cuerpo: bytes) -> None:
        posiciones[numero] = len(salida)
        salida.extend(_objeto(numero, cuerpo))

    texto = b"BT /F1 24 Tf 72 700 Td (Pagina 1) Tj ET"
    agregar(1, b"<< /Type /Catalog /Pages 2 0 R >>")
    agregar(2, b"<< /Type /Pages /Kids [5 0 R] /Count 1 >>")
    agregar(3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    agregar(4, b"<< /Length %d >>\nstream\n" % len(texto) + texto + b"\nendstream")
    agregar(5, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
            b"<< /Font << /F1 3 0 R >> >> /Contents 4 0 R >>")  # fmt: skip
    xref = 7 + len(rellenos)  # 7, 8, ...: un flujo de objetos por relleno; después, la tabla
    valores = [xref + 1 + i for i in range(len(rellenos))]  # el segundo tramo del /Index
    agregar(6, b"<< " + b" ".join(b"/Valor%d %d 0 R" % (v, v) for v in valores) + b" >>")
    for i, (valor, relleno) in enumerate(zip(valores, rellenos, strict=True)):
        cabecera = b"%d 0 " % valor
        comprimido = zlib.compress(cabecera + b"(Cotizacion) " + b" " * relleno, 9)
        diccionario = b"<< /Type /ObjStm /N 1 /First %d /Filter /FlateDecode /Length %d >>" % (
            len(cabecera),
            len(comprimido),
        )
        agregar(7 + i, diccionario + b"\nstream\n" + comprimido + b"\nendstream")
    posiciones[xref] = len(salida)
    filas = [(0, 0, 65535)] + [(1, posiciones[n], 0) for n in range(1, xref + 1)]
    filas += [(2, 7 + i, 0) for i in range(len(rellenos))] + [(2, 99, 0)] * huerfana
    tabla = zlib.compress(b"".join(struct.pack(">BIH", *f) for f in filas), 9)
    salida += _objeto(xref, b"<< /Type /XRef /Size %d /Index [0 %d %d %d] /W [1 4 2] /Root 1 0 R "
                      b"/Info 6 0 R /Filter /FlateDecode /Length %d >>\nstream\n"
                      % (len(filas), xref + 1, xref + 1, len(filas) - xref - 1, len(tabla))
                      + tabla + b"\nendstream")  # fmt: skip
    salida += b"startxref\n%d\n%%%%EOF\n" % posiciones[xref]
    return bytes(salida)


def pdf_con_tramo_negativo(relleno: int) -> bytes:
    """Un `/Info` cuyo único valor (el objeto 9) vive en un flujo de objetos con `relleno` espacios,
    alcanzable solo con una cuenta negativa en el `/Index` de las referencias cruzadas en flujo:
    `[9 -2 9 1 0 9]`. `get_pos` acumula el -2 y lee la entrada del 9 con el índice -2, la penúltima
    de los datos contada desde el final; la suma de las cuentas (8) deja esa entrada fuera de las
    que se recorren hacia adelante. Con el -1 del segundo tramo, el objeto `n` lee la entrada
    `n - 1`. La norma no admite cuentas negativas."""
    import struct
    import zlib

    salida = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    posiciones: dict[int, int] = {}

    def agregar(numero: int, cuerpo: bytes) -> None:
        posiciones[numero] = len(salida)
        salida.extend(_objeto(numero, cuerpo))

    texto = b"BT /F1 24 Tf 72 700 Td (Pagina 1) Tj ET"
    agregar(1, b"<< /Type /Catalog /Pages 2 0 R >>")
    agregar(2, b"<< /Type /Pages /Kids [5 0 R] /Count 1 >>")
    agregar(3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    agregar(4, b"<< /Length %d >>\nstream\n" % len(texto) + texto + b"\nendstream")
    agregar(5, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
            b"<< /Font << /F1 3 0 R >> >> /Contents 4 0 R >>")  # fmt: skip
    agregar(6, b"<< /Valor9 9 0 R >>")
    comprimido = zlib.compress(b"9 0 (Cotizacion) " + b" " * relleno, 9)
    agregar(7, b"<< /Type /ObjStm /N 1 /First 4 /Filter /FlateDecode /Length %d >>\nstream\n"
            % len(comprimido) + comprimido + b"\nendstream")  # fmt: skip
    posiciones[8] = len(salida)
    filas = [(1, posiciones[n], 0) for n in range(1, 9)] + [(2, 7, 0), (0, 0, 0)]
    tabla = zlib.compress(b"".join(struct.pack(">BIH", *f) for f in filas), 9)
    salida += _objeto(8, b"<< /Type /XRef /Size 10 /Index [9 -2 9 1 0 9] /W [1 4 2] /Root 1 0 R "
                      b"/Info 6 0 R /Filter /FlateDecode /Length %d >>\nstream\n" % len(tabla)
                      + tabla + b"\nendstream")  # fmt: skip
    salida += b"startxref\n%d\n%%%%EOF\n" % posiciones[8]
    return bytes(salida)


def pdf_con_fuente_incrustada(relleno: int, *, cid: bool = False) -> bytes:
    """Un PDF de 1 página con texto en Helvetica y, en los recursos de la página, una segunda fuente
    cuyo programa incrustado (`FlateDecode`) pesa `relleno` bytes: una Type1 sin `/Encoding`, con
    `/FontFile`, o (`cid`) una Type0 que desciende a una CIDFontType2 con `/FontFile2` (D2 de la
    tercera revisión de seguridad). pdfminer decodifica ese programa al cargar los recursos de la
    página, aunque el texto no use la fuente."""
    import zlib

    if cid:
        programa = b"\x00\x01\x00\x00" + b"\x00" * (relleno - 4)  # un TrueType sin tablas
        archivo, fuente = b"FontFile2", b"/Type0 /Encoding /Identity-H /DescendantFonts [9 0 R]"
    else:
        cabecera = b"%!PS-AdobeFont-1.0: Incrustada\n"
        programa = cabecera + b" " * (relleno - len(cabecera))
        archivo, fuente = b"FontFile", b"/Type1 /FontDescriptor 7 0 R"
    comprimido = zlib.compress(programa, 9)
    texto = b"BT /F1 24 Tf 72 700 Td (Pagina 1) Tj ET"
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [5 0 R] /Count 1 >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(texto) + texto + b"\nendstream",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
        b"<< /Font << /F1 3 0 R /F2 6 0 R >> >> /Contents 4 0 R >>",
        b"<< /Type /Font /Subtype " + fuente + b" /BaseFont /Incrustada >>",
        b"<< /Type /FontDescriptor /FontName /Incrustada /Flags 32 /FontBBox [0 0 1000 1000] "
        b"/ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /" + archivo
        + b" 8 0 R >>",
        b"<< /Filter /FlateDecode /Length %d /Length1 %d >>\nstream\n"
        % (len(comprimido), len(programa)) + comprimido + b"\nendstream",
    ]  # fmt: skip
    if cid:
        objetos.append(b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /Incrustada "
                       b"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
                       b"/FontDescriptor 7 0 R >>")  # fmt: skip
    return _pdf(objetos)
