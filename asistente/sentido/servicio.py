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

Para las rutas (T7, §3.8): `Revisora` es quién revisa en la instalación; `elegir_revisora` la
elige entre las ofertas de la fábrica (T10; `asistente.instalacion.revisora_de_sentido`, la
dependencia `revisora_de_la_instalacion`); `disponibilidad` suma el tope mensual;
`vista_previa` arma exactamente lo que se enviaría, con su cota, sin llamar a nadie; y
`decidir_aviso` pasa un aviso de `pendiente` a `aceptada` o `rechazada` una sola vez, con el
`decidir_con_conteo` de A.

`costo_por_libro` es el informe de costo por libro (RF-242, §3.10): lee el registro `ia_*` y suma,
por libro, los turnos de sus revisiones. `preparar_vista` (los pasos 2 y 3) lo usa también la
medición con casos construidos (T9), que salta solo la disponibilidad, como A salta solo D2.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Final, Literal

from sqlalchemy import select
from sqlalchemy.engine import Connection, Row

from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import NombresConocidos
from asistente.cotizaciones.servicio import tope_mensual_alcanzado
from asistente.fabrica import Oferta
from asistente.proveedores.base import Disponibilidad, Mensaje, ProveedorIA, Tarifa
from asistente.registro import CapacidadIA, RegistroIA, ia_propuestas, ia_sesiones, ia_turnos
from asistente.sentido.contrato import PartidaVista
from asistente.sentido.disponibilidad import disponibilidad_de_sentido
from asistente.sentido.preparacion import MotivoDeNegativa, RevisionNegada, preparar_vista
from asistente.sentido.revisor import (
    ResultadoRevision,
    RevisorIA,
    TopesDeRevision,
    fichas_de_entrada,
    mensaje_de_la_vista,
    quien_anotado,
)

__all__ = [
    "NO_CONECTADA",
    "TOPE_MENSUAL",
    "AvisoInexistente",
    "AvisoYaDecidido",
    "CostoDelLibro",
    "MotivoDeNegativa",
    "RevisionNegada",
    "Revisora",
    "VistaPrevia",
    "costo_por_libro",
    "decidir_aviso",
    "disponibilidad",
    "elegir_revisora",
    "preparar_vista",
    "proyecto_del_libro",
    "revisar_libro",
    "vista_previa",
]

#: Lo que ve la persona sin ninguna oferta de la fábrica. Sin «IA» ni «modelo» (como A).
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
    #: Sin proveedor, a dónde iría el texto con el que hay (para `/disponible`); `None`, ninguno.
    envia_fuera_del_equipo: bool | None = None


def disponibilidad(revisora: Revisora, gastado: Decimal) -> Disponibilidad:
    """Si se puede revisar: sin proveedor, su motivo; la de `disponibilidad_de_sentido`; y el tope
    mensual de D3 (RNF-32: lo gastado en el mes por toda la instalación, de A)."""
    if revisora.proveedor is None:
        return Disponibilidad(False, revisora.motivo)
    propia = disponibilidad_de_sentido(revisora.configuracion, revisora.proveedor)
    if propia.disponible and tope_mensual_alcanzado(gastado):
        return Disponibilidad(False, TOPE_MENSUAL)
    return propia


def elegir_revisora(
    ofertas: Mapping[str, Oferta],
    *,
    configuracion: ConfiguracionIA,
    preferido: str,
    tarifa_de: Callable[[ProveedorIA], Tarifa],
) -> Revisora:
    """Quién revisa entre las ofertas de la fábrica para «sentido» (T10), como `elegir_lectora` de
    A: el preferido del administrador primero y después los demás, sin cambiar en silencio (la
    disponibilidad dice a dónde va el texto). El primero que B ofrece (`disponibilidad_de_sentido`:
    el permiso de la empresa y D2; con D2 = «No», ninguno de nube). Si ninguno, NO lleva proveedor
    (revisión de seguridad de T10, G5: uno que no se puede usar no queda a mano de nadie): el motivo
    es el del primero que hay (o el de la oferta del preferido) y a dónde iría queda aparte, para
    `/disponible`. El tope por revisión es el del administrador (`tope_usd`)."""
    topes = TopesDeRevision(costo=configuracion.tope_usd)
    orden = [preferido, *(nombre for nombre in ofertas if nombre != preferido)]
    hay = [p for nombre in orden if nombre in ofertas and (p := ofertas[nombre][0]) is not None]
    elegido = next((p for p in hay if disponibilidad_de_sentido(configuracion, p).disponible), None)
    if elegido is not None:
        return Revisora(elegido, tarifa_de(elegido), configuracion, topes)
    sin_revisora = Tarifa(Decimal(0), Decimal(0))
    if hay:
        motivo = disponibilidad_de_sentido(configuracion, hay[0]).motivo
        return Revisora(
            None, sin_revisora, configuracion, topes, motivo or NO_CONECTADA,
            envia_fuera_del_equipo=hay[0].envia_fuera_del_equipo,
        )  # fmt: skip
    motivo = ofertas[preferido][1] if preferido in ofertas else ""
    return Revisora(None, sin_revisora, configuracion, topes, motivo or NO_CONECTADA)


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
    return preparar_vista(datos, nombre, topes, nombres)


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
    fichas = fichas_de_entrada([Mensaje("usuario", texto=texto)])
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
    pedida_por: str = "",
) -> ResultadoRevision | RevisionNegada:
    """Los pasos del módulo; `RevisionNegada` si alguno lo niega antes de enviar nada. La sesión
    anota quién pidió la revisión (`pedida_por`, H19): solo esa persona o quien revisa decide."""
    vista = _preparar(datos, nombre, proveedor, topes, configuracion, nombres)
    if isinstance(vista, RevisionNegada):
        return vista
    revisor = RevisorIA(
        proveedor,
        tarifa,
        registro=registro,
        proyecto=proyecto_del_libro(datos),
        topes=topes,
        pedida_por=pedida_por,
    )
    return revisor.revisar_con_detalle(vista)


