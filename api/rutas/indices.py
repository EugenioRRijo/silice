"""`/v1/indices/*`: «Índices del BCV» por HTTP (migración; UC-17 pasos 1-3, RM-3).

Es `ui/paginas/indices.py` hecha servicio sobre `aplicacion.indices` (la misma lógica que usa
Streamlit; los mensajes de error son los suyos). Todas las rutas exigen `ADMINISTRAR_PRECIOS` (rol
administrador) con sesión o clave de API y trabajan sobre el caso de la sesión (`SesionDep`):

- `GET /contexto` -> los tipos de archivo, las periodicidades, la unidad por defecto, las
  extensiones, si este equipo lee `.xls` (falta el extra `bcv` si no) y el responsable.
- `POST /leer` (multipart) -> el informe previo del archivo: filas, series con su rango, rechazos
  y advertencias. **No escribe nada.**
- `POST /confirmar` (multipart) -> vuelve a leer el archivo, comprueba que sea el que se leyó
  (`huella`) y guarda todas sus series en una transacción; dice qué hizo con cada una.

- `GET /en-usd/origenes`, `POST /en-usd/ver` y `POST /en-usd/confirmar` (RF-214, ola 2 línea 4):
  expresar en USD un índice mensual en Bs ya importado (`aplicacion.indices_usd`), para el reajuste
  de un contrato en USD. `ver` no escribe y trae una muestra de la cuenta (primer y último mes);
  `confirmar` exige la huella que `ver` devolvió (409 si los datos cambiaron).

- `GET /series-viales` y `POST /series-viales/importar` (multipart): las dos series de precios del
  riesgo vial (`aplicacion.riesgo.series.SERIES_VIALES`) con su historia cargada, y la importación
  de una de ellas desde su CSV canónico (todo o nada; el mismo archivo dos veces no escribe nada).
  Piden además el módulo «Riesgo» encendido (404 si no): son los datos que ese módulo proyecta.

Sin estado en el servidor: el informe no se guarda entre «leer» y «confirmar»; el cliente reenvía
el archivo y la ruta lo vuelve a leer, así que lo que se guarda es siempre lo que el archivo dice.
El contenido de lo que se sube nunca se confía: el nombre se reduce a su último componente válido
en Windows, el tamaño tiene tope, un `.xlsx` pasa por la guardia (`adapters.hoja_empresa.guardia`)
y por los topes de filas y columnas del lector (`lector.comprobar_topes_del_libro`) antes del
lector del BCV, el archivo vive en una carpeta temporal y un 422 de forma no repite lo
enviado (`RutaSinEco`). Los valores de los índices no viajan en la respuesta: solo recuentos y
rangos de fechas, como la pantalla clásica. Leer (`/contexto`, `/leer`) acepta sesión o clave de
API; confirmar solo la sesión de una cuenta con el rol (la clave recibe 403) y el responsable
es SIEMPRE la persona de la sesión (RF-82), nunca el formulario.
"""

from __future__ import annotations

import csv
import json
import tempfile
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Annotated, cast

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from adapters.bcv.informe import FormatoNoReconocido, InformeImportacion
from adapters.bcv.libro import LIMITE_BYTES
from adapters.hoja_empresa.guardia import ArchivoRechazado, verificar_archivo
from adapters.hoja_empresa.lector import comprobar_topes_del_libro
from api.acceso_modulos import ModuloRiesgo
from api.admin_acceso import administrar
from api.archivos import NombreInutilizable, nombre_seguro
from api.dependencias import SesionDeEscrituraDep, SesionDep
from api.presentacion import cifra_presentada, exacto_sin_ceros
from api.sesion_web import ahora, exigir_clave_o_sesion
from api.sin_eco import RutaSinEco
from aplicacion import indices as logica
from aplicacion import indices_usd
from aplicacion.cifras import texto_de_cifra
from aplicacion.riesgo import series as series_viales
from seguridad.permisos import Accion
from seguridad.sesiones import SesionActiva

