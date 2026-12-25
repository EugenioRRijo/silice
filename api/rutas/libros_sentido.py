"""`/v1/libros/sentido`: «Revisar el sentido» de los APU de un libro (capacidad B, especificación
§3.8; RF-236 a RF-241; tarea T7).

Rutas finas: validan la entrada, llaman a `asistente.sentido.servicio` y traducen el resultado a
HTTP. No leen el libro, no arman la vista ni revisan. Van en su propio módulo, como
`libros_causas.py`, porque `api/rutas/libros.py` está sellado; tienen la misma puerta,
`ACCESO_LIBROS`, que `api/main.py` les pone al incluirlas.

- `GET /disponible` → `{disponible, motivo, envia_fuera_del_equipo, permiso_empresa}`.
- `POST /vista-previa` (multipart `libro`) → `{destino, texto, partidas, costo_estimado}`: el texto
  exacto que se enviaría y la cota de su costo; no llama al proveedor.
- `POST /` (multipart `libro`) → 201 `{sesion, revisor, motivo_fin, avisos, rechazados, repetidos,
  descartados}`. Cada aviso trae su código y su tipo, la evidencia (texto de la IA) y cada celda
  citada con el texto que vio el modelo (requisito H9 de la pantalla).
- `POST /{sesion}/avisos/{aviso}/decision` `{estado}` → `{id, estado}`.

Errores: 415 y 413 los de la entrada del libro; 409 sin disponibilidad (el asistente apagado, sin
permiso, D2 o sin revisora); 422 un libro que no se lee, con más partidas que el tope, con algo que
parece una clave o cuya cota pasa el tope de costo; 503 `{detalle, categoria: "tope_mensual"}`. Lo
que no es de la persona pasa por `api.errores.rechazo` (500 con un mensaje fijo). El registro va
por una conexión propia a `instalacion.db` que confirma cada escritura. Ninguna respuesta lleva el
costo gastado (queda en el registro); `costo_estimado` es la cota de la vista previa, un decimal con
punto. `Cache-Control: no-store` en toda respuesta. `revisora_de_la_instalacion` es la de la
fábrica (T10, `asistente.instalacion.revisora_de_sentido`): con D2 = «No» ningún proveedor de nube
revisa un libro de la empresa. Las pruebas la reemplazan por el guionado y ninguna llama a una API.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Path, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from api.dependencias import MAYOR_ID, ConexionDeInstalacionDep, responsable_de
from api.errores import rechazo
from api.presentacion import exacto
from api.rutas.libros import ACCESO_LIBROS, ERRORES_DEL_USUARIO, _exigir_extension, _leer, _nombre
from api.rutas.sesion import Detalle
from api.sesion_web import ahora
from api.sin_cache import RutaSinCache
from asistente import instalacion
from asistente.cotizaciones.servicio import nombres_de_la_instalacion
from asistente.gasto import gasto_del_mes
from asistente.orquestador import MotivoFin
from asistente.proveedores.base import ProveedorIA
from asistente.registro import RegistroIA
from asistente.sentido.contrato import CODIGO_DE, TEXTO_DE
from asistente.sentido.servicio import (
    AvisoInexistente,
    AvisoYaDecidido,
    RevisionNegada,
    Revisora,
    decidir_aviso,
    disponibilidad,
    revisar_libro,
    vista_previa,
)
from seguridad.permisos import Rol
from seguridad.sesiones import SesionActiva

MENSAJE_INESPERADO = "No se pudo revisar el sentido del libro; la auditoría por reglas sigue igual."
MENSAJE_COTA = (
    "El costo estimado de la revisión pasa del tope por revisión; no se envió nada. Revise un "
    "libro más pequeño o pida al administrador que suba el tope."
)
_LARGO_AVISO = 20

router = APIRouter(prefix="/v1/libros/sentido", tags=["libros"], route_class=RutaSinCache)
Activa = Annotated[SesionActiva | None, Depends(ACCESO_LIBROS)]
SesionId = Annotated[int, Path(ge=1, le=MAYOR_ID)]
AvisoId = Annotated[str, Path(min_length=1, max_length=_LARGO_AVISO)]


def revisora_de_la_instalacion() -> Revisora:
    """Quién revisa el sentido en esta instalación: la de la fábrica (T10). Las pruebas la
    reemplazan por el guionado (`dependency_overrides`)."""
    return instalacion.revisora_de_sentido()


RevisoraDep = Annotated[Revisora, Depends(revisora_de_la_instalacion)]


# --- esquemas ------------------------------------------------------------------------------------


class SentidoDisponible(BaseModel):
    disponible: bool
    motivo: str = Field(description="Lo que se le dice a la persona; vacío si está disponible")
    envia_fuera_del_equipo: bool | None
    permiso_empresa: bool = Field(description="Si la empresa dejó que la composición salga")


class SentidoNoDisponible(BaseModel):
    detalle: str
    categoria: Literal["tope_mensual"]


class VistaPreviaDeSentido(BaseModel):
    destino: str = Field(description="«este equipo» o el servicio al que iría el texto")
    texto: str = Field(description="Exactamente lo que se enviaría")
    partidas: int
    costo_estimado: str = Field(description="La cota del costo del primer turno, decimal con punto")
    tope_revision: str = Field(
        description="Lo más que puede costar la revisión entera (el tope por revisión), con punto"
    )


class CeldaCitadaDeSentido(BaseModel):
    ref: str = Field(description="HOJA!REF")
    contenido: str = Field(description="El texto de la celda que vio el modelo")


class AvisoDeSentido(BaseModel):
    id: str
    codigo: str = Field(description="S1 a S4")
    tipo: str
    tipo_texto: str
    fila: int
    hoja: str | None = Field(description="La hoja de la fila (la del presupuesto)")
    evidencia: str = Field(description="Texto de la IA, no del libro")
    celdas: list[CeldaCitadaDeSentido]
    estado: Literal["pendiente", "aceptada", "rechazada"]


class RevisionDeSentido(BaseModel):
    sesion: int
    revisor: str
    motivo_fin: str
    avisos: list[AvisoDeSentido]
    rechazados: int
    repetidos: int
    descartados: int


class DecisionDeSentido(BaseModel):
    estado: Literal["aceptada", "rechazada"]


class DecisionDeSentidoRespuesta(BaseModel):
    id: str
    estado: Literal["aceptada", "rechazada"]


_TOPE_MENSUAL: dict[int | str, dict[str, object]] = {
    503: {"model": SentidoNoDisponible, "description": "Se alcanzó el tope mensual"}
}
#: Lo que responden las rutas que reciben el libro, además de su éxito (ADR 18): sin
#: disponibilidad, la entrada del libro (la de `entrada_del_libro`) y el tope mensual.
_CON_EL_LIBRO: dict[int | str, dict[str, object]] = {
    409: {"model": Detalle, "description": "No hay revisión de sentido disponible (el motivo)"},
    413: {"model": Detalle, "description": "El cuerpo pasa de 20 MiB"},
    415: {"model": Detalle, "description": "El archivo no es un .xlsx"},
    **_TOPE_MENSUAL,
}


# --- traducción ----------------------------------------------------------------------------------


def _traducir[T](hacer: Callable[[], T], que: str) -> T:
    try:
        return hacer()
    except (HTTPException, SQLAlchemyError):
        raise
    except AvisoInexistente as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except AvisoYaDecidido as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except Exception as error:  # noqa: BLE001 (la frontera decide qué es de la persona)
        raise rechazo(
            error, del_usuario=ERRORES_DEL_USUARIO, mensaje_fijo=MENSAJE_INESPERADO, que=que
        ) from None


def _gastado() -> Decimal:
    """Lo gastado en IA este mes en toda la instalación, con el reloj de la sesión (RNF-32)."""
    return gasto_del_mes(ahora().date())


async def _libro(libro: UploadFile) -> tuple[bytes, str]:
    nombre = _nombre(libro)
    _exigir_extension(nombre, ".xlsx", "libro")
    return await _leer(libro, "libro"), nombre


def _proveedor_disponible(revisora: Revisora) -> ProveedorIA | JSONResponse:
    """El proveedor si se puede revisar; si no, 409 con el motivo, o 503 si lo único que falta es
    el tope mensual (RNF-32, como en A)."""
    sin_tope = disponibilidad(revisora, Decimal(0))
    if revisora.proveedor is None or not sin_tope.disponible:
        raise HTTPException(status.HTTP_409_CONFLICT, sin_tope.motivo)
    con_tope = _traducir(lambda: disponibilidad(revisora, _gastado()), "disponibilidad")
    if not con_tope.disponible:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detalle": con_tope.motivo, "categoria": "tope_mensual"},
        )
    return revisora.proveedor


def _negada(negada: RevisionNegada) -> HTTPException:
    if negada.motivo.value == "no_disponible":
        return HTTPException(status.HTTP_409_CONFLICT, negada.detalle)
    return HTTPException(422, negada.detalle)


# --- rutas ---------------------------------------------------------------------------------------


@router.get("/disponible", response_model=SentidoDisponible)
def disponible(revisora: RevisoraDep) -> SentidoDisponible:
    """Si se puede revisar el sentido; si no, por qué, en palabras de la persona."""
    estado = _traducir(lambda: disponibilidad(revisora, _gastado()), "disponibilidad")
    proveedor = revisora.proveedor
    return SentidoDisponible(
        disponible=estado.disponible,
        motivo="" if estado.disponible else estado.motivo,
        envia_fuera_del_equipo=(
            revisora.envia_fuera_del_equipo
            if proveedor is None
            else proveedor.envia_fuera_del_equipo
        ),
        permiso_empresa=revisora.configuracion.sentido_en_la_nube,
    )


@router.post("/vista-previa", response_model=VistaPreviaDeSentido, responses=_CON_EL_LIBRO)
async def previa(
    revisora: RevisoraDep,
    conexion: ConexionDeInstalacionDep,
    libro: Annotated[UploadFile, File(description="Libro de la empresa (.xlsx sin macros)")],
) -> VistaPreviaDeSentido | JSONResponse:
    """Exactamente lo que se enviaría y su costo estimado; no envía nada."""
    datos, nombre = await _libro(libro)
    proveedor = _proveedor_disponible(revisora)
    if isinstance(proveedor, JSONResponse):
        return proveedor
    # H18: leer el libro y armar la vista es trabajo de CPU y de disco: fuera del hilo del bucle
    resultado = await run_in_threadpool(
        _traducir,
        lambda: vista_previa(
            datos,
            nombre,
            proveedor,
            revisora.tarifa,
            revisora.topes,
            configuracion=revisora.configuracion,
            nombres=nombres_de_la_instalacion(conexion),
        ),
        "la vista previa del sentido",
    )
    if isinstance(resultado, RevisionNegada):
        raise _negada(resultado)
    return VistaPreviaDeSentido(
        destino="otro servicio, fuera del equipo"
        if proveedor.envia_fuera_del_equipo
        else "este equipo",
        texto=resultado.texto,
        partidas=resultado.partidas,
        costo_estimado=exacto(resultado.costo_estimado),
        tope_revision=exacto(revisora.topes.costo),
    )


@router.post(
    "",
    response_model=RevisionDeSentido,
    status_code=status.HTTP_201_CREATED,
    responses=_CON_EL_LIBRO,
)
async def revisar(
    revisora: RevisoraDep,
    conexion: ConexionDeInstalacionDep,
    activa: Activa,
    libro: Annotated[UploadFile, File(description="Libro de la empresa (.xlsx sin macros)")],
) -> RevisionDeSentido | JSONResponse:
    """Revisa el sentido del libro y deja cada aviso válido como propuesta pendiente."""
    datos, nombre = await _libro(libro)
    proveedor = _proveedor_disponible(revisora)
    if isinstance(proveedor, JSONResponse):
        return proveedor
    pedida_por = responsable_de(activa)
    # H18: hasta 120 s de un proveedor, openpyxl y SQLite: fuera del hilo del bucle
    resultado = await run_in_threadpool(
        _traducir,
        lambda: revisar_libro(
            datos,
            nombre,
            proveedor,
            revisora.tarifa,
            RegistroIA(conexion, ahora, confirmar=True),
            revisora.topes,
            configuracion=revisora.configuracion,
            nombres=nombres_de_la_instalacion(conexion),
            pedida_por=pedida_por,
        ),
        "revisar el sentido",
    )
    if isinstance(resultado, RevisionNegada):
        raise _negada(resultado)
    if resultado.sesion is None and resultado.motivo_fin is MotivoFin.TOPE_DE_COSTO:
        raise HTTPException(422, MENSAJE_COTA)
    if resultado.sesion is None:  # pragma: no cover (con registro siempre hay sesión)
        raise HTTPException(500, MENSAJE_INESPERADO)
    return RevisionDeSentido(
        sesion=resultado.sesion,
        revisor=f"{proveedor.nombre}/{proveedor.modelo}",
        motivo_fin=resultado.motivo_fin.value,
        avisos=[
            AvisoDeSentido(
                id=registrado.id,
                codigo=CODIGO_DE[registrado.aviso.tipo],
                tipo=registrado.aviso.tipo.value,
                tipo_texto=TEXTO_DE[registrado.aviso.tipo],
                fila=registrado.aviso.fila,
                hoja=registrado.hoja,
                evidencia=registrado.aviso.evidencia,
                celdas=[
                    CeldaCitadaDeSentido(ref=ref, contenido=texto)
                    for ref, texto in registrado.citado
                ],
                estado="pendiente",
            )
            for registrado in resultado.avisos
        ],
        rechazados=resultado.rechazados,
        repetidos=resultado.repetidos,
        descartados=resultado.descartados,
    )


@router.post(
    "/{sesion}/avisos/{aviso}/decision",
    response_model=DecisionDeSentidoRespuesta,
    responses={404: {"description": "El aviso no existe"}, 409: {"description": "Ya decidido"}},
)
def decidir(
    conexion: ConexionDeInstalacionDep,
    sesion: SesionId,
    aviso: AvisoId,
    decision: DecisionDeSentido,
    activa: Activa,
) -> DecisionDeSentidoRespuesta:
    """«Es un error» (`aceptada`) o «No lo es» (`rechazada`), una sola vez; queda quién y cuándo."""
    _traducir(
        lambda: decidir_aviso(
            conexion,
            sesion,
            aviso,
            decision.estado,
            responsable_de(activa),
            ahora,
            puede_revisar=activa is not None and Rol.REVISA in activa.roles,
        ),
        "decidir un aviso de sentido",
    )
    return DecisionDeSentidoRespuesta(id=aviso, estado=decision.estado)
