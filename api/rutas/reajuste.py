"""`/v1/reajuste/*`: «Reajuste de precios» por HTTP (ola 4 de la sesión 2b; UC-18, RF-71 y RF-72).

Es `ui/paginas/reajuste.py` hecha servicio sobre `aplicacion.reajuste` (la misma lógica que usa
Streamlit; los mensajes de error son los suyos). Todas las rutas exigen `CONVERTIR_Y_REAJUSTAR`
(rol arma) con sesión o clave de API (RM-3) y trabajan sobre el caso de la sesión (`SesionDep`):

- `GET /contexto?proyecto=` → versiones (con su motivo y si son revaloradas, las que sirven a la
  comprobación directa) y las opciones de los desplegables.
- `GET /parciales?proyecto=&version=` → estudios «parcial al corte» que un cerrado puede reemplazar.
- `POST /calcular` → la tabla lado a lado como texto, avisos y estado; **no escribe**.
- `POST /guardar` → guarda el estudio y confirma; dice su número y su estado.
- `POST /excel` → el libro de la versión con las hojas Reajuste y Ejecutado.

Sin estado en el servidor: cada POST trae la cláusula, los componentes, los periodos y lo
ejecutado, y la ruta vuelve a calcular (lo que se ve es lo que se guardaría, como en la pantalla).
Un dato malo es 422 con el mensaje de la pantalla clásica. Con `con_valuaciones` lo ejecutado sale
de las valuaciones registradas y no anuladas (RF-72) y `ejecutado` se ignora. Montos y tasas viajan
como texto (NORMAS.md, regla 3); el navegador no calcula nada. Un 422 de forma del cuerpo no repite
lo enviado (`RutaSinEco`). «Responsable» en blanco es la persona de la sesión.
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING, Annotated, TypedDict

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.dependencias import USUARIO_API, SesionDeEscrituraDep, SesionDep
from api.esquemas_partidas import PartidasDelContratoRespuesta, partidas_a_respuesta
from api.sesion_web import ahora, exigir_clave_o_sesion
from api.sin_eco import RutaSinEco
from aplicacion import reajuste as logica
from aplicacion.errores import HojaInvalida
from aplicacion.proyectos import proyecto_por_nombre
from seguridad.permisos import Accion
from seguridad.sesiones import SesionActiva

if TYPE_CHECKING:
    from core.budget.reajuste import Clausula, PeriodoDeclarado, ResultadoEstudio

MENSAJE_CUERPO_INVALIDO = (
    "Los datos del estudio no tienen la forma esperada: escriba cada campo como texto."
)
MENSAJE_NUMERO_ENORME = "Un número del estudio es demasiado grande o no es válido."
PROYECTO_INEXISTENTE = "La obra no existe en esta carpeta."
VERSION_INEXISTENTE = "La obra no tiene esa versión."
MENSAJE_BASE_PARTIDAS = "No se pudieron leer las partidas del contrato de la carpeta de trabajo."
MENSAJE_BASE_SERIES = "No se pudieron leer las series de índices de la carpeta de trabajo."
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SIN_CACHE = {"Cache-Control": "no-store"}
PERIODICIDADES = ["mensual", "trimestral"]  # las que ofrece la pantalla clásica

REAJUSTAR = Depends(exigir_clave_o_sesion(Accion.CONVERTIR_Y_REAJUSTAR))


class _RutaReajuste(RutaSinEco):
    mensaje_por_omision = MENSAJE_CUERPO_INVALIDO


router = APIRouter(
    prefix="/v1/reajuste", tags=["reajuste"], route_class=_RutaReajuste, dependencies=[REAJUSTAR]
)

Texto = Annotated[str, Field(max_length=500)]
Fila = dict[Texto, Texto]


# --- Esquemas -----------------------------------------------------------------------------


class ClausulaTextos(BaseModel):
    """Los campos de la cláusula como los escribe la persona (S1 §8.1); se validan al calcular."""

    fecha_inicio: Texto = ""
    duracion_meses: Texto = ""
    fecha_referencia_primer_anio: Texto = ""
    periodicidad: Texto = ""
    mecanismo: Texto = ""
    mecanismo_pagadero: Texto = ""
    fuente_pagadero: Texto = ""
    estructura: Texto = ""
    fecha_base_indices: Texto = ""
    r: Texto = ""
    fuente_r: Texto = ""
    r_en_comprobacion: Texto = "no"
    fuente: Texto = ""


class EstudioPeticion(BaseModel):
    proyecto: str = Field(min_length=1, max_length=200)
    version: str = Field(min_length=1, max_length=40)
    clausula: ClausulaTextos
    componentes: list[Fila] = Field(default_factory=list, max_length=20)
    periodos: list[Fila] = Field(default_factory=list, max_length=500)
    ejecutado: list[Fila] = Field(default_factory=list, max_length=5000)
    con_valuaciones: bool = False


class GuardarPeticion(EstudioPeticion):
    fuente: Texto = ""
    reemplaza_a: int | None = None


class VersionRespuesta(BaseModel):
    codigo: str
    motivo: str
    revalorada: bool


class ContextoRespuesta(BaseModel):
    versiones: list[VersionRespuesta]
    periodicidades: list[str]
    mecanismos: list[str]
    estructuras: list[str]
    componentes: list[str]


class ParcialRespuesta(BaseModel):
    id: int
    fecha_calculo: str


class CalculoRespuesta(BaseModel):
    estado: str
    moneda: str
    columnas: list[str]
    filas: list[dict[str, str]]
    avisos: list[str]
    mensaje_parcial: str
    parciales: list[ParcialRespuesta]


class GuardadoRespuesta(BaseModel):
    estudio: int
    estado: str


# --- Ayudas -------------------------------------------------------------------------------


class _OpcionesDeGuardado(TypedDict):
    """Los argumentos con nombre de `logica.guardar` y `logica.guardar_con_valuaciones`."""

    fecha_calculo: date
    fuente: str
    responsable: str
    reemplaza_a: int | None


def _hay_proyecto(sesion: Session, nombre: str) -> bool:
    return proyecto_por_nombre(sesion, nombre) is not None


def _proyecto_existente(sesion: Session, nombre: str) -> None:
    if not _hay_proyecto(sesion, nombre):
        raise HTTPException(404, f"La obra «{nombre}» no existe en esta carpeta.")


def _quien(activa: SesionActiva | None) -> str:
    """RF-82: quien firma lo que se guarda es la persona de la sesión o, con clave, la API; nunca
    un campo del cuerpo."""
    return USUARIO_API if activa is None else activa.usuario


def _preparar(
    sesion: Session,
    p: EstudioPeticion,
    activa: SesionActiva | None,
    fecha: date,
    *,
    en_la_transaccion: bool = False,
) -> tuple[Clausula, list[PeriodoDeclarado], ResultadoEstudio]:
    """Cláusula, periodos y resultado en memoria (nada queda escrito). `HojaInvalida` → 422.
    `en_la_transaccion`: la de `guardar`, que escribe después sin soltar el bloqueo."""
    campos = p.clausula.model_dump()
    campos["responsable"] = _quien(activa)
    try:
        clausula = logica.clausula_desde_textos(campos, p.componentes)
        if p.con_valuaciones:
            periodos = logica.periodos_desde_valuaciones(sesion, p.proyecto, p.periodos)
        else:
            periodos = logica.periodos_desde_filas(p.periodos, p.ejecutado)
        resultado = logica.calcular(
            sesion,
            p.proyecto,
            p.version,
            clausula,
            periodos,
            fecha_calculo=fecha,
            en_la_transaccion=en_la_transaccion,
        )
    except HojaInvalida as error:
        raise HTTPException(422, str(error)) from None
    except ArithmeticError:  # Decimal fuera de rango, exponentes enormes
        raise HTTPException(422, MENSAJE_NUMERO_ENORME) from None
    return clausula, periodos, resultado


def _parciales(sesion: Session, proyecto: str, version: str) -> list[ParcialRespuesta]:
    try:
        lista = logica.parciales_por_reemplazar(sesion, proyecto, version)
    except HojaInvalida as error:
        raise HTTPException(404, str(error)) from None
    return [ParcialRespuesta(id=i, fecha_calculo=f.isoformat()) for i, f in lista]


def nombre_excel(version: str) -> str:
    """`reajuste_<version>.xlsx` con solo caracteres seguros para una cabecera."""
    return f"reajuste_{re.sub(r'[^A-Za-z0-9._-]', '_', version)}.xlsx"


# --- Rutas --------------------------------------------------------------------------------


@router.get("/contexto", response_model=ContextoRespuesta)
def contexto(
    sesion: SesionDep, response: Response, proyecto: Annotated[str, Query(max_length=200)]
) -> ContextoRespuesta:
    """Las versiones del proyecto (de la más antigua a la más reciente) y las opciones."""
    response.headers.update(SIN_CACHE)
    _proyecto_existente(sesion, proyecto)
    opciones = logica.opciones_de_la_clausula()
    return ContextoRespuesta(
        versiones=[
            VersionRespuesta(codigo=c, motivo=m, revalorada=m == "revaloracion")
            for c, m in logica.versiones_del_proyecto(sesion, proyecto)
        ],
        periodicidades=PERIODICIDADES,
        mecanismos=list(opciones.mecanismos),
        estructuras=list(opciones.estructuras),
        componentes=list(opciones.componentes),
    )


@router.get("/parciales", response_model=list[ParcialRespuesta])
def parciales(
    sesion: SesionDep,
    response: Response,
    proyecto: Annotated[str, Query(max_length=200)],
    version: Annotated[str, Query(max_length=40)],
) -> list[ParcialRespuesta]:
    response.headers.update(SIN_CACHE)
    _proyecto_existente(sesion, proyecto)
    return _parciales(sesion, proyecto, version)


@router.get("/partidas", response_model=PartidasDelContratoRespuesta)
def partidas(
    sesion: SesionDep,
    response: Response,
    proyecto: Annotated[str, Query(max_length=200)],
    version: Annotated[str, Query(max_length=40)],
) -> PartidasDelContratoRespuesta:
    """AC2: las partidas de la versión del contrato elegida, para el campo «Partida» de lo
    ejecutado. El cálculo rechaza una partida que no está en ella; aquí solo se ofrecen.
    `truncada` dice si la lista se recortó al tope.

    Errores fijos, como `/v1/consulta` (diseño de autocompletado, H-17): el 404 no repite el
    proyecto ni la versión pedidos y un fallo de la base es el 503 sin SQL ni rutas; los dos van
    también con `Cache-Control: no-store`."""
    response.headers.update(SIN_CACHE)
    try:
        if not _hay_proyecto(sesion, proyecto):
            raise HTTPException(404, PROYECTO_INEXISTENTE, headers=SIN_CACHE)
        try:
            halladas = logica.partidas_de_la_version(sesion, proyecto, version)
        except HojaInvalida:
            raise HTTPException(404, VERSION_INEXISTENTE, headers=SIN_CACHE) from None
    except SQLAlchemyError:
        raise HTTPException(503, MENSAJE_BASE_PARTIDAS, headers=SIN_CACHE) from None
    return partidas_a_respuesta(halladas)


class SerieRespuesta(BaseModel):
    clave: str = Field(description="El código de la serie, como se cita en un componente")
    nombre: str
    organismo: str
    unidad: str
    periodicidad: str


@router.get("/series", response_model=list[SerieRespuesta])
def series(sesion: SesionDep, response: Response) -> list[SerieRespuesta]:
    """AC2: las series de índices guardadas (UC-17), para el campo «Serie» de los componentes.
    Solo su definición: ningún valor del índice sale por esta ruta. Un fallo de la base es el 503
    fijo, sin SQL ni rutas."""
    response.headers.update(SIN_CACHE)
    try:
        guardadas = logica.series_de_indices(sesion)
    except SQLAlchemyError:
        raise HTTPException(503, MENSAJE_BASE_SERIES, headers=SIN_CACHE) from None
    return [
        SerieRespuesta(
            clave=s.codigo,
            nombre=s.nombre,
            organismo=s.organismo,
            unidad=s.unidad,
            periodicidad=s.periodicidad,
        )
        for s in guardadas
    ]


@router.post("/calcular", response_model=CalculoRespuesta)
def calcular(
    sesion: SesionDep,
    peticion: EstudioPeticion,
    response: Response,
    activa: Annotated[SesionActiva | None, REAJUSTAR],
) -> CalculoRespuesta:
    response.headers.update(SIN_CACHE)
    _, _, resultado = _preparar(sesion, peticion, activa, ahora().date())
    return _respuesta(sesion, peticion, resultado)


def _respuesta(
    sesion: Session, p: EstudioPeticion, resultado: ResultadoEstudio
) -> CalculoRespuesta:
    parcial = ""
    if logica.esta_parcial(resultado):
        parcial = (
            f"El último período aún no cierra: el estudio se guardará «parcial al corte» al "
            f"{resultado.fecha_corte:%d/%m/%Y} y se reemplaza al cerrar el mes."
        )
    return CalculoRespuesta(
        estado=resultado.estado.value,
        moneda=resultado.moneda,
        columnas=list(logica.COLUMNAS_REAJUSTE),
        filas=logica.filas_lado_a_lado(resultado),
        avisos=logica.avisos_con_remedio(resultado.avisos),
        mensaje_parcial=parcial,
        parciales=_parciales(sesion, p.proyecto, p.version)
        if logica.esta_cerrado(resultado)
        else [],
    )


@router.post("/guardar", response_model=GuardadoRespuesta)
def guardar(
    sesion: SesionDeEscrituraDep,
    peticion: GuardarPeticion,
    response: Response,
    activa: Annotated[SesionActiva | None, REAJUSTAR],
) -> GuardadoRespuesta:
    response.headers.update(SIN_CACHE)
    # Un solo reloj y un solo bloqueo (DS-110): el estado que decide `reemplaza_a` y el que se
    # responde son los del estudio que se guarda.
    dia = ahora().date()
    clausula, periodos, resultado = _preparar(sesion, peticion, activa, dia, en_la_transaccion=True)
    responsable = _quien(activa)
    opciones: _OpcionesDeGuardado = {
        "fecha_calculo": dia,
        "fuente": peticion.fuente,
        "responsable": responsable,
        "reemplaza_a": peticion.reemplaza_a if logica.esta_cerrado(resultado) else None,
    }
    try:
        if peticion.con_valuaciones:
            estudio = logica.guardar_con_valuaciones(
                sesion, peticion.proyecto, peticion.version, clausula, peticion.periodos, **opciones
            )
        else:
            estudio = logica.guardar(
                sesion, peticion.proyecto, peticion.version, clausula, periodos, **opciones
            )
    except HojaInvalida as error:
        raise HTTPException(422, str(error)) from None
    except ArithmeticError:
        raise HTTPException(422, MENSAJE_NUMERO_ENORME) from None
    return GuardadoRespuesta(estudio=estudio, estado=resultado.estado.value)


@router.post("/excel", response_class=Response, responses={200: {"content": {XLSX: {}}}})
def excel(
    sesion: SesionDep,
    peticion: EstudioPeticion,
    activa: Annotated[SesionActiva | None, REAJUSTAR],
) -> Response:
    _, periodos, resultado = _preparar(sesion, peticion, activa, ahora().date())
    try:
        contenido = logica.excel_en_bytes(
            sesion, peticion.proyecto, peticion.version, resultado, periodos
        )
    # ValueError del núcleo: requiere expediente
    except (HojaInvalida, ValueError) as error:
        detalle = logica.con_tildes_de_reajuste(str(error))
        raise HTTPException(422, f"No se pudo preparar el Excel: {detalle}") from None
    return Response(
        content=contenido,
        media_type=XLSX,
        headers={
            **SIN_CACHE,
            "Content-Disposition": f'attachment; filename="{nombre_excel(peticion.version)}"',
        },
    )
