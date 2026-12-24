"""Las piezas de base de `anonimizar_libro.py`: los sustitutos, los patrones y las constantes del
paquete OOXML, los escapes de XML y el `Dato` descubierto (partido de `anonimizar_libro.py`
el 2026-12-09, sin cambiar conducta). No lee ni escribe libros: solo da los nombres que comparten
el anonimizador y su verificacion. `anonimizar_libro.py` los reexporta."""

from __future__ import annotations

import posixpath
import re
import struct
import zlib
from dataclasses import dataclass
from urllib.parse import unquote

#: Texto que sustituye a cada clase de dato. `{e}` es la etiqueta del caso.
SUSTITUTOS: dict[str, str] = {
    "cliente": "CLIENTE-{e}",
    "contratista": "CONTRATISTA-{e}",
    "ubicacion": "UBICACIÓN ANONIMIZADA",
    "firma": "PERSONA-{e}",
    "rif": "J-00000000-0",
}

#: Rotulos de la PORTADA (normalizados: sin acentos, en minusculas, sin ':').
ROTULOS: dict[str, str] = {
    "cliente": "cliente",
    "contratista": "contratista",
    "ubicacion": "ubicacion",
}
ROTULOS_FIRMA: tuple[str, ...] = ("elaborado por", "aprobado por")
ROTULO_OBRA = "presupuesto de obra"

RIF = re.compile(r"(?<![A-Za-z0-9])[JVEGP]-?\d{7,9}-?\d?(?![0-9])")
RIF_NEUTRO = SUSTITUTOS["rif"]

#: Un fragmento mas corto que esto no se usa como variante (seria demasiado generico).
LARGO_MINIMO_VARIANTE = 5

ANONIMO = "anonimo"

LITERAL_FORMULA = re.compile(r'"(?:[^"]|"")*"')

# --- Paquete -----------------------------------------------------------------------------------

#: Partes que se quitan enteras (prefijo del nombre en el paquete).
QUITADAS: tuple[str, ...] = ("xl/externalLinks/", "xl/printerSettings/")
MEDIA = "xl/media/"
HOJAS: tuple[str, ...] = (
    "xl/worksheets/",
    "xl/chartsheets/",
    "xl/dialogsheets/",
    "xl/macrosheets/",
)
#: Relaciones que se quitan por su tipo (final del atributo Type).
TIPOS_REL_QUITADOS: tuple[str, ...] = ("/externalLink", "/hyperlink", "/printerSettings")

CAMPOS_CORE: tuple[str, ...] = (
    "creator",
    "lastModifiedBy",
    "title",
    "subject",
    "keywords",
    "description",
    "category",
    "contentStatus",
    "identifier",
)
CAMPOS_APP: tuple[str, ...] = ("Company", "Manager")
CUSTOM_VACIO = (
    b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
    b'<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"'
    b' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"/>'
)

#: Etiquetas (nombre local) cuyo texto es una formula: solo se tocan sus literales.
FORMULAS: frozenset[str] = frozenset({"f", "formula", "formula1", "formula2", "definedName"})
ENCABEZADOS: frozenset[str] = frozenset(
    {"oddHeader", "oddFooter", "evenHeader", "evenFooter", "firstHeader", "firstFooter"}
)
#: Textos de una hoja que se sustituyen (las cadenas en linea `<is>` van aparte).
TEXTOS_HOJA: frozenset[str] = FORMULAS | ENCABEZADOS | {"v"}
#: Etiquetas de hoja con atributos tecnicos que no se revisan (son la mayoria: rapidez).
ETIQUETAS_TECNICAS_HOJA: frozenset[str] = frozenset(
    {"c", "row", "col", "f", "v", "pane", "selection"}
)
#: Etiquetas con texto en el formato escapado de OOXML (`_x000D_`).
TEXTOS_OOXML: frozenset[str] = frozenset({"t", "v"}) | ENCABEZADOS

# --- XML a mano, con expresiones acotadas ------------------------------------------------------

_ATRS = r"(?:\s+[^\s=/<>]+\s*=\s*(?:\"[^\"]*\"|'[^']*'))*\s*"
_NOMBRE = r"[A-Za-z_][\w.:-]*"
_APERTURA = re.compile(rf"<(?P<tag>{_NOMBRE})(?P<attrs>{_ATRS})(?P<fin>/?)>")
_ATRIBUTO = re.compile(r"(?P<pre>\s+(?P<nombre>[^\s=/<>]+)\s*=\s*)(?P<q>[\"'])(?P<valor>.*?)(?P=q)")
_HOJA_XML = re.compile(rf"<(?P<tag>{_NOMBRE})(?P<attrs>{_ATRS})>(?P<texto>[^<]*)</(?P=tag)>")
_ENTIDAD = re.compile(r"&(#[xX][0-9A-Fa-f]+|#[0-9]+|amp|lt|gt|quot|apos);")
_NOMBRADAS = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
_ESCAPE_OOXML = re.compile(r"_x([0-9A-Fa-f]{4})_")
_GUID = re.compile(r"\{?[0-9A-Fa-f]{8}-(?:[0-9A-Fa-f]{4}-){3}[0-9A-Fa-f]{12}\}?")
_REF_RELACION = re.compile(r"\s(?:r:(?:id|embed|link|pict)|o:relid)\s*=\s*\"([^\"]*)\"")


