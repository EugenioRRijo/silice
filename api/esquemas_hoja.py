"""Esquemas de `/v1/hoja` (T10, 3b-1; diseño §4.2 y §4.3).

Los montos viajan como `Monto {texto, exacto}`: `texto` a dos decimales (como la página clásica) y
`exacto` sin redondear; ningún `float` en el JSON. Los conteos son enteros. Las rebanadas 3b-2 y
3b-3 añaden aquí las vistas de cada pestaña; la 3c-1, el cuerpo y la respuesta de la edición del
espacio (E1).

Este módulo es la puerta: los esquemas viven en `esquemas_hoja_base` (montos, resumen, versiones,
borradores), `esquemas_hoja_vistas` (una respuesta por pestaña), `esquemas_hoja_edicion` (cuerpos y
respuestas de la edición) y `esquemas_hoja_versiones` (guardar, versiones nuevas, cadena y partidas
a mano), y se reexportan aquí para que las rutas y las pruebas sigan importando de un solo lugar.
El contrato no cambia: los nombres de componente, el orden de los campos y las descripciones son
los de `docs/api.json`.
"""

from __future__ import annotations

from dataclasses import asdict

from pydantic import BaseModel

from api.esquemas_hoja_base import (
    BaseAbiertaRespuesta,
    BorradorAbierto,
    BorradorHojaRespuesta,
    BorradorNuevo,
    HallazgosHojaRespuesta,
    ImportacionDeObraRespuesta,
    ImportacionesRespuesta,
    InstantaneaHojaRespuesta,
    MontoHojaRespuesta,
    ResumenHojaRespuesta,
    Texto500,
    VersionesHojaRespuesta,
    VersionHojaRespuesta,
    base_a_respuesta,
    importaciones_a_respuesta,
    monto_a_respuesta,
    resumen_a_respuesta,
    version_a_respuesta,
)
from api.esquemas_hoja_edicion import (
    AgregarLineaApu,
    AntesYDespuesRespuesta,
    BorradoresHojaRespuesta,
    BorradorRetomableRespuesta,
    CambioDeInsumo,
    CambioHojaRespuesta,
    CambiosHojaRespuesta,
    EdicionApu,
    EdicionApuRespuesta,
    EdicionCantidades,
    EdicionCantidadesRespuesta,
    EdicionEspacio,
    EdicionEspacioRespuesta,
    EdicionParametros,
    EdicionParametrosRespuesta,
    EdicionPlan,
    EdicionPlanRespuesta,
    EdicionRendimientos,
    EdicionRendimientosRespuesta,
    EdicionSecuencial,
    FilaDeCantidad,
    FilaDePlanCuerpo,
    FilaDeTabla,
    InsumoHojaRespuesta,
    InsumosHojaRespuesta,
    LineasDeApu,
    NombreDeColumna,
    PartidaAntesYDespuesRespuesta,
    QuitarLineaApu,
    TablasEspacioCuerpo,
    TextoDeLinea,
    TipoDeLinea,
    _monto_o_nada,
    antes_y_despues_a_respuesta,
    borradores_a_respuesta,
    cambios_a_respuesta,
    insumos_a_respuesta,
)
from api.esquemas_hoja_versiones import (
    _AAAA_MM_DD,
    AgregarPartida,
    CadenaHojaRespuesta,
    ConvertirVersion,
    CotizarVersion,
    GuardarVersion,
    PartidaQuitadaRespuesta,
    QuitarPartida,
    Referencia,
    RestaurarVersion,
    RetirarCotizacion,
    VersionNuevaRespuesta,
    cadena_a_respuesta,
    version_nueva_a_respuesta,
)
from api.esquemas_hoja_vistas import (
    CampoParametroRespuesta,
    CantidadDerivadaRespuesta,
    ColumnaApuRespuesta,
    ColumnaPrecioRespuesta,
    ColumnaTablaRespuesta,
    DetalleApuRespuesta,
    EstadoFilaRespuesta,
    FilaCierreRespuesta,
    FilaPlanRespuesta,
    FilaPrecioRespuesta,
    FilaPresupuestoRespuesta,
    GrupoApuRespuesta,
    MetricasApuRespuesta,
    OpcionListaRespuesta,
    PartidaListaRespuesta,
    PreciosHojaRespuesta,
    PuntoCurvaRespuesta,
    RegistroCambioRespuesta,
    TablaEspacioRespuesta,
    TrazabilidadHojaRespuesta,
    VistaApuRespuesta,
    VistaEquilibrioRespuesta,
    VistaEspacioRespuesta,
    VistaParametrosRespuesta,
    VistaPlanRespuesta,
    VistaPresupuestoRespuesta,
    precios_a_respuesta,
    trazabilidad_a_respuesta,
    vista_apu_a_respuesta,
    vista_equilibrio_a_respuesta,
    vista_espacio_a_respuesta,
    vista_parametros_a_respuesta,
    vista_plan_a_respuesta,
    vista_presupuesto_a_respuesta,
)
from aplicacion.hoja_guardado import Guardado


