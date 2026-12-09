"""Esquemas de las vistas de cada pestaña de `/v1/hoja` (rebanadas 3b-2 y 3b-3).

Espacio, presupuesto, APU, plan, equilibrio, parámetros, trazabilidad y precios: la respuesta de
cada vista y la función que la arma desde la vista de `aplicacion.hoja_vista`. Reexportados por
`esquemas_hoja`.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field

from api.esquemas import ImpuestosRespuesta, impuestos_a_respuesta
from api.esquemas_hoja_base import (
    MontoHojaRespuesta,
    VersionHojaRespuesta,
    monto_a_respuesta,
    version_a_respuesta,
)
from api.esquemas_hoja_desperdicio import DesgloseGuardadoRespuesta, DesperdicioLineaRespuesta
from aplicacion.hoja_vista import (
    VistaApu,
    VistaEquilibrio,
    VistaEspacio,
    VistaParametros,
    VistaPlan,
    VistaPrecios,
    VistaPresupuesto,
    VistaTrazabilidad,
)
from aplicacion.impuestos import con_iva

# --- las vistas de las pestanas (3b-2) -------------------------------------------------------


class EstadoFilaRespuesta(BaseModel):
    severidad: str | None
    texto: str


class OpcionListaRespuesta(BaseModel):
    valor: str
    rotulo: str


class ColumnaTablaRespuesta(BaseModel):
    clave: str
    rotulo: str
    lista: list[OpcionListaRespuesta] | None


class TablaEspacioRespuesta(BaseModel):
    clave: str
    rotulo: str
    columnas: list[ColumnaTablaRespuesta]
    con_estado: bool


class CantidadDerivadaRespuesta(BaseModel):
    partida: str
    descripcion: str
    unidad: str
    cantidad: MontoHojaRespuesta
    origen: str


class VistaEspacioRespuesta(BaseModel):
    ayuda: str
    tablas: list[TablaEspacioRespuesta]
    filas: dict[str, list[dict[str, str]]]
    estado: dict[str, EstadoFilaRespuesta]
    derivadas: list[CantidadDerivadaRespuesta]
    total: MontoHojaRespuesta
    moneda: str
    pendientes: int
    vacio_mensaje: str | None


def vista_espacio_a_respuesta(vista: VistaEspacio) -> VistaEspacioRespuesta:
    return VistaEspacioRespuesta.model_validate(vista, from_attributes=True)


class FilaPresupuestoRespuesta(BaseModel):
    clave: str
    partida: str
    descripcion: str
    unidad: str
    cantidad: str
    cantidad_calculada: str
    escrita: bool
    pu: MontoHojaRespuesta | None
    total: MontoHojaRespuesta | None
    estado: EstadoFilaRespuesta
    #: Tarea 9: el renglón es de la versión (se quita); su nota de medición y su cálculo (con coma).
    quitable: bool
    nota: str | None
    calculo: str | None
    #: D8: el renglón viene de un tramo vial (su cantidad sale de la regla del tramo).
    de_tramo: bool = False
    #: El frente del renglón; `None` sin frente (pasada en navegador de la ola 2, D5).
    frente: str | None = None


class VistaPresupuestoRespuesta(BaseModel):
    filas: list[FilaPresupuestoRespuesta]
    total: MontoHojaRespuesta
    moneda: str
    vacio_mensaje: str | None
    #: Tarea 5b de F4: el IVA sobre el total (plan vial, Tarea 18). `total` sigue siendo el costo
    #: sin IVA.
    impuestos: ImpuestosRespuesta


def vista_presupuesto_a_respuesta(vista: VistaPresupuesto) -> VistaPresupuestoRespuesta:
    """La vista de `aplicacion.hoja_vista` más el IVA. Se calcula aquí, en la capa de la API, y no
    en `aplicacion/hoja/` (congelado por el experimento): sobre el total EXACTO, no su texto."""
    filas = [FilaPresupuestoRespuesta.model_validate(f, from_attributes=True) for f in vista.filas]
    return VistaPresupuestoRespuesta(
        filas=filas,
        total=monto_a_respuesta(vista.total),
        moneda=vista.moneda,
        vacio_mensaje=vista.vacio_mensaje,
        impuestos=impuestos_a_respuesta(con_iva(Decimal(vista.total.exacto))),
    )


class PartidaListaRespuesta(BaseModel):
    codigo: str
    descripcion: str


class ColumnaApuRespuesta(BaseModel):
    clave: str
    rotulo: str


class GrupoApuRespuesta(BaseModel):
    clave: str
    rotulo: str
    columnas: list[ColumnaApuRespuesta]
    filas: list[dict[str, str]]
    subtotal: MontoHojaRespuesta


class FilaCierreRespuesta(BaseModel):
    concepto: str
    monto: MontoHojaRespuesta
    nota: str


class MetricasApuRespuesta(BaseModel):
    materiales: MontoHojaRespuesta
    equipos: MontoHojaRespuesta
    mano_obra: MontoHojaRespuesta
    precio_unitario: MontoHojaRespuesta


class DetalleApuRespuesta(BaseModel):
    codigo: str
    descripcion: str
    unidad: str
    rendimiento: str
    grupos: list[GrupoApuRespuesta]
    cierre: list[FilaCierreRespuesta]
    metricas: MetricasApuRespuesta
    estados: list[str]
    solo_lectura_insumos: bool
    desperdicios: list[DesperdicioLineaRespuesta] = []
    desglose_guardado: DesgloseGuardadoRespuesta | None = None


class VistaApuRespuesta(BaseModel):
    partidas: list[PartidaListaRespuesta]
    sin_coincidencias: bool
    seleccionada: str | None
    detalle: DetalleApuRespuesta | None
    vacio_mensaje: str | None


def vista_apu_a_respuesta(vista: VistaApu) -> VistaApuRespuesta:
    return VistaApuRespuesta.model_validate(vista, from_attributes=True)


class FilaPlanRespuesta(BaseModel):
    partida: str
    valores: dict[str, str]


class PuntoCurvaRespuesta(BaseModel):
    periodo: str
    monto: MontoHojaRespuesta
    acumulado: MontoHojaRespuesta
    porcentaje: MontoHojaRespuesta


class VistaPlanRespuesta(BaseModel):
    hay_plan: bool
    partidas: list[str] = Field(
        description=(
            "Las partidas del presupuesto en su orden, con plan o sin él: las cuadrillas se "
            "ponen antes de hacer el plan"
        )
    )
    etiquetas: list[str]
    filas: list[FilaPlanRespuesta]
    curva: list[PuntoCurvaRespuesta]
    moneda: str
    mensaje: str | None


def vista_plan_a_respuesta(vista: VistaPlan) -> VistaPlanRespuesta:
    return VistaPlanRespuesta.model_validate(vista, from_attributes=True)


class VistaEquilibrioRespuesta(BaseModel):
    estado: str
    moneda: str
    venta: MontoHojaRespuesta
    costo_variable: MontoHojaRespuesta
    costo_fijo: MontoHojaRespuesta
    utilidad: MontoHojaRespuesta
    punto: MontoHojaRespuesta | None
    porcentaje: MontoHojaRespuesta | None
    periodo: str | None
    fraccion_periodo: str | None
    mensaje: str


def vista_equilibrio_a_respuesta(vista: VistaEquilibrio) -> VistaEquilibrioRespuesta:
    return VistaEquilibrioRespuesta.model_validate(vista, from_attributes=True)


class CampoParametroRespuesta(BaseModel):
    clave: str
    rotulo: str
    valor: str


class VistaParametrosRespuesta(BaseModel):
    campos: list[CampoParametroRespuesta]
    moneda_proyecto: str | None
    total: MontoHojaRespuesta
    puede_convertir: bool


def vista_parametros_a_respuesta(vista: VistaParametros) -> VistaParametrosRespuesta:
    return VistaParametrosRespuesta.model_validate(vista, from_attributes=True)


class RegistroCambioRespuesta(BaseModel):
    objeto: str
    clave: str
    campo: str
    antes: str
    despues: str
    fuente: str
    responsable: str
    fecha_hora: str


class TrazabilidadHojaRespuesta(BaseModel):
    versiones: list[VersionHojaRespuesta]
    registros: list[RegistroCambioRespuesta]
    vacio_mensaje: str | None


def trazabilidad_a_respuesta(vista: VistaTrazabilidad) -> TrazabilidadHojaRespuesta:
    return TrazabilidadHojaRespuesta(
        versiones=[version_a_respuesta(v) for v in vista.versiones],
        registros=[
            RegistroCambioRespuesta.model_validate(r, from_attributes=True) for r in vista.registros
        ],
        vacio_mensaje=vista.vacio_mensaje,
    )


class ColumnaPrecioRespuesta(BaseModel):
    clave: str
    rotulo: str
    numerica: bool


class FilaPrecioRespuesta(BaseModel):
    insumo: str
    codigo: str
    tipo: str
    precio: MontoHojaRespuesta
    lista: str
    moneda: str
    fecha_precio: str
    tasa: MontoHojaRespuesta | None
    fecha_tasa: str | None
    referencia: str
    cotizacion: str
    moneda_original: str
    precio_original: MontoHojaRespuesta | None
    fuente_tasa: str
    fuente: str
    propio: str
    erosion_usd: MontoHojaRespuesta | None
    erosion_bs: MontoHojaRespuesta | None
    erosion_pct: MontoHojaRespuesta | None
    erosion_indice: MontoHojaRespuesta | None
    estado: str


class PreciosHojaRespuesta(BaseModel):
    moneda: str
    fecha_evaluacion: str
    columnas: list[ColumnaPrecioRespuesta]
    filas: list[FilaPrecioRespuesta]


def precios_a_respuesta(vista: VistaPrecios) -> PreciosHojaRespuesta:
    return PreciosHojaRespuesta.model_validate(vista, from_attributes=True)