def _png_neutro() -> bytes:
    """PNG de 1x1 transparente, armado aqui para no depender de Pillow."""

    def trozo(tipo: bytes, datos: bytes) -> bytes:
        crc = zlib.crc32(tipo + datos)
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", crc)

    cabecera = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    pixel = zlib.compress(b"\x00\x00\x00\x00\x00", 9)
    firma = b"\x89PNG\r\n\x1a\n"
    return firma + trozo(b"IHDR", cabecera) + trozo(b"IDAT", pixel) + trozo(b"IEND", b"")


PNG_NEUTRO = _png_neutro()


def _local(nombre: str) -> str:
    return nombre.rsplit(":", 1)[-1]


def _des_xml(texto: str) -> str:
    if "&" not in texto:
        return texto

    def entidad(m: re.Match[str]) -> str:
        e = m.group(1)
        if e.startswith("#"):
            return chr(int(e[2:], 16) if e[1] in "xX" else int(e[1:]))
        return _NOMBRADAS[e]

    return _ENTIDAD.sub(entidad, texto)


def _a_xml(texto: str, *, atributo: bool = False) -> str:
    texto = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    texto = texto.replace("\r", "&#13;")
    if atributo:
        texto = texto.replace('"', "&quot;").replace("'", "&apos;")
        texto = texto.replace("\n", "&#10;").replace("\t", "&#9;")
    return texto


def _des_ooxml(texto: str) -> str:
    return _ESCAPE_OOXML.sub(lambda m: chr(int(m.group(1), 16)), texto)


def _a_ooxml(texto: str) -> str:
    texto = re.sub(r"_(?=x[0-9A-Fa-f]{4}_)", "_x005F_", texto)
    return re.sub(r"[\x00-\x08\x0b-\x1f]", lambda m: f"_x{ord(m.group(0)):04X}_", texto)


def _tiene_letra(texto: str) -> bool:
    return any(c.isalpha() for c in texto)


def _atributos(attrs: str) -> dict[str, str]:
    return {
        _local(m.group("nombre")): _des_xml(m.group("valor")) for m in _ATRIBUTO.finditer(attrs)
    }


# --- Descubrimiento ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Dato:
    """Un texto identificable descubierto en el libro y lo que lo sustituye.

    `palabra`: solo cuenta como palabra completa (los nombres de autor, que pueden ser cortos).
    """

    tipo: str
    texto: str
    sustituto: str
    palabra: bool = False

    @property
    def patron(self) -> re.Pattern[str]:
        cuerpo = r"\s+".join(re.escape(p) for p in self.texto.split())
        if self.palabra:
            cuerpo = rf"(?<!\w){cuerpo}(?!\w)"
        return re.compile(cuerpo, re.IGNORECASE)


def _es_parte_de_comentarios(nombre: str) -> bool:
    return nombre.startswith(("xl/comments", "xl/threadedComments/", "xl/persons/"))


def _es_lista_literal(cuerpo: str, attrs: str) -> bool:
    """Validacion de tipo lista cuyos valores van escritos en la regla (`"a,b,c"`)."""
    if _atributos(attrs).get("type") != "list":
        return False
    m = re.search(r"<(?:\w+:)?formula1>(?:\s*<(?:\w+:)?f>)?([^<]*)", cuerpo)
    return m is not None and _des_xml(m.group(1)).strip().startswith('"')


def _origen_de_rels(nombre: str) -> tuple[str, str]:
    """`xl/worksheets/_rels/sheet1.xml.rels` -> (`xl/worksheets/sheet1.xml`, `xl/worksheets`)."""
    carpeta, archivo = posixpath.split(nombre)
    base = posixpath.dirname(carpeta)
    return posixpath.join(base, archivo.removesuffix(".rels")), base


def _resolver(base: str, destino: str) -> str:
    destino = unquote(destino)
    if destino.startswith("/"):
        return destino.lstrip("/")
    return posixpath.normpath(posixpath.join(base, destino))


_RELACION = re.compile(
    rf"<(?P<p>(?:\w+:)?)Relationship\b(?P<attrs>{_ATRS})(?:/>|>\s*</(?P=p)Relationship>)"
)


def _es_xml(nombre: str) -> bool:
    return nombre.endswith((".xml", ".rels", ".vml")) or nombre == "[Content_Types].xml"