MENSAJE_CUERPO_INVALIDO = (
    "Los datos enviados no son válidos: "
    "revise el tipo de archivo, el archivo y la fecha de descarga."
)
MENSAJE_TIPO = "Tipo de archivo no reconocido; se espera tasa, inpc o csv."
MENSAJE_EXTENSION = "Solo se aceptan archivos .xls, .xlsx o .csv."
MENSAJE_SIN_NOMBRE = "El archivo subido no trae un nombre utilizable"
MENSAJE_DEFINICIONES = "Las definiciones de las series no tienen la forma esperada."
MENSAJE_HUELLA = "El archivo no es el que se leyó; léalo de nuevo antes de confirmar."
MENSAJE_SOLO_CSV = "Solo se acepta un archivo .csv."
MENSAJE_SIN_FUENTE = "Escriba la fuente: de dónde bajó la serie."
MENSAJE_FUENTE_CON_CONTROL = "La fuente no puede llevar caracteres de control."
MENSAJE_SERIE_NO_VIAL = "Esa no es una serie vial: elija {opciones}."
MENSAJE_YA_ESTABA = (
    "Ya estaba importado: este archivo ya se cargó antes para esta serie; no se escribió nada."
)
EXTENSIONES = [".xls", ".xlsx", ".csv"]
MAXIMO_HISTORIA_VIAL = 240  # los últimos valores de cada serie; el total viaja aparte
MAXIMO_DETALLE_VIAL = 1500
MAXIMO_RECHAZOS = 500  # el informe cuenta todos; la lista que viaja se acota
MAXIMO_MENSAJE = 500
MAXIMO_DEFINICIONES = 50
CAMPOS_DEFINICION = ("serie", "nombre", "organismo", "unidad", "periodicidad")
SIN_CACHE = {"Cache-Control": "no-store"}

ADMINISTRAR = Depends(exigir_clave_o_sesion(Accion.ADMINISTRAR_PRECIOS))
#: Escribir es de una persona con rol: la clave de API recibe 403 (MEDIO-1).
SOLO_CUENTA = Depends(administrar(Accion.ADMINISTRAR_PRECIOS))


class _RutaIndices(RutaSinEco):
    mensaje_por_omision = MENSAJE_CUERPO_INVALIDO


router = APIRouter(
    prefix="/v1/indices", tags=["indices"], route_class=_RutaIndices, dependencies=[ADMINISTRAR]
)


# --- Esquemas -----------------------------------------------------------------------------


class TipoRespuesta(BaseModel):
    id: str
    rotulo: str


class ContextoRespuesta(BaseModel):
    tipos: list[TipoRespuesta]
    periodicidades: list[str]
    unidad_por_defecto: str
    extensiones: list[str]
    lee_xls: bool
    responsable: str


class SerieRespuesta(BaseModel):
    clave: str
    valores: int
    desde: str
    hasta: str


class RechazoRespuesta(BaseModel):
    lugar: str
    motivo: str


class InformeRespuesta(BaseModel):
    archivo: str
    huella: str
    fuente: str
    fecha_descarga: date
    filas_leidas: int
    filas_rechazadas: int
    provisionales: int
    series: list[SerieRespuesta]
    rechazos: list[RechazoRespuesta]
    rechazos_omitidos: int
    advertencias: list[str]


class ConfirmacionRespuesta(BaseModel):
    mensajes: list[str]


# --- Ayudas -------------------------------------------------------------------------------


def _lee_xls() -> bool:
    """¿Está `xlrd` (extra `bcv`)? Sin él, un `.xls` no se puede leer."""
    from importlib.util import find_spec

    try:
        return find_spec("xlrd") is not None
    except ValueError:  # un módulo sin __spec__ en sys.modules: está importado
        return True


def _corto(error: object, maximo: int = MAXIMO_MENSAJE) -> str:
    texto = str(error)
    return texto if len(texto) <= maximo else texto[: maximo - 1] + "…"


def _no_importa(motivo: object) -> HTTPException:
    return HTTPException(422, f"No se importo nada: {_corto(motivo)}")


def _no_importo_vial(motivo: object) -> HTTPException:
    """Un 422 de las series viales: lo que dice el lector o la importación, en una frase."""
    if isinstance(motivo, series_viales.FilasRechazadasError):
        motivo = f"filas rechazadas: {motivo.detalle}"
    texto = _corto(motivo, MAXIMO_DETALLE_VIAL)
    punto = "" if texto.endswith(".") else "."
    return HTTPException(422, f"No se importó nada: {texto}{punto}", headers=SIN_CACHE)


