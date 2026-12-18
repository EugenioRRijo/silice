"""Una lectura de cotización tal como quedó en el registro `ia_*` (capacidad A, §3.4 y §3.12; T9).

`lectura_registrada` arma, desde las filas que escribió `leer_cotizacion` (T7), lo que la API
responde al leer y al volver a pedir la lectura (`GET /v1/cotizaciones/lecturas/{id}`): UN solo
camino para las dos, con los estados de las propuestas al día. El registro es la fuente: la
sesión da el motivo de fin (y de él, el estado y el mensaje, los mismos de `servicio.fin_de`);
`ia_propuestas`, cada propuesta con su línea y su cita; `ia_llamadas`, los rechazos (`resultado =
"rechazo"`, con la causa en `motivo` y el detalle en `respuesta`) y los ilegibles. Si la lectura
terminó fuera del esquema, su única fila de rechazo es el de toda la lectura, no el de una línea.

Una sesión sin motivo de fin está `en_curso` (`EstadoLectura.EN_CURSO`): el registro confirma cada
escritura y la lectura puede estar esperando al proveedor, o la cortó un proceso que se cerró a
medias. Solo lee.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from sqlalchemy import select
from sqlalchemy.engine import Connection, RowMapping

from asistente.cotizaciones.esquema import Ilegible, LineaDeCotizacion
from asistente.cotizaciones.servicio import EstadoLectura, PropuestaDeObservacion, fin_de
from asistente.cotizaciones.validacion import LineaRechazada
from asistente.orquestador import MotivoFin
from asistente.propuestas import EstadoPropuesta
from asistente.registro import CapacidadIA, ia_llamadas, ia_propuestas, ia_sesiones
from asistente.validacion import Causa, Rechazo

__all__ = ["LecturaRegistrada", "lectura_registrada", "vista_del_rechazo"]

_MENSAJE_EN_CURSO: Final = "La lectura todavía no terminó."
#: Lo más largo que se muestra de un texto de una línea rechazada (el fragmento del esquema).
_LARGO_MAXIMO: Final = 300


@dataclass(frozen=True, slots=True)
class LecturaRegistrada:
    sesion: int
    estado: EstadoLectura
    motivo: MotivoFin | None
    mensaje: str
    propuestas: tuple[PropuestaDeObservacion, ...]
    rechazos: tuple[LineaRechazada, ...]
    ilegibles: tuple[Ilegible, ...]
    rechazo_de_la_lectura: Rechazo | None
    #: Lo que duró, de la apertura al cierre de la sesión; `None` si no terminó.
    segundos: int | None


def _propuesta(fila: RowMapping) -> PropuestaDeObservacion:
    (linea,) = json.loads(str(fila["filas"]))
    cita = json.loads(str(fila["citas"]))
    return PropuestaDeObservacion(
        str(fila["propuesta"]),
        LineaDeCotizacion.model_validate({**linea, "cita": cita}),
        EstadoPropuesta(str(fila["estado"])),
    )


def _rechazo(fila: RowMapping) -> Rechazo:
    return Rechazo(Causa(str(fila["motivo"])), str(fila["respuesta"] or ""))


def lectura_registrada(conexion: Connection, sesion: int) -> LecturaRegistrada | None:
    """La lectura `sesion` (una sesión con `capacidad="cotizaciones"`), o `None` si no hay."""
    fila = (
        conexion.execute(
            select(ia_sesiones).where(
                ia_sesiones.c.id == sesion,
                ia_sesiones.c.capacidad == CapacidadIA.COTIZACIONES.value,
            )
        )
        .mappings()
        .one_or_none()
    )
    if fila is None:
        return None
    motivo = None if fila["motivo_fin"] is None else MotivoFin(fila["motivo_fin"])
    fin = None if motivo is None else fin_de(motivo)
    estado, mensaje = (EstadoLectura.EN_CURSO, _MENSAJE_EN_CURSO) if fin is None else fin
    propuestas = conexion.execute(
        select(ia_propuestas)
        .where(ia_propuestas.c.sesion_id == sesion)
        .order_by(ia_propuestas.c.id)
    ).mappings()
    llamadas = list(
        conexion.execute(
            select(ia_llamadas).where(ia_llamadas.c.sesion_id == sesion).order_by(ia_llamadas.c.id)
        ).mappings()
    )
    rechazos = [f for f in llamadas if f["resultado"] == "rechazo"]
    de_la_lectura = motivo is MotivoFin.ESQUEMA_INVALIDO and len(rechazos) == 1
    return LecturaRegistrada(
        sesion=sesion,
        estado=estado,
        motivo=motivo,
        mensaje=mensaje,
        propuestas=tuple(_propuesta(p) for p in propuestas),
        rechazos=()
        if de_la_lectura
        else tuple(LineaRechazada(json.loads(f["argumentos"]), _rechazo(f)) for f in rechazos),
        ilegibles=tuple(
            Ilegible.model_validate(json.loads(f["argumentos"]))
            for f in llamadas
            if f["resultado"] == "ilegible"
        ),
        rechazo_de_la_lectura=_rechazo(rechazos[0]) if de_la_lectura else None,
        segundos=None
        if fila["fin"] is None
        else int((fila["fin"] - fila["inicio"]).total_seconds()),
    )


def _texto(valor: object) -> str | None:
    return valor[:_LARGO_MAXIMO] if isinstance(valor, str) else None


def vista_del_rechazo(original: Mapping[str, object]) -> tuple[str | None, str | None, str | None]:
    """`(insumo, precio, fragmento)` de una línea rechazada tal como llegó del modelo, para que la
    persona sepa cuál teclear: solo lo que llegó como texto, recortado. Lo demás no se muestra."""
    cita = original.get("cita")
    fragmento = cita.get("fragmento") if isinstance(cita, Mapping) else None
    return _texto(original.get("insumo")), _texto(original.get("precio")), _texto(fragmento)
