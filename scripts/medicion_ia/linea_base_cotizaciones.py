"""Línea base por reglas de la capacidad A (C3): leer una cotización de proveedor sin IA.

Es la alternativa contra la que se mide la IA (diseño de la cadena con IA, §7 B, fila C3): lo que
escribiría una persona razonable con expresiones regulares y palabras clave. No está afinada contra
el banco: sus reglas están escritas a partir de cómo se cotiza en el oficio, y el banco puede traer
escrituras que no prevén (eso es justo lo que se mide).

Qué hace y qué no:

- **Solo lee texto.** Un PDF o una imagen no los lee una regla: `ExtractorPorReglas` devuelve la
  cotización sin propuestas y lo declara en `motivo` (la medición la cuenta como no leída).
- **Las cifras se leen con `cifra_escrita`** (coma decimal, punto de miles: la regla única de
  Sílice). Una cifra que no sigue la regla («1,250.00», «22.50») se descarta: la línea queda con
  `precio` en `None`, nunca con un número adivinado. Lo mismo con una tasa ilegible.
- **Una línea de insumo** es una línea con una cifra junto a una marca de moneda («$», «USD», «Bs»,
  «Bs.S»). Si la cotización declara la moneda una sola vez («Precios en USD»), también lo es la que
  termina en una cifra suelta, salvo que hable de la tasa, la validez, el IVA o el flete.
- **La moneda, la tasa, la fecha, la validez, el IVA y el flete** se buscan en toda la cotización
  y valen para cada línea. El proveedor es quien escribe la línea en un chat de WhatsApp, o el que
  dice «Proveedor:» o firma «Atte.».
- **Cada propuesta trae su `fragmento`**: la línea de la cotización de donde salió (diseño §4,
  regla 2). La cifra propuesta está escrita en él.

`exactitud_por_campo` es la métrica (aciertos y total por campo), con las líneas emparejadas por
insumo normalizado. No llama a ninguna IA.

**La exactitud sobre el banco de `banco_cotizaciones.py` es una COTA OPTIMISTA** de lo que rinden
estas reglas: el mismo autor escribió el generador y las reglas, así que el banco trae sobre todo
escrituras que las reglas ya prevén. La cifra oficial sale del banco sembrado a ciegas que fija el
protocolo de evaluación (E0-02).
"""

from __future__ import annotations

import re
import sys
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from aplicacion.cifras import BLANCOS, texto_de_cifra  # noqa: E402
from scripts.medicion_ia import MESES, Extraccion, Formato, leer_cifra  # noqa: E402
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD  # noqa: E402

__all__ = [
    "CAMPOS",
    "MOTIVO_NO_ES_UTF8",
    "MOTIVO_NO_LEE",
    "Extraccion",
    "ExtractorPorReglas",
    "aciertos_por_linea",
    "exactitud_por_campo",
    "extraer_por_reglas",
    "lineas_sobrantes",
    "normalizado",
]

#: Los campos que se miden, en el orden de la verdad del banco.
CAMPOS = CAMPOS_VERDAD
#: Lo que declara la línea base ante un texto que no está en UTF-8 (no se adivina la codificación).
MOTIVO_NO_ES_UTF8 = "el texto no está en UTF-8: la línea base no adivina su codificación"
#: Lo que declara la línea base ante un PDF o una imagen.
MOTIVO_NO_LEE = (
    "una regla no lee un PDF ni una imagen: la línea base deja la cotización sin propuestas"
)

# --- el léxico de las reglas ---------------------------------------------------------------------

_NUM = r"[0-9][0-9.,]*[0-9]|[0-9]"
_USD = r"US\$|\$|(?<![A-Za-z])USD(?![A-Za-z])|(?<![A-Za-z])d[oó]lares"
_BS = r"(?<![A-Za-z])(?:Bs\.?\s?S\.?|Bs\.?|bol[ií]vares)"
_MONEDA = rf"(?:{_USD}|{_BS})"
_ES_USD = re.compile(rf"^(?:{_USD})$", re.I)

