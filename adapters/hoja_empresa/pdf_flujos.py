"""El tope a lo que se infla un PDF al leerlo (revisión de T9, H1; RNF-21).

El tamaño del PDF crudo no dice cuánto pesa su contenido: un flujo `FlateDecode` de 50 KiB puede
inflarse a cientos de MiB y pdfminer descomprime sin tope. Antes de entregar el documento, `_abrir`
llama a `vigilar_flujos`, que recorre lo que pdfminer va a decodificar —los flujos de contenido de
cada página, los formularios (`/Subtype /Form`) que sus recursos invocan y los mapas `ToUnicode` de
sus fuentes— y los decodifica con tope, filtro por filtro, contra UN presupuesto para todo el
documento. Un flujo que se pasa lanza `FlujoDemasiadoGrande` sin haber inflado más que el
presupuesto (con `zlib.decompressobj().decompress(datos, max_length=…)`, nunca completo).

Las imágenes no cuentan: ni pdfminer ni pdfplumber las decodifican al leer el texto, y una imagen
legítima de 4000 x 3000 píxeles pesa 36 MiB inflada. Lo que no cubre (se anota en la bitácora): el
tiempo de interpretar muchas veces un mismo formulario.

Las referencias cruzadas en flujo (`/Type /XRef`) y los flujos de objetos (`/Type /ObjStm`) los
decodifica pdfminer al ABRIR el documento, antes de que exista para `vigilar_flujos`, y PDFium otra
vez al contar las páginas (F9, C1 de la segunda revisión de seguridad). Para eso está
`paginas_con_tope`: abre el documento con un analizador propio cuyos flujos se decodifican contra un
presupuesto, y cuenta sus páginas. `_abrir` la llama antes que cualquier otro lector; con
`reparando=True` cuenta como un lector que repara el archivo (B3 de la misma revisión).
"""

from __future__ import annotations

import zlib
from collections.abc import Iterator
from io import BytesIO
from typing import Any

from pdfminer.ascii85 import ascii85decode, asciihexdecode
from pdfminer.lzw import LZWDecoder
from pdfminer.pdfdocument import PDFDocument, PDFNoValidXRef
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfparser import PDFParser
from pdfminer.pdftypes import (
    LITERALS_ASCII85_DECODE,
    LITERALS_ASCIIHEX_DECODE,
    LITERALS_FLATE_DECODE,
    LITERALS_LZW_DECODE,
    LITERALS_RUNLENGTH_DECODE,
    PDFStream,
    resolve1,
)

__all__ = ["FlujoDemasiadoGrande", "paginas_con_tope", "vigilar_flujos"]

_BLOQUE = 1 << 20


class FlujoDemasiadoGrande(ValueError):  # noqa: N818 (nombre de dominio)
    """Lo que pdfminer va a decodificar se infla más que el presupuesto del documento."""


def vigilar_flujos(doc: Any, presupuesto: int) -> None:
    """Decodifica con tope los flujos que se leerán de las páginas de `doc` (el de pdfplumber).

    Cada flujo distinto se cuenta una vez (pdfminer guarda lo decodificado); la suma no pasa de
    `presupuesto` bytes. Si pasa, `FlujoDemasiadoGrande`."""
    restante = presupuesto
    for flujo in _flujos(doc.doc):
        restante -= _inflar_con_tope(flujo, restante)


class _Presupuesto:
    """Lo que queda por inflar de UN documento; lo comparten todos sus flujos."""

    def __init__(self, bytes_: int) -> None:
        self.restante = bytes_

    def gastar(self, flujo: PDFStream) -> None:
        self.restante -= _inflar_con_tope(flujo, self.restante)


class _FlujoAcotado(PDFStream):
    """Un flujo que, antes de decodificarse como siempre, se infla con tope contra el presupuesto.
    """

    def __init__(self, flujo: PDFStream, presupuesto: _Presupuesto) -> None:
        super().__init__(flujo.attrs, flujo.rawdata, flujo.decipher)
        self._presupuesto = presupuesto

    def decode(self) -> None:
        self._presupuesto.gastar(self)
        super().decode()


class _AnalizadorAcotado(PDFParser):
    """El analizador de pdfminer, pero cada flujo que arma es un `_FlujoAcotado`: las referencias
    cruzadas en flujo y los flujos de objetos que el documento decodifica al abrirse quedan bajo
    el presupuesto."""

    def __init__(self, datos: bytes, presupuesto: _Presupuesto) -> None:
        super().__init__(BytesIO(datos))
        self._presupuesto = presupuesto

    def do_keyword(self, pos: int, token: Any) -> None:
        super().do_keyword(pos, token)
        if token is self.KEYWORD_STREAM and self.curstack:
            posicion, objeto = self.curstack[-1]
            if type(objeto) is PDFStream:
                self.curstack[-1] = (posicion, _FlujoAcotado(objeto, self._presupuesto))


class _DocumentoReparado(PDFDocument):
    """El documento que arma un lector que repara: no sigue la tabla `xref`, recorre el archivo
    (`PDFXRefFallback`, donde el último `N 0 obj` repetido gana)."""

    def find_xref(self, parser: PDFParser) -> int:
        raise PDFNoValidXRef("se recorre el archivo, como un lector que repara")


