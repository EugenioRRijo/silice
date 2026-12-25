"""El banco A: cada cotización, con su archivo y lo que la clave dice de sus líneas."""

from __future__ import annotations

import codecs
import io
import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

import pypdfium2
from PIL import Image

from aplicacion.cifras import cifras_en
from aplicacion.plural import plural
from asistente.cotizaciones import entrada
from asistente.cotizaciones.servicio import Formato as FormatoDelServicio
from scripts.medicion_ia import Formato, leer_cifra
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD
from scripts.medicion_ia.entrega import valores
from scripts.medicion_ia.entrega.archivos import (
    BANCO_A,
    Archivo,
    avisar_de_los_que_sobran,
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
from scripts.medicion_ia.linea_base_cotizaciones import normalizado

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
#: La coma que se teclea en una hoja con punto decimal, como las de Google, separa los miles.
_CON_MILES: Final = (
    "tiene separador de miles; si su coma era decimal, la hoja cambió la cifra (0,850 queda como "
    "850): escríbala con un apóstrofo delante, como '0,850"
)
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
    cotizaciones = tuple(una for una in leidas if una is not None)
    avisar_de_los_que_sobran(archivos, _CODIGO_A, "A-001.txt", BANCO_A, revision)
    _avisar_de_las_cantidades(lineas, revision)
    for una in cotizaciones:
        _avisar_de_la_clave(una, revision)
    return cotizaciones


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
            return _defecto_del_pdf(archivo.datos)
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


_COMO_SE_QUITA: Final = (
    "en Windows se quita con clic derecho, Propiedades, Detalles, «Quitar propiedades e "
    "información personal»"
)


def _defecto_del_pdf(datos: bytes) -> str | None:
    """Se abre con PDFium, el lector de Chrome, que no abre uno con contraseña o sin páginas."""
    try:
        with closing(pypdfium2.PdfDocument(datos)) as documento:
            ubicado = any(_ubicadas(documento))
    except pypdfium2.PdfiumError:
        return "su PDF no se abre; está dañado o tiene contraseña"
    if ubicado:
        return (
            f"una foto de su PDF dice dónde se tomó; {_COMO_SE_QUITA}, y después se hace otra vez "
            "el PDF"
        )
    return None


def _ubicadas(documento: Any) -> Iterator[bool]:
    """De cada foto que el PDF guarda tal como llegó, si dice dónde se tomó. De las demás solo
    guarda los puntos, y las que Pillow no lee no son fotos."""
    for pagina in documento:
        for imagen in pagina.get_objects(filter=[pypdfium2.raw.FPDF_PAGEOBJ_IMAGE]):
            if imagen.get_filters(skip_simple=True):
                datos = bytes(imagen.get_data(decode_simple=True))
                with suppress(Exception):
                    yield _dice_donde(datos)


def _defecto_de_la_foto(datos: bytes) -> str | None:
    try:
        ubicada = _dice_donde(datos)
    except Exception:  # noqa: BLE001 (Pillow lanza tipos muy variados ante una imagen dañada)
        return "su imagen no se abre; está dañada o es demasiado grande"
    return f"su foto dice dónde se tomó; {_COMO_SE_QUITA}" if ubicada else None


#: Los puntos de una foto que se expanden para mirarla. Pillow no admite tantos, y hay teléfonos con
#: 200 millones.
MAXIMO_DE_PUNTOS: Final = 250_000_000
#: Dónde guarda el EXIF los datos del satélite, y entre ellos la latitud.
_GPS, _LATITUD = 0x8825, 2


def _dice_donde(datos: bytes) -> bool:
    """Si una foto trae la latitud, en su EXIF o en su XMP. Si no se abre, el error de Pillow."""
    antes = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAXIMO_DE_PUNTOS // 2  # se niega a partir del doble
    try:
        with Image.open(io.BytesIO(datos)) as foto:
            foto.load()
            gps = foto.getexif().get_ifd(_GPS)
            textos = str(foto.info)  # una PNG puede llevar el XMP comprimido
    finally:
        Image.MAX_IMAGE_PIXELS = antes
    return _LATITUD in gps or b"GPSLatitude" in datos or "GPSLatitude" in textos


def _lineas_de_la_clave(filas: Iterable[Fila], revision: Revision) -> dict[str, list[_Linea]]:
    """Las líneas de cada cotización según la clave. De una ilegible solo se lee que está: lo
    correcto es no proponer nada por ella (protocolo §3.4)."""
    lineas: dict[str, list[_Linea]] = {}
    for fila in filas:
        linea = leer_fila(fila, _DE_LA_LINEA, _CLAVE_A, revision)
        if not linea.get("ilegible"):
            linea |= leer_fila(fila, _DE_LA_VERDAD, _CLAVE_A, revision)
            for columna in _CIFRAS:
                if columna in fila.con_miles:
                    revision.aviso(_CLAVE_A, f"«{columna}» {_CON_MILES}", fila.numero)
        elif _es_cifra(fila.valores.get("precio")):
            revision.aviso(_CLAVE_A, "dice «ilegible» y trae un precio", fila.numero)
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
    if not all(_entera(linea) for linea in lineas):
        return None
    en_orden = sorted(lineas, key=lambda linea: linea["linea"])
    return Cotizacion(id_, formato, f"{id_}{extension}", archivo.datos, en_orden)


def _entera(linea: _Linea) -> bool:
    """Si de la línea se entendió todo lo que se le pide."""
    suyas = _DE_LA_LINEA.keys() if linea.get("ilegible") else _DE_LA_LINEA.keys() | CAMPOS_VERDAD
    return suyas <= linea.keys()


# --- los avisos -----------------------------------------------------------------------------------

#: Lo que pide la carta (protocolo, Anexo P.4): cotizaciones de cada formato y líneas de cada una.
_PEDIDAS: Final[Mapping[Formato, int]] = {
    Formato.TEXTO: 40,
    Formato.PDF: 10,
    Formato.IMAGEN: 10,
}
_LINEAS_PEDIDAS: Final = range(2, 7)
_CIFRAS: Final = ("precio", "tasa_declarada")
#: Lo que una cotización dice una vez para todas sus líneas.
_DE_TODA: Final = (
    "tasa_declarada", "fecha", "validez_dias", "proveedor", "iva_incluido", "flete_aparte",
)  # fmt: skip


def _avisar_de_las_cantidades(lineas: Mapping[str, Sequence[_Linea]], revision: Revision) -> None:
    de_cada = Counter(suyas[0].get("formato") for suyas in lineas.values())
    if any(de_cada[formato] != pedidas for formato, pedidas in _PEDIDAS.items()):
        en_texto = plural(de_cada[Formato.TEXTO], "cotización", "cotizaciones")
        revision.aviso(
            BANCO_A,
            f"trae {en_texto} en texto, {de_cada[Formato.PDF]} en PDF y {de_cada[Formato.IMAGEN]} "
            "en imagen; la carta pide 40, 10 y 10",
        )
    for id_, suyas in lineas.items():
        if len(suyas) not in _LINEAS_PEDIDAS:
            revision.aviso("", "su número de líneas no está entre 2 y 6", id_)


def _avisar_de_la_clave(una: Cotizacion, revision: Revision) -> None:
    """Lo que parece un descuido de la clave: en la medición contaría como un error del sistema. La
    métrica empareja cada línea por el nombre de su insumo."""
    texto = _texto_de(una)
    for linea in una.lineas:
        if texto is not None and not linea["ilegible"]:
            for columna in _lo_que_no_dice(texto, linea):
                revision.aviso(
                    _CLAVE_A,
                    f"«{columna}» no aparece en el texto de su cotización",
                    linea["fila"],
                )
    for columna in _DE_TODA:
        if len({linea[columna] for linea in una.verdad}) > 1:
            revision.aviso("", f"en la clave, «{columna}» no es igual en todas sus líneas", una.id)


def _texto_de(una: Cotizacion) -> str | None:
    """El de un `.txt` o la capa de texto de un PDF; `None` si no se puede leer sin la IA."""
    if una.formato is Formato.TEXTO:
        return una.datos.decode("utf-8-sig")
    try:
        return entrada.documento_de_archivo(una.datos).texto
    except entrada.ArchivoNoAdmitido:
        return None


def _lo_que_no_dice(texto: str, linea: _Linea) -> Iterator[str]:
    """Las columnas de la línea que no están en el texto de su cotización. El insumo tiene que estar
    palabra por palabra, que es como lo empareja la métrica."""
    palabras, cifras = normalizado(texto), _cifras_de(texto)
    if f" {normalizado(linea['insumo'])} " not in f" {palabras} ":
        yield "insumo"
    for columna in ("unidad", "proveedor"):
        if _pegado(normalizado(linea[columna] or "")) not in _pegado(palabras):
            yield columna
    for columna in _CIFRAS:
        cifra = leer_cifra(linea[columna])  # `None` si está vacía o dice «BCV»
        if cifra is not None and cifra not in cifras:
            yield columna


def _pegado(texto: str) -> str:
    return texto.replace(" ", "")


def _cifras_de(texto: str) -> set[Decimal]:
    """Las cifras del texto en cualquiera de sus lecturas: «1,250» es 1,25 y también 1250. Cómo se
    escribe una cifra es lo que se examina, y el aviso no puede empujar a cambiarlo."""
    sin_espacios = re.sub(r"(?<=\d)\s(?=\d{3}(?!\d))", "", texto)
    lecturas = (texto, sin_espacios, texto.replace(",", ""), texto.replace(".", ","))
    return {cifra for una in lecturas for cifra in cifras_en(una, con_punto_decimal=False)}


def _es_cifra(valor: object) -> bool:
    with suppress(ValueError):
        return bool(valores.cifra(valor))
    return False
