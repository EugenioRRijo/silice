"""Cuerpos y respuestas de la edición de la hoja (3c-1 a 3c-3 y la Tarea 26).

Edición del espacio, de las cantidades, de los parámetros y del plan, del APU y del cambio de
insumo, líneas del APU con su antes y después, insumos, cambios y borradores retomables. Los topes
de cada campo son SUPUESTOS declarados del diseño §4.1. Reexportados por `esquemas_hoja`.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from api.esquemas_hoja_base import (
    MontoHojaRespuesta,
    ResumenHojaRespuesta,
    Texto500,
    monto_a_respuesta,
)
from api.esquemas_hoja_vistas import (
    VistaApuRespuesta,
    VistaEspacioRespuesta,
    VistaParametrosRespuesta,
    VistaPlanRespuesta,
    VistaPresupuestoRespuesta,
)
from api.presentacion import exacto_sin_ceros
from aplicacion.hoja import CambioEditado, FilaInsumo
from aplicacion.hoja_borradores import BorradorVivo
from aplicacion.hoja_lineas_apu import PartidaAntesYDespues
from aplicacion.hoja_vista import (
    monto,
)

# --- la edicion del espacio (3c-1, E1) ---------------------------------------------------------
#
# Topes del diseño (§4.1, D-9, SUPUESTOS declarados): una celda ≤ 500 caracteres y filas por tabla
# ≤ 5000 orígenes, 1000 ambientes, 1000 fuentes, 5000 puntos y 20000 vértices. Una fila admite
# hasta 40 columnas de nombre ≤ 64 caracteres (hardening: la mayor tiene 13).

NombreDeColumna = Annotated[str, Field(max_length=64)]
FilaDeTabla = Annotated[dict[NombreDeColumna, Texto500], Field(max_length=40)]


class TablasEspacioCuerpo(BaseModel):
    """Las cinco tablas del editor del espacio, completas; una ausente cuenta como vacía."""

    model_config = ConfigDict(extra="forbid")

    origenes: Annotated[list[FilaDeTabla], Field(max_length=5000)] = Field(default_factory=list)
    ambientes: Annotated[list[FilaDeTabla], Field(max_length=1000)] = Field(default_factory=list)
    fuentes: Annotated[list[FilaDeTabla], Field(max_length=1000)] = Field(default_factory=list)
    puntos: Annotated[list[FilaDeTabla], Field(max_length=5000)] = Field(default_factory=list)
    tramos: Annotated[list[FilaDeTabla], Field(max_length=20000)] = Field(default_factory=list)

    def como_filas(self) -> dict[str, list[dict[str, str]]]:
        return {nombre: getattr(self, nombre) for nombre in type(self).model_fields}


class EdicionEspacio(BaseModel):
    """`rev` es el que la persona vio (`ResumenHoja.rev`); un entero, no texto ni decimal."""

    rev: Annotated[int, Field(strict=True, ge=0)]
    tablas: TablasEspacioCuerpo


class EdicionEspacioRespuesta(BaseModel):
    """El borrador ya recalculado: su `rev` nuevo, el resumen y la vista del espacio (como R5)."""

    rev: int
    resumen: ResumenHojaRespuesta
    espacio: VistaEspacioRespuesta


# --- la edicion de las cantidades, los parametros y el plan (3c-2, E2 a E5) ---------------------
#
# Topes (D-9, SUPUESTOS declarados): cada texto ≤ 500 caracteres; hasta 20000 renglones de
# cantidades (más que los 5000 puntos del espacio: un punto deriva varias partidas); de 1 a 500
# periodos y hasta 5000 filas de plan (una por partida). `extra` prohibido: un campo desconocido es
# un cuerpo con otra forma.


class FilaDeCantidad(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clave: Texto500
    cantidad: Texto500


class EdicionCantidades(BaseModel):
    """Solo los renglones TOCADOS: el servidor arma la tabla completa del presupuesto."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    filas: Annotated[list[FilaDeCantidad], Field(max_length=20000)]

    def como_filas(self) -> list[dict[str, str]]:
        return [{"clave": f.clave, "cantidad": f.cantidad} for f in self.filas]


class EdicionCantidadesRespuesta(BaseModel):
    """El borrador ya recalculado: su `rev` nuevo, el resumen y la vista del presupuesto (R6)."""

    rev: int
    resumen: ResumenHojaRespuesta
    presupuesto: VistaPresupuestoRespuesta


