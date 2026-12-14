"""El validador puro de la lectura de una cotización (capacidad A, especificación §3.6, RF-227).

`validar_lectura` no escribe ni llama a la red. La envoltura se valida entera (capa 0): si no es
una sola llamada a `leer_cotizacion` que cumple `LecturaDeCotizacion`, toda la lectura es un
`Rechazo`. Después cada línea pasa sus capas en orden, y el primer rechazo gana:

1. cumple `LineaDeCotizacion`, ya sin los blancos de los extremos de sus textos;
2. cada fragmento citado está literalmente en el texto fuente, después de juntar los blancos y de
   quitar los caracteres invisibles, dentro de un solo renglón y sin cortar una cifra; el del
   precio y el de la tasa traen además una palabra que diga de qué es la cifra;
3. el precio, leído con `cifra_escrita`, está entre las cifras de su fragmento (`cifras_en`);
4. la moneda está marcada en el fragmento o, si este no marca ninguna, en `fragmento_moneda`;
5. con `tasa_declarada`, su cifra está en `fragmento_tasa` o en el fragmento;
6. la línea no repite a otra ya válida.

Una línea mala no tumba a las demás. Las cifras de una cita las lee `cifras_en`, la regla única de
`aplicacion/cifras.py`; aquí solo se decide qué tramo del texto se le pasa.

**Miles con espacio** (revisión de T1, §3.6). En «1 250,00» el rastreo de `cifras_en` encuentra 1 y
250,00. Para que un precio de 1 o de 250 no pase por la capa 3, un tramo con la forma de los miles
separados (de 1 a 3 cifras y después grupos de 3 separados por un blanco o un apóstrofo, «1 250,00»,
«1'250,00» o «12 345 678») no aporta ninguna cifra a la cita, y una cita no puede empezar ni acabar
dentro de él. Así la línea se rechaza y se teclea. Un código seguido del precio («RC-250 1,41») no
tiene esa forma y pasa. Los blancos de un salto de línea no unen grupos: una línea que acaba en «90»
no se pega a la fecha con que empieza la siguiente.

**Correcciones de seguridad** (revisión de T5, 2026-12-13, §3.6). La cita es un solo renglón (H1).
La del precio y la de la tasa traen una palabra de tres letras o más que no sea una marca de moneda
(H2): «25» sola se encuentra en cualquier fecha. Los caracteres de formato invisibles (categoría
Unicode `Cf`, como U+200B o el U+200E que mete WhatsApp) se quitan de la fuente y de la cita antes
de compararlas (H3), y cada guion o signo menos de Unicode se escribe «-». El texto propio tiene
el tope de la transcripción, `CARACTERES_DEL_DOCUMENTO`, y cada cita se busca como mucho
`APARICIONES_REVISADAS` veces (H4). Cada motivo tiene tope (H5).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from pydantic import ValidationError

from aplicacion.cifras import (
    BLANCOS,
    PUNTO_DECIMAL_EN_COTIZACIONES,
    cifra_escrita,
    cifras_en,
    cifras_sueltas_en,
    entero_con_miles,
)
from asistente.cotizaciones.esquema import (
    CARACTERES_DEL_DOCUMENTO,
    Ilegible,
    LecturaDeCotizacion,
    LineaDeCotizacion,
)
from asistente.cotizaciones.monedas import es_marca, monedas_en
from asistente.proveedores.base import LlamadaHerramienta
from asistente.validacion import Causa, Rechazo, _rechazar_pydantic

__all__ = [
    "APARICIONES_REVISADAS",
    "HERRAMIENTA",
    "LecturaValidada",
    "LineaAceptada",
    "LineaRechazada",
    "saneado",
    "validar_lectura",
]

#: La única herramienta de la capacidad A.
HERRAMIENTA: Final = "leer_cotizacion"
#: Los textos de la línea que se guardan sin los blancos de los extremos (nota de T4, §3.6).
_TEXTOS: Final = ("insumo", "unidad", "precio", "tasa_declarada", "proveedor", "condiciones")
#: Lo que cuenta como salto de línea dentro de una tirada de blancos (los de `str.splitlines`).
_SALTOS: Final = frozenset("\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029")
_TIRADA_DE_BLANCOS: Final = re.compile(r"\s+")
#: Los nombres del catálogo cerrado, para reconocer los errores del esquema que ya traen su causa.
_CAUSAS: Final = frozenset(causa.value for causa in Causa)
#: Cuántas veces se busca una cita en la fuente antes de darla por no hallada (H4): una cita
#: legítima aparece pocas veces, y sin tope un fragmento repetido cuesta CPU sin límite.
APARICIONES_REVISADAS: Final = 16
#: El largo de un motivo de rechazo (H5): lo escribe el validador, pero repite texto del modelo.
_MOTIVO_MAXIMO: Final = 200
#: Lo que se muestra del nombre de una herramienta en un motivo.
_NOMBRE_MAXIMO: Final = 40
#: Una cifra con su signo menos y sus puntos y comas internos: lo que una cita no puede cortar
#: («5 Bs», cortado de «Descuento -5 Bs», no cita un 5).
_CIFRA: Final = re.compile(r"-?[0-9]+(?:[.,][0-9]+)*")
#: Los guiones y signos menos de Unicode, que el rastreo de `cifras_en` no ve: se escriben «-», así
#: «Descuento ‐5 Bs» da -5 y no 5 (revisión de T5, 2026-12-13).
_GUIONES: Final = str.maketrans(
    dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63\uff0d", "-")
)
#: Miles separados por un blanco (ya juntado en uno) o por un apóstrofo: «1 250,00», «1'250,00»,
#: «12 345 678». No empieza tras una cifra, una coma o un punto pegado a una cifra (sí tras el de
#: «Bs.»).
_MILES_SEPARADOS: Final = re.compile(
    r"(?<![0-9,])(?<![0-9]\.)[0-9]{1,3}(?:[ '\u2019][0-9]{3})+(?:[.,][0-9]+)?(?![0-9])"
)
#: Una palabra de tres letras o más: lo que dice de qué es la cifra de una cita (H2).
_PALABRA: Final = re.compile(r"[^\W\d_]{3,}")


@dataclass(frozen=True, slots=True)
class LineaAceptada:
    """Una línea que pasó todas las capas: la que llegó y la normalizada, que se propone."""

    original: Mapping[str, object]
    linea: LineaDeCotizacion


@dataclass(frozen=True, slots=True)
class LineaRechazada:
    """Una línea que el validador rechazó: no es una propuesta (§3.3), queda con su causa."""

    original: Mapping[str, object]
    rechazo: Rechazo


@dataclass(frozen=True, slots=True)
class LecturaValidada:
    """Cada línea en el orden en que llegó, aceptada o rechazada, y los tramos ilegibles."""

    lineas: tuple[LineaAceptada | LineaRechazada, ...]
    ilegibles: tuple[Ilegible, ...]


def saneado(texto: str) -> str:
    """Sin los caracteres de formato (categoría `Cf`: U+200B, U+FEFF, U+00AD, U+200E…; H3) y con
    cada guion o signo menos de Unicode escrito «-»."""
    return "".join(c for c in texto if unicodedata.category(c) != "Cf").translate(_GUIONES)


def _juntado(texto: str) -> str:
    """Cada tirada de blancos, un solo carácter: «\\n» si trae un salto de línea, « » si no.

    Tiene el mismo largo que el texto con todos los blancos juntados en « », así que las posiciones
    de uno sirven en el otro.
    """
    return _TIRADA_DE_BLANCOS.sub(
        lambda tirada: "\n" if _SALTOS.intersection(tirada[0]) else " ",
        saneado(texto).strip(),
    )


def _plano(texto: str) -> str:
    """Sin invisibles y con todos los blancos juntados en un espacio: lo que compara la cita."""
    return " ".join(saneado(texto).split())


class _Fuente:
    """El texto fuente, preparado una vez para todas las citas de la lectura."""

    def __init__(self, texto: str) -> None:
        self.juntado = _juntado(texto)
        self.plano = self.juntado.replace("\n", " ")
        #: Las posiciones que caen dentro de una cifra o de unos miles separados.
        self._dentro = bytearray(len(self.juntado) + 1)
        for patron in (_CIFRA, _MILES_SEPARADOS):
            for tramo in patron.finditer(self.juntado):
                self._dentro[tramo.start() + 1 : tramo.end()] = b"\x01" * (len(tramo[0]) - 1)

    def cita(self, fragmento: str) -> str | None:
        """El fragmento normalizado, si aparece en un solo renglón de la fuente sin cortar una
        cifra; `None` si no (o si no aparece así en sus primeras `APARICIONES_REVISADAS`)."""
        buscado = _plano(fragmento)
        inicio = self.plano.find(buscado) if buscado else -1
        for _ in range(APARICIONES_REVISADAS):
            if inicio < 0:
                return None
            fin = inicio + len(buscado)
            enteras = not (self._dentro[inicio] or self._dentro[fin])
            if enteras and "\n" not in self.juntado[inicio:fin]:
                return buscado
            inicio = self.plano.find(buscado, inicio + 1)
        return None


def _con_contexto(cita: str) -> bool:
    """La cita trae una palabra de tres letras o más que no es una marca de moneda (H2)."""
    return any(not es_marca(palabra) for palabra in _PALABRA.findall(cita))


def _cifras(cita: str) -> tuple[tuple[Decimal, ...], tuple[Decimal, ...]]:
    """Las cifras de la cita y, aparte, las de sus miles separados, que no cuentan."""
    sueltas = cifras_en(
        _MILES_SEPARADOS.sub(" ", cita), con_punto_decimal=PUNTO_DECIMAL_EN_COTIZACIONES
    )
    pegadas = cifras_en(
        " ".join(_MILES_SEPARADOS.findall(cita)), con_punto_decimal=PUNTO_DECIMAL_EN_COTIZACIONES
    )
    return sueltas, pegadas


def _cifra_en_la_cita(campo: str, cifra: str, cita: str) -> Rechazo | None:
    """Capas 3 y 5: la cifra propuesta está entre las de su cita, y la cita no trae cifras que el
    rastreo no toma (`cifras_sueltas_en`): un dígito de ancho completo o arábigo-índico, o un «½»,
    un «¹» o un «²» pegado al precio («１10,22», «10½»), cambia la cifra que dice el documento, y
    el rastreo solo leería el tramo ASCII. Un tramo ASCII que la regla no lee («42.5 kg») no tumba
    la línea (revisión de seguridad, H6): no cambia el precio."""
    if ilegibles := cifras_sueltas_en(cita):
        return Rechazo(
            Causa.NUMERO_AUSENTE_DE_LA_CITA,
            f"{campo}: la cita trae {' '.join(ilegibles)[:40]!r}, una cifra que no se puede leer; "
            "teclee la línea",
        )
    valor = cifra_escrita(cifra)
    sueltas, pegadas = _cifras(cita)
    if valor in sueltas:
        return None
    if valor in pegadas:
        return Rechazo(
            Causa.NUMERO_AUSENTE_DE_LA_CITA,
            f"{campo}: {cifra} está pegada por un blanco o un apóstrofo a otra cifra de la cita, "
            "como en unos miles con espacio («1 250,00»); teclee la línea",
        )
    return Rechazo(Causa.NUMERO_AUSENTE_DE_LA_CITA, f"{campo}: {cifra} no está en su cita")


def _rechazo_del_esquema(error: ValidationError) -> Rechazo:
    """El esquema nombra con su causa los errores propios (`precio_no_positivo`); el resto, como
    en las herramientas de «armar» (`_rechazar_pydantic`)."""
    detalle = error.errors()[0]
    if detalle["type"] in _CAUSAS:
        donde = ".".join(str(p) for p in detalle["loc"])
        return _acotado(Rechazo(Causa(detalle["type"]), f"{donde}: {detalle['msg']}"))
    return _acotado(_rechazar_pydantic(error))


def _acotado(rechazo: Rechazo) -> Rechazo:
    """El rechazo con su motivo de como mucho `_MOTIVO_MAXIMO` caracteres (H5): un campo de más o un
    nombre de herramienta los escribe el modelo, sin tope."""
    if len(rechazo.motivo) <= _MOTIVO_MAXIMO:
        return rechazo
    return Rechazo(rechazo.causa, rechazo.motivo[: _MOTIVO_MAXIMO - 1] + "…")


def _recortada(cruda: Mapping[str, object]) -> dict[str, object]:
    """La línea sin los blancos de los extremos de sus textos: «   » queda vacía y se rechaza."""
    return {
        campo: valor.strip(BLANCOS) if campo in _TEXTOS and isinstance(valor, str) else valor
        for campo, valor in cruda.items()
    }


def _moneda(linea: LineaDeCotizacion) -> Rechazo | None:
    """Capa 4: la moneda está marcada en el fragmento o, si este no marca ninguna, en
    `fragmento_moneda`; si la marca que vale es solo la otra, la cita la contradice."""
    marcadas = monedas_en(linea.cita.fragmento)
    if not marcadas and linea.cita.fragmento_moneda is not None:
        marcadas = monedas_en(linea.cita.fragmento_moneda)
    if linea.moneda in marcadas:
        return None
    if marcadas:
        return Rechazo(
            Causa.MONEDA_CONTRADICE_LA_CITA, f"moneda: {linea.moneda}, pero la cita marca otra"
        )
    return Rechazo(Causa.MONEDA_SIN_CITA, f"moneda: {linea.moneda} sin marca en la cita")


def _tasa(linea: LineaDeCotizacion, citas: Mapping[str, str]) -> Rechazo | None:
    """Capa 5: la tasa declarada está en su cita o en el fragmento del precio."""
    if linea.tasa_declarada is None:
        return None
    if _cifra_en_la_cita("tasa_declarada", linea.tasa_declarada, citas["fragmento"]) is None:
        return None
    if linea.cita.fragmento_tasa is None:
        return Rechazo(Causa.SIN_CITA_NI_SUPUESTO, "tasa_declarada: sin cita")
    return _cifra_en_la_cita("tasa_declarada", linea.tasa_declarada, citas["fragmento_tasa"])


def _clave(linea: LineaDeCotizacion) -> tuple[str, Decimal, str, str]:
    """Lo que hace repetida a una línea: insumo (sin mayúsculas ni blancos de más), precio,
    moneda y fragmento."""
    return (
        _plano(linea.insumo).casefold(),
        cifra_escrita(linea.precio),
        linea.moneda,
        _plano(linea.cita.fragmento),
    )


def _validar_linea(
    cruda: Mapping[str, object], fuente: _Fuente, vistas: set[tuple[str, Decimal, str, str]]
) -> LineaDeCotizacion | Rechazo:
    try:
        linea = LineaDeCotizacion.model_validate(_recortada(cruda))
    except ValidationError as error:
        return _rechazo_del_esquema(error)
    citas: dict[str, str] = {}
    for campo, fragmento in (
        ("fragmento", linea.cita.fragmento),
        ("fragmento_moneda", linea.cita.fragmento_moneda),
        ("fragmento_tasa", linea.cita.fragmento_tasa),
    ):
        if fragmento is None:
            continue
        cita = fuente.cita(fragmento)
        if cita is None:
            return Rechazo(
                Causa.CITA_NO_LITERAL,
                f"cita.{campo}: no está en un renglón de la cotización tal cual, o corta una cifra",
            )
        if campo != "fragmento_moneda" and not _con_contexto(cita):
            return Rechazo(
                Causa.SIN_CITA_NI_SUPUESTO,
                f"cita.{campo}: le falta una palabra que diga de qué es la cifra",
            )
        citas[campo] = cita
    rechazo = (
        _cifra_en_la_cita("precio", linea.precio, citas["fragmento"])
        or _moneda(linea)
        or _tasa(linea, citas)
    )
    if rechazo is not None:
        return rechazo
    if _clave(linea) in vistas:
        return Rechazo(Causa.LINEA_REPETIDA, "la línea repite a otra ya leída")
    return linea


def _envoltura(llamadas: Sequence[LlamadaHerramienta]) -> LecturaDeCotizacion | Rechazo:
    """Capa 0: una sola llamada, a `leer_cotizacion`, que cumple la envoltura."""
    if len(llamadas) != 1 or llamadas[0].nombre != HERRAMIENTA:
        nombres = ", ".join(repr(llamada.nombre[:_NOMBRE_MAXIMO]) for llamada in llamadas[:3])
        return _acotado(
            Rechazo(
                Causa.TIPO_INVALIDO,
                f"se espera una sola llamada a {HERRAMIENTA}; llegaron {len(llamadas)}: {nombres}",
            )
        )
    try:
        return LecturaDeCotizacion.model_validate(llamadas[0].argumentos)
    except ValidationError as error:
        return _acotado(_rechazar_pydantic(error))


def validar_lectura(
    texto_del_documento: str | None, llamadas: Sequence[LlamadaHerramienta]
) -> LecturaValidada | Rechazo:
    """Las capas de la §3.6 sobre las llamadas de un turno.

    `texto_del_documento` es el texto propio del documento (el pegado, o el extraído de un PDF con
    capa de texto); `None` para una imagen o un PDF sin texto, y entonces las citas se comparan con
    la `transcripcion` del modelo (límite L-IMG). Con texto propio, la transcripción no cuenta.
    Un `Rechazo` es de toda la lectura: la envoltura no cumple el esquema, o el texto propio pasa de
    `CARACTERES_DEL_DOCUMENTO` (el servicio lo comprueba al recibir, §3.11; aquí es la defensa).
    """
    if texto_del_documento is not None and len(texto_del_documento) > CARACTERES_DEL_DOCUMENTO:
        return Rechazo(
            Causa.TIPO_INVALIDO,
            f"el texto del documento pasa de {entero_con_miles(CARACTERES_DEL_DOCUMENTO)} "
            "caracteres (§3.11)",
        )
    lectura = _envoltura(llamadas)
    if isinstance(lectura, Rechazo):
        return lectura
    if texto_del_documento is not None:
        fuente = _Fuente(texto_del_documento)
    else:
        fuente = _Fuente(lectura.transcripcion or "")
    vistas: set[tuple[str, Decimal, str, str]] = set()
    lineas: list[LineaAceptada | LineaRechazada] = []
    for cruda in lectura.lineas:
        validada = _validar_linea(cruda, fuente, vistas)
        if isinstance(validada, Rechazo):
            lineas.append(LineaRechazada(cruda, validada))
        else:
            vistas.add(_clave(validada))
            lineas.append(LineaAceptada(cruda, validada))
    return LecturaValidada(tuple(lineas), tuple(lectura.ilegibles))