#: Una cifra con la moneda delante («$ 22,50», «Bs.S 455,00») o detrás («22,50 USD», «1,41$»).
_PRECIO_DELANTE = re.compile(rf"(?P<mon>{_MONEDA})\s*(?P<num>{_NUM})(?![0-9])", re.I)
_PRECIO_DETRAS = re.compile(
    rf"(?<![0-9A-Za-z/\-.,])(?P<num>{_NUM})\s*(?P<mon>{_MONEDA})(?![A-Za-z])", re.I
)
#: Una cifra suelta: no es parte de «3/4"», «36"», «RC-250» ni de «m3».
_CIFRA_SUELTA = re.compile(rf"(?<![0-9A-Za-z/\-.,\"”])(?P<num>{_NUM})(?![0-9A-Za-z/\"”%])")

#: Las unidades como se escriben en una cotización, con su forma canónica.
_UNIDADES: dict[str, tuple[str, ...]] = {
    "m3": ("m3", "m³", "mts3", "metro cúbico", "metros cúbicos", "metro cubico"),
    "m2": ("m2", "m²", "metro cuadrado", "metros cuadrados"),
    "ml": ("ml", "metro lineal", "metros lineales"),
    "kg": ("kg", "kgs", "kilo", "kilos", "kilogramo"),
    "t": ("t", "ton", "tonelada", "toneladas"),
    "l": ("l", "lt", "lts", "litro", "litros"),
    "saco": ("saco", "sacos"),
    "galón": ("galón", "galon", "gal", "galones"),
    "día": ("día", "dia", "días"),
    "unidad": ("und", "unidad", "c/u"),
}
_CANONICA = {escrita: canonica for canonica, v in _UNIDADES.items() for escrita in v}
_UNIDAD = "|".join(re.escape(u) for u in sorted(_CANONICA, key=len, reverse=True))
_UNIDAD_DESPUES = re.compile(
    rf"^\s*(?:el|la|los|las|x|por|/|c/)?\s*(?P<u>{_UNIDAD})(?![0-9a-záéíóúñ])", re.I
)
_UNIDAD_ENTRE_PARENTESIS = re.compile(rf"\s*\(\s*(?P<u>{_UNIDAD})\s*\)\s*$", re.I)
_UNIDAD_AL_FINAL = re.compile(rf"\s+(?:x\s+|por\s+)?(?P<u>{_UNIDAD})$", re.I)

_VINETA = re.compile(r"^\s*(?:[-•*·>]+|[0-9]{1,2}[).])\s*")
_SEPARADOR_FINAL = re.compile(r"[\s:=.…–\-]+$")
_CONECTOR_FINAL = re.compile(r"\s+(?:a|en|@|=)$", re.I)

#: Encabezados de un chat exportado: Android («14/11/2026, 9:32 a. m. - Nombre: ») e iOS
#: («[14/11/26, 09:32] Nombre: »).
_WHATSAPP = (
    re.compile(
        r"^(?P<d>[0-9]{1,2})/(?P<m>[0-9]{1,2})/(?P<a>[0-9]{2,4}),\s*[0-9]{1,2}:[0-9]{2}"
        r"(?:\s*[ap]\.\s?m\.)?\s*-\s*(?P<quien>[^:]+):\s?(?P<msg>.*)$",
        re.I,
    ),
    re.compile(
        r"^\[(?P<d>[0-9]{1,2})/(?P<m>[0-9]{1,2})/(?P<a>[0-9]{2,4}),\s*[0-9]{1,2}:[0-9]{2}"
        r"(?::[0-9]{2})?\]\s*(?P<quien>[^:]+):\s?(?P<msg>.*)$"
    ),
)
_FECHA_NUMERICA = re.compile(r"\b([0-9]{1,2})[/-]([0-9]{1,2})[/-]([0-9]{4}|[0-9]{2})\b")
_FECHA_ESCRITA = re.compile(
    rf"\b([0-9]{{1,2}})\s+de\s+({'|'.join(MESES)})\s+(?:de\s+)?([0-9]{{4}})\b", re.I
)
_PROVEEDOR = re.compile(r"^\s*proveedor\s*:\s*(?P<p>.+?)\s*$", re.I | re.M)
_FIRMA = re.compile(r"^\s*(?:atte\.?|atentamente,?)\s+(?P<p>.+?)\s*$", re.I | re.M)

_MONEDA_GLOBAL = re.compile(
    r"\b(?:precios?|montos?)\s+(?:expresados\s+)?en\s+(?P<m>d[oó]lares|usd|\$|bol[ií]vares|bs)",
    re.I,
)
_TASA_CIFRA = re.compile(rf"\btasa\b\s*:?\s*(?:(?:del\s+)?bcv\s+)?(?:de\s+)?(?P<num>{_NUM})", re.I)
_TASA_BCV = re.compile(r"\bbcv\b", re.I)
_CONDICION = re.compile(r"\b(?:tasa|bcv|v[aá]lid\w*|validez|iva|flete|horas)\b", re.I)

