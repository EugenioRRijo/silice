"""La clave A, comparada con el texto de cada cotización.

Lo que la clave dice mal contaría en la medición como un error del sistema, y si es el precio, la
moneda o la tasa, como uno peligroso. Aquí se busca lo que parece un descuido de quien la escribió,
con las reglas de la carta. Nada de esto mira lo que respondería el sistema ni su línea base: quien
arma los bancos no puede verlo antes del sello (protocolo §2).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from decimal import Decimal
from typing import Final

from aplicacion.cifras import cifras_en
from asistente.cotizaciones import entrada
from asistente.cotizaciones.esquema import Moneda
from asistente.cotizaciones.monedas import monedas_en
from scripts.medicion_ia import MESES, Formato, leer_cifra
from scripts.medicion_ia.entrega.banco_a import CLAVE_A, Cotizacion, Linea
from scripts.medicion_ia.entrega.revision import Revision
from scripts.medicion_ia.linea_base_cotizaciones import normalizado

__all__ = ["contrastar"]

_SIN_COMPARAR: Final = (
    "este programa no puede leer su texto ni compararlo con la clave; repase otra vez sus líneas, "
    "una por una: el insumo, el precio, la moneda y la tasa"
)
_OTRA_TASA: Final = (
    "«tasa_declarada» no es la que dice el texto de su cotización: va la cifra, si la escribe; "
    "BCV, si solo lo nombra; y vacía, si no dice ninguna de las dos"
)
#: Lo que una cotización dice una vez para todas sus líneas.
_DE_TODA: Final = (
    "tasa_declarada", "fecha", "validez_dias", "proveedor", "iva_incluido", "flete_aparte",
)  # fmt: skip


def contrastar(una: Cotizacion, revision: Revision) -> None:
    """Anota como avisos lo que parece un descuido en la clave de `una`."""
    texto = _texto_de(una)
    if texto is None:
        revision.aviso("", _SIN_COMPARAR, una.id)
    else:
        for linea in una.legibles:
            for aviso in _lo_que_no_cuadra(texto, linea, una.legibles):
                revision.aviso(CLAVE_A, aviso, linea["fila"])
    for columna in _las_de_toda(texto, una.legibles):
        if len({linea[columna] for linea in una.legibles}) > 1:
            revision.aviso("", f"en la clave, «{columna}» no es igual en todas sus líneas", una.id)
    if len({normalizado(linea["insumo"]) for linea in una.legibles}) < len(una.legibles):
        revision.aviso(
            "",
            "en la clave, tiene líneas del mismo insumo; van en el orden en que las trae la "
            "cotización",
            una.id,
        )


def _texto_de(una: Cotizacion) -> str | None:
    """El de un `.txt` o la capa de texto de un PDF; `None` si no se puede leer sin la IA."""
    if una.formato is Formato.TEXTO:
        return una.datos.decode("utf-8-sig")
    try:
        return entrada.documento_de_archivo(una.datos).texto
    except entrada.ArchivoNoAdmitido:
        return None


def _las_de_toda(texto: str | None, legibles: Sequence[Linea]) -> tuple[str, ...]:
    """Las columnas que tienen que ser iguales en todas las líneas. La moneda, salvo que el texto
    marque la de cada una junto a su precio: una cotización puede mezclarlas."""
    if texto is not None and all(
        _marcadas_junto_al_precio(texto, linea) == {linea["moneda"]} for linea in legibles
    ):
        return _DE_TODA
    return "moneda", *_DE_TODA


def _lo_que_no_cuadra(texto: str, linea: Linea, legibles: Sequence[Linea]) -> Iterator[str]:
    """Lo que la línea dice y el texto de su cotización, no. El insumo tiene que estar palabra por
    palabra, que es como lo empareja la métrica; la unidad y el proveedor, aunque vayan pegados."""
    if not _nombra(texto, linea["insumo"]):
        yield _no_aparece("insumo")
    for columna in ("unidad", "proveedor"):
        if _pegado(linea[columna] or "") not in _pegado(texto):
            yield _no_aparece(columna)
    if leer_cifra(linea["precio"]) not in _cifras_de(texto):
        yield _no_aparece("precio")
    elif _esta_cruzado(texto, linea, legibles):
        yield "«precio» está en el renglón de otro insumo de su cotización"
    if (marcadas := _monedas_de(texto, linea)) and linea["moneda"] not in marcadas:
        yield "«moneda» no es la que marca el texto de su cotización"
    if not _es_su_tasa(texto, linea["tasa_declarada"], legibles):
        yield _OTRA_TASA


def _no_aparece(columna: str) -> str:
    return f"«{columna}» no aparece en el texto de su cotización"


def _nombra(texto: str, insumo: str) -> bool:
    return f" {normalizado(insumo)} " in f" {normalizado(texto)} "


def _pegado(texto: str) -> str:
    return normalizado(texto).replace(" ", "")


def _cifras_de(texto: str) -> set[Decimal]:
    """Las cifras del texto en cualquiera de sus lecturas: «1,250» es 1,25 y también 1250. Cómo se
    escribe una cifra es lo que se examina, y el aviso no puede empujar a cambiarlo."""
    sin_espacios = re.sub(r"(?<=\d)\s(?=\d{3}(?!\d))", "", texto)
    lecturas = (texto, sin_espacios, texto.replace(",", ""), texto.replace(".", ","))
    return {cifra for una in lecturas for cifra in cifras_en(una, con_punto_decimal=False)}


# --- el precio y su moneda ------------------------------------------------------------------------


def _renglones_con(texto: str, linea: Linea) -> list[str]:
    """Los renglones donde está el precio de la línea."""
    precio = leer_cifra(linea["precio"])
    return [renglon for renglon in texto.splitlines() if precio in _cifras_de(renglon)]


def _esta_cruzado(texto: str, linea: Linea, legibles: Sequence[Linea]) -> bool:
    """Si el precio de la línea no está en el renglón de su insumo y sí en el de otro."""
    con_su_precio = _renglones_con(texto, linea)
    if any(_nombra(renglon, linea["insumo"]) for renglon in con_su_precio):
        return False
    en_un_renglon = any(_nombra(renglon, linea["insumo"]) for renglon in texto.splitlines())
    return en_un_renglon and any(
        _nombra(renglon, otra["insumo"]) for renglon in con_su_precio for otra in legibles
    )


#: Las marcas que una persona entiende y que no están en la tabla del sistema (`monedas.MARCAS`).
_OTRAS_MARCAS: Final[Mapping[Moneda, re.Pattern[str]]] = {
    "USD": re.compile(r"(?<![^\W\d_])(?i:dls|dlls|ref)(?![^\W\d_])"),
    "Bs": re.compile(r"(?<![^\W\d_])(?:VES|(?i:bs[dfs]))(?![^\W\d_])"),
}
#: Puede decir en qué van los precios o solo cómo se puede pagar.
_DIVISAS: Final = re.compile(r"\bdivisas?\b", re.IGNORECASE)


def _marcadas_en(renglones: Iterable[str]) -> frozenset[Moneda]:
    texto = "\n".join(renglones)
    return monedas_en(texto) | {m for m, marca in _OTRAS_MARCAS.items() if marca.search(texto)}


def _marcadas_junto_al_precio(texto: str, linea: Linea) -> frozenset[Moneda]:
    """Las del renglón que trae el precio y nombra el insumo; si no marca ninguna, las de todos los
    que traen el precio: el nombre puede llevar una medida igual («42,5 kg»)."""
    con_su_precio = _renglones_con(texto, linea)
    suyos = [renglon for renglon in con_su_precio if _nombra(renglon, linea["insumo"])]
    return _marcadas_en(suyos) or _marcadas_en(con_su_precio)


def _monedas_de(texto: str, linea: Linea) -> frozenset[Moneda]:
    """Las que marca el renglón del precio. Si no marca ninguna, las que marca el resto del texto,
    y solo en último lugar las que van con la tasa, que suele nombrar las dos. Ninguna, si el texto
    habla de divisas: no se sabe."""
    renglones = texto.splitlines()
    sin_la_tasa = [renglon for renglon in renglones if not _LA_TASA.search(renglon)]
    if marcadas := _marcadas_junto_al_precio(texto, linea):
        return marcadas
    if _DIVISAS.search(texto):
        return frozenset()
    return _marcadas_en(sin_la_tasa) or _marcadas_en(renglones)


# --- la tasa --------------------------------------------------------------------------------------

_BCV: Final = r"bcv|\bb\. ?c\. ?v\b|\bbanco central\b"
_EL_BCV: Final = re.compile(_BCV, re.IGNORECASE)
#: «Sujetos a cambio sin previo aviso» no la nombra.
_LA_TASA: Final = re.compile(rf"{_BCV}|\btasas?\b|\b(?:tipo de|al) cambio\b", re.IGNORECASE)
_MES: Final = "|".join(f"{mes[:3]}(?:{mes[3:]})?" for mes in MESES)
#: Lo que sigue a una cifra que no es la tasa: es un porcentaje, una hora o el día de una fecha.
_DE_OTRA_COSA: Final = (
    r"\s*(?:%|por ciento\b|[ap]\.?\s?m\b|h(?:oras?|rs?)?\b|de la (?:ma[ñn]ana|tarde|noche)\b"
    rf"|(?:de )?(?:{_MES})\b)"
)
#: Una cifra entera o con decimales, y si es de otra cosa.
_ESCRITA: Final = re.compile(rf"(\d[\d.,]*+)({_DE_OTRA_COSA})?", re.IGNORECASE)
#: Una cifra entera pegada al nombre de la tasa: «BCV 40», «al cambio de Bs. 40».
_ENTERA_PEGADA: Final = re.compile(
    r"[\s:=(]*(?:(?:de|de hoy|del d[ií]a)[\s:=(]+)?(?:bs\.?s?\.?\s*)?(\d++)"
    rf"(?![.,/:-]+\d|{_DE_OTRA_COSA})",
    re.IGNORECASE,
)


def _es_su_tasa(texto: str, tasa: str | None, legibles: Sequence[Linea]) -> bool:
    """La regla de la carta: la cifra, si la cotización la escribe; «BCV», si solo lo nombra; y
    nada, si no dice ninguna de las dos."""
    cifra = leer_cifra(tasa)
    if cifra is not None:
        return cifra in _cifras_de(texto)
    ya_dichas = {leer_cifra(linea["precio"]) for linea in legibles}
    ya_dichas |= {una for linea in legibles for una in _cifras_de(linea["insumo"])}
    if any(lecturas.isdisjoint(ya_dichas) for lecturas in _tasas_escritas(texto)):
        return False
    return (tasa is not None) == bool(_EL_BCV.search(texto))


def _tasas_escritas(texto: str) -> Iterator[set[Decimal]]:
    """Las cifras que siguen al nombre de la tasa en su renglón y pueden ser ella: la entera que va
    pegada y las que tienen decimales; cada una, en todas sus lecturas."""
    for renglon in texto.splitlines():
        nombres = [nombre.end() for nombre in _LA_TASA.finditer(renglon)]
        for donde in nombres:
            if pegada := _ENTERA_PEGADA.match(renglon, donde):
                yield {Decimal(pegada[1])}
        for escrita, de_otra_cosa in _ESCRITA.findall(renglon, nombres[0]) if nombres else ():
            lecturas = _cifras_de(escrita)
            if not de_otra_cosa and any(cifra != cifra.to_integral_value() for cifra in lecturas):
                yield lecturas