def _subida(
    archivo: UploadFile,
    extensiones: list[str],
    mensaje_extension: str,
    no_importa: Callable[[object], HTTPException],
    palabra_limite: str = "limite",
) -> tuple[str, bytes]:
    """Lo que se subió: su nombre reducido a un componente válido y su contenido, con tope de
    tamaño. 422 con los mensajes de la pantalla si no tiene nombre, la extensión no es de las
    admitidas o pesa de más."""
    try:
        nombre = nombre_seguro(archivo.filename)
    except NombreInutilizable:
        raise HTTPException(422, MENSAJE_SIN_NOMBRE, headers=SIN_CACHE) from None
    if Path(nombre).suffix.lower() not in extensiones:
        raise HTTPException(422, mensaje_extension, headers=SIN_CACHE)
    archivo.file.seek(0, 2)
    tamano = archivo.file.tell()
    archivo.file.seek(0)
    if tamano > LIMITE_BYTES:
        raise no_importa(
            f"{nombre}: pesa {tamano / 2**20:.1f} MB; "
            f"el {palabra_limite} es {LIMITE_BYTES // 2**20} MB"
        )
    return nombre, archivo.file.read(LIMITE_BYTES + 1)


def _leer_archivo(
    archivo: UploadFile, tipo: str, fuente: str, fecha_descarga: date
) -> InformeImportacion:
    """Guarda la subida en una carpeta temporal y la lee. 422 con los mensajes de la pantalla."""
    if tipo not in logica.TIPOS:
        raise HTTPException(422, MENSAJE_TIPO)
    nombre, contenido = _subida(archivo, EXTENSIONES, MENSAJE_EXTENSION, _no_importa)
    try:
        if nombre.lower().endswith(".xlsx"):
            verificar_archivo(contenido, nombre)
            # El lector del BCV recorre cada hoja sin tope de filas (una hoja sin `<dimension>`
            # con A1048576 le entrega un millón): los topes del lector, antes (como las listas).
            comprobar_topes_del_libro(contenido, nombre)
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / nombre
            ruta.write_bytes(contenido)
            return logica.leer(ruta, tipo, fuente=fuente, fecha_descarga=fecha_descarga)
    except (ArchivoRechazado, FormatoNoReconocido, logica.IndiceInvalido) as error:  # UC-17 2a
        raise _no_importa(error) from None


def _definiciones(texto: str) -> list[dict[str, str]]:
    """Las definiciones que declara quien importa un CSV, de su JSON. 422 sin eco si no tiene la
    forma `[{serie, nombre, organismo, unidad, periodicidad}, ...]` (todo texto)."""
    try:
        filas = json.loads(texto)
    except json.JSONDecodeError:
        raise HTTPException(422, MENSAJE_DEFINICIONES) from None
    if (
        not isinstance(filas, list)
        or len(filas) > MAXIMO_DEFINICIONES
        or not all(
            isinstance(f, dict)
            and set(f) == set(CAMPOS_DEFINICION)
            and all(isinstance(f[c], str) for c in CAMPOS_DEFINICION)
            for f in filas
        )
    ):
        raise HTTPException(422, MENSAJE_DEFINICIONES)
    # `cast` seguro: la condición de arriba comprobó una lista de `dict` con solo esos campos, todos
    # texto.
    return cast(list[dict[str, str]], filas)


def _informe_de(informe: InformeImportacion) -> InformeRespuesta:
    rechazos = logica.filas_del_informe(informe)
    return InformeRespuesta(
        archivo=informe.archivo,
        huella=informe.huella,
        fuente=informe.fuente,
        fecha_descarga=informe.fecha_descarga,
        filas_leidas=informe.filas_leidas,
        filas_rechazadas=informe.filas_rechazadas,
        provisionales=informe.provisionales,
        series=[
            SerieRespuesta(
                clave=s["serie"], valores=s["valores"], desde=s["desde"], hasta=s["hasta"]
            )
            for s in logica.resumen_de_series(informe)
        ],
        rechazos=[
            RechazoRespuesta(lugar=r["Lugar"], motivo=r["Motivo"])
            for r in rechazos[:MAXIMO_RECHAZOS]
        ],
        rechazos_omitidos=max(0, len(rechazos) - MAXIMO_RECHAZOS),
        advertencias=list(informe.advertencias),
    )


# --- Rutas --------------------------------------------------------------------------------


