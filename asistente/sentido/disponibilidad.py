"""Si la revision de sentido (capacidad B) se ofrece con un proveedor dado (especificacion §3.5 y
§3.6).

En orden: el asistente apagado no ofrece nada (el motivo de `asistente.fabrica`); un proveedor que
no esta disponible dice el suyo; uno que no sale del equipo se ofrece; uno que sale del equipo
exige el permiso de la empresa (`ConfiguracionIA.sentido_en_la_nube`) y que D2 deje salir el texto.
La tabla de D2 vive en `asistente/cotizaciones/envio.py` (`puede_leer_cotizaciones`, que lee
`D2_VIGENTE` al llamar): con la decision vigente, «No», B no se ofrece en la nube. Sin
disponibilidad, «Libro de la empresa» es el de hoy, solo las reglas.
"""

from __future__ import annotations

from typing import Final

from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import puede_leer_cotizaciones
from asistente.fabrica import APAGADO
from asistente.proveedores.base import Disponibilidad, ProveedorIA

__all__ = ["SIN_PERMISO_D2", "SIN_PERMISO_DE_LA_EMPRESA", "disponibilidad_de_sentido"]

SIN_PERMISO_DE_LA_EMPRESA: Final = (
    "La empresa no autorizo que la composicion de sus APU salga del equipo: "
    "el administrador anota la fecha y la referencia de su carta."
)
SIN_PERMISO_D2: Final = (
    "Nada de la empresa sale del equipo (D2 = «No»): la revision de sentido solo se ofrece "
    "cuando corre en este equipo."
)


def disponibilidad_de_sentido(
    configuracion: ConfiguracionIA, proveedor: ProveedorIA
) -> Disponibilidad:
    """Si B se ofrece con `proveedor`, o por que no."""
    if not configuracion.activo:
        return Disponibilidad(False, APAGADO)
    propia = proveedor.disponible()
    if not propia.disponible or not proveedor.envia_fuera_del_equipo:
        return propia
    if not configuracion.sentido_en_la_nube:
        return Disponibilidad(False, SIN_PERMISO_DE_LA_EMPRESA)
    if not puede_leer_cotizaciones(proveedor):
        return Disponibilidad(False, SIN_PERMISO_D2)
    return Disponibilidad(True)
