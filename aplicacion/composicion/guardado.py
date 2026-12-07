"""Guardar una composición: `guardar_composicion` (UC-10 y UC-11, RB-3) y el botón «Guardar
composición» de la pantalla (`guardar_desde_tablas`). Escriben filas, nunca confirman: el `commit`
es de quien llama, y solo con resultado.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from aplicacion.cifras import texto_de_cifra
from aplicacion.composicion.edicion import motivo_para_no_reemplazar
from aplicacion.composicion.evaluacion import _historial_de_rendimiento
from aplicacion.composicion.mensajes import (
    MENSAJE_CONDICIONES_OBLIGATORIAS,
    MENSAJE_SIN_JUSTIFICACION,
    MENSAJE_SIN_RENDIMIENTO_NUEVO,
)
from aplicacion.composicion.tablas import ComposicionInvalida, composicion_desde_tablas, desglose
from aplicacion.listas_para_armar import lista_de_hoy
from core.catalog import Catalogo, advertencia_rendimiento, justificar_rendimiento
from core.contracts.apu import ComposicionAPU, ResultadoAPU
from core.contracts.dominio import Dominio
from core.verification.informe import DECIMALES_PRESENTACION
from core.verification.texto import formatear_decimal

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core import models
    from core.catalog import ResumenCarga


def presentar(valor: Decimal) -> str:
    """Un `Decimal` como lo presenta el sistema: dos decimales, con la fuente única (INV-045)."""
    return formatear_decimal(valor, DECIMALES_PRESENTACION)


@dataclass(frozen=True, slots=True)
class Guardado:
    """Lo que dejo `guardar_composicion`: el desglose guardado o el motivo para no guardar."""

    resultado: ResultadoAPU | None = None
    motivo: str | None = None

    def __post_init__(self) -> None:
        if (self.resultado is None) == (self.motivo is None):
            raise ValueError("un Guardado lleva exactamente uno de los dos: resultado o motivo")


@dataclass(frozen=True, slots=True)
class _Escrito:
    """Lo que escribió un guardado: la lista donde quedaron los precios y el resumen del núcleo
    (`ResumenCarga.variantes`, los insumos creados por llegar con otro precio)."""

    lista: models.ListaPrecios
    resumen: ResumenCarga


def _guardar_composicion(
    sesion: Session,
    composicion: ComposicionAPU,
    dominio: Dominio,
    fecha: date,
    condiciones: str,
) -> tuple[Guardado, _Escrito | None]:
    """`guardar_composicion` con lo que escribió (`None` con motivo: no escribió nada)."""
    catalogo = Catalogo(sesion)
    try:
        partida = catalogo.partida(composicion.codigo_partida)
    except KeyError:
        partida = None
    else:
        motivo = motivo_para_no_reemplazar(partida.descripcion, partida.unidad, composicion)
        if motivo is not None:
            return Guardado(motivo=motivo), None
    # MP-1, Tarea 3 (O-13): los precios tecleados van a la lista para armar de `fecha`, derivada
    # de la vigente si hace falta; nunca a una lista vieja. Se pide después del motivo para no
    # crear una lista que no se usará.
    lista = lista_de_hoy(sesion, fecha, nueva_si_usada=False)
    if partida is None:
        resumen = catalogo.cargar_composicion(composicion, lista, dominio, fecha, condiciones)
    else:
        resumen = catalogo.reemplazar_composicion(composicion, lista, dominio, fecha, condiciones)
    return Guardado(resultado=desglose(composicion)), _Escrito(lista, resumen)


def guardar_composicion(
    sesion: Session,
    composicion: ComposicionAPU,
    dominio: Dominio,
    fecha: date,
    condiciones: str,
) -> Guardado:
    """Persiste la composicion: UC-10 si la partida no existe, UC-11 si ya existe.

    Sobre una partida existente, `motivo_para_no_reemplazar` decide antes de escribir: una
    composicion sin lineas borraria el desglose, y una cabecera distinta se descartaria en silencio
    (`reemplazar_composicion` solo sustituye lineas y rendimiento). En ese caso devuelve el motivo
    y no escribe nada. Los precios van a la lista de hoy (`lista_de_hoy` con
    `nueva_si_usada=False`, MP-1 Tarea 3): `SinListaParaArmar` sin lista para armar o con la
    vigente en otra moneda que la carpeta, antes de escribir. **No confirma**: el `commit` lo
    decide quien llama.
    """
    return _guardar_composicion(sesion, composicion, dominio, fecha, condiciones)[0]


@dataclass(frozen=True, slots=True)
class ResultadoGuardado:
    """Lo que dejó `guardar_desde_tablas`: con `precio_unitario` (texto presentado) y el
    `mensaje` de éxito de la página, o con el `motivo` para no guardar (nada se escribió)."""

    precio_unitario: str | None = None
    mensaje: str | None = None
    motivo: str | None = None
    justificada: bool = False
    avisos: tuple[str, ...] = ()


def _cuantos_rendimientos(catalogo: Catalogo, codigo: str) -> int:
    """Los rendimientos registrados de la partida; cero si todavia no existe (UC-10)."""
    try:
        return len(catalogo.rendimientos(codigo))
    except KeyError:
        return 0


def guardar_desde_tablas(
    sesion: Session,
    codigo: str,
    descripcion: str,
    unidad: str,
    dominio: Dominio,
    rendimiento: str,
    filas_materiales: Sequence[Mapping[str, str]],
    filas_equipos: Sequence[Mapping[str, str]],
    filas_mano_obra: Sequence[Mapping[str, str]],
    *,
    fecha: date,
    condiciones: str,
    justificacion: str | None = None,
) -> ResultadoGuardado:
    """El botón «Guardar composicion» de la página (`_guardar`), sin pintar y **sin confirmar**.

    `ComposicionInvalida` si faltan las condiciones (RF-33) o la composición no es válida, antes
    de escribir nada; `SinListaParaArmar` sin lista para armar a `fecha` o con la vigente en otra
    moneda que la carpeta (MP-1, Tarea 3), tampoco escribe. Los precios van a la lista de hoy
    (`guardar_composicion`). Sobre una partida existente, `motivo_para_no_reemplazar` decide
    (`ResultadoGuardado.motivo`). UC-06 4a: con la advertencia de rango a la vista (la misma que
    `evaluar_composicion`, sobre el histórico de antes de guardar), la justificación se registra
    en la misma transacción solo si el guardado registró un rendimiento nuevo y hay texto; si no,
    `avisos` trae el mensaje de la página.
    """
    return _guardar_desde_tablas(
        sesion,
        codigo,
        descripcion,
        unidad,
        dominio,
        rendimiento,
        filas_materiales,
        filas_equipos,
        filas_mano_obra,
        fecha=fecha,
        condiciones=condiciones,
        justificacion=justificacion,
    )[0]


def _guardar_desde_tablas(
    sesion: Session,
    codigo: str,
    descripcion: str,
    unidad: str,
    dominio: Dominio,
    rendimiento: str,
    filas_materiales: Sequence[Mapping[str, str]],
    filas_equipos: Sequence[Mapping[str, str]],
    filas_mano_obra: Sequence[Mapping[str, str]],
    *,
    fecha: date,
    condiciones: str,
    justificacion: str | None,
) -> tuple[ResultadoGuardado, _Escrito | None]:
    """`guardar_desde_tablas` con lo que escribió (`None` con motivo: no escribió nada)."""
    if not condiciones.strip():
        raise ComposicionInvalida(MENSAJE_CONDICIONES_OBLIGATORIAS)
    composicion = composicion_desde_tablas(
        codigo,
        descripcion,
        unidad,
        rendimiento,
        filas_materiales,
        filas_equipos,
        filas_mano_obra,
    )
    dispersion, _ = _historial_de_rendimiento(sesion, codigo)
    advertencia = advertencia_rendimiento(dispersion, composicion.rendimiento)

    catalogo = Catalogo(sesion)
    codigo_partida = composicion.codigo_partida
    antes = _cuantos_rendimientos(catalogo, codigo_partida)
    guardado, escrito = _guardar_composicion(sesion, composicion, dominio, fecha, condiciones)
    if guardado.resultado is None:
        return ResultadoGuardado(motivo=guardado.motivo), None

    justificada = False
    avisos: list[str] = []
    if advertencia:
        if _cuantos_rendimientos(catalogo, codigo_partida) == antes:
            avisos.append(MENSAJE_SIN_RENDIMIENTO_NUEVO)
        elif justificacion is not None and justificacion.strip():
            justificar_rendimiento(sesion, codigo_partida, justificacion, advertencia, fecha)
            justificada = True
        else:
            avisos.append(MENSAJE_SIN_JUSTIFICACION)
    # El aviso se lee en pantalla: coma decimal y punto de miles (el campo `precio_unitario` de la
    # respuesta sigue con punto, es el contrato).
    precio = presentar(guardado.resultado.precio_unitario)
    mensaje = (
        f"Composición guardada para la partida {codigo_partida}: precio unitario "
        f"{texto_de_cifra(Decimal(precio))}."
    )
    if justificada:  # UC-06, flujo 4a
        mensaje += (
            " Justificación de la advertencia registrada junto al rendimiento "
            f"{texto_de_cifra(composicion.rendimiento)}."
        )
    resultado = ResultadoGuardado(
        precio_unitario=precio, mensaje=mensaje, justificada=justificada, avisos=tuple(avisos)
    )
    return resultado, escrito
