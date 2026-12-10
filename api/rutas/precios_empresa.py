"""Precios de la empresa (UC-17 4-5; migracion de `ui/paginas/precios_empresa.py`, sesion 2b).

La logica vive en `aplicacion.precios_empresa` (la misma de la pantalla de Streamlit); aqui solo el
esquema HTTP. Rol `administrar_precios` (el administrador) en las cuatro rutas. Leer (`GET`)
acepta sesion o clave de API; las dos que escriben (`referencia` y `listas`) solo la sesion de
una cuenta: la clave recibe 403.

- `GET /v1/precios-empresa` -> `{bases, listas}`: las listas que pueden ser base y las de empresa.
- `POST /v1/precios-empresa/referencia` -> `{mensaje}`: carga la referencia MaPreX en Bs.
- `POST /v1/precios-empresa/listas` (multipart) -> 201 con la lista creada y los insumos que el
  catalogo no conoce. El archivo viene de fuera: solo `.csv` o `.xlsx`, tope de `TOPE_BYTES`, la
  guardia de `adapters.hoja_empresa` si es un libro, y nada de lo enviado vuelve en un error de
  validacion (`RutaSinEco`).
- `POST /v1/precios-empresa/listas/revision` (multipart: archivo) -> `{reconocidos, nuevos,
  otra_unidad}`: lo que la lista haria con el archivo, sin escribir (2026-11-13, D-8). Con
  `dar_de_alta=true` en `POST .../listas` los `nuevos` se dan de alta y su precio entra; la
  respuesta dice `dados_de_alta` y, por fila de otra unidad, `otra_unidad` con la del catalogo.
- `GET /v1/precios-empresa/listas/{id}/hallazgos?fecha=` -> R11 y R12 de la lista sola, en memoria.
- `GET /v1/precios-empresa/listas/{id}/atipicos` -> `{disponible, avisos, variaciones}`: el boton
  «Buscar variaciones atipicas de precio» (RF-100) sobre los insumos de la lista. Solo lee; cada
  variacion es una ADVERTENCIA y no impide nada. La logica es `aplicacion.atipicos` (T4 de la
  migracion final), la misma de la pagina clasica; los avisos van sin escapar (aqui no hay
  Markdown) y los hallazgos, por partes, en `variaciones`.

Los mensajes son los de la pagina clasica. Un error de base no sale con su texto (lleva el SQL).

C11b: cargar la referencia o crear una lista, ya confirmada la carpeta, avisa a quienes arman
(`aplicacion.avisos_por_evento.lista_cargada`) en una transacción propia de la instalación
(`api.avisos.avisar`); un fallo al avisar no cambia la respuesta.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.admin_acceso import administrar
from api.archivos import NombreInutilizable, guardar_subida, nombre_seguro
from api.avisos import avisar
from api.dependencias import (
    SesionDeEscrituraDep,
    SesionDep,
    carpeta_de_la_empresa,
    carpeta_de_la_peticion,
    sin_culpar_a_la_entrada,
)
from api.esquemas_atipicos import AtipicosRespuesta, atipicos_a_respuesta
from api.presentacion import exacto
from api.redaccion import pulir
from api.sesion_web import ahora, exigir_clave_o_sesion
from api.sin_eco import RutaSinEco, sin_eco
from aplicacion import atipicos as busqueda_atipica
from aplicacion import avisos_por_evento
from aplicacion import precios_empresa as logica
from aplicacion.carga_de_listas import comprobar_libro_legible
from aplicacion.listas_para_armar import moneda_de_la_carpeta
from aplicacion.plural import plural
from seguridad.permisos import Accion
from seguridad.sesiones import SesionActiva

MENSAJE_INVALIDO = "Los datos enviados no son válidos."
MENSAJE_CASO = "No se pudo leer o escribir la carpeta abierta."
MENSAJE_FALTA = "Elija la moneda de la lista y el archivo de precios: no tienen valor por defecto."
MENSAJE_FORMATO = "No se creó la lista: el archivo debe ser CSV o XLSX."
MENSAJE_TAMANO = "No se creó la lista: el archivo pesa más del máximo permitido (20 MB)."
MENSAJE_REFERENCIA_ILEGIBLE = (
    "No se cargó la referencia: no se pudo leer el archivo de la referencia."
)
AVISO_DESCONOCIDOS = "Estos insumos no están en el catálogo y no entraron a la lista (UC-17 4a):"
NOTA_HALLAZGOS = "Sin versión, el impacto es por unidad de insumo. Nada de esto se guarda."
SUFIJOS = (".csv", ".xlsx")
#: El tope real del cuerpo de cualquier peticion (`LimiteDeCuerpo`, api/proteccion.py): 20 MiB.
TOPE_BYTES = 20 * 2**20
LARGO_MAXIMO_DEL_MOTIVO = 500

#: Escribir es de una persona con rol: la clave de API recibe 403 (MEDIO-1).
SOLO_CUENTA = Depends(administrar(Accion.ADMINISTRAR_PRECIOS))
#: La persona que escribe (la misma dependencia: FastAPI la resuelve una vez por petición).
Administra = Annotated[SesionActiva, SOLO_CUENTA]

router = APIRouter(
    prefix="/v1/precios-empresa",
    tags=["precios-empresa"],
    dependencies=[Depends(exigir_clave_o_sesion(Accion.ADMINISTRAR_PRECIOS))],
    route_class=RutaSinEco,
)


class BaseRespuesta(BaseModel):
    id: int
    nombre: str
    moneda: str


class ListaEmpresaRespuesta(BaseModel):
    id: int
    nombre: str


class EstadoRespuesta(BaseModel):
    bases: list[BaseRespuesta]
    listas: list[ListaEmpresaRespuesta]


class MensajeRespuesta(BaseModel):
    mensaje: str


class ListaCreadaRespuesta(BaseModel):
    id: int
    nombre: str
    propios: int
    desconocidos: list[str]
    mensaje: str
    aviso: str | None
    dados_de_alta: list[str] = []
    otra_unidad: list[str] = []
    #: La moneda de la lista y, si la carpeta trabaja en otra, por qué no puede ser su lista para
    #: armar: la interfaz lo dice en vez de ofrecer el botón (pasada en navegador, D9b).
    moneda: str = ""
    aviso_para_armar: str | None = None


class InsumoNuevoRespuesta(BaseModel):
    tipo: str
    insumo: str
    unidad: str
    precio: str


class RevisionRespuesta(BaseModel):
    reconocidos: int
    nuevos: list[InsumoNuevoRespuesta]
    otra_unidad: list[str]


class HallazgosRespuesta(BaseModel):
    columnas: list[str]
    filas: list[dict[str, str]]
    nota: str


@contextmanager
def _caso_legible() -> Iterator[None]:
    """El texto de un error de base lleva el SQL y sus parametros: no sale por la API."""
    try:
        yield
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MENSAJE_CASO) from None


def _motivo(error: Exception) -> str:
    return str(error)[:LARGO_MAXIMO_DEL_MOTIVO]


def _avisar_lista(request: Request, quien: SesionActiva, lista_id: int, nombre: str) -> None:
    """C11b: la lista ya está confirmada en la carpeta; avisa a quienes arman."""
    caso, empresa, momento = carpeta_de_la_peticion(request), carpeta_de_la_empresa(), ahora()
    avisar(
        lambda instalacion: avisos_por_evento.lista_cargada(
            instalacion,
            caso=caso,
            carpeta_empresa=empresa,
            lista_id=lista_id,
            nombre=nombre,
            quien=quien,
            ahora=momento,
        )
    )


def _exigir_lista_de_empresa(sesion: Session, lista_id: int) -> None:
    """La pagina clasica solo ofrece las listas de empresa: otra lista es un 404."""
    if lista_id not in {i for i, _ in logica.listas_de_empresa(sesion)}:
        raise HTTPException(404, f"la lista {lista_id} no es una lista de empresa de esta carpeta")


@router.get("", response_model=EstadoRespuesta)
@sin_eco(MENSAJE_INVALIDO)
def estado(sesion: SesionDep) -> EstadoRespuesta:
    """Las listas que pueden ser base de la de una empresa y las listas de empresa del caso."""
    with _caso_legible():
        bases = logica.listas_base(sesion)
        listas = logica.listas_de_empresa(sesion)
    return EstadoRespuesta(
        bases=[BaseRespuesta(id=i, nombre=n, moneda=m) for i, n, m in bases],
        listas=[ListaEmpresaRespuesta(id=i, nombre=n) for i, n in listas],
    )


@router.post("/referencia", response_model=MensajeRespuesta)
@sin_eco(MENSAJE_INVALIDO)
def cargar_referencia(
    request: Request, sesion: SesionDeEscrituraDep, quien: Administra
) -> MensajeRespuesta:
    """Carga la referencia MaPreX en Bs; una ya cargada no se duplica."""

    def al_cargar(lista_id: int, nombre: str) -> None:
        _avisar_lista(request, quien, lista_id, nombre)

    with _caso_legible():
        try:
            return MensajeRespuesta(
                mensaje=logica.cargar_referencia_maprex(sesion, al_cargar=al_cargar)
            )
        except OSError:
            # El texto de un OSError lleva la ruta del servidor.
            raise HTTPException(422, MENSAJE_REFERENCIA_ILEGIBLE) from None
        except ValueError as error:  # ValueError del núcleo: requiere expediente
            raise HTTPException(422, f"No se cargó la referencia: {_motivo(error)}") from None


@router.post(
    "/listas",
    response_model=ListaCreadaRespuesta,
    status_code=status.HTTP_201_CREATED,
)
@sin_eco(MENSAJE_INVALIDO)
def crear_lista(
    request: Request,
    sesion: SesionDeEscrituraDep,
    quien: Administra,
    base_id: Annotated[int, Form()],
    fecha: Annotated[date, Form()],
    empresa: Annotated[str, Form(max_length=200)] = "",
    rif: Annotated[str, Form(max_length=200)] = "",
    fuente: Annotated[str, Form(max_length=500)] = "",
    moneda: Annotated[str, Form(max_length=20)] = "",
    nombre: Annotated[str, Form(max_length=200)] = "",
    archivo: Annotated[UploadFile | None, File()] = None,
    dar_de_alta: Annotated[bool, Form()] = False,
) -> ListaCreadaRespuesta:
    """UC-17 4: crea la lista de la empresa sobre una lista base con los precios del archivo.

    Empresa, RIF y fuente vacios llegan al nucleo, que los rechaza con su mensaje (como la pagina
    clasica). Todo o nada: ante cualquier error no queda nada escrito. Los insumos del archivo
    que el catalogo no conoce se informan y no se dan de alta (UC-17 4a), salvo con `dar_de_alta`
    (la confirmacion tras `POST .../listas/revision`, D-8); los de otra unidad, nunca.
    """
    if not moneda or archivo is None:
        raise HTTPException(422, MENSAJE_FALTA)
    # La moneda de la carpeta se lee con la lista escrita y antes del commit: tras él, consultar
    # abriría otra transacción (DS-57).
    de_la_carpeta: str | None = None

    def leer_la_moneda() -> None:
        nonlocal de_la_carpeta
        de_la_carpeta = moneda_de_la_carpeta(sesion)

    with _caso_legible():
        try:
            with _archivo_subido(archivo) as ruta:
                resumen = logica.crear_lista(
                    sesion,
                    ruta,
                    empresa_nombre=empresa,
                    empresa_rif=rif,
                    base_id=base_id,
                    moneda=moneda,
                    fecha=fecha,
                    fuente=fuente,
                    nombre=nombre,
                    dar_de_alta=dar_de_alta,
                    antes_de_confirmar=sin_culpar_a_la_entrada(leer_la_moneda),
                )
        except ValueError as error:  # ValueError del núcleo: requiere expediente
            raise HTTPException(422, f"No se creó la lista: {_motivo(error)}") from None
    assert resumen.lista_id is not None  # `crear_lista` siempre la da
    _avisar_lista(request, quien, resumen.lista_id, resumen.nombre)
    return ListaCreadaRespuesta(
        id=resumen.lista_id,
        nombre=resumen.nombre,
        propios=resumen.propios,
        desconocidos=list(resumen.desconocidos),
        mensaje=_mensaje_creada(resumen),
        aviso=AVISO_DESCONOCIDOS if resumen.desconocidos else None,
        dados_de_alta=list(resumen.dados_de_alta),
        otra_unidad=list(resumen.otra_unidad),
        moneda=moneda,
        aviso_para_armar=_aviso_para_armar(moneda, de_la_carpeta),
    )


def _aviso_para_armar(moneda: str, de_la_carpeta: str | None) -> str | None:
    """Por qué la lista no puede ser la lista para armar de la carpeta (la misma regla que
    `listas_para_armar._desde_empresa`, que daría el 409), o `None` si puede."""
    if de_la_carpeta is None or de_la_carpeta == moneda:
        return None
    return (
        f"Esta carpeta trabaja en {de_la_carpeta}: una lista en {moneda} no puede ser su lista "
        f"para armar. Cree la lista de la empresa en {de_la_carpeta}."
    )


def _mensaje_creada(resumen: logica.ResumenEmpresa) -> str:
    propios = plural(resumen.propios, "precio propio", "precios propios")
    dados = len(resumen.dados_de_alta)
    if not dados:
        return f"Lista «{resumen.nombre}» creada con {propios}."
    verbo = "se dio" if dados == 1 else "se dieron"
    altas = plural(dados, "insumo nuevo", "insumos nuevos")
    return f"Lista «{resumen.nombre}» creada con {propios}; {verbo} de alta {altas} en el catálogo."


@contextmanager
def _archivo_subido(archivo: UploadFile) -> Iterator[Path]:
    """El archivo subido en un directorio temporal, si es CSV o XLSX, cabe en `TOPE_BYTES` y, si
    es un libro, pasa la guardia; si no, el 422 con el motivo (sin eco de lo enviado)."""
    try:
        sufijo = Path(nombre_seguro(archivo.filename)).suffix.lower()
    except NombreInutilizable:
        sufijo = ""
    if sufijo not in SUFIJOS:
        raise HTTPException(422, MENSAJE_FORMATO)
    if len(archivo.file.read(TOPE_BYTES + 1)) > TOPE_BYTES:
        raise HTTPException(422, MENSAJE_TAMANO)
    archivo.file.seek(0)
    with tempfile.TemporaryDirectory() as directorio:
        ruta = guardar_subida(directorio, archivo)
        comprobar_libro_legible(ruta)
        yield ruta


@router.post("/listas/revision", response_model=RevisionRespuesta, dependencies=[SOLO_CUENTA])
@sin_eco(MENSAJE_INVALIDO)
def revisar_archivo(
    sesion: SesionDep, archivo: Annotated[UploadFile | None, File()] = None
) -> RevisionRespuesta:
    """D-8 (2026-11-13): lo que la lista haria con el archivo, sin escribir nada: cuantas filas
    reconoce el catalogo, los insumos nuevos que se pueden dar de alta y el aviso de cada fila que
    el catalogo tiene con otra unidad."""
    if archivo is None:
        raise HTTPException(422, MENSAJE_FALTA)
    with _caso_legible():
        try:
            with _archivo_subido(archivo) as ruta:
                revision = logica.revisar_archivo(sesion, ruta)
        except ValueError as error:  # ValueError del núcleo: requiere expediente
            raise HTTPException(422, f"No se revisó el archivo: {_motivo(error)}") from None
    return RevisionRespuesta(
        reconocidos=revision.reconocidos,
        nuevos=[
            InsumoNuevoRespuesta(
                tipo=n.tipo.value,
                insumo=n.descripcion,
                unidad=n.unidad or "",
                precio=exacto(n.precio),
            )
            for n in revision.nuevos
        ],
        otra_unidad=list(revision.otra_unidad),
    )


@router.get("/listas/{lista_id}/hallazgos", response_model=HallazgosRespuesta)
@sin_eco(MENSAJE_INVALIDO)
def hallazgos(lista_id: int, sesion: SesionDep, fecha: date | None = None) -> HallazgosRespuesta:
    """R11 y R12 de la lista sola a `fecha` (hoy si falta). No escribe nada."""
    with _caso_legible():
        _exigir_lista_de_empresa(sesion, lista_id)
        filas = logica.hallazgos_de_lista(sesion, lista_id, fecha or ahora().date())
    filas = [{**f, "Descripción": pulir(f["Descripción"])} for f in filas]
    return HallazgosRespuesta(
        columnas=list(logica.COLUMNAS_HALLAZGOS), filas=filas, nota=NOTA_HALLAZGOS
    )


@router.get("/listas/{lista_id}/atipicos", response_model=AtipicosRespuesta)
@sin_eco(MENSAJE_INVALIDO)
def atipicos(lista_id: int, sesion: SesionDep) -> AtipicosRespuesta:
    """RF-100: las variaciones atipicas de precio de los insumos de la lista de empresa elegida
    (lo que hace el boton de la pagina clasica). Solo lee: nada se guarda ni se bloquea."""
    with _caso_legible():
        _exigir_lista_de_empresa(sesion, lista_id)
        busqueda = busqueda_atipica.atipicos_de_insumos(
            sesion, busqueda_atipica.codigos_de_la_lista(sesion, lista_id)
        )
    return atipicos_a_respuesta(busqueda)
