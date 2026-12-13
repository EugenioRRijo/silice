"""El validador puro de la lectura de una cotización (capacidad A, especificación §3.6, RF-227).

`validar_lectura` no escribe ni llama a la red. La envoltura se valida entera (capa 0): si no es
una sola llamada a `leer_cotizacion` que cumple `LecturaDeCotizacion`, toda la lectura es un
`Rechazo`. Después cada línea pasa sus capas en orden, y el primer rechazo gana:

1. cumple `LineaDeCotizacion`, ya sin los blancos de los extremos de sus textos;
2. cada fragmento citado está literalmente en el texto fuente, después de juntar los blancos, y no
   corta una cifra;
3. el precio, leído con `cifra_escrita`, está entre las cifras de su fragmento (`cifras_en`);
4. la moneda está marcada en el fragmento o, si este no marca ninguna, en `fragmento_moneda`;
5. con `tasa_declarada`, su cifra está en `fragmento_tasa` o en el fragmento;
6. la línea no repite a otra ya válida.

Una línea mala no tumba a las demás. Las cifras de una cita las lee `cifras_en`, la regla única de
`aplicacion/cifras.py`; aquí solo se decide qué tramo del texto se le pasa.

**Miles con espacio** (revisión de T1, §3.6). En «1 250,00» el rastreo de `cifras_en` encuentra 1 y
250,00. Para que un precio de 1 o de 250 no pase por la capa 3, un tramo con la forma de los miles
con espacio (de 1 a 3 cifras y después grupos de 3 separados por un blanco, «1 250,00» o
«12 345 678») no aporta ninguna cifra a la cita, y una cita no puede empezar ni acabar dentro de
él. Así la línea se rechaza y se teclea. Un código seguido del precio («RC-250 1,41») no tiene esa
forma y pasa. Los blancos de un salto de línea no unen grupos: una línea que acaba en «90» no se
pega a la fecha con que empieza la siguiente.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from pydantic import ValidationError

from aplicacion.cifras import BLANCOS, PUNTO_DECIMAL_EN_COTIZACIONES, cifra_escrita, cifras_en
from asistente.cotizaciones.esquema import Ilegible, LecturaDeCotizacion, LineaDeCotizacion
from asistente.cotizaciones.monedas import monedas_en
from asistente.proveedores.base import LlamadaHerramienta
from asistente.validacion import Causa, Rechazo, _rechazar_pydantic

__all__ = [
    "HERRAMIENTA",
    "LecturaValidada",
    "LineaAceptada",
    "LineaRechazada",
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
#: Una cifra con sus puntos y comas internos: lo que una cita no puede cortar.
_CIFRA: Final = re.compile(r"[0-9]+(?:[.,][0-9]+)*")
#: Miles con espacio, ya con los blancos juntados en uno: «1 250,00», «12 345 678». No empieza tras
#: una cifra, una coma o un punto pegado a una cifra (sí tras el de «Bs.»).
_MILES_CON_ESPACIO: Final = re.compile(
    r"(?<![0-9,])(?<![0-9]\.)[0-9]{1,3}(?: [0-9]{3})+(?:[.,][0-9]+)?(?![0-9])"
)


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


def _juntado(texto: str) -> str:
    """Cada tirada de blancos, un solo carácter: «\\n» si trae un salto de línea, « » si no.

    Tiene el mismo largo que el texto con todos los blancos juntados en « », así que las posiciones
    de uno sirven en el otro.
    """
    return _TIRADA_DE_BLANCOS.sub(
        lambda tirada: "\n" if _SALTOS.intersection(tirada[0]) else " ", texto.strip()
    )


def _plano(texto: str) -> str:
    """El texto con todos los blancos juntados en un espacio: lo que compara la cita literal."""
    return " ".join(texto.split())


class _Fuente:
    """El texto fuente, preparado una vez para todas las citas de la lectura."""

    def __init__(self, texto: str) -> None:
        self.juntado = _juntado(texto)
        self.plano = self.juntado.replace("\n", " ")
        #: Las posiciones que caen dentro de una cifra o de unos miles con espacio.
        self._dentro = bytearray(len(self.juntado) + 1)
        for patron in (_CIFRA, _MILES_CON_ESPACIO):
            for tramo in patron.finditer(self.juntado):
                self._dentro[tramo.start() + 1 : tramo.end()] = b"\x01" * (len(tramo[0]) - 1)

    def apariciones(self, fragmento: str) -> tuple[str, ...]:
        """El fragmento tal como está en la fuente, cada vez que aparece sin cortar una cifra."""
        buscado = _plano(fragmento)
        halladas: set[str] = set()
        inicio = self.plano.find(buscado) if buscado else -1
        while inicio >= 0:
            fin = inicio + len(buscado)
            if not (self._dentro[inicio] or self._dentro[fin]):
                halladas.add(self.juntado[inicio:fin])
            inicio = self.plano.find(buscado, inicio + 1)
        return tuple(halladas)


def _cifras(apariciones: Sequence[str]) -> tuple[set[Decimal], set[Decimal]]:
    """Las cifras de la cita y, aparte, las de sus miles con espacio, que no cuentan."""
    sueltas: set[Decimal] = set()
    pegadas: set[Decimal] = set()
    for aparicion in apariciones:
        sueltas.update(
            cifras_en(
                _MILES_CON_ESPACIO.sub(" ", aparicion),
                con_punto_decimal=PUNTO_DECIMAL_EN_COTIZACIONES,
            )
        )
        for miles in _MILES_CON_ESPACIO.findall(aparicion):
            pegadas.update(cifras_en(miles, con_punto_decimal=PUNTO_DECIMAL_EN_COTIZACIONES))
    return sueltas, pegadas


def _cifra_en_la_cita(campo: str, cifra: str, apariciones: Sequence[str]) -> Rechazo | None:
    """Capas 3 y 5: la cifra propuesta está entre las de su cita."""
    valor = cifra_escrita(cifra)
    sueltas, pegadas = _cifras(apariciones)
    if valor in sueltas:
        return None
    if valor in pegadas:
        return Rechazo(
            Causa.NUMERO_AUSENTE_DE_LA_CITA,
            f"{campo}: {cifra} está pegada por un blanco a otra cifra de la cita, como en unos "
            "miles con espacio («1 250,00»); teclee la línea",
        )
    return Rechazo(Causa.NUMERO_AUSENTE_DE_LA_CITA, f"{campo}: {cifra} no está en su cita")


def _rechazo_del_esquema(error: ValidationError) -> Rechazo:
    """El esquema nombra con su causa los errores propios (`precio_no_positivo`); el resto, como
    en las herramientas de «armar» (`_rechazar_pydantic`)."""
    detalle = error.errors()[0]
    if detalle["type"] in _CAUSAS:
        donde = ".".join(str(p) for p in detalle["loc"])
        return Rechazo(Causa(detalle["type"]), f"{donde}: {detalle['msg']}")
    return _rechazar_pydantic(error)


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


def _tasa(linea: LineaDeCotizacion, citas: Mapping[str, tuple[str, ...]]) -> Rechazo | None:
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
    citas: dict[str, tuple[str, ...]] = {}
    for campo, fragmento in (
        ("fragmento", linea.cita.fragmento),
        ("fragmento_moneda", linea.cita.fragmento_moneda),
        ("fragmento_tasa", linea.cita.fragmento_tasa),
    ):
        if fragmento is None:
            continue
        citas[campo] = fuente.apariciones(fragmento)
        if not citas[campo]:
            return Rechazo(
                Causa.CITA_NO_LITERAL,
                f"cita.{campo}: no está en la cotización tal cual, o corta una cifra",
            )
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
        nombres = [llamada.nombre for llamada in llamadas]
        return Rechazo(
            Causa.TIPO_INVALIDO, f"se espera una sola llamada a {HERRAMIENTA}; llegó {nombres}"
        )
    try:
        return LecturaDeCotizacion.model_validate(llamadas[0].argumentos)
    except ValidationError as error:
        return _rechazar_pydantic(error)


def validar_lectura(
    texto_del_documento: str | None, llamadas: Sequence[LlamadaHerramienta]
) -> LecturaValidada | Rechazo:
    """Las capas de la §3.6 sobre las llamadas de un turno.

    `texto_del_documento` es el texto propio del documento (el pegado, o el extraído de un PDF con
    capa de texto); `None` para una imagen o un PDF sin texto, y entonces las citas se comparan con
    la `transcripcion` del modelo (límite L-IMG). Con texto propio, la transcripción no cuenta.
    Un `Rechazo` es de toda la lectura: la envoltura no cumple el esquema.
    """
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