class EdicionParametros(BaseModel):
    """Los CUATRO parametros de costo, como los textos de los cuadros de la clásica."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    fcas: Texto500
    bono_alimentacion: Texto500
    administracion: Texto500
    utilidad: Texto500

    def como_textos(self) -> dict[str, str]:
        return {
            "fcas": self.fcas,
            "bono_alimentacion": self.bono_alimentacion,
            "administracion": self.administracion,
            "utilidad": self.utilidad,
        }


class EdicionParametrosRespuesta(BaseModel):
    """El borrador ya recalculado: su `rev` nuevo, el resumen y la vista de parámetros (R10)."""

    rev: int
    resumen: ResumenHojaRespuesta
    parametros: VistaParametrosRespuesta


class FilaDePlanCuerpo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    partida: Texto500
    valores: Annotated[dict[Texto500, Texto500], Field(max_length=500)]


class EdicionPlan(BaseModel):
    """La matriz partida por periodo. Las etiquetas son distintas entre sí y ninguna es «partida»
    (es la columna de la partida en la matriz de la clásica)."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    etiquetas: Annotated[list[Texto500], Field(min_length=1, max_length=500)]
    filas: Annotated[list[FilaDePlanCuerpo], Field(max_length=5000)]

    @field_validator("etiquetas")
    @classmethod
    def _distintas(cls, etiquetas: list[str]) -> list[str]:
        if len(set(etiquetas)) != len(etiquetas) or "partida" in etiquetas:
            raise ValueError("etiquetas repetidas o reservadas")
        return etiquetas

    def como_filas(self) -> list[dict[str, str]]:
        return [{**f.valores, "partida": f.partida} for f in self.filas]


class EdicionPlanRespuesta(BaseModel):
    """El borrador ya recalculado: su `rev` nuevo, el resumen y la vista del plan (R8)."""

    rev: int
    resumen: ResumenHojaRespuesta
    plan: VistaPlanRespuesta


class EdicionSecuencial(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]


class EdicionRendimientos(BaseModel):
    """El plan desde los rendimientos (Tarea 21): las cuadrillas tecleadas por partida (texto; las
    lee `aplicacion.plan_rendimientos.cuadrillas_escritas`), las partidas que van en paralelo con
    la anterior y la unidad de los periodos."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    cuadrillas: Annotated[dict[Texto500, Texto500], Field(max_length=5000)]
    paralelas: Annotated[list[Texto500], Field(max_length=5000)]
    unidad: Literal["dia", "semana", "mes"]


class EdicionRendimientosRespuesta(EdicionPlanRespuesta):
    """Como E4, mas los avisos de las partidas sin rendimiento o con cantidad 0 (en orden)."""

    avisos: list[str]


# --- el APU, el cambio de insumo, los cambios y retomar (3c-3, E6 a E11) -----------------------
#
# Topes (D-9, SUPUESTOS declarados): cada texto ≤ 500 caracteres y a lo sumo 500 lineas por rubro de
# un APU (el mayor del caso medido tiene 4). `extra` prohibido.

LineasDeApu = Annotated[list[Texto500], Field(max_length=500)]


class EdicionApu(BaseModel):
    """El rendimiento y UNA cantidad por linea de cada rubro, en el orden del APU."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    rendimiento: Texto500
    materiales: LineasDeApu
    equipos: LineasDeApu
    mano_obra: LineasDeApu
    #: Un porcentaje de desperdicio por material («» sin desperdicio; 2026-11-13): con uno, la
    #: cantidad del material es su neta y el servidor guarda neta × (1 + porcentaje / 100).
    desperdicios: LineasDeApu | None = None


class EdicionApuRespuesta(BaseModel):
    """El borrador ya recalculado: su `rev` nuevo, el resumen y la vista del APU (como R7)."""

    rev: int
    resumen: ResumenHojaRespuesta
    apu: VistaApuRespuesta


