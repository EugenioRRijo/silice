"""La vista de un libro para la revisión de sentido, sin la disponibilidad (capacidad B, §3.2):
la lectura con el único lector, el tope de partidas y la vista saneada (H3, H13).

Vive aparte del servicio para que la ruta de la medición con casos construidos
(`asistente/cotizaciones/casos_construidos.py`, T10) la use sin importar el servicio, que importa la
disponibilidad y la fábrica (que importa el adaptador de Gemini, que importa los casos construidos):
así no hay ciclo. El servicio la reexporta.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from adapters.hoja_empresa.lector import leer_libro
from asistente.cotizaciones.envio import NombresConocidos
from asistente.sentido.contrato import PartidaVista
from asistente.sentido.revisor import TopesDeRevision
from asistente.sentido.vista import LibroConSecreto, vista_saneada

__all__ = ["MotivoDeNegativa", "RevisionNegada", "preparar_vista"]


class MotivoDeNegativa(StrEnum):
    NO_DISPONIBLE = "no_disponible"
    DEMASIADAS_PARTIDAS = "demasiadas_partidas"
    SECRETO = "secreto"


_SECRETO: Final = "El libro trae algo que parece una clave; no se envía nada."


@dataclass(frozen=True, slots=True)
class RevisionNegada:
    """Por qué no se revisa el libro, y el texto que ve la persona."""

    motivo: MotivoDeNegativa
    detalle: str


def preparar_vista(
    datos: bytes, nombre: str, topes: TopesDeRevision, nombres: NombresConocidos
) -> tuple[PartidaVista, ...] | RevisionNegada:
    """Los pasos 2 y 3 del módulo: la lectura (con el tope de partidas) y la vista saneada, la que
    recibe el modelo. Sin la disponibilidad: quien llame decide si se puede enviar."""
    leido = leer_libro(datos, nombre)
    if len(leido.partidas) > topes.partidas:
        return RevisionNegada(
            MotivoDeNegativa.DEMASIADAS_PARTIDAS,
            f"El libro tiene {len(leido.partidas)} partidas y la revisión llega a "
            f"{topes.partidas}.",
        )
    try:
        return vista_saneada(leido, nombres)
    except LibroConSecreto:
        return RevisionNegada(MotivoDeNegativa.SECRETO, _SECRETO)
