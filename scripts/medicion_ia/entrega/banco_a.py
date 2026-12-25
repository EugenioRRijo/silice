"""El banco A: cada cotización, con su archivo y lo que la clave dice de sus líneas."""

from __future__ import annotations

import codecs
import io
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from asistente.cotizaciones import entrada
from asistente.cotizaciones.servicio import Formato as FormatoDelServicio
from scripts.medicion_ia import Formato
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD
from scripts.medicion_ia.entrega import valores
from scripts.medicion_ia.entrega.archivos import (
    BANCO_A,
    Archivo,
    con_codigo,
    leer_zip,
    que_no_se_repitan,
)
from scripts.medicion_ia.entrega.hojas import (
    UN_TEXTO,
    VACIA,
    Columna,
    Fila,
    filas_de_verdad,
    leer_fila,
)
from scripts.medicion_ia.entrega.revision import Revision

__all__ = ["Cotizacion", "leer_banco_a"]

_CODIGO_A: Final = re.compile(r"A-\d{3}")
_CLAVE_A: Final = "Clave A"
#: La fila de ejemplo que trae la clave A en la plantilla, como se ve: todas sus columnas.
_EJEMPLO_A: Final[Mapping[str, str | None]] = {
    "cotizacion_id": "A-001",
    "formato": "texto",
    "linea": "1",
    "insumo": "Cemento gris tipo I (saco 42,5 kg)",
    "unidad": "saco",
    "precio": "12,50",
    "moneda": "USD",
    "tasa_declarada": "BCV",
    "fecha": "2026-12-20",
    "validez_dias": "5",
    "proveedor": "Ferretería Inventada El Ejemplo",
    "iva_incluido": "no",
    "flete_aparte": None,
    "ilegible": None,
}
_VACIA_Y_LEGIBLE: Final = "está vacía y la línea no dice «ilegible»"
_SI_O_NO: Final = Columna(valores.si_no, "tiene que ser sí, no o quedar vacía")
_DE_LA_LINEA: Final[Mapping[str, Columna]] = {
    "cotizacion_id": Columna(
        valores.codigo(_CODIGO_A), "tiene que ser un código como A-001", VACIA
    ),
    "formato": Columna(valores.formato, "tiene que ser texto, pdf o imagen", VACIA),
    "linea": Columna(valores.entero, "tiene que ser el número de la línea: 1, 2, 3", VACIA),
    "ilegible": _SI_O_NO,
}
#: Los `CAMPOS_VERDAD`: lo que la cotización dice de la línea.
_DE_LA_VERDAD: Final[Mapping[str, Columna]] = {
    "insumo": Columna(valores.texto, UN_TEXTO, _VACIA_Y_LEGIBLE),
    "unidad": Columna(valores.texto, UN_TEXTO),
    "precio": Columna(
        valores.cifra,
        "no es una cifra mayor que cero con coma decimal, como 1250,00",
        _VACIA_Y_LEGIBLE,
    ),
    "moneda": Columna(valores.moneda, "tiene que ser Bs o USD", _VACIA_Y_LEGIBLE),
    "tasa_declarada": Columna(
        valores.tasa, "tiene que ser BCV, una cifra con coma decimal o quedar vacía"
    ),
    "fecha": Columna(valores.fecha, "tiene que ser una fecha como 2026-12-20 o quedar vacía"),
    "validez_dias": Columna(
        valores.entero, "tiene que ser un número entero de días o quedar vacía"
    ),
    "proveedor": Columna(valores.texto, UN_TEXTO),
    "iva_incluido": _SI_O_NO,
    "flete_aparte": _SI_O_NO,
}


#: Lo que la clave dice de una línea, por columna, y su `fila` en la hoja.
_Linea = dict[str, Any]


@dataclass(frozen=True)
class Cotizacion:
    """Una cotización de la entrega: su archivo y las líneas de su clave, en orden."""

    id: str
    formato: Formato
    archivo: str
    datos: bytes
    lineas: Sequence[_Linea]

    @property
    def verdad(self) -> list[dict[str, object]]:
        """Lo que dice cada línea que se puede leer."""
        return [{c: li[c] for c in CAMPOS_VERDAD} for li in self.lineas if not li["ilegible"]]

    @property
    def ilegibles(self) -> int:
        return len(self.lineas) - len(self.verdad)


_FORMATO_DE: Final[Mapping[FormatoDelServicio | None, tuple[Formato, str]]] = {
    None: (Formato.TEXTO, ".txt"),
    FormatoDelServicio.PDF: (Formato.PDF, ".pdf"),
    FormatoDelServicio.PNG: (Formato.IMAGEN, ".png"),
    FormatoDelServicio.JPEG: (Formato.IMAGEN, ".jpg"),
}


