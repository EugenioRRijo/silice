"""El servicio de la revisión de sentido de un libro (capacidad B, especificación §3.2, §3.5
y §3.7).

`revisar_libro` recibe los bytes del libro que le pasa la ruta y hace todo lo demás, en orden:

1. **La disponibilidad** (`disponibilidad_de_sentido`, revisión de seguridad H2): el asistente
   encendido, el proveedor disponible y, si sale del equipo, el permiso de la empresa y D2. Si B no
   está disponible no se lee el libro, no se abre sesión y no se envía nada.
2. **La lectura** con el único lector (`adapters.hoja_empresa.lector.leer_libro`, el mismo de la
   auditoría). Un libro con más partidas que `TopesDeRevision.partidas` no se revisa: nunca se
   revisa una parte en silencio, porque la duplicada necesita verlas todas.
3. **La vista saneada** (`vista_saneada`, H3): si un texto trae algo que parece una clave, no se
   envía nada; los nombres conocidos y los de la PORTADA se reemplazan, y los precios se tapan.
4. **La revisión** con `RevisorIA`. El libro no se guarda (RNF-28): la sesión `ia_*` lleva como
   proyecto «libro:» y los 16 primeros caracteres del SHA-256 del libro.

Todo lo que se niega antes de la revisión devuelve `RevisionNegada` y no deja registro.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from adapters.hoja_empresa.lector import leer_libro
from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import NombresConocidos
from asistente.proveedores.base import ProveedorIA, Tarifa
from asistente.registro import RegistroIA
from asistente.sentido.disponibilidad import disponibilidad_de_sentido
from asistente.sentido.revisor import ResultadoRevision, RevisorIA, TopesDeRevision
from asistente.sentido.vista import LibroConSecreto, vista_saneada

__all__ = ["MotivoDeNegativa", "RevisionNegada", "proyecto_del_libro", "revisar_libro"]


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


def proyecto_del_libro(datos: bytes) -> str:
    """El proyecto de la sesión `ia_*` de un libro: «libro:» y el principio de su SHA-256."""
    return "libro:" + hashlib.sha256(datos).hexdigest()[:16]


def revisar_libro(
    datos: bytes,
    nombre: str,
    proveedor: ProveedorIA,
    tarifa: Tarifa,
    registro: RegistroIA | None,
    topes: TopesDeRevision,
    *,
    configuracion: ConfiguracionIA,
    nombres: NombresConocidos,
) -> ResultadoRevision | RevisionNegada:
    """Los pasos del módulo; `RevisionNegada` si alguno lo niega antes de enviar nada."""
    disponibilidad = disponibilidad_de_sentido(configuracion, proveedor)
    if not disponibilidad.disponible:
        return RevisionNegada(MotivoDeNegativa.NO_DISPONIBLE, disponibilidad.motivo)
    leido = leer_libro(datos, nombre)
    if len(leido.partidas) > topes.partidas:
        return RevisionNegada(
            MotivoDeNegativa.DEMASIADAS_PARTIDAS,
            f"El libro tiene {len(leido.partidas)} partidas y la revisión llega a "
            f"{topes.partidas}.",
        )
    try:
        vista = vista_saneada(leido, nombres)
    except LibroConSecreto:
        return RevisionNegada(MotivoDeNegativa.SECRETO, _SECRETO)
    revisor = RevisorIA(
        proveedor, tarifa, registro=registro, proyecto=proyecto_del_libro(datos), topes=topes
    )
    return revisor.revisar_con_detalle(vista)
