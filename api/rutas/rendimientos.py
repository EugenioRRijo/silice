"""Rutas de rendimientos auditables y ejecuciones (UC-06, Sesion I6.2).

RF-25 (registro con trazabilidad a la ejecucion), RF-26 (historico con dispersion y propuesta) y
RF-27 (advertencia cuando el valor se aparta del comportamiento observado, **sin impedir** el
registro: la respuesta es 201 con el campo `advertencia`). La regla y el registro viven en
`aplicacion/rendimientos.py` (la advertencia de rango y, con el extra `ml`, el veredicto del
detector de anomalias); esta ruta solo traduce HTTP.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, status

from api.acceso import EDITAR, LEER
from api.dependencias import SesionDeEscrituraDep, SesionDep
from api.esquemas import (
    DispersionRespuesta,
    EjecucionPeticion,
    EjecucionRespuesta,
    PropuestaRendimientoRespuesta,
    RegistroRendimientoRespuesta,
    RendimientoPeticion,
    RendimientoRespuesta,
    RendimientosRespuesta,
    decimal_desde_texto,
)
from api.presentacion import exacto
from aplicacion.elaboracion import ejecuciones
from aplicacion.rendimientos import (
    historico_de_rendimientos,
    registrar_obra_ejecutada,
    registrar_rendimiento_advertido,
)
from core.contracts.apu import Rendimiento, TipoRendimiento

if TYPE_CHECKING:
    from aplicacion.rendimientos import DispersionRendimiento, PropuestaRendimiento

router = APIRouter(tags=["rendimientos"])

#: El tipo por su texto: buscarlo no lanza, así el texto desconocido lleva su propio mensaje.
_TIPOS = {tipo.value: tipo for tipo in TipoRendimiento}


@router.post(
    "/ejecuciones",
    response_model=EjecucionRespuesta,
    status_code=status.HTTP_201_CREATED,
    dependencies=EDITAR,
)
def crear_ejecucion(
    sesion: SesionDeEscrituraDep, peticion: EjecucionPeticion
) -> EjecucionRespuesta:
    """Registra una obra ejecutada (referencia unica) y confirma la transaccion."""
    ejecucion = registrar_obra_ejecutada(
        sesion,
        referencia=peticion.referencia,
        fecha_inicio=peticion.fecha_inicio,
        fecha_fin=peticion.fecha_fin,
        descripcion=peticion.descripcion,
    )
    return EjecucionRespuesta.model_validate(ejecucion)


@router.get("/ejecuciones", response_model=list[EjecucionRespuesta], dependencies=LEER)
def listar_ejecuciones(sesion: SesionDep) -> list[EjecucionRespuesta]:
    """Obras ejecutadas registradas, de la mas antigua a la mas reciente."""
    return [EjecucionRespuesta.model_validate(e) for e in ejecuciones(sesion)]


@router.get(
    "/partidas/{codigo}/rendimientos", response_model=RendimientosRespuesta, dependencies=LEER
)
def obtener_rendimientos(sesion: SesionDep, codigo: str) -> RendimientosRespuesta:
    """El historico de la partida con su dispersion y su propuesta (RF-26)."""
    leido = historico_de_rendimientos(sesion, codigo)  # KeyError -> 404 si la partida no existe
    return RendimientosRespuesta(
        historico=[_a_rendimiento_respuesta(r) for r in leido.historico],
        dispersion=_a_dispersion_respuesta(leido.dispersion)
        if leido.dispersion is not None
        else None,
        propuesta=propuesta_respuesta(leido.propuesta),
    )


@router.post(
    "/partidas/{codigo}/rendimientos",
    response_model=RegistroRendimientoRespuesta,
    status_code=status.HTTP_201_CREATED,
    dependencies=EDITAR,
)
def crear_rendimiento(
    sesion: SesionDeEscrituraDep, codigo: str, peticion: RendimientoPeticion
) -> RegistroRendimientoRespuesta:
    """RF-25 + RF-27: registra el rendimiento y advierte si se aparta de lo observado.

    La advertencia se evalua contra el comportamiento observado ANTES de este registro (el valor
    nuevo no participa de su propio rango) y nunca impide: con un valor valido la respuesta es 201
    con el registro hecho y la transaccion confirmada, haya advertencia o no. La unica excepcion
    que trae UC-06 4a es una justificacion en blanco junto a una advertencia (422, ver abajo).

    UC-06, flujo 4a (INV-093): si hubo advertencia y la peticion trae `justificacion`, se registra
    con `justificar_rendimiento`, que la liga al ultimo rendimiento de la partida, el que esta
    misma peticion acaba de registrar en su transaccion (revision de arquitectura de C6, N-5). Sin
    advertencia la justificacion se ignora: el cliente no sabe de antemano si la habra, y
    rechazarla impediria un registro que RF-27 no impide. Si el nucleo la rechaza (en blanco), se
    deshace tambien el rendimiento y la respuesta es 422: la peticion es una sola operacion.
    """
    valor = decimal_desde_texto(peticion.valor, "valor")
    tipo = _TIPOS.get(peticion.tipo)
    if tipo is None:  # el ValueError es el 422 del manejador global
        raise ValueError(
            f"tipo de rendimiento desconocido: {peticion.tipo!r} (use 'estimado' o 'medido')"
        )
    registrado = registrar_rendimiento_advertido(
        sesion,
        codigo,  # KeyError -> 404 si la partida no existe
        valor=valor,
        tipo=tipo,
        fecha=peticion.fecha,
        condiciones=peticion.condiciones,
        referencia_ejecucion=peticion.referencia_ejecucion,
        justificacion=peticion.justificacion,
    )
    return RegistroRendimientoRespuesta(
        rendimiento=_a_rendimiento_respuesta(registrado.rendimiento),
        advertencia=registrado.advertencia,
        justificacion=registrado.justificacion,
    )


# ---------------------------------------------------------------------------------------------
# Ayudantes
# ---------------------------------------------------------------------------------------------


def propuesta_respuesta(
    propuesta: PropuestaRendimiento | None,
) -> PropuestaRendimientoRespuesta | None:
    """La propuesta de `proponer_rendimiento` como respuesta (RF-26); la usan esta ruta y el 409
    de `POST /presupuestos` (UC-01, flujo 3b)."""
    if propuesta is None:
        return None
    return PropuestaRendimientoRespuesta(
        rendimiento=_a_rendimiento_respuesta(propuesta.rendimiento),
        dispersion=_a_dispersion_respuesta(propuesta.dispersion),
    )


def _a_rendimiento_respuesta(rendimiento: Rendimiento) -> RendimientoRespuesta:
    return RendimientoRespuesta(
        valor=exacto(rendimiento.valor),
        tipo=rendimiento.tipo.value,
        fecha=rendimiento.fecha,
        condiciones=rendimiento.condiciones,
        referencia_ejecucion=rendimiento.referencia_ejecucion,
    )


def _a_dispersion_respuesta(dispersion: DispersionRendimiento) -> DispersionRespuesta:
    return DispersionRespuesta(
        observaciones=dispersion.observaciones,
        media=exacto(dispersion.media),
        minimo=exacto(dispersion.minimo),
        maximo=exacto(dispersion.maximo),
        medidos=dispersion.medidos,
        estimados=dispersion.estimados,
    )
