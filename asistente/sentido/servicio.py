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

Para las rutas (T7, §3.8): `Revisora` es quién revisa en la instalación (la dependencia
`revisora_de_la_instalacion`, que T10 une a la fábrica); `disponibilidad` suma el tope mensual;
`vista_previa` arma exactamente lo que se enviaría, con su cota, sin llamar a nadie; y
`decidir_aviso` pasa un aviso de `pendiente` a `aceptada` o `rechazada` una sola vez, con el
`decidir_con_conteo` de A.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Final, Literal

from sqlalchemy import select
from sqlalchemy.engine import Connection

from adapters.hoja_empresa.lector import leer_libro
from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import NombresConocidos
from asistente.cotizaciones.servicio import tope_mensual_alcanzado
from asistente.proveedores.base import (
    Disponibilidad,
    Mensaje,
    ProveedorIA,
    Tarifa,
    fichas_de_entrada_cota,
)
from asistente.registro import CapacidadIA, RegistroIA, ia_propuestas, ia_sesiones
from asistente.sentido.contrato import PartidaVista
from asistente.sentido.disponibilidad import disponibilidad_de_sentido
from asistente.sentido.revisor import (
    HERRAMIENTAS,
    INSTRUCCIONES,
    ResultadoRevision,
    RevisorIA,
    TopesDeRevision,
    mensaje_de_la_vista,
)
from asistente.sentido.vista import LibroConSecreto, vista_saneada

__all__ = [
    "NO_CONECTADA",
    "TOPE_MENSUAL",
    "AvisoInexistente",
    "AvisoYaDecidido",
    "MotivoDeNegativa",
    "RevisionNegada",
    "Revisora",
    "VistaPrevia",
    "decidir_aviso",
    "disponibilidad",
    "proyecto_del_libro",
    "revisar_libro",
    "vista_previa",
]

#: Lo que ve la persona sin revisora (T7; T10 une la fábrica). Sin «IA» ni «modelo» (como A).
NO_CONECTADA: Final = (
    "La revisión de sentido todavía no está conectada en esta instalación: la auditoría por reglas "
    "es la de siempre."
)
TOPE_MENSUAL: Final = (
    "Ya se gastó este mes lo previsto para las revisiones automáticas; vuelva el mes que viene."
)


@dataclass(frozen=True)
class Revisora:
    """Quién revisa el sentido en esta instalación: el proveedor (o `None` y por qué no hay), su
    tarifa, la configuración del asistente (el permiso y si está encendido) y los topes."""

    proveedor: ProveedorIA | None
    tarifa: Tarifa
    configuracion: ConfiguracionIA
    topes: TopesDeRevision = field(default_factory=TopesDeRevision)
    motivo: str = NO_CONECTADA


def disponibilidad(revisora: Revisora, gastado: Decimal) -> Disponibilidad:
    """Si se puede revisar: sin proveedor, su motivo; la de `disponibilidad_de_sentido`; y el tope
    mensual de D3 (RNF-32: lo gastado en el mes por toda la instalación, de A)."""
    if revisora.proveedor is None:
        return Disponibilidad(False, revisora.motivo)
    propia = disponibilidad_de_sentido(revisora.configuracion, revisora.proveedor)
    if propia.disponible and tope_mensual_alcanzado(gastado):
        return Disponibilidad(False, TOPE_MENSUAL)
    return propia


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


@dataclass(frozen=True, slots=True)
class VistaPrevia:
    """Exactamente lo que se enviaría (RF-240), sin enviarlo: el texto, cuántas partidas y la cota
    de costo del primer turno (`Tarifa.cota` con `fichas_de_entrada_cota`)."""

    texto: str
    partidas: int
    costo_estimado: Decimal


def _preparar(
    datos: bytes,
    nombre: str,
    proveedor: ProveedorIA,
    topes: TopesDeRevision,
    configuracion: ConfiguracionIA,
    nombres: NombresConocidos,
) -> tuple[PartidaVista, ...] | RevisionNegada:
    """Los pasos 1 a 3 del módulo: la disponibilidad, la lectura y la vista saneada."""
    propia = disponibilidad_de_sentido(configuracion, proveedor)
    if not propia.disponible:
        return RevisionNegada(MotivoDeNegativa.NO_DISPONIBLE, propia.motivo)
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


def vista_previa(
    datos: bytes,
    nombre: str,
    proveedor: ProveedorIA,
    tarifa: Tarifa,
    topes: TopesDeRevision,
    *,
    configuracion: ConfiguracionIA,
    nombres: NombresConocidos,
) -> VistaPrevia | RevisionNegada:
    """Lo que se enviaría con `revisar_libro`, sin llamar al proveedor ni registrar nada."""
    vista = _preparar(datos, nombre, proveedor, topes, configuracion, nombres)
    if isinstance(vista, RevisionNegada):
        return vista
    texto = mensaje_de_la_vista(vista)
    fichas = fichas_de_entrada_cota(INSTRUCCIONES, [Mensaje("usuario", texto=texto)], HERRAMIENTAS)
    return VistaPrevia(texto, len(vista), tarifa.cota(fichas, topes.salida))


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
    vista = _preparar(datos, nombre, proveedor, topes, configuracion, nombres)
    if isinstance(vista, RevisionNegada):
        return vista
    revisor = RevisorIA(
        proveedor, tarifa, registro=registro, proyecto=proyecto_del_libro(datos), topes=topes
    )
    return revisor.revisar_con_detalle(vista)


# --- la decisión de un aviso (RF-239) ---------------------------------------------------------


class AvisoInexistente(LookupError):  # noqa: N818 (nombre de dominio)
    """No hay un aviso de sentido con ese id en esa revisión."""


class AvisoYaDecidido(RuntimeError):  # noqa: N818 (nombre de dominio)
    """El aviso ya estaba decidido: decidir es una sola vez (§3.4)."""


def decidir_aviso(
    conexion: Connection,
    sesion: int,
    aviso: str,
    estado: Literal["aceptada", "rechazada"],
    quien: str,
    ahora: Callable[[], datetime],
) -> None:
    """Pasa el aviso de `pendiente` a `estado` una sola vez (`decidir_con_conteo` de A, que
    confirma en el acto). `AvisoInexistente` si no es un aviso de una revisión de sentido;
    `AvisoYaDecidido` si otra decisión llegó antes."""
    existe = conexion.execute(
        select(ia_propuestas.c.id)
        .join(ia_sesiones, ia_sesiones.c.id == ia_propuestas.c.sesion_id)
        .where(
            ia_propuestas.c.sesion_id == sesion,
            ia_propuestas.c.propuesta == aviso,
            ia_sesiones.c.capacidad == CapacidadIA.SENTIDO.value,
        )
    ).first()
    if existe is None:
        raise AvisoInexistente(f"No hay ningún aviso {aviso} en la revisión n.º {sesion}.")
    registro = RegistroIA(conexion, ahora, confirmar=True)
    if registro.decidir_con_conteo(sesion, aviso, estado, quien) != 1:
        raise AvisoYaDecidido(f"El aviso {aviso} ya estaba decidido.")