def leer_banco_a(datos: bytes, revision: Revision) -> tuple[Cotizacion, ...]:
    """Las cotizaciones de `banco_A.zip` sin ningún problema, en el orden de su código."""
    archivos = leer_zip(datos, BANCO_A, revision)
    if archivos is None:
        return ()
    suyos = con_codigo(archivos, _CODIGO_A, revision)
    sanos = {id_: a for id_, a in suyos.items() if a is not None and _sirve(id_, a, revision)}
    que_no_se_repitan(sanos, revision)
    libros = [a for a in archivos if a.extension == ".xlsx"]
    filas = filas_de_verdad(libros, _EJEMPLO_A, _CLAVE_A, BANCO_A, revision)
    if filas is None:
        return ()
    lineas = _lineas_de_la_clave(filas, revision)
    revision.problema_de(
        f"está en la clave y su archivo no está en {BANCO_A}", lineas.keys() - suyos.keys()
    )
    revision.problema_de(
        f"su archivo está en {BANCO_A} y no está en la clave", suyos.keys() - lineas.keys()
    )
    leidas = (_cotizacion(id_, sanos[id_], lineas[id_], revision) for id_ in sanos if id_ in lineas)
    return tuple(una for una in leidas if una is not None)


def _sirve(id_: str, archivo: Archivo, revision: Revision) -> bool:
    if defecto := _defecto(archivo):
        revision.problema("", defecto, id_)
    return defecto is None


def _defecto(archivo: Archivo) -> str | None:
    """Por qué el archivo de una cotización no sirve, si no sirve. Solo lo que nadie podría leer, o
    lo que no debe salir del equipo: lo que el sistema no acepta (un PDF de seis páginas) es parte
    de lo que se mide, y no se pide cambiarlo."""
    if not archivo.datos.removeprefix(codecs.BOM_UTF8).strip():
        return "su archivo está vacío"
    match entrada.formato_por_firma(archivo.datos):
        case None if archivo.extension == ".txt":
            return None if _es_utf8(archivo.datos) else _NO_ES_UTF8
        case None:
            return (
                "su archivo no es un .txt, un PDF, un PNG ni un JPG; una foto .heic se guarda "
                "antes como .jpg"
            )
        case FormatoDelServicio.PDF:
            abre = _abre_el_pdf(archivo.datos)
            return None if abre else "su PDF no se abre; está dañado o tiene contraseña"
        case _:
            return _defecto_de_la_foto(archivo.datos)


_NO_ES_UTF8: Final = (
    "su texto no está en UTF-8; ábralo en el Bloc de notas y guárdelo con Guardar como, "
    "Codificación: UTF-8"
)


def _es_utf8(datos: bytes) -> bool:
    try:
        return "\0" not in datos.decode("utf-8")
    except UnicodeDecodeError:
        return False


def _abre_el_pdf(datos: bytes) -> bool:
    """Si lo abre PDFium, el lector de Chrome, sin pedir contraseña."""
    import pypdfium2

    try:
        documento = pypdfium2.PdfDocument(datos)
    except pypdfium2.PdfiumError:
        return False
    try:
        return len(documento) > 0
    finally:
        documento.close()


#: Dónde guarda el EXIF los datos del satélite, y entre ellos la latitud.
_GPS, _LATITUD = 0x8825, 2


def _defecto_de_la_foto(datos: bytes) -> str | None:
    from PIL import Image

    tope = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = None  # hay teléfonos con más puntos de los que Pillow admite
    try:
        with Image.open(io.BytesIO(datos)) as foto:
            gps = foto.getexif().get_ifd(_GPS)
            foto.load()
    except Exception:  # noqa: BLE001 (Pillow lanza tipos muy variados ante una imagen dañada)
        return "su imagen está dañada y no se abre"
    finally:
        Image.MAX_IMAGE_PIXELS = tope
    if _LATITUD in gps or b"GPSLatitude" in datos:  # en el EXIF o en el XMP
        return (
            "su foto dice dónde se tomó; en Windows se quita con clic derecho, Propiedades, "
            "Detalles, «Quitar propiedades e información personal»"
        )
    return None


def _lineas_de_la_clave(filas: Iterable[Fila], revision: Revision) -> dict[str, list[_Linea]]:
    """Las líneas de cada cotización según la clave. De una ilegible solo se lee que está: lo
    correcto es no proponer nada por ella (protocolo §3.4)."""
    lineas: dict[str, list[_Linea]] = {}
    for fila in filas:
        linea = leer_fila(fila, _DE_LA_LINEA, _CLAVE_A, revision)
        if not linea.get("ilegible"):
            linea |= leer_fila(fila, _DE_LA_VERDAD, _CLAVE_A, revision)
        if "cotizacion_id" in linea:
            lineas.setdefault(linea["cotizacion_id"], []).append(linea | {"fila": fila.numero})
    return lineas


def _cotizacion(
    id_: str, archivo: Archivo, lineas: Sequence[_Linea], revision: Revision
) -> Cotizacion | None:
    """La cotización con su archivo; `None` si una de sus líneas no se entiende o no cuadra."""
    formato, extension = _FORMATO_DE[entrada.formato_por_firma(archivo.datos)]
    if any(linea.get("formato", formato) != formato for linea in lineas):
        revision.problema("", "en la clave, su formato no es el de su archivo", id_)
    numeros = [linea["linea"] for linea in lineas if "linea" in linea]
    if len(numeros) == len(lineas) and sorted(numeros) != list(range(1, len(lineas) + 1)):
        revision.problema(
            "", "en la clave, sus líneas no van 1, 2, 3 sin repetir ni saltar ninguna", id_
        )
    if revision.problemas:
        return None
    en_orden = sorted(lineas, key=lambda linea: linea["linea"])
    return Cotizacion(id_, formato, f"{id_}{extension}", archivo.datos, en_orden)