@router.get("/contexto", response_model=ContextoRespuesta)
def contexto(activa: Annotated[SesionActiva | None, ADMINISTRAR]) -> ContextoRespuesta:
    return ContextoRespuesta(
        tipos=[TipoRespuesta(id=t, rotulo=logica.ROTULOS_TIPO[t]) for t in logica.TIPOS],
        periodicidades=list(logica.PERIODICIDADES),
        unidad_por_defecto=logica.UNIDAD_INDICE_BS,
        extensiones=EXTENSIONES,
        lee_xls=_lee_xls(),
        responsable="" if activa is None else activa.usuario,
    )


@router.post("/leer", response_model=InformeRespuesta)
def leer(
    tipo: Annotated[str, Form(max_length=20)],
    archivo: Annotated[UploadFile, File()],
    fecha_descarga: Annotated[date, Form()],
    fuente: Annotated[str, Form(max_length=500)] = "",
) -> InformeRespuesta:
    """UC-17 1-2: lee el archivo y muestra lo que se importaría. No escribe nada."""
    return _informe_de(_leer_archivo(archivo, tipo, fuente, fecha_descarga))


@router.post("/confirmar", response_model=ConfirmacionRespuesta)
def confirmar(
    activa: Annotated[SesionActiva, SOLO_CUENTA],  # antes que la sesión: sin permiso no se abre
    sesion: SesionDeEscrituraDep,
    tipo: Annotated[str, Form(max_length=20)],
    archivo: Annotated[UploadFile, File()],
    fecha_descarga: Annotated[date, Form()],
    fuente: Annotated[str, Form(max_length=500)] = "",
    definiciones: Annotated[str, Form(max_length=20000)] = "[]",
    huella: Annotated[str, Form(max_length=64)] = "",
) -> ConfirmacionRespuesta:
    """UC-17 3: guarda las series del archivo con su huella; el mismo archivo dos veces no
    escribe nada. Todo o nada."""
    filas = _definiciones(definiciones)
    informe = _leer_archivo(archivo, tipo, fuente, fecha_descarga)
    if huella and huella != informe.huella:
        raise HTTPException(409, MENSAJE_HUELLA)
    quien = activa.usuario  # RF-82: siempre la persona de la sesion
    try:
        declaradas = logica.definiciones_desde_filas(filas) if tipo == "csv" else None
        mensajes = logica.confirmar(
            sesion, informe, responsable=quien, definiciones_csv=declaradas, ahora=ahora()
        )
    except ValueError as error:  # ValueError del núcleo: requiere expediente
        raise HTTPException(422, f"No se guardo nada: {_corto(error)}") from None
    # Un `SQLAlchemyError` sigue al manejador común (`api/main.py`): 503 fijo, el motor al
    # registro con su traza (regla C1, DS-113). La sesión de escritura deshace al cerrarse.
    return ConfirmacionRespuesta(mensajes=mensajes)


# --- Las series del riesgo vial (cemento asfáltico y gasoil) ------------------------------


class ObservacionVialRespuesta(BaseModel):
    fecha: date
    valor: str = Field(description="El valor exacto, con punto decimal.")
    provisional: bool


class SerieVialRespuesta(BaseModel):
    codigo: str
    nombre: str
    organismo: str
    unidad: str
    periodicidad: str
    observaciones: int
    desde: str
    hasta: str
    historia: list[ObservacionVialRespuesta]
    omitidas: int = Field(description="Valores más antiguos que no viajan (solo los últimos).")


class SeriesVialesRespuesta(BaseModel):
    series: list[SerieVialRespuesta]
    responsable: str


class ImportacionVialRespuesta(BaseModel):
    serie: str
    importada: bool
    observaciones: int | None
    desde: date | None
    hasta: date | None
    mensaje: str


def _serie_vial(serie: series_viales.SerieVialCargada) -> SerieVialRespuesta:
    definicion, cargadas = serie.definicion, serie.observaciones
    visibles = cargadas[-MAXIMO_HISTORIA_VIAL:]
    return SerieVialRespuesta(
        codigo=definicion.codigo,
        nombre=definicion.nombre,
        organismo=definicion.organismo,
        unidad=definicion.unidad,
        periodicidad=definicion.periodicidad,
        observaciones=len(cargadas),
        desde=cargadas[0].fecha.isoformat() if cargadas else "",
        hasta=cargadas[-1].fecha.isoformat() if cargadas else "",
        historia=[
            ObservacionVialRespuesta(
                fecha=o.fecha, valor=exacto_sin_ceros(o.valor), provisional=o.provisional
            )
            for o in visibles
        ],
        omitidas=len(cargadas) - len(visibles),
    )


