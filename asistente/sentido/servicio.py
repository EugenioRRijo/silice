"""El servicio de la revisión de sentido de un libro (capacidad B, especificación §3.2 y §3.7).

`revisar_libro` recibe los bytes del libro que le pasa la ruta y hace todo lo demás: lo lee con el
único lector (`adapters.hoja_empresa.lector.leer_libro`, el mismo de la auditoría), arma la vista
(`vista_de_libro`) y la revisa con `RevisorIA`. El libro no se guarda (RNF-28): la sesión `ia_*`
lleva como proyecto «libro:» y los 16 primeros caracteres del SHA-256 del libro.

Un libro con más partidas que `TopesDeRevision.partidas` no se revisa ni se registra
(`RevisionNegada`): nunca se revisa una parte en silencio, porque la duplicada necesita verlas
todas. La disponibilidad (asistente, permiso, D2) la decide antes quien llama
(`asistente.sentido.disponibilidad`).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from adapters.hoja_empresa.lector import leer_libro
from asistente.proveedores.base import ProveedorIA, Tarifa
from asistente.registro import RegistroIA
from asistente.sentido.revisor import ResultadoRevision, RevisorIA, TopesDeRevision
from asistente.sentido.vista import vista_de_libro

__all__ = ["RevisionNegada", "proyecto_del_libro", "revisar_libro"]


@dataclass(frozen=True, slots=True)
class RevisionNegada:
    """El libro tiene `partidas` y el tope es `tope`: no se revisa."""

    partidas: int
    tope: int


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
) -> ResultadoRevision | RevisionNegada:
    """Lee el libro, arma su vista y la revisa; `RevisionNegada` si pasa del tope de partidas."""
    vista = vista_de_libro(leer_libro(datos, nombre))
    if len(vista) > topes.partidas:
        return RevisionNegada(partidas=len(vista), tope=topes.partidas)
    revisor = RevisorIA(
        proveedor, tarifa, registro=registro, proyecto=proyecto_del_libro(datos), topes=topes
    )
    return revisor.revisar_con_detalle(vista)
