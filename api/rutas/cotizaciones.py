"""`/v1/cotizaciones`: leer una cotización con IA y decidir cada propuesta (capacidad A, §3.12 y ADR
18; RF-226 a RF-229, RNF-31 y RNF-32; tarea T9).

Rutas finas: traducen HTTP y llaman a `asistente.cotizaciones` (la lectura) y a
`aplicacion.cotizaciones` (la decisión, la única puerta al estudio de mercado, ADR 13). Todas exigen
`EDITAR_HOJA`, la misma acción que `POST /v1/mercado/observaciones` (§3.1): arma, o la clave de API.
El prefijo es propio porque bajo `/v1/mercado` un `GET` chocaría con `/{lado}/{codigo:path}`.

- `GET /lectura/disponible` → `{disponible, categoria, motivo, proveedor, modelo,
  envia_fuera_del_equipo, destino, formatos, topes}`: quién leería y a dónde va el documento, o por
  qué no se puede (la pantalla deja «Teclear la observación», RNF-31).
- `POST /lecturas` (multipart: `texto` o `archivo`, uno solo) → 201 la lectura. El tipo real del
  archivo se mira en sus bytes (`asistente.cotizaciones.entrada`). 422 con el mensaje de la
  persona: sin entrada o con las dos, el formato, el tamaño, las páginas, un secreto, un destino que
  D2 no autoriza, un proveedor que no lee adjuntos o el costo estimado. 503 `{detalle, categoria}`:
  sin lectora (`apagado`, `no_autorizado`, `sin_conexion`), con el tope mensual alcanzado
  (`tope_mensual`, con lo gastado de `gasto_del_mes` en el mes del reloj de la sesión) o si el
  proveedor no contestó (`sin_conexion`, `clave_invalida`, `otro`, `tope_de_tiempo`). La lectura
  escribe su registro por una conexión propia que confirma cada escritura: el bloqueo de escritura
  no dura lo que tarda el proveedor, y una lectura que falla queda cerrada.
- `GET /lecturas/{sesion_id}` → la misma lectura, armada del registro, con los estados al día; 404.
- `POST /lecturas/{sesion_id}/propuestas/{propuesta_id}/aceptar` `{codigo, precio, moneda, fecha,
  nota}` → 201 `{observacion_id, estado, aviso_de_tasa}`; `…/rechazar` → 200 `{estado}`. 404 lo que
  no existe (también el insumo); 409 una propuesta ya decidida o una carpeta sin moneda (como en
  `/v1/mercado`); 422 por `ReglaDeMercado` o `CifraInvalida`.

Ninguna respuesta lleva el costo (queda en el registro, RV-19). Los precios van como decimal con
punto, como en toda la API (`api.presentacion`); la coma la pone el navegador. Un error que no es de
la persona pasa por la frontera de `api.errores.rechazo` (500 con un mensaje fijo y la traza en el
registro); uno de la base, por el manejador global (503). `Cache-Control: no-store` en toda
respuesta.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.dependencias import (
    MAYOR_ID,
    ConexionDelCasoDep,
    SesionDeEscrituraDep,
    SesionDep,
    SesionInstalacionDep,
    responsable_de,
)
from api.errores import rechazo
from api.presentacion import exacto
from api.sesion_web import ahora, exigir_clave_o_sesion
from api.sin_cache import RutaSinCache
from api.sin_eco import RutaSinEco
from aplicacion.cifras import CifraInvalida, cifra_escrita
from aplicacion.cotizaciones import (
    LoDecidido,
    YaDecidida,
    aceptar_propuesta,
    aviso_de_tasa,
    rechazar_propuesta,
)
from aplicacion.mercado import CarpetaSinMoneda, NoExiste, ReglaDeMercado
from asistente import instalacion
from asistente.cotizaciones.consulta import (
    LecturaRegistrada,
    lectura_registrada,
    vista_del_rechazo,
)
from asistente.cotizaciones.disponibilidad import (
    CategoriaSinLectura,
    FormatoLeido,
    Lectora,
    SinLectora,
    con_el_tope_mensual,
    destino,
    formatos,
    sin_lectura,
)
from asistente.cotizaciones.entrada import ArchivoNoAdmitido, documento_de_archivo
from asistente.cotizaciones.servicio import (
    TOPES,
    Documento,
    EstadoLectura,
    LecturaNegada,
    PropuestaDeObservacion,
    ResultadoLectura,
    leer_cotizacion,
    nombres_conocidos,
)
from asistente.gasto import gasto_del_mes
from asistente.propuestas import EstadoPropuesta
from asistente.registro import RegistroIA
from seguridad.permisos import Accion
from seguridad.sesiones import SesionActiva

MENSAJE_FORMA = (
    "Los datos de la lectura de cotizaciones no son válidos: el código del insumo va con hasta "
    "40 caracteres, el precio como texto, la moneda es Bs o USD y la fecha va como aaaa-mm-dd."
)
MENSAJE_ENTRADA = (
    "Pegue el texto de la cotización o suba un archivo (PDF, PNG o JPEG): uno de los dos."
)
MENSAJE_INESPERADO = "No se pudo leer la cotización; teclee la observación."
_LARGO_CODIGO = 40
#: El id de una propuesta en el registro es `String(20)` (`asistente/registro.py`).
_LARGO_PROPUESTA = 20

Moneda = Literal["Bs", "USD"]


class _RutaCotizaciones(RutaSinCache, RutaSinEco):
    """El orden importa: `RutaSinCache` envuelve a `RutaSinEco` (como `/v1/mercado`)."""

    mensaje_por_omision = MENSAJE_FORMA


router = APIRouter(prefix="/v1/cotizaciones", tags=["cotizaciones"], route_class=_RutaCotizaciones)
EDITAR_HOJA = Depends(exigir_clave_o_sesion(Accion.EDITAR_HOJA))
Activa = Annotated[SesionActiva | None, EDITAR_HOJA]
SesionId = Annotated[int, Path(ge=1, le=MAYOR_ID)]
PropuestaId = Annotated[str, Path(min_length=1, max_length=_LARGO_PROPUESTA)]


def lectora_de_la_instalacion() -> Lectora | SinLectora:
    """Quién lee las cotizaciones en esta instalación. Las pruebas la reemplazan por el guionado
    (`dependency_overrides`): ninguna llama a una API."""
    return instalacion.lectora_de_cotizaciones()


LectoraDep = Annotated[Lectora | SinLectora, Depends(lectora_de_la_instalacion)]


# --- esquemas -----------------------------------------------------------------------------------


class TopesDeLectura(BaseModel):
    bytes: int
    paginas: int
    caracteres: int
    lineas: int


class CotizacionDisponible(BaseModel):
    disponible: bool
    categoria: CategoriaSinLectura | None = Field(description="Por qué no se puede leer con IA")
    motivo: str = Field(description="Lo que se le dice a la persona; vacío si está disponible")
    proveedor: str | None
    modelo: str | None
    envia_fuera_del_equipo: bool | None
    destino: str | None = Field(description="«este equipo» o el servicio al que va el documento")
    formatos: list[FormatoLeido]
    topes: TopesDeLectura


class LecturaNoDisponible(BaseModel):
    detalle: str
    categoria: CategoriaSinLectura


class CitaLeida(BaseModel):
    fragmento: str
    fragmento_moneda: str | None
    fragmento_tasa: str | None


class PropuestaLeida(BaseModel):
    id: str
    estado: EstadoPropuesta
    insumo: str
    unidad: str | None
    precio: str = Field(description="Decimal con punto, el leído de la cotización")
    moneda: Moneda
    tasa_declarada: str | None = Field(description="Bs por USD, decimal con punto; solo un dato")
    fecha: str | None
    validez_dias: int | None
    proveedor: str | None
    iva_incluido: bool | None
    flete_aparte: bool | None
    condiciones: str | None
    cita: CitaLeida
    aviso_de_tasa: str | None = Field(
        description="Si la tasa declarada no es la del BCV de esa fecha (RF-228); nunca bloquea"
    )


class LineaRechazadaLeida(BaseModel):
    insumo: str | None = Field(description="Lo que leyó el modelo, si llegó como texto")
    precio: str | None = Field(description="Tal como lo escribió el modelo, si llegó como texto")
    fragmento: str | None
    causa: str
    motivo: str


class IlegibleLeido(BaseModel):
    fragmento: str
    motivo: str


class RechazoDeLaLectura(BaseModel):
    causa: str
    motivo: str


class LecturaRespuesta(BaseModel):
    sesion_id: int
    estado: EstadoLectura
    motivo: str | None = Field(description="El motivo de fin de la sesión (§3.3)")
    mensaje: str
    propuestas: list[PropuestaLeida]
    rechazos: list[LineaRechazadaLeida] = Field(description="Las líneas que rechazó el validador")
    ilegibles: list[IlegibleLeido]
    rechazo_de_la_lectura: RechazoDeLaLectura | None = Field(
        description="Si la respuesta entera no cumplió el esquema"
    )
    segundos: int | None


class AceptarPropuesta(BaseModel):
    codigo: str = Field(min_length=1, max_length=_LARGO_CODIGO)
    precio: str = Field(max_length=60)
    moneda: Moneda
    fecha: date
    nota: str | None = Field(
        default=None, max_length=2000, description="Sin ella, la nota de la cotización"
    )


class PropuestaAceptada(BaseModel):
    observacion_id: int
    estado: Literal["aceptada", "editada"]
    aviso_de_tasa: str | None


class PropuestaRechazada(BaseModel):
    estado: Literal["rechazada"]


_NO_DISPONIBLE: dict[int | str, dict[str, Any]] = {
    503: {"model": LecturaNoDisponible, "description": "La lectura con IA no está disponible"}
}
_NO_EXISTE: dict[int | str, dict[str, Any]] = {404: {"description": "La lectura no existe"}}
_DECISION: dict[int | str, dict[str, Any]] = {
    404: {"description": "La lectura, la propuesta o el insumo no existen"},
    409: {"description": "La propuesta ya está decidida"},
}


# --- traducción ---------------------------------------------------------------------------------


def _traducir[T](hacer: Callable[[], T], que: str) -> T:
    """Corre `hacer` y lleva cada error a su código HTTP; lo que no es de la persona, a la frontera
    de `api.errores` (500 con un mensaje fijo y la traza en el registro)."""
    try:
        return hacer()
    except (HTTPException, SQLAlchemyError):
        raise
    except NoExiste as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except (YaDecidida, CarpetaSinMoneda) as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except Exception as error:  # noqa: BLE001 (la frontera decide qué es de la persona)
        raise rechazo(
            error,
            del_usuario=(ReglaDeMercado, CifraInvalida, ArchivoNoAdmitido),
            mensaje_fijo=MENSAJE_INESPERADO,
            que=que,
        ) from None


def _no_disponible(sin: SinLectora) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detalle": sin.motivo, "categoria": sin.categoria.value},
    )


def _gastado() -> Decimal:
    """Lo gastado en IA este mes en toda la instalación, con el reloj de la sesión (RNF-32)."""
    return gasto_del_mes(ahora().date())


def _propuesta(sesion: Session, propuesta: PropuestaDeObservacion) -> PropuestaLeida:
    linea = propuesta.linea
    # La fecha del aviso es la de la cotización o, si no trae, la de hoy: la que tendría la
    # observación al aceptarla (§3.7).
    fecha = ahora().date() if linea.fecha is None else date.fromisoformat(linea.fecha)
    return PropuestaLeida(
        id=propuesta.id,
        estado=propuesta.estado,
        insumo=linea.insumo,
        unidad=linea.unidad,
        precio=exacto(cifra_escrita(linea.precio)),
        moneda=linea.moneda,
        tasa_declarada=None
        if linea.tasa_declarada is None
        else exacto(cifra_escrita(linea.tasa_declarada)),
        fecha=linea.fecha,
        validez_dias=linea.validez_dias,
        proveedor=linea.proveedor,
        iva_incluido=linea.iva_incluido,
        flete_aparte=linea.flete_aparte,
        condiciones=linea.condiciones,
        cita=CitaLeida(**linea.cita.model_dump()),
        aviso_de_tasa=aviso_de_tasa(sesion, linea.tasa_declarada, fecha),
    )


def _respuesta(sesion: Session, lectura: LecturaRegistrada) -> LecturaRespuesta:
    rechazos = []
    for linea in lectura.rechazos:
        insumo, precio, fragmento = vista_del_rechazo(linea.original)
        rechazos.append(
            LineaRechazadaLeida(
                insumo=insumo,
                precio=precio,
                fragmento=fragmento,
                causa=linea.rechazo.causa.value,
                motivo=linea.rechazo.motivo,
            )
        )
    de_la_lectura = lectura.rechazo_de_la_lectura
    return LecturaRespuesta(
        sesion_id=lectura.sesion,
        estado=lectura.estado,
        motivo=None if lectura.motivo is None else lectura.motivo.value,
        mensaje=lectura.mensaje,
        propuestas=[_propuesta(sesion, p) for p in lectura.propuestas],
        rechazos=rechazos,
        ilegibles=[IlegibleLeido(**i.model_dump()) for i in lectura.ilegibles],
        rechazo_de_la_lectura=None
        if de_la_lectura is None
        else RechazoDeLaLectura(causa=de_la_lectura.causa.value, motivo=de_la_lectura.motivo),
        segundos=lectura.segundos,
    )


def _registrada(sesion: Session, conexion: Connection, sesion_id: int) -> LecturaRespuesta:
    lectura = lectura_registrada(conexion, sesion_id)
    if lectura is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"No hay ninguna lectura de cotización n.º {sesion_id}."
        )
    return _respuesta(sesion, lectura)


def _documento(texto: str | None, archivo: UploadFile | None) -> Documento:
    if archivo is None:
        return Documento.de_texto(texto or "")
    # Se lee como mucho un byte más que el tope: lo que pasa, el servicio lo niega por su tamaño.
    return documento_de_archivo(archivo.file.read(TOPES.bytes + 1))


# --- rutas --------------------------------------------------------------------------------------


@router.get("/lectura/disponible", response_model=CotizacionDisponible, dependencies=[EDITAR_HOJA])
def disponible(lectora: LectoraDep) -> CotizacionDisponible:
    """Si se puede leer con IA, quién lee y a dónde va el documento; si no, por qué."""
    eleccion = (
        lectora
        if isinstance(lectora, SinLectora)
        else _traducir(lambda: con_el_tope_mensual(lectora, _gastado()), "disponible")
    )
    topes = TopesDeLectura(
        bytes=TOPES.bytes, paginas=TOPES.paginas, caracteres=TOPES.caracteres, lineas=TOPES.lineas
    )
    if isinstance(eleccion, SinLectora):
        return CotizacionDisponible(
            disponible=False,
            categoria=eleccion.categoria,
            motivo=eleccion.motivo,
            proveedor=None,
            modelo=None,
            envia_fuera_del_equipo=None,
            destino=None,
            formatos=[],
            topes=topes,
        )
    proveedor = eleccion.proveedor
    return CotizacionDisponible(
        disponible=True,
        categoria=None,
        motivo="",
        proveedor=proveedor.nombre,
        modelo=proveedor.modelo,
        envia_fuera_del_equipo=proveedor.envia_fuera_del_equipo,
        destino=destino(proveedor),
        formatos=list(formatos(proveedor)),
        topes=topes,
    )


@router.post(
    "/lecturas",
    response_model=LecturaRespuesta,
    status_code=status.HTTP_201_CREATED,
    dependencies=[EDITAR_HOJA],
    responses=_NO_DISPONIBLE,
)
def leer(
    lectora: LectoraDep,
    conexion: ConexionDelCasoDep,
    sesion: SesionDep,
    instalacion_db: SesionInstalacionDep,
    activa: Activa,
    texto: Annotated[str | None, Form(description="El texto pegado de la cotización")] = None,
    archivo: Annotated[UploadFile | None, File(description="PDF, PNG o JPEG")] = None,
) -> LecturaRespuesta | JSONResponse:
    """Lee la cotización en UN turno y deja sus líneas válidas como propuestas pendientes."""
    if (texto is None) == (archivo is None):
        raise HTTPException(422, MENSAJE_ENTRADA)
    if isinstance(lectora, SinLectora):
        return _no_disponible(lectora)

    def hacer() -> ResultadoLectura | LecturaNegada:
        return leer_cotizacion(
            _documento(texto, archivo),
            lectora.proveedor,
            registro=RegistroIA(conexion, ahora, confirmar=True),
            tarifa=lectora.tarifa,
            nombres=nombres_conocidos(conexion, instalacion_db.connection()),
            gastado_en_el_mes=_gastado(),
            pedida_por=responsable_de(activa),
        )

    resultado = _traducir(hacer, "leer una cotización")
    sin = sin_lectura(resultado)
    if sin is not None:
        return _no_disponible(sin)
    if isinstance(resultado, LecturaNegada):
        raise HTTPException(422, resultado.mensaje)
    sesion_ia = resultado.sesion
    return _traducir(lambda: _registrada(sesion, conexion, sesion_ia), "armar la lectura")


@router.get(
    "/lecturas/{sesion_id}",
    response_model=LecturaRespuesta,
    dependencies=[EDITAR_HOJA],
    responses=_NO_EXISTE,
)
def lectura(
    sesion: SesionDep, conexion: ConexionDelCasoDep, sesion_id: SesionId
) -> LecturaRespuesta:
    """La lectura tal como quedó en el registro, con los estados de sus propuestas al día."""
    return _traducir(lambda: _registrada(sesion, conexion, sesion_id), "leer una lectura")


@router.post(
    "/lecturas/{sesion_id}/propuestas/{propuesta_id}/aceptar",
    response_model=PropuestaAceptada,
    status_code=status.HTTP_201_CREATED,
    dependencies=[EDITAR_HOJA],
    responses=_DECISION,
)
def aceptar(
    sesion: SesionDeEscrituraDep,
    sesion_id: SesionId,
    propuesta_id: PropuestaId,
    datos: AceptarPropuesta,
    activa: Activa,
) -> PropuestaAceptada:
    """Registra la observación con el insumo elegido y lo decidido; la propuesta queda `aceptada`
    o `editada` (en una sola transacción, §3.8)."""
    decidido = LoDecidido(datos.codigo, datos.precio, datos.moneda, datos.fecha, datos.nota)
    hecho = _traducir(
        lambda: aceptar_propuesta(
            sesion,
            sesion_ia=sesion_id,
            propuesta=propuesta_id,
            decidido=decidido,
            responsable=responsable_de(activa),
            ahora=ahora(),
        ),
        "aceptar una propuesta",
    )
    return PropuestaAceptada(
        observacion_id=hecho.observacion_id,
        estado=hecho.estado,
        aviso_de_tasa=hecho.aviso_de_tasa,
    )


@router.post(
    "/lecturas/{sesion_id}/propuestas/{propuesta_id}/rechazar",
    response_model=PropuestaRechazada,
    dependencies=[EDITAR_HOJA],
    responses=_DECISION,
)
def rechazar(
    sesion: SesionDeEscrituraDep, sesion_id: SesionId, propuesta_id: PropuestaId, activa: Activa
) -> PropuestaRechazada:
    """Marca la propuesta `rechazada`; no escribe en el estudio de mercado."""
    _traducir(
        lambda: rechazar_propuesta(
            sesion,
            sesion_ia=sesion_id,
            propuesta=propuesta_id,
            responsable=responsable_de(activa),
            ahora=ahora(),
        ),
        "rechazar una propuesta",
    )
    return PropuestaRechazada(estado="rechazada")