class CambioDeInsumo(BaseModel):
    """`tipo` y `indice` los valida la hoja con el texto de la clasica; aqui solo la forma."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    tipo: Texto500
    indice: Annotated[int, Field(strict=True, ge=0, le=1_000_000)]
    insumo: Texto500


# --- agregar y quitar lineas del APU de la version y su antes y despues (Tarea 26) -------------
#
# Lo tecleado llega como texto tal cual (`strict`: una cifra enviada como numero es de otra forma) y
# lo lee la regla de las cifras en `aplicacion.hoja_edicion`; `extra` prohibido.

TipoDeLinea = Literal["material", "equipo", "mano_obra"]
TextoDeLinea = Annotated[str, Field(strict=True, max_length=500)]


class AgregarLineaApu(BaseModel):
    """Un insumo de la lista de la version (`insumo`, su codigo) o uno nuevo (`insumo` vacio, con
    `descripcion`, `unidad` y `precio`), con su `cantidad`; `depreciacion` es de un equipo y
    `modalidad`, de la mano de obra."""

    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    tipo: TipoDeLinea
    insumo: TextoDeLinea = ""
    descripcion: TextoDeLinea = ""
    unidad: TextoDeLinea = ""
    cantidad: TextoDeLinea = ""
    precio: TextoDeLinea = ""
    depreciacion: TextoDeLinea = ""
    modalidad: Literal["jornal", "destajo"] = "jornal"


class QuitarLineaApu(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rev: Annotated[int, Field(strict=True, ge=0)]
    tipo: TipoDeLinea
    indice: Annotated[int, Field(strict=True, ge=0, le=1_000_000)]


class PartidaAntesYDespuesRespuesta(BaseModel):
    """Montos como `{texto, exacto}`; cantidad y duraciones (dias habiles) como decimal con punto;
    el termino en dias. `null`: no se pudo calcular."""

    partida: str
    descripcion: str
    unidad: str
    cantidad: str
    costo_antes: MontoHojaRespuesta
    costo_despues: MontoHojaRespuesta
    duracion_antes: str
    duracion_despues: str
    termino_antes: int | None
    termino_despues: int | None
    equilibrio_antes: MontoHojaRespuesta | None
    equilibrio_despues: MontoHojaRespuesta | None


class AntesYDespuesRespuesta(BaseModel):
    linea_base: str | None
    version: str | None
    moneda: str
    filas: list[PartidaAntesYDespuesRespuesta]
    aviso: str | None


def _monto_o_nada(valor: Decimal | None) -> MontoHojaRespuesta | None:
    return None if valor is None else monto_a_respuesta(monto(valor))


def antes_y_despues_a_respuesta(
    linea_base: str | None,
    version: str | None,
    moneda: str,
    filas: list[PartidaAntesYDespues],
    aviso: str | None,
) -> AntesYDespuesRespuesta:
    return AntesYDespuesRespuesta(
        linea_base=linea_base,
        version=version,
        moneda=moneda,
        aviso=aviso,
        filas=[
            PartidaAntesYDespuesRespuesta(
                partida=f.partida,
                descripcion=f.descripcion,
                unidad=f.unidad,
                cantidad=exacto_sin_ceros(f.cantidad),
                costo_antes=monto_a_respuesta(monto(f.costo_antes)),
                costo_despues=monto_a_respuesta(monto(f.costo_despues)),
                duracion_antes=exacto_sin_ceros(f.duracion_antes),
                duracion_despues=exacto_sin_ceros(f.duracion_despues),
                termino_antes=f.termino_antes,
                termino_despues=f.termino_despues,
                equilibrio_antes=_monto_o_nada(f.equilibrio_antes),
                equilibrio_despues=_monto_o_nada(f.equilibrio_despues),
            )
            for f in filas
        ],
    )


class InsumoHojaRespuesta(BaseModel):
    codigo: str
    descripcion: str
    unidad: str
    precio: MontoHojaRespuesta


class InsumosHojaRespuesta(BaseModel):
    insumos: list[InsumoHojaRespuesta]
    hay_mas: bool


def insumos_a_respuesta(filas: list[FilaInsumo], hay_mas: bool) -> InsumosHojaRespuesta:
    return InsumosHojaRespuesta(
        insumos=[
            InsumoHojaRespuesta(
                codigo=f.codigo,
                descripcion=f.descripcion,
                unidad=f.unidad,
                precio=monto_a_respuesta(monto(f.precio)),
            )
            for f in filas
        ],
        hay_mas=hay_mas,
    )


class CambioHojaRespuesta(BaseModel):
    objeto: str
    clave: str
    campo: str
    antes: str
    despues: str
    insumo: str | None = None  # el de la línea de una clave «{partida}|{rubro}|{n}» (DS-75)


class CambiosHojaRespuesta(BaseModel):
    rev: int
    cambios: list[CambioHojaRespuesta]


def cambios_a_respuesta(
    rev: int, cambios: list[tuple[CambioEditado, str | None]]
) -> CambiosHojaRespuesta:
    return CambiosHojaRespuesta(
        rev=rev,
        cambios=[
            CambioHojaRespuesta(
                objeto=c.objeto,
                clave=c.clave,
                campo=c.campo,
                antes=c.valor_anterior,
                despues=c.valor_nuevo,
                insumo=insumo,
            )
            for c, insumo in cambios
        ],
    )


class BorradorRetomableRespuesta(BaseModel):
    id: str
    proyecto: str
    version: str | None
    cambios: int
    rev: int
    tocado: str


class BorradoresHojaRespuesta(BaseModel):
    borradores: list[BorradorRetomableRespuesta]


def borradores_a_respuesta(filas: list[tuple[BorradorVivo, int]]) -> BorradoresHojaRespuesta:
    return BorradoresHojaRespuesta(
        borradores=[
            BorradorRetomableRespuesta(
                id=vivo.id,
                proyecto=vivo.proyecto,
                version=vivo.version,
                cambios=cambios,
                rev=vivo.rev,
                tocado=vivo.tocado.isoformat(timespec="seconds"),
            )
            for vivo, cambios in filas
        ]
    )
