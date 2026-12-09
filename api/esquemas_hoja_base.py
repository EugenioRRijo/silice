"""Esquemas base de `/v1/hoja`: montos, resumen, versiones, importaciones y borradores.

Los montos viajan como `Monto {texto, exacto}`: `texto` a dos decimales y `exacto` sin redondear;
ningún `float` en el JSON. Los conteos son enteros. Es lo que comparten las demás piezas
(`esquemas_hoja_vistas`, `esquemas_hoja_edicion`, `esquemas_hoja_versiones`); `esquemas_hoja` los
reexporta todos para que las rutas sigan importando de un solo lugar. Partir los esquemas no
cambia el contrato: `docs/api.json` es el mismo.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StrictBool

from aplicacion.hoja import FilaVersion
from aplicacion.hoja_vista import (
    BaseAbierta,
    Monto,
    ResumenHoja,
)
from aplicacion.importaciones import ImportacionDeObra

#: Cada texto de celda o de código llega acotado (diseño §4.1): ≤ 500 caracteres.
Texto500 = Annotated[str, Field(max_length=500)]


class MontoHojaRespuesta(BaseModel):
    texto: str
    exacto: str


class HallazgosHojaRespuesta(BaseModel):
    severidad: str
    total: int


class BaseAbiertaRespuesta(BaseModel):
    proyecto: str
    version: str | None
    vigente: str | None
    lista: str | None
    espacio_de: str | None
    solo_lectura: bool
    moneda: str


class ResumenHojaRespuesta(BaseModel):
    rev: int
    moneda: str
    total: MontoHojaRespuesta
    cambios: int
    pendientes_catalogo: int
    hallazgos: list[HallazgosHojaRespuesta]
    hay_plan: bool
    version_mas_nueva: str | None
    guardado_como: str | None
    #: El borrador no tiene espacio (una obra civil): la Hoja abre en Presupuesto (Tarea 9, O-7).
    espacio_vacio: bool
    desgloses: int  # de los `cambios`, los de un desglose del desperdicio (anexo A.6)


class VersionHojaRespuesta(BaseModel):
    codigo: str
    fecha: str
    #: Cómo se creó (`""` elaborada, `edicion`, `restauracion`…); la pantalla lo escribe.
    motivo: str
    #: Lo que escribió quien la creó (su registro de cambios); `""` sin registro (E2E-3).
    fuente: str = ""
    origen: str
    vigente: bool
    descartada: bool
    cambios: int


def version_a_respuesta(fila: FilaVersion, fuente: str = "") -> VersionHojaRespuesta:
    return VersionHojaRespuesta(
        codigo=fila.codigo,
        fecha=fila.fecha.isoformat(),
        motivo=fila.motivo,
        fuente=fuente,
        origen=fila.origen,
        vigente=fila.vigente,
        descartada=fila.descartada,
        cambios=fila.cambios,
    )


class VersionesHojaRespuesta(BaseModel):
    proyecto: str
    moneda: str
    por_omision: str | None
    versiones: list[VersionHojaRespuesta]


class ImportacionDeObraRespuesta(BaseModel):
    """Una fila del registro de importaciones de la obra (F4, Tarea 10). `version: null` y
    `guardada: false` son lo importado que sigue en un borrador sin guardar."""

    tipo: Literal["plano", "computo"]
    archivo: str
    fecha_hora: str
    usuario: str
    resumen: str
    version: str | None
    guardada: bool


class ImportacionesRespuesta(BaseModel):
    importaciones: list[ImportacionDeObraRespuesta]


def importaciones_a_respuesta(filas: list[ImportacionDeObra]) -> ImportacionesRespuesta:
    return ImportacionesRespuesta(
        importaciones=[
            ImportacionDeObraRespuesta(
                tipo=f.tipo,
                archivo=f.archivo,
                fecha_hora=f.fecha_hora.isoformat(timespec="seconds"),
                usuario=f.usuario,
                resumen=f.resumen,
                version=f.version,
                guardada=f.guardada,
            )
            for f in filas
        ]
    )


class BorradorNuevo(BaseModel):
    """`version: null` abre un borrador en blanco para un proyecto que aún no tiene versiones."""

    proyecto: Annotated[str, Field(min_length=1, max_length=500)]
    version: Texto500 | None = None
    #: E11: descartar el borrador de esa version que ya tenga cambios sin guardar (sin esto, 409).
    reemplazar: StrictBool = False


class InstantaneaHojaRespuesta(BaseModel):
    creadas: int
    mensaje: str | None


class BorradorHojaRespuesta(BaseModel):
    id: str
    base: BaseAbiertaRespuesta
    resumen: ResumenHojaRespuesta


class BorradorAbierto(BorradorHojaRespuesta):
    instantanea: InstantaneaHojaRespuesta


def monto_a_respuesta(monto: Monto) -> MontoHojaRespuesta:
    return MontoHojaRespuesta(texto=monto.texto, exacto=monto.exacto)


def base_a_respuesta(base: BaseAbierta) -> BaseAbiertaRespuesta:
    return BaseAbiertaRespuesta(
        proyecto=base.proyecto,
        version=base.version,
        vigente=base.vigente,
        lista=base.lista,
        espacio_de=base.espacio_de,
        solo_lectura=base.solo_lectura,
        moneda=base.moneda,
    )


def resumen_a_respuesta(resumen: ResumenHoja) -> ResumenHojaRespuesta:
    return ResumenHojaRespuesta(
        rev=resumen.rev,
        moneda=resumen.moneda,
        total=monto_a_respuesta(resumen.total),
        cambios=resumen.cambios,
        pendientes_catalogo=resumen.pendientes_catalogo,
        hallazgos=[
            HallazgosHojaRespuesta(severidad=h.severidad, total=h.total) for h in resumen.hallazgos
        ],
        hay_plan=resumen.hay_plan,
        version_mas_nueva=resumen.version_mas_nueva,
        guardado_como=resumen.guardado_como,
        espacio_vacio=resumen.espacio_vacio,
        desgloses=resumen.desgloses,
    )