# --- la decisión de un aviso (RF-239) ---------------------------------------------------------


def _pedida_por(pedido: str) -> str:
    """Quién pidió la revisión, leído del pedido de su sesión («…; pedida_por=Ana <ana>»)."""
    campos = dict(campo.partition("=")[::2] for campo in pedido.split("; "))
    return campos.get("pedida_por", "")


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
    *,
    puede_revisar: bool = False,
) -> None:
    """Pasa el aviso de `pendiente` a `estado` una sola vez (`decidir_con_conteo` de A, que
    confirma en el acto). `AvisoInexistente` si no es un aviso de una revisión de sentido, o si
    `quien` no la pidió y no puede revisar (H19: para esa persona, el aviso no existe);
    `AvisoYaDecidido` si otra decisión llegó antes."""
    existe = conexion.execute(
        select(ia_propuestas.c.id, ia_sesiones.c.pedido)
        .join(ia_sesiones, ia_sesiones.c.id == ia_propuestas.c.sesion_id)
        .where(
            ia_propuestas.c.sesion_id == sesion,
            ia_propuestas.c.propuesta == aviso,
            ia_sesiones.c.capacidad == CapacidadIA.SENTIDO.value,
        )
    ).first()
    if existe is None or not (puede_revisar or _pedida_por(existe.pedido) == quien_anotado(quien)):
        raise AvisoInexistente(f"No hay ningún aviso {aviso} en la revisión n.º {sesion}.")
    registro = RegistroIA(conexion, ahora, confirmar=True)
    if registro.decidir_con_conteo(sesion, aviso, estado, quien) != 1:
        raise AvisoYaDecidido(f"El aviso {aviso} ya estaba decidido.")


# --- el informe de costo por libro (RF-242) ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CostoDelLibro:
    """Lo que costaron las revisiones de sentido de un libro: cuántas, sus turnos, sus fichas y la
    suma de `ia_turnos.costo` (USD, con la tarifa con que se registró cada turno)."""

    revisiones: int
    turnos: int
    entrada: int
    salida: int
    costo: Decimal


def costo_por_libro(conexion: Connection) -> dict[str, CostoDelLibro]:
    """El informe de costo por libro (RF-242; §3.10; plan maestro §6, punto 5), de solo lectura:
    las sesiones de sentido agrupadas por `proyecto` («libro:» y el principio del SHA-256 del
    libro), con la suma de los turnos de esas sesiones. Las de otra capacidad no cuentan."""
    revisiones = conexion.execute(
        select(ia_sesiones.c.id, ia_sesiones.c.proyecto).where(
            ia_sesiones.c.capacidad == CapacidadIA.SENTIDO.value
        )
    ).all()
    turnos: dict[int, list[Row[tuple[int, int, int, str]]]] = {}
    for turno in conexion.execute(
        select(ia_turnos.c.sesion_id, ia_turnos.c.entrada, ia_turnos.c.salida, ia_turnos.c.costo)
    ):
        turnos.setdefault(turno.sesion_id, []).append(turno)
    informe: dict[str, CostoDelLibro] = {}
    for sesion, proyecto in revisiones:
        propios = turnos.get(sesion, [])
        antes = informe.get(proyecto, CostoDelLibro(0, 0, 0, 0, Decimal(0)))
        informe[proyecto] = CostoDelLibro(
            antes.revisiones + 1,
            antes.turnos + len(propios),
            antes.entrada + sum(t.entrada for t in propios),
            antes.salida + sum(t.salida for t in propios),
            antes.costo + sum((Decimal(t.costo) for t in propios), Decimal(0)),
        )
    return informe