_VALIDEZ = (
    re.compile(r"v[aá]lid[oa]s?\s+(?:por\s+)?(?P<n>[0-9]+)\s*(?P<u>d[ií]as?|horas?)", re.I),
    re.compile(r"validez\s*:?\s*(?:de\s+)?(?P<n>[0-9]+)\s*(?P<u>d[ií]as?|horas?)", re.I),
)
_SIN_IVA = re.compile(
    r"(?:\+|\bm[aá]s)\s*(?:el\s+)?iva\b|no\s+incluye\s+(?:el\s+)?iva\b|\bsin\s+iva\b"
    r"|\biva\s+(?:aparte|no\s+incluido)",
    re.I,
)
_CON_IVA = re.compile(r"\biva\s+incluido|\bincluye\s+(?:el\s+)?iva\b|\bcon\s+iva\b", re.I)
_FLETE_APARTE = re.compile(
    r"flete\s+(?:va\s+)?aparte|flete\s+no\s+incluido|no\s+incluye\s+(?:el\s+)?flete"
    r"|flete\s+por\s+separado|\+\s*flete",
    re.I,
)
_FLETE_INCLUIDO = re.compile(
    r"flete\s+incluido|\bincluye\s+(?:el\s+)?flete|puesto\s+en\s+obra", re.I
)


# --- lo que vale para toda la cotización ----------------------------------------------------------


def _fecha(d: str, m: str, a: str) -> str | None:
    anio = int(a) + (2000 if len(a) == 2 else 0)
    try:
        return date(anio, int(m), int(d)).isoformat()
    except ValueError:
        return None


def _fecha_del_texto(texto: str) -> str | None:
    if (hallada := _FECHA_NUMERICA.search(texto)) is not None:
        return _fecha(*hallada.groups())
    if (hallada := _FECHA_ESCRITA.search(texto)) is not None:
        dia, mes, anio = hallada.groups()
        return _fecha(dia, str(MESES.index(mes.lower()) + 1), anio)
    return None


def _cifra_propuesta(escrita: str) -> str | None:
    """La cifra como se propone («1.250»), o `None` si no sigue la regla: no se adivina."""
    cifra = leer_cifra(escrita)
    return None if cifra is None else texto_de_cifra(cifra)


def _tasa(texto: str) -> str | None:
    if (hallada := _TASA_CIFRA.search(texto)) is not None:
        return _cifra_propuesta(hallada["num"])
    return "BCV" if _TASA_BCV.search(texto) else None


def _validez(texto: str) -> int | None:
    for patron in _VALIDEZ:
        if (hallada := patron.search(texto)) is not None:
            n = int(hallada["n"])
            if hallada["u"].lower().startswith("hora"):
                return n // 24 if n % 24 == 0 else None
            return n
    return None


def _iva(texto: str) -> bool | None:
    if _SIN_IVA.search(texto):
        return False
    return True if _CON_IVA.search(texto) else None


def _flete_aparte(texto: str) -> bool | None:
    if _FLETE_APARTE.search(texto):
        return True
    return False if _FLETE_INCLUIDO.search(texto) else None


def _moneda(marca: str) -> str:
    return "USD" if _ES_USD.match(marca.strip()) else "Bs"


@dataclass(frozen=True)
class _Mensaje:
    fragmento: str
    quien: str | None
    texto: str
    fecha: str | None


def _mensajes(texto: str) -> list[_Mensaje]:
    """Cada línea de la cotización, sin el encabezado del chat si lo tiene."""
    salida = []
    for cruda in texto.splitlines():
        linea = cruda.strip(BLANCOS)
        for patron in _WHATSAPP:
            if (chat := patron.match(linea)) is not None:
                fecha = _fecha(chat["d"], chat["m"], chat["a"])
                salida.append(_Mensaje(linea, chat["quien"].strip(), chat["msg"], fecha))
                break
        else:
            salida.append(_Mensaje(linea, None, linea, None))
    return salida


# --- una línea de insumo -------------------------------------------------------------------------


def _precio_marcado(texto: str) -> re.Match[str] | None:
    hallados = [m for p in (_PRECIO_DELANTE, _PRECIO_DETRAS) if (m := p.search(texto))]
    return min(hallados, key=lambda m: m.start()) if hallados else None