@router.get("/series-viales", response_model=SeriesVialesRespuesta)
def leer_series_viales(
    activa: Annotated[SesionActiva | None, ADMINISTRAR],
    _modulo: ModuloRiesgo,
    sesion: SesionDep,  # después del permiso y del módulo: sin ellos no se abre el caso
    response: Response,
) -> SeriesVialesRespuesta:
    """Las series viales con su definición y su historia cargada. No escribe nada."""
    response.headers.update(SIN_CACHE)
    return SeriesVialesRespuesta(
        series=[_serie_vial(s) for s in series_viales.series_viales_cargadas(sesion)],
        responsable="" if activa is None else activa.usuario,
    )


def _mensaje_de_importacion(cuantos: int, desde: date, hasta: date) -> str:
    if cuantos == 1:
        return f"Se importó 1 valor, el {desde:%d/%m/%Y}."
    return f"Se importaron {cuantos} valores del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}."


@router.post("/series-viales/importar", response_model=ImportacionVialRespuesta)
def importar_serie_vial(
    activa: Annotated[SesionActiva, SOLO_CUENTA],  # antes que la sesión: sin permiso no se abre
    _modulo: ModuloRiesgo,
    sesion: SesionDeEscrituraDep,
    serie: Annotated[str, Form(max_length=40)],
    archivo: Annotated[UploadFile, File()],
    fecha_descarga: Annotated[date, Form()],
    fuente: Annotated[str, Form(max_length=500)],
    response: Response,
) -> ImportacionVialRespuesta:
    """Importa SOLO la serie elegida del CSV canónico: todo o nada, y el mismo archivo dos veces
    no escribe nada. El responsable es la persona de la sesión (RF-82)."""
    response.headers.update(SIN_CACHE)
    codigos = [s.codigo for s in series_viales.SERIES_VIALES]
    if serie not in codigos:
        raise HTTPException(
            422, MENSAJE_SERIE_NO_VIAL.format(opciones=" o ".join(codigos)), headers=SIN_CACHE
        )
    fuente = fuente.strip()
    if not fuente:
        raise HTTPException(422, MENSAJE_SIN_FUENTE, headers=SIN_CACHE)
    if any(ord(c) < 32 or ord(c) == 127 for c in fuente):
        raise HTTPException(422, MENSAJE_FUENTE_CON_CONTROL, headers=SIN_CACHE)
    nombre, contenido = _subida(archivo, [".csv"], MENSAJE_SOLO_CSV, _no_importo_vial, "límite")
    try:
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / nombre
            ruta.write_bytes(contenido)
            importacion = series_viales.importar_serie_csv(
                sesion,
                serie,
                ruta,
                fuente=fuente,
                responsable=activa.usuario,  # RF-82: siempre la persona de la sesión
                hoy=fecha_descarga,
            )
        if importacion is None:
            sesion.rollback()
            return ImportacionVialRespuesta(
                serie=serie,
                importada=False,
                observaciones=None,
                desde=None,
                hasta=None,
                mensaje=MENSAJE_YA_ESTABA,
            )
        cuantos, desde, hasta = series_viales.resumen_de_importacion(sesion, importacion)
        if desde is None or hasta is None:  # una importación sin valores no se guarda
            raise ValueError("el archivo no trae valores de la serie")
        sesion.commit()
    # ValueError del núcleo: requiere expediente (filas rechazadas, serie ausente, CSV ilegible...)
    except (ValueError, csv.Error) as error:
        sesion.rollback()
        raise _no_importo_vial(error) from None
    except SQLAlchemyError:
        # 503 fijo del manejador común (`api/main.py`), el motor al registro (regla C1, DS-113)
        sesion.rollback()
        raise
    return ImportacionVialRespuesta(
        serie=serie,
        importada=True,
        observaciones=cuantos,
        desde=desde,
        hasta=hasta,
        mensaje=_mensaje_de_importacion(cuantos, desde, hasta),
    )


# --- Un índice en USD (RF-214) ------------------------------------------------------------


class SerieOrigen(BaseModel):
    clave: str
    nombre: str
    organismo: str


class OrigenesRespuesta(BaseModel):
    series: list[SerieOrigen]
    lados: list[str]
    lado_por_omision: str


class EnUsdPeticion(BaseModel):
    serie: str = Field(min_length=1, max_length=40)
    lado: str = Field(default="venta", max_length=10)