# `GuardadoRespuesta` se queda aquí y no en `esquemas_hoja_versiones`: hay otras con el mismo nombre
# (`rutas/composicion`, `rutas/reajuste`) y FastAPI nombra el componente con el módulo, así que
# moverla cambiaría `api__esquemas_hoja__GuardadoRespuesta` en `docs/api.json`.
class GuardadoRespuesta(BaseModel):
    codigo: str
    proyecto: str
    cambios: int
    total: MontoHojaRespuesta
    primera: bool
    mensaje: str
    #: A.6: falso si solo se guardó el desglose (`codigo` es la abierta, que sigue igual).
    version_nueva: bool
    desgloses: int


def guardado_a_respuesta(guardado: Guardado) -> GuardadoRespuesta:
    return GuardadoRespuesta(**asdict(guardado))  # `total` (Monto) llega como {texto, exacto}


__all__ = [
    "AgregarLineaApu",
    "AgregarPartida",
    "AntesYDespuesRespuesta",
    "BaseAbiertaRespuesta",
    "BorradorAbierto",
    "BorradorHojaRespuesta",
    "BorradorNuevo",
    "BorradorRetomableRespuesta",
    "BorradoresHojaRespuesta",
    "CadenaHojaRespuesta",
    "CambioDeInsumo",
    "CambioHojaRespuesta",
    "CambiosHojaRespuesta",
    "CampoParametroRespuesta",
    "CantidadDerivadaRespuesta",
    "ColumnaApuRespuesta",
    "ColumnaPrecioRespuesta",
    "ColumnaTablaRespuesta",
    "ConvertirVersion",
    "CotizarVersion",
    "DetalleApuRespuesta",
    "EdicionApu",
    "EdicionApuRespuesta",
    "EdicionCantidades",
    "EdicionCantidadesRespuesta",
    "EdicionEspacio",
    "EdicionEspacioRespuesta",
    "EdicionParametros",
    "EdicionParametrosRespuesta",
    "EdicionPlan",
    "EdicionPlanRespuesta",
    "EdicionRendimientos",
    "EdicionRendimientosRespuesta",
    "EdicionSecuencial",
    "EstadoFilaRespuesta",
    "FilaCierreRespuesta",
    "FilaDeCantidad",
    "FilaDePlanCuerpo",
    "FilaDeTabla",
    "FilaPlanRespuesta",
    "FilaPrecioRespuesta",
    "FilaPresupuestoRespuesta",
    "GrupoApuRespuesta",
    "GuardadoRespuesta",
    "GuardarVersion",
    "HallazgosHojaRespuesta",
    "ImportacionDeObraRespuesta",
    "ImportacionesRespuesta",
    "InstantaneaHojaRespuesta",
    "InsumoHojaRespuesta",
    "InsumosHojaRespuesta",
    "LineasDeApu",
    "MetricasApuRespuesta",
    "MontoHojaRespuesta",
    "NombreDeColumna",
    "OpcionListaRespuesta",
    "PartidaAntesYDespuesRespuesta",
    "PartidaListaRespuesta",
    "PartidaQuitadaRespuesta",
    "PreciosHojaRespuesta",
    "PuntoCurvaRespuesta",
    "QuitarLineaApu",
    "QuitarPartida",
    "Referencia",
    "RegistroCambioRespuesta",
    "RestaurarVersion",
    "ResumenHojaRespuesta",
    "RetirarCotizacion",
    "TablaEspacioRespuesta",
    "TablasEspacioCuerpo",
    "Texto500",
    "TextoDeLinea",
    "TipoDeLinea",
    "TrazabilidadHojaRespuesta",
    "VersionHojaRespuesta",
    "VersionNuevaRespuesta",
    "VersionesHojaRespuesta",
    "VistaApuRespuesta",
    "VistaEquilibrioRespuesta",
    "VistaEspacioRespuesta",
    "VistaParametrosRespuesta",
    "VistaPlanRespuesta",
    "VistaPresupuestoRespuesta",
    "_AAAA_MM_DD",
    "_monto_o_nada",
    "antes_y_despues_a_respuesta",
    "base_a_respuesta",
    "borradores_a_respuesta",
    "cadena_a_respuesta",
    "cambios_a_respuesta",
    "guardado_a_respuesta",
    "importaciones_a_respuesta",
    "insumos_a_respuesta",
    "monto_a_respuesta",
    "precios_a_respuesta",
    "resumen_a_respuesta",
    "trazabilidad_a_respuesta",
    "version_a_respuesta",
    "version_nueva_a_respuesta",
    "vista_apu_a_respuesta",
    "vista_equilibrio_a_respuesta",
    "vista_espacio_a_respuesta",
    "vista_parametros_a_respuesta",
    "vista_plan_a_respuesta",
    "vista_presupuesto_a_respuesta",
]
