"""El validador puro de un aviso de sentido (capacidad B, especificación §3.3; RF-237, RNF-36).

`validar_aviso(argumentos, vista)` no escribe ni llama a la red: recibe los argumentos de una
llamada a `avisar_sentido` y la vista del libro, y devuelve el `Aviso` del contrato o un `Rechazo`
con su causa y su motivo (los nombres de `asistente.validacion.Rechazo`). Las capas van en orden y
el primer rechazo gana:

1. **Esquema.** `AvisarSentido` es estricto (`extra="forbid"`, sin campo de cifra, corrección ni
   severidad): tipos, campos de más o de menos, evidencia de hasta `TOPE_EVIDENCIA` caracteres y de
   1 a `MAXIMO_CELDAS` celdas distintas (`esquema`); el tipo, uno de `TipoSentido`
   (`tipo_desconocido`); la evidencia, con al menos una letra o una cifra: vacía, de solo espacios
   o de caracteres invisibles (U+200B, U+2060, U+00AD) no dice nada (`sin_evidencia`); y sin
   caracteres de control ni de formato (`Cc`, `Cf`: un U+202E invierte lo que se lee; `esquema`).
2. **Referencias.** La fila es una partida de la vista (`fila_inexistente`); cada celda es de esa
   partida: su descripción, su unidad, su rendimiento o la cantidad de uno de sus componentes
   (`celda_ajena`). Una `partida_duplicada` cita además la descripción de **otra** partida, su
   par, y solo una (`par_invalido`); no hay campo `par`, para no cambiar el `Aviso`.
3. **Cifras.** La evidencia no trae nada que parezca cifra y no se pueda leer
   (`cifras_ilegibles_en`: ancho completo, arábigo-índicas, «,5», «1..5»), y toda cifra que trae
   está en el texto de las celdas citadas (`cifra_no_citada`). Los dos lados se leen con
   `cifras_en`, la regla única de `aplicacion/cifras.py`, con `PUNTO_DECIMAL_EN_SENTIDO`; lo citado
   se escribe con `texto_de_cifra`, con coma decimal, como la vista que recibe el modelo. Es
   estricta: el número de una fila («igual a la partida 5») tampoco está en las celdas.

Ningún motivo repite más de `_ECO` caracteres de lo que mandó el modelo: vuelve al modelo y queda
en `ia_llamadas`. La repetición de un aviso (la misma fila y el mismo tipo) no es un rechazo: la
resuelve quien revisa, que conoce los avisos ya aceptados.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Final

from pydantic import (
    AfterValidator,
    Field,
    StrictInt,
    StrictStr,
    StringConstraints,
    ValidationError,
)

from aplicacion.cifras import cifras_en, cifras_ilegibles_en, texto_de_cifra
from asistente.herramientas import _Estricto
from asistente.sentido.contrato import (
    TIPOS_SENTIDO,
    Aviso,
    PartidaVista,
    TipoSentido,
    tipo_sentido,
)

__all__ = [
    "MAXIMO_CELDAS",
    "PUNTO_DECIMAL_EN_SENTIDO",
    "TOPE_EVIDENCIA",
    "AvisarSentido",
    "Causa",
    "Rechazo",
    "textos_citados",
    "validar_aviso",
]

#: El largo máximo de la evidencia: el valor del tope del mensaje del historial
#: (`fusion/historial.py`, `TOPE_MENSAJE`; una prueba los iguala). Propuesta de la especificación
#: de B (§3.3).
TOPE_EVIDENCIA: Final = 500
#: Cuántas celdas puede citar un aviso.
MAXIMO_CELDAS: Final = 4
#: Las cifras de la evidencia y de lo citado se leen con la vía del punto: «7.5» y «7,5» son el
#: mismo número, y una cifra que la IA escriba con punto no escapa a la comparación (con `False` se
#: descartaría y la capa 3 se cumpliría sin comprobar nada). Es el único lugar donde B lo decide.
PUNTO_DECIMAL_EN_SENTIDO: Final[bool] = True
#: Cuánto de un texto del modelo (una celda, un tipo, un campo, una cifra ilegible) se repite en el
#: motivo.
_ECO: Final = 40
#: Las categorías Unicode que una evidencia no puede traer (revisión de seguridad, H8): `Cc`
#: (control: saltos de línea, tabuladores) y `Cf` (formato: U+200B, U+202E…).
_CONTROL_Y_FORMATO: Final = frozenset({"Cc", "Cf"})


class Causa(StrEnum):
    """Las causas de la tabla de la §3.3, en el orden de sus capas."""

    ESQUEMA = "esquema"
    TIPO_DESCONOCIDO = "tipo_desconocido"
    SIN_EVIDENCIA = "sin_evidencia"
    FILA_INEXISTENTE = "fila_inexistente"
    CELDA_AJENA = "celda_ajena"
    PAR_INVALIDO = "par_invalido"
    CIFRA_NO_CITADA = "cifra_no_citada"


@dataclass(frozen=True, slots=True)
class Rechazo:
    """Un aviso que no pasa: la causa y el motivo que vuelve al modelo y queda en el registro."""

    causa: Causa
    motivo: str


def _sin_repetidas(celdas: list[str]) -> list[str]:
    if len(set(celdas)) != len(celdas):
        raise ValueError("una celda se cita una sola vez")
    return celdas


class AvisarSentido(_Estricto):
    """Los argumentos de `avisar_sentido`: sin ningún otro campo. El tipo se publica con su enum
    pero se lee como texto, para que uno ajeno sea `tipo_desconocido` y no `esquema`."""

    fila: StrictInt
    tipo: Annotated[StrictStr, Field(json_schema_extra={"enum": [t.value for t in TIPOS_SENTIDO]})]
    evidencia: Annotated[StrictStr, StringConstraints(max_length=TOPE_EVIDENCIA)]
    celdas: Annotated[
        list[StrictStr],
        Field(min_length=1, max_length=MAXIMO_CELDAS),
        AfterValidator(_sin_repetidas),
    ]


def validar_aviso(
    argumentos: Mapping[str, object], vista: Sequence[PartidaVista]
) -> Aviso | Rechazo:
    """El `Aviso` de `argumentos` si pasa las tres capas sobre `vista`; si no, su `Rechazo`."""
    leido = _esquema(argumentos)
    if isinstance(leido, Rechazo):
        return leido
    datos, tipo = leido
    partida = next((p for p in vista if p.fila == datos.fila), None)
    if partida is None:
        return Rechazo(Causa.FILA_INEXISTENTE, f"fila: {datos.fila} no es una partida del libro")
    citables = _citables(partida, vista, tipo)
    rechazo = _referencias(partida, datos.celdas, citables, vista, tipo) or _cifras_citadas(
        datos.evidencia, [citables[celda] for celda in datos.celdas]
    )
    if rechazo is not None:
        return rechazo
    return Aviso(datos.fila, tipo, datos.evidencia, tuple(datos.celdas))


def textos_citados(aviso: Aviso, vista: Sequence[PartidaVista]) -> tuple[tuple[str, str], ...]:
    """Cada celda de un aviso válido con el texto que vio el modelo (requisito H9 para la
    pantalla: la evidencia de la IA junto al contenido de la celda citada)."""
    partida = next(p for p in vista if p.fila == aviso.fila)
    citables = _citables(partida, vista, aviso.tipo)
    return tuple((celda, citables[celda]) for celda in aviso.celdas)


def _eco(texto: str) -> str:
    return repr(texto[:_ECO])


def _esquema(argumentos: Mapping[str, object]) -> tuple[AvisarSentido, TipoSentido] | Rechazo:
    """Capa 1: el esquema estricto, el tipo y que la evidencia diga algo."""
    try:
        datos = AvisarSentido.model_validate(argumentos)
    except ValidationError as error:
        detalle = error.errors()[0]
        donde = ".".join(str(p)[:_ECO] for p in detalle["loc"]) or "argumentos"
        return Rechazo(Causa.ESQUEMA, f"{donde}: {detalle['msg']}")
    try:
        tipo = tipo_sentido(datos.tipo)
    except ValueError:  # su mensaje repite el tipo entero: aquí va recortado
        return Rechazo(
            Causa.TIPO_DESCONOCIDO,
            f"tipo: {_eco(datos.tipo)} desconocido; los tipos son {', '.join(TIPOS_SENTIDO)}",
        )
    if not any(c.isalnum() for c in datos.evidencia):
        return Rechazo(Causa.SIN_EVIDENCIA, "evidencia: no tiene ninguna letra ni cifra")
    if any(unicodedata.category(c) in _CONTROL_Y_FORMATO for c in datos.evidencia):
        return Rechazo(
            Causa.ESQUEMA,
            "evidencia: trae caracteres de control o invisibles (saltos de línea, tabuladores, "
            "marcas de dirección); escríbala en una sola línea de texto",
        )
    return datos, tipo


def _cifras(texto: str) -> tuple[Decimal, ...]:
    return cifras_en(texto, con_punto_decimal=PUNTO_DECIMAL_EN_SENTIDO)


def _cifras_citadas(evidencia: str, citados: Sequence[str]) -> Rechazo | None:
    """Capa 3: ninguna cifra ilegible, y las legibles, dentro de lo citado."""
    if ilegibles := cifras_ilegibles_en(evidencia, con_punto_decimal=PUNTO_DECIMAL_EN_SENTIDO):
        return Rechazo(
            Causa.CIFRA_NO_CITADA,
            f"evidencia: {_eco(' '.join(ilegibles))} no es una cifra que se pueda leer",
        )
    citadas: set[Decimal] = set()
    for texto in citados:
        citadas.update(_cifras(texto))
    if sobran := set(_cifras(evidencia)) - citadas:
        cifras = ", ".join(sorted(texto_de_cifra(c) for c in sobran))
        return Rechazo(
            Causa.CIFRA_NO_CITADA, f"evidencia: {_eco(cifras)} no está en las celdas citadas"
        )
    return None


def _propias(partida: PartidaVista) -> dict[str, str]:
    """Celda → texto de lo que la partida muestra: descripción, unidad, rendimiento y cantidades."""
    textos = {
        partida.celdas["descripcion"]: partida.descripcion,
        partida.celdas["unidad"]: partida.unidad,
    }
    if partida.rendimiento is not None:
        textos[partida.celdas["rendimiento"]] = texto_de_cifra(partida.rendimiento)
    textos.update({c.celda: texto_de_cifra(c.cantidad) for c in partida.componentes})
    return textos


def _citables(
    partida: PartidaVista, vista: Sequence[PartidaVista], tipo: TipoSentido
) -> dict[str, str]:
    """Las celdas que el aviso puede citar, con su texto; una duplicada, también la descripción de
    las demás partidas (la de su par)."""
    citables = _propias(partida)
    if tipo is TipoSentido.PARTIDA_DUPLICADA:
        for otra in vista:
            if otra.fila != partida.fila:
                citables.setdefault(otra.celdas["descripcion"], otra.descripcion)
    return citables


def _referencias(
    partida: PartidaVista,
    celdas: Collection[str],
    citables: Mapping[str, str],
    vista: Sequence[PartidaVista],
    tipo: TipoSentido,
) -> Rechazo | None:
    """Capa 2, después de la fila: celdas de la partida y, en una duplicada, un solo par."""
    if ajenas := [c for c in celdas if c not in citables]:
        nombres = ", ".join(_eco(c) for c in ajenas)
        return Rechazo(Causa.CELDA_AJENA, f"celdas: {nombres} no son de la partida {partida.fila}")
    if tipo is not TipoSentido.PARTIDA_DUPLICADA:
        return None
    pares = {o.fila for o in vista if o.fila != partida.fila and o.celdas["descripcion"] in celdas}
    if partida.celdas["descripcion"] not in celdas or len(pares) != 1:
        return Rechazo(
            Causa.PAR_INVALIDO,
            "celdas: una partida_duplicada cita su descripción y la de una sola otra partida",
        )
    return None