class EnUsdConfirmacion(EnUsdPeticion):
    huella: str = Field(min_length=64, max_length=64)


class MesMuestra(BaseModel):
    mes: str
    indice_bs: str
    tasa_promedio: str
    valor: str


class MesSinUsd(BaseModel):
    mes: str
    motivo: str


class EnUsdRespuesta(BaseModel):
    serie_nueva: str
    nombre: str
    meses: int
    desde: str
    hasta: str
    provisionales: int
    muestra: list[MesMuestra] = Field(description="El primer y el último mes, con su cuenta.")
    omitidos: list[MesSinUsd]
    huella: str
    ya_guardada: bool


def _en_usd[T](funcion: Callable[[], T]) -> T:
    """Los errores de `aplicacion.indices_usd` con su código: 404, 409 o 422; nunca el SQL. Un
    `SQLAlchemyError` sigue al manejador común (`api/main.py`): 503 fijo, el motor al registro
    (regla C1, DS-113); `indices_usd` ya deshace lo suyo."""
    try:
        return funcion()
    except indices_usd.SerieInexistente as error:
        raise HTTPException(404, _corto(error), headers=SIN_CACHE) from None
    except indices_usd.HuellaCambiada as error:
        raise HTTPException(409, _corto(error), headers=SIN_CACHE) from None
    except ValueError as error:  # ValueError del núcleo: requiere expediente
        raise HTTPException(422, _corto(error), headers=SIN_CACHE) from None


@router.get("/en-usd/origenes", response_model=OrigenesRespuesta)
def origenes_en_usd(sesion: SesionDep, response: Response) -> OrigenesRespuesta:
    """Los índices mensuales en Bs que se pueden expresar en USD (solo su definición)."""
    response.headers.update(SIN_CACHE)
    series = _en_usd(lambda: indices_usd.origenes(sesion))
    return OrigenesRespuesta(
        series=[
            SerieOrigen(clave=s.codigo, nombre=s.nombre, organismo=s.organismo) for s in series
        ],
        lados=list(indices_usd.LADOS),
        lado_por_omision="venta",
    )


@router.post("/en-usd/ver", response_model=EnUsdRespuesta)
def ver_en_usd(sesion: SesionDep, peticion: EnUsdPeticion, response: Response) -> EnUsdRespuesta:
    """Lo que se guardaría, con la cuenta del primer y el último mes. No escribe nada."""
    response.headers.update(SIN_CACHE)
    vista = _en_usd(lambda: indices_usd.ver(sesion, peticion.serie, lado=peticion.lado))
    extremos = vista.meses[:1] + vista.meses[1:][-1:]
    return EnUsdRespuesta(
        serie_nueva=vista.serie_nueva,
        nombre=vista.nombre,
        meses=len(vista.meses),
        desde=f"{vista.meses[0].mes:%m/%Y}" if vista.meses else "",
        hasta=f"{vista.meses[-1].mes:%m/%Y}" if vista.meses else "",
        provisionales=sum(1 for m in vista.meses if m.provisional),
        muestra=[
            MesMuestra(
                mes=f"{m.mes:%m/%Y}",
                indice_bs=texto_de_cifra(m.indice_bs.normalize()),
                tasa_promedio=cifra_presentada(m.tasa_promedio, 4),
                valor=cifra_presentada(m.valor, 6),
            )
            for m in extremos
        ],
        omitidos=[MesSinUsd(mes=f"{o.mes:%m/%Y}", motivo=o.motivo) for o in vista.omitidos],
        huella=vista.huella,
        ya_guardada=vista.ya_guardada,
    )


@router.post("/en-usd/confirmar", response_model=ConfirmacionRespuesta)
def confirmar_en_usd(
    activa: Annotated[SesionActiva, SOLO_CUENTA],  # antes que la sesión: sin permiso no se abre
    sesion: SesionDeEscrituraDep,
    peticion: EnUsdConfirmacion,
    response: Response,
) -> ConfirmacionRespuesta:
    """Guarda la serie en USD si sus valores son los que se revisaron; el responsable es la
    persona de la sesión (RF-82)."""
    response.headers.update(SIN_CACHE)
    mensaje = _en_usd(
        lambda: indices_usd.guardar(
            sesion,
            peticion.serie,
            huella=peticion.huella,
            responsable=activa.usuario,
            ahora=ahora(),
            lado=peticion.lado,
        )
    )
    return ConfirmacionRespuesta(mensajes=[mensaje])
