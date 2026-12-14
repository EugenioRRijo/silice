"""El validador puro de un aviso de sentido (capacidad B, especificación §3.3; RF-237, RNF-36).

`validar_aviso(argumentos, vista)` no escribe ni llama a la red: recibe los argumentos de una
llamada a `avisar_sentido` y la vista del libro, y devuelve el `Aviso` del contrato o un `Rechazo`
con su motivo. Las capas van en orden y el primer rechazo gana:

1. **Esquema.** `AvisarSentido` es estricto (`extra="forbid"`, sin campo de cifra, corrección ni
   severidad): tipos, campos de más o de menos, evidencia de hasta `TOPE_EVIDENCIA` caracteres y de
   1 a `MAXIMO_CELDAS` celdas (`esquema`); el tipo, uno de `TipoSentido` (`tipo_desconocido`); la
   evidencia, no vacía ni de solo espacios (`sin_evidencia`).
2. **Referencias.** La fila es una partida de la vista (`fila_inexistente`); cada celda es de esa
   partida: su descripción, su unidad, su rendimiento o la cantidad de uno de sus componentes
   (`celda_ajena`). Una `partida_duplicada` cita además la descripción de **otra** partida, su
   par, y solo una (`par_invalido`); no hay campo `par`, para no cambiar el `Aviso`.
3. **Cifras.** Toda cifra de la evidencia está en el texto de las celdas citadas
   (`cifra_no_citada`). Los dos lados se leen con `cifras_en`, la regla única de
   `aplicacion/cifras.py`, con `PUNTO_DECIMAL_EN_SENTIDO`; lo citado se escribe con
   `texto_de_cifra`, con coma decimal, como la vista que recibe el modelo.

La repetición de un aviso (la misma fila y el mismo tipo) no es un rechazo: la resuelve quien
revisa, que conoce los avisos ya aceptados.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Final

from pydantic import Field, StrictInt, StrictStr, StringConstraints, ValidationError

from aplicacion.cifras import cifras_en, texto_de_cifra
from asistente.herramientas import _Estricto
from asistente.sentido.contrato import Aviso, PartidaVista, TipoSentido, tipo_sentido

__all__ = [
    "MAXIMO_CELDAS",
    "PUNTO_DECIMAL_EN_SENTIDO",
    "TOPE_EVIDENCIA",
    "AvisarSentido",
    "MotivoRechazo",
    "Rechazo",
    "validar_aviso",
]

#: El largo máximo de la evidencia: el valor del tope del mensaje del historial
#: (`fusion/historial.py`, `TOPE_MENSAJE`). Es una propuesta de la especificación de B (§3.3).
TOPE_EVIDENCIA: Final = 500
#: Cuántas celdas puede citar un aviso.
MAXIMO_CELDAS: Final = 4
#: Las cifras de la evidencia y de lo citado se leen con la vía del punto: «7.5» y «7,5» son el
#: mismo número, y una cifra que la IA escriba con punto no escapa a la comparación (con `False` se
#: descartaría y la capa 3 se cumpliría sin comprobar nada). Es el único lugar donde B lo decide.
PUNTO_DECIMAL_EN_SENTIDO: Final[bool] = True
#: Cuánto de una celda que no es de la partida se repite en el motivo.
_ECO_DE_CELDA: Final = 40


class MotivoRechazo(StrEnum):
    """Los motivos de la tabla de la §3.3, en el orden de sus capas."""

    ESQUEMA = "esquema"
    TIPO_DESCONOCIDO = "tipo_desconocido"
    SIN_EVIDENCIA = "sin_evidencia"
    FILA_INEXISTENTE = "fila_inexistente"
    CELDA_AJENA = "celda_ajena"
    PAR_INVALIDO = "par_invalido"
    CIFRA_NO_CITADA = "cifra_no_citada"


@dataclass(frozen=True, slots=True)
class Rechazo:
    """Un aviso que no pasa: el motivo y el detalle que vuelve al modelo y queda en el registro."""

    motivo: MotivoRechazo
    detalle: str


class AvisarSentido(_Estricto):
    """Los argumentos de `avisar_sentido`: sin ningún otro campo."""

    fila: StrictInt
    tipo: StrictStr
    evidencia: Annotated[StrictStr, StringConstraints(max_length=TOPE_EVIDENCIA)]
    celdas: Annotated[list[StrictStr], Field(min_length=1, max_length=MAXIMO_CELDAS)]


def validar_aviso(
    argumentos: Mapping[str, object], vista: Sequence[PartidaVista]
) -> Aviso | Rechazo:
    """El `Aviso` de `argumentos` si pasa las tres capas sobre `vista`; si no, su `Rechazo`."""
    try:
        datos = AvisarSentido.model_validate(argumentos)
    except ValidationError as error:
        detalle = error.errors()[0]
        donde = ".".join(str(p) for p in detalle["loc"]) or "argumentos"
        return Rechazo(MotivoRechazo.ESQUEMA, f"{donde}: {detalle['msg']}")
    try:
        tipo = tipo_sentido(datos.tipo)
    except ValueError as error:
        return Rechazo(MotivoRechazo.TIPO_DESCONOCIDO, str(error))
    if not datos.evidencia.strip():
        return Rechazo(MotivoRechazo.SIN_EVIDENCIA, "evidencia: está vacía")
    partida = next((p for p in vista if p.fila == datos.fila), None)
    if partida is None:
        return Rechazo(
            MotivoRechazo.FILA_INEXISTENTE, f"fila: {datos.fila} no es una partida del libro"
        )
    citables = _citables(partida, vista, tipo)
    rechazo = _referencias(partida, datos.celdas, citables, vista, tipo)
    if rechazo is not None:
        return rechazo
    citadas = set().union(*(_cifras(citables[celda]) for celda in datos.celdas))
    if sobran := set(_cifras(datos.evidencia)) - citadas:
        cifras = ", ".join(sorted(texto_de_cifra(c) for c in sobran))
        return Rechazo(
            MotivoRechazo.CIFRA_NO_CITADA, f"evidencia: {cifras} no está en las celdas citadas"
        )
    return Aviso(datos.fila, tipo, datos.evidencia, tuple(datos.celdas))


def _cifras(texto: str) -> tuple[Decimal, ...]:
    return cifras_en(texto, con_punto_decimal=PUNTO_DECIMAL_EN_SENTIDO)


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
        nombres = ", ".join(repr(c[:_ECO_DE_CELDA]) for c in ajenas)
        return Rechazo(
            MotivoRechazo.CELDA_AJENA, f"celdas: {nombres} no son de la partida {partida.fila}"
        )
    if tipo is not TipoSentido.PARTIDA_DUPLICADA:
        return None
    pares = {o.fila for o in vista if o.fila != partida.fila and o.celdas["descripcion"] in celdas}
    if partida.celdas["descripcion"] not in celdas or len(pares) != 1:
        return Rechazo(
            MotivoRechazo.PAR_INVALIDO,
            "celdas: una partida_duplicada cita su descripción y la de una sola otra partida",
        )
    return None