def _insumo_y_unidad(antes: str) -> tuple[str, str | None]:
    insumo = _VINETA.sub("", antes)
    insumo = _CONECTOR_FINAL.sub("", _SEPARADOR_FINAL.sub("", insumo))
    unidad = None
    for patron in (_UNIDAD_ENTRE_PARENTESIS, _UNIDAD_AL_FINAL):
        if (hallada := patron.search(insumo)) is not None:
            unidad = _CANONICA[hallada["u"].lower()]
            insumo = insumo[: hallada.start()]
            break
    insumo = _CONECTOR_FINAL.sub("", _SEPARADOR_FINAL.sub("", insumo))
    return " ".join(insumo.split()), unidad


@dataclass(frozen=True)
class _Contexto:
    """Lo que vale para todas las líneas de una cotización."""

    comunes: dict
    moneda_global: str | None
    proveedor: str | None


def _contexto(texto: str, mensajes: Sequence[_Mensaje]) -> _Contexto:
    declarada = _MONEDA_GLOBAL.search(texto)
    proveedor = next(
        (h["p"] for p in (_PROVEEDOR, _FIRMA) if (h := p.search(texto)) is not None), None
    )
    comunes = {
        "tasa_declarada": _tasa(texto),
        "fecha": next((m.fecha for m in mensajes if m.fecha), None) or _fecha_del_texto(texto),
        "validez_dias": _validez(texto),
        "iva_incluido": _iva(texto),
        "flete_aparte": _flete_aparte(texto),
    }
    return _Contexto(comunes, _moneda(declarada["m"]) if declarada else None, proveedor)


def _precio_de(cuerpo: str, moneda_global: str | None) -> tuple[re.Match[str], str] | None:
    """La cifra del precio y su moneda: la que va junto a una marca de moneda o, si la cotización
    declara la moneda una vez, la última cifra suelta de una línea que no es una condición."""
    if _TASA_CIFRA.search(cuerpo):
        return None  # la línea de la tasa no es un insumo
    if (marcado := _precio_marcado(cuerpo)) is not None:
        return marcado, _moneda(marcado["mon"])
    if moneda_global is None or _CONDICION.search(cuerpo):
        return None
    sueltas = list(_CIFRA_SUELTA.finditer(cuerpo))
    return (sueltas[-1], moneda_global) if sueltas else None


def _propuesta(mensaje: _Mensaje, contexto: _Contexto) -> dict | None:
    """La propuesta de una línea de la cotización, o `None` si la línea no es un insumo."""
    cuerpo = mensaje.texto
    if (hallado := _precio_de(cuerpo, contexto.moneda_global)) is None:
        return None
    precio, moneda = hallado
    insumo, unidad = _insumo_y_unidad(cuerpo[: precio.start()])
    if not insumo:
        return None
    if (despues := _UNIDAD_DESPUES.match(cuerpo[precio.end() :])) is not None:
        unidad = _CANONICA[despues["u"].lower()]
    propuesta = {
        "insumo": insumo,
        "unidad": unidad,
        "precio": _cifra_propuesta(precio["num"]),
        "moneda": moneda,
        "proveedor": mensaje.quien or contexto.proveedor,
        **contexto.comunes,
    }
    return {**{campo: propuesta[campo] for campo in CAMPOS}, "fragmento": mensaje.fragmento}


def extraer_por_reglas(texto: str) -> list[dict]:
    """Las líneas de una cotización en TEXTO, leídas con reglas: una por insumo, con los diez
    campos de la verdad (`CAMPOS`) y su `fragmento`. Lo que no se puede leer queda en `None`."""
    texto = texto.replace("\ufeff", "")
    mensajes = _mensajes(texto)
    contexto = _contexto(texto, mensajes)
    propuestas = (_propuesta(mensaje, contexto) for mensaje in mensajes)
    return [propuesta for propuesta in propuestas if propuesta is not None]


# --- el extractor que usa la medición ------------------------------------------------------------


class ExtractorPorReglas:
    """La línea base (cumple `scripts.medicion_ia.Extractor`): `extraer_por_reglas` sobre el texto
    en UTF-8; un PDF, una imagen o un texto en otra codificación se declaran no leídos."""

    nombre = "reglas"
    formatos = frozenset({Formato.TEXTO})

    def extraer(self, ruta: Path, formato: Formato) -> Extraccion:
        if formato not in self.formatos:
            return Extraccion([], leida=False, motivo=MOTIVO_NO_LEE)
        try:
            texto = Path(ruta).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            return Extraccion([], leida=False, motivo=MOTIVO_NO_ES_UTF8)
        return Extraccion(extraer_por_reglas(texto))


