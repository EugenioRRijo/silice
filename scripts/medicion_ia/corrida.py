"""La maquinaria de la corrida con la API del modelo (diseño de la corrida, §4 a §7; T11 de A).

Esta es la capa de la **medición** (`scripts/`): la API y `aplicacion/` no la importan. El adaptador
y los clientes reales viven en `asistente/proveedores/` (T12); aquí solo hay lo que se prueba sin
red, con un cliente de mentira inyectado.

- `ProveedorGrabado` reproduce las respuestas ya grabadas, por clave y sin orden.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from asistente.proveedores.base import (
    Disponibilidad,
    ErrorDeProveedor,
    EsquemaHerramienta,
    Mensaje,
    Turno,
)
from scripts.medicion_ia.grabaciones import Grabacion, clave_de_peticion

__all__ = [
    "ConstructorDePeticion",
    "LectorDeRespuesta",
    "ProveedorGrabado",
    "SinGrabacion",
]

#: El constructor del cuerpo exacto de la petición: `peticion_gemini` en T12, uno de mentira en T11.
ConstructorDePeticion = Callable[
    [str, Sequence[Mensaje], Sequence[EsquemaHerramienta]], Mapping[str, object]
]
#: Lo que vuelve una respuesta cruda en un `Turno`: `turno_de_respuesta` en T12.
LectorDeRespuesta = Callable[[Mapping[str, object]], Turno]


class SinGrabacion(ErrorDeProveedor):
    """No hay respuesta grabada para la clave de esta petición: queda pendiente."""

    def __init__(self, clave: str) -> None:
        super().__init__("otro", f"sin grabación para la clave {clave[:12]}…")
        self.clave = clave


class ProveedorGrabado:
    """Reproduce las respuestas de la corrida: cumple `ProveedorIA` como el guionado, pero busca por
    la CLAVE de la petición y no por el orden (`ProveedorGuionado` reproduce en orden y no mira la
    petición, así que no sirve para k corridas por caso ni para respuestas sin orden).

    Una instancia es UNA repetición `r`. La clave sale del mismo constructor que usa quien envía.
    Si la clave no está (o solo tiene una falla técnica), se anota en `pendientes`, que es la
    entrada de la ronda siguiente, y se lanza `SinGrabacion`, un `ErrorDeProveedor`: el servicio de
    lectura la cierra como falla del proveedor y la medición la cuenta como no leída.
    """

    nombre = "grabado"
    envia_fuera_del_equipo = True  # reproduce a Gemini: pasa por la misma tabla de D2 que él
    admite_adjuntos = True

    def __init__(
        self,
        respuestas: Mapping[str, Grabacion],
        *,
        constructor: ConstructorDePeticion,
        lector: LectorDeRespuesta,
        r: int,
        modelo: str = "grabado",
    ) -> None:
        self.modelo = modelo
        self.pendientes: list[str] = []
        self._respuestas = respuestas
        self._constructor = constructor
        self._lector = lector
        self._r = r

    def disponible(self) -> Disponibilidad:
        return Disponibilidad(True)

    def turno(
        self,
        sistema: str,
        mensajes: Sequence[Mensaje],
        herramientas: Sequence[EsquemaHerramienta],
    ) -> Turno:
        clave = clave_de_peticion(self._constructor(sistema, mensajes, herramientas), self._r)
        grabada = self._respuestas.get(clave)
        if grabada is None or grabada.respuesta_cruda is None:
            if clave not in self.pendientes:
                self.pendientes.append(clave)
            raise SinGrabacion(clave)
        return self._lector(grabada.respuesta_cruda)