def paginas_con_tope(datos: bytes, presupuesto: int, *, reparando: bool = False) -> int:
    """Las páginas de `datos` según pdfminer, con todo lo que decodifica al abrir y al recorrer el
    árbol de páginas inflado contra `presupuesto` (`FlujoDemasiadoGrande` si se pasa). Con
    `reparando`, como un lector que repara el archivo. Cualquier otra falla de pdfminer sube."""
    analizador = _AnalizadorAcotado(datos, _Presupuesto(presupuesto))
    documento = (_DocumentoReparado if reparando else PDFDocument)(analizador)
    return sum(1 for _ in PDFPage.create_pages(documento))


def _flujos(documento: Any) -> Iterator[PDFStream]:
    """Los flujos de las páginas, sus formularios y sus `ToUnicode`, una vez cada uno."""
    vistos: set[int] = set()
    pendientes: list[Any] = []
    for pagina in PDFPage.create_pages(documento):
        pendientes.extend(pagina.contents)
        pendientes.append(pagina.resources)
    while pendientes:
        objeto = resolve1(pendientes.pop())
        if id(objeto) in vistos:
            continue
        vistos.add(id(objeto))
        if isinstance(objeto, PDFStream):
            yield objeto
            pendientes.append(objeto.attrs.get("Resources"))  # un formulario trae los suyos
        elif isinstance(objeto, dict):
            pendientes.extend(_hijos_de_recursos(objeto))


def _hijos_de_recursos(recursos: dict[Any, Any]) -> list[Any]:
    """De un diccionario de recursos: sus formularios y los `ToUnicode` de sus fuentes."""
    hijos: list[Any] = []
    for clave in ("XObject", "Font"):
        coleccion = resolve1(recursos.get(clave))
        if not isinstance(coleccion, dict):
            continue
        for valor in coleccion.values():
            objeto = resolve1(valor)
            if clave == "XObject" and isinstance(objeto, PDFStream) and _es_formulario(objeto):
                hijos.append(objeto)
            elif clave == "Font" and isinstance(objeto, dict):
                hijos.append(objeto.get("ToUnicode"))
    return hijos


def _es_formulario(flujo: PDFStream) -> bool:
    subtipo = resolve1(flujo.attrs.get("Subtype"))
    return getattr(subtipo, "name", None) == "Form"


def _inflar_con_tope(flujo: PDFStream, limite: int) -> int:
    """Decodifica `flujo` filtro por filtro sin pasar de `limite` bytes en ninguna etapa; devuelve
    cuánto pesa decodificado, o lanza `FlujoDemasiadoGrande`."""
    datos = flujo.rawdata or b""
    filtros = flujo.get_filters()
    if not filtros:
        return _dentro_del_limite(len(datos), limite)
    for nombre, _ in filtros:
        datos = _decodificar(nombre, datos, limite)
    return len(datos)


def _decodificar(filtro: Any, datos: bytes, limite: int) -> bytes:
    if filtro in LITERALS_FLATE_DECODE:
        return _flate(datos, limite)
    if filtro in LITERALS_LZW_DECODE:
        return _lzw(datos, limite)
    if filtro in LITERALS_RUNLENGTH_DECODE:
        return _run_length(datos, limite)
    if filtro in LITERALS_ASCII85_DECODE:
        return ascii85decode(datos)  # nunca pesa más que su entrada
    if filtro in LITERALS_ASCIIHEX_DECODE:
        return asciihexdecode(datos)
    return datos  # imágenes y filtros que pdfminer no expande al leer texto


def _flate(datos: bytes, limite: int) -> bytes:
    descompresor = zlib.decompressobj()
    salida = bytearray()
    resto = datos
    while not descompresor.eof:
        try:
            trozo = descompresor.decompress(resto, min(_BLOQUE, limite - len(salida) + 1))
        except zlib.error:
            break  # un flujo dañado: pdfminer lo trata aparte; lo inflado hasta aquí ya cuenta
        salida += trozo
        _dentro_del_limite(len(salida), limite)
        resto = descompresor.unconsumed_tail
        if not trozo and not resto:
            break  # sin más entrada ni más salida pendiente (flujo truncado)
    return bytes(salida)


def _lzw(datos: bytes, limite: int) -> bytes:
    salida = bytearray()
    for trozo in LZWDecoder(BytesIO(datos)).run():
        salida += trozo
        _dentro_del_limite(len(salida), limite)
    return bytes(salida)


def _run_length(datos: bytes, limite: int) -> bytes:
    """RunLength de PDF 1.4 §3.3.4 con tope: nunca construye más de `limite` bytes."""
    salida = bytearray()
    i = 0
    while i < len(datos):
        largo = datos[i]
        if largo == 128:  # fin de datos
            break
        if largo < 128:  # `largo + 1` bytes literales
            salida += datos[i + 1 : i + 2 + largo]
            i += largo + 2
        else:  # el byte siguiente, `257 - largo` veces
            salida += datos[i + 1 : i + 2] * (257 - largo)
            i += 2
        _dentro_del_limite(len(salida), limite)
    return bytes(salida)


def _dentro_del_limite(peso: int, limite: int) -> int:
    if peso > limite:
        raise FlujoDemasiadoGrande(f"un flujo se infla a más de {limite} bytes")
    return peso