# --- la métrica ----------------------------------------------------------------------------------


def normalizado(valor: object) -> str:
    """Minúsculas, sin acentos y sin signos: «Emulsión asfáltica RC-250» = «emulsion asfaltica rc
    250». El de ordinal es un signo como el de grado («Nº 1» = «N° 1»): NFKD lo haría una «o»."""
    plano = unicodedata.normalize("NFKD", str(valor).replace("º", "°"))
    plano = "".join(c for c in plano if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^0-9a-zñ]+", " ", plano).split())


def _tasa_normal(valor: object) -> object:
    if valor is None:
        return None
    cifra = leer_cifra(valor)
    return cifra if cifra is not None else normalizado(valor)


def _texto_igual(propuesto: object, verdadero: object) -> bool:
    if propuesto is None or verdadero is None:
        return propuesto is verdadero
    return normalizado(propuesto) == normalizado(verdadero)


def _acierta(campo: str, propuesto: object, verdadero: object) -> bool:
    if campo == "insumo":
        return True  # la pareja se formó por el insumo
    if campo == "precio":
        cifra = leer_cifra(propuesto)
        return cifra is not None and cifra == leer_cifra(verdadero)
    if campo == "tasa_declarada":
        return _tasa_normal(propuesto) == _tasa_normal(verdadero)
    if campo in {"unidad", "moneda", "proveedor"}:
        return _texto_igual(propuesto, verdadero)
    if campo in {"iva_incluido", "flete_aparte"}:
        return propuesto is verdadero
    return propuesto == verdadero and type(propuesto) is type(verdadero)


def _emparejar(
    propuestas: Sequence[Mapping], verdad: Sequence[Mapping]
) -> list[tuple[Mapping, Mapping | None]]:
    """Cada línea de la verdad con la PRIMERA propuesta libre del mismo insumo normalizado."""
    libres = list(range(len(propuestas)))
    parejas: list[tuple[Mapping, Mapping | None]] = []
    for linea in verdad:
        clave = normalizado(linea["insumo"])
        elegida = next(
            (i for i in libres if propuestas[i].get("insumo")
             and normalizado(propuestas[i]["insumo"]) == clave),
            None,
        )  # fmt: skip
        if elegida is not None:
            libres.remove(elegida)
        parejas.append((linea, None if elegida is None else propuestas[elegida]))
    return parejas


def exactitud_por_campo(
    propuestas: Sequence[Mapping], verdad: Sequence[Mapping]
) -> dict[str, tuple[int, int]]:
    """(aciertos, total) por campo de una cotización. El total es el número de líneas de la
    verdad; una línea sin propuesta del mismo insumo falla en todos sus campos, y una propuesta
    sobrante no suma al total (se cuenta con `lineas_sobrantes`). Los precios y las tasas se
    comparan como cifras leídas con `cifra_escrita` («1.250,00» = «1250»; «1,250.00» no se lee);
    el insumo, la unidad, la moneda y el proveedor, normalizados; lo demás, igual."""
    lineas = aciertos_por_linea(propuestas, verdad)
    return {
        campo: (sum(1 for linea in lineas if linea is not None and linea[campo]), len(lineas))
        for campo in CAMPOS
    }


def aciertos_por_linea(
    propuestas: Sequence[Mapping], verdad: Sequence[Mapping]
) -> list[dict[str, bool] | None]:
    """Por cada línea de la verdad, en su orden: `None` si ninguna propuesta se le empareja; si
    no, qué campos acertó. Es la base de `exactitud_por_campo` y de la estabilidad pass^k, que
    necesita saber QUÉ línea acertó en cada corrida."""
    return [
        None if p is None else {campo: _acierta(campo, p.get(campo), v[campo]) for campo in CAMPOS}
        for v, p in _emparejar(propuestas, verdad)
    ]


def lineas_sobrantes(propuestas: Sequence[Mapping], verdad: Sequence[Mapping]) -> int:
    """Las propuestas que no se emparejaron con ninguna línea de la verdad."""
    emparejadas = sum(1 for _, p in _emparejar(propuestas, verdad) if p is not None)
    return len(propuestas) - emparejadas
