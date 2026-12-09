"""`/v1/hoja`: la hoja del proyecto en la interfaz nueva, lectura y navegación (T10, rebanada 3b).

Es la página `ui/paginas/hoja.py` hecha servicio sobre `aplicacion.hoja` (la COPIA del Plan C: la
clásica y su módulo están en el congelado del experimento y no se tocan), `aplicacion.hoja_vista`
y `aplicacion.hoja_borradores`. Esta rebanada trae las rutas R1 a R4 del diseño
(`docs/especificaciones/2026-10-19-hoja-react-design.md`, §4.3):

- `GET /v1/hoja/versiones?proyecto=` → las versiones del proyecto y la que se preselecciona
  (`por_omision`, calculada aquí). Clave de API o sesión con `LEER_PROYECTO` (F4 2b).
- `POST /v1/hoja/borradores` `{proyecto, version}` → 201: abre la versión como borrador VIVO del
  servidor (el equivalente de `st.session_state["hoja_borrador"]`). Escribe, y solo eso, la
  instantánea de las composiciones si faltaba (UC-15e), a nombre de la persona de la sesión.
  `version: null` es un proyecto sin versiones: borrador en blanco.
- `GET /v1/hoja/borradores/{id}` y `DELETE` (204, idempotente).
- Vistas del borrador vivo (solo cuenta): R5 a R8 (3b-2: espacio, presupuesto, APU, plan) y R9 a R11
  (3b-3: `/vistas/equilibrio`, `/vistas/parametros`, `/vistas/auditoria`, esta con R17).
- Edición del borrador vivo (3c): E1 a E5 (espacio, cantidades, parámetros, plan) y el plan desde
  los rendimientos (`POST /borradores/{id}/plan/rendimientos`, Tarea 21), E6
  `PUT /apu/{partida}` y E7 `POST /apu/{partida}/insumo`, la lectura de los candidatos E8
  (`/insumos`) y de los cambios E9 (`/cambios`), E10 `GET /borradores` (retomar) y E11, el
  `reemplazar` de R2 (3c-3). Nada de esto escribe en la base: el guardado es 3d.
- Lecturas de una versión GUARDADA (3b-3; clave de API o sesión con `LEER_PROYECTO`; sin borrador y
  solo leen): R12 `GET /precios?proyecto=&version=`, R13 `GET /precios/atipicos?...` y R14
  `GET /trazabilidad?...`.
- Líneas del APU de la versión (Tarea 26): `POST /borradores/{id}/apu/{partida}/lineas` agrega un
  insumo de la lista de la versión o uno nuevo con su precio, y `…/lineas/quitar` quita una línea;
  `GET /antes-y-despues?proyecto=&version=` compara el APU de cada partida cambiada con la línea
  base (costo, duración, término y punto de equilibrio) para Control de obra; solo lee.
- Partidas a mano (Tarea 9 de montar un presupuesto): `POST /borradores/{id}/partidas` agrega una
  partida del catálogo con su cantidad, su cálculo y su nota, y `POST /borradores/{id}/partidas/
  quitar` quita un renglón de la versión. El borrador en blanco nace en la moneda de la obra y se
  valora con `lista_para_el_proyecto` (la de la carpeta o su conversión con la tasa del BCV).

**Quién lee y quién escribe (F4 2b, Eugenio, 2026-10-31).** Quien revisa ve la Hoja en solo
lectura: las rutas que solo leen, y abrir, leer y cerrar el borrador PROPIO (vive en memoria),
exigen `LEER_PROYECTO`; todo lo que cambia el borrador o la base exige `EDITAR_HOJA`. Abrir una
versión sin instantánea la escribiría (UC-15e): sin `EDITAR_HOJA`, la sesión va `sin_escribir` y
responde 409 sin tocar la base.

Los borradores y todo lo que los toca son **solo de una cuenta** (RF-82: el responsable es la
persona de la sesión, nunca un campo): con `X-Silice-Clave`, 403. Un borrador de otra ficha no
existe (404, no 403) y uno abierto en otro caso da 409 con un mensaje fijo, sin tocar ninguna base.
Montos como `{texto, exacto}`; `Cache-Control: no-store` también en los errores; el 422 no repite
lo enviado (`_RutaHoja` combina `RutaSinCache` y `RutaSinEco` **en ese orden**: al revés, la
primera atrapa el `RequestValidationError` antes y devuelve el 422 con eco).

Desde la tarea 4.2 del desenredo, las lecturas (Tarea 26, E8, E9 y R5 a R14) viven en
`hoja_lecturas.py` y S2 a S6 en `hoja_cadena.py`, con la clase de ruta y los ayudantes de aquí.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from functools import partial
from typing import TYPE_CHECKING, Annotated, Any, TypedDict, cast

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.acceso_modulos import ModuloEdificacion
from api.admin_acceso import cuenta_con
from api.dependencias import SesionDeEscrituraDep, SesionDep, url_de_la_peticion
from api.esquemas_hoja import (
    AgregarLineaApu,
    AgregarPartida,
    BorradorAbierto,
    BorradoresHojaRespuesta,
    BorradorHojaRespuesta,
    BorradorNuevo,
    CambioDeInsumo,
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
    GuardadoRespuesta,
    GuardarVersion,
    ImportacionesRespuesta,
    InstantaneaHojaRespuesta,
    PartidaQuitadaRespuesta,
    QuitarLineaApu,
    QuitarPartida,
    VersionesHojaRespuesta,
    base_a_respuesta,
    borradores_a_respuesta,
    guardado_a_respuesta,
    importaciones_a_respuesta,
    resumen_a_respuesta,
    version_a_respuesta,
    vista_apu_a_respuesta,
    vista_espacio_a_respuesta,
    vista_parametros_a_respuesta,
    vista_plan_a_respuesta,
    vista_presupuesto_a_respuesta,
)
from api.esquemas_hoja_partidas import PartidaAgregadaRespuesta
from api.sesion_web import exigir_clave_o_sesion
from api.sin_cache import RutaSinCache
from api.sin_eco import RutaSinEco, sin_eco
from api.sin_escribir import EscrituraNegada, sin_escribir
from aplicacion import (
    elaboracion,
    hoja,
    hoja_borradores,
    hoja_edicion,
    hoja_guardado,
    hoja_versiones,
    hoja_vista,
    importaciones,
)
from aplicacion.desperdicio import quien_guardo_el_desglose, trazas_vigentes
from aplicacion.entrega import con_anexos_de_cadena
from aplicacion.errores import HojaInvalida
from aplicacion.errores_del_nucleo import CatalogoIncompleto
from aplicacion.hoja_borradores import BorradorInexistente, BorradorVivo, RevDesactualizado
from aplicacion.hoja_catalogo import abrir_version_del_caso, moneda_del_proyecto
from aplicacion.proyectos import resolver_proyecto
from seguridad.permisos import Accion, permitido
from seguridad.sesiones import SesionActiva

if TYPE_CHECKING:
    from api.esquemas_hoja import BaseAbiertaRespuesta, ResumenHojaRespuesta
    from core import models

MENSAJE_FORMA = "Los datos de la hoja no tienen la forma esperada: escriba cada celda como texto."
MENSAJE_SOLO_CUENTA = (
    "La hoja de la obra se edita y se guarda con una cuenta; la clave de API no sirve."
)
MENSAJE_FALTA = (
    "Ese borrador ya no está en el servidor (se reinició Sílice, venció o se descartó). "
    "Lo que no guardó se perdió: abra la versión otra vez."
)
MENSAJE_OTRO_CASO = (
    "El caso cambió desde que abrió este borrador: ábralo de nuevo en el caso actual."
)
MENSAJE_BASE = (
    "No se pudo leer o escribir el caso. Revise que el archivo exista y no esté abierto en otro "
    "programa."
)
MENSAJE_SIN_PREPARAR = (
    "Esta versión todavía no se puede ver en solo lectura: quien arma el presupuesto tiene que "
    "abrirla una vez para prepararla."
)
MENSAJE_CON_VERSIONES = "Esta obra ya tiene versiones: elija una de la lista."
MENSAJE_REV = "El borrador cambió en otra ventana: vuelva a cargarlo."
MENSAJE_FORMA_ESPACIO = (
    "Los datos del espacio no tienen la forma esperada: escriba cada celda como texto de hasta "
    "500 caracteres y no pase de 5000 orígenes, 1000 ambientes, 1000 fuentes, 5000 puntos y "
    "20000 vértices."
)
FORMA_CANTIDADES = (
    "Las cantidades no tienen la forma esperada: envíe cada renglón como clave y cantidad en "
    "texto de hasta 500 caracteres, con no más de 20000 renglones."
)
FORMA_PARAMETROS = (
    "Los parámetros no tienen la forma esperada: envíe fcas, bono_alimentacion, administracion y "
    "utilidad, cada uno como texto de hasta 500 caracteres."
)
FORMA_PLAN = (
    "El plan no tiene la forma esperada: envíe periodos distintos (de 1 a 500) y cada fracción "
    "como texto de hasta 500 caracteres, con no más de 5000 partidas."
)
FORMA_REV = "La petición debe traer el rev del borrador, un número entero."
FORMA_RENDIMIENTOS = (
    "El plan desde los rendimientos no tiene la forma esperada: envíe rev (entero), las "
    "cuadrillas de cada partida como texto, las partidas en paralelo y la unidad (dia, semana o "
    "mes)."
)
FORMA_APU = (
    "El APU no tiene la forma esperada: envíe el rendimiento y las cantidades de materiales, "
    "equipos y mano de obra (y, si quiere, el desperdicio de cada material), cada una como texto "
    "de hasta 500 caracteres, con no más de 500 líneas por rubro."
)
FORMA_INSUMO = (
    "El cambio de insumo no tiene la forma esperada: envíe tipo, indice (entero), insumo "
    "(código) y rev."
)
FORMA_BUSQUEDA = (
    "La búsqueda de insumos no tiene la forma esperada: indique tipo (material, equipo o "
    "mano_obra), un texto de hasta 500 caracteres y un límite de 1 a 301."
)
FORMA_GUARDAR = (
    "El guardado no tiene la forma esperada: envíe rev (entero) y la fuente como texto de hasta "
    "300 caracteres."
)
FORMA_RESTAURAR = (
    "La restauración no tiene la forma esperada: envíe proyecto, version y la fuente como texto "
    "de hasta 300 caracteres."
)
FORMA_COTIZAR = (
    "La cotización no tiene la forma esperada: envíe proyecto, version, insumo, precio (texto), "
    "proveedor, numero, fecha (AAAA-MM-DD) y, si quiere, la evidencia; cada texto con su tope."
)
FORMA_RETIRAR = (
    "El retiro no tiene la forma esperada: envíe proyecto, version, insumo (código) y el motivo "
    "como texto de hasta 300 caracteres."
)
FORMA_CONVERTIR = (
    "La conversión no tiene la forma esperada: envíe proyecto, version, moneda, lado (venta o "
    "compra) y la fuente como texto de hasta 300 caracteres."
)
FORMA_CADENA = "Indique la obra (código o nombre) de hasta 500 caracteres."
MENSAJE_PARTIDA = "Esa partida no tiene APU en este borrador: vuelva a cargar la lista de partidas."
MENSAJE_SIN_VERSION = "Abra una version guardada: los insumos se eligen de su lista de precios."
MENSAJE_SIN_PLAN = "Esta versión no tiene plan de trabajo: cree primero el plan secuencial."
MENSAJE_YA_TIENE_PLAN = "Esta versión ya tiene plan de trabajo: edítelo en la matriz del plan."
FORMA_PARTIDA = (
    "La partida no tiene la forma esperada: envíe rev (entero), codigo, cantidad, calculo y nota "
    "como texto; la nota, de hasta 500 caracteres."
)
FORMA_QUITAR = "La petición no tiene la forma esperada: envíe rev (entero) y la clave de la fila."
FORMA_LINEA = (
    "La línea no tiene la forma esperada: envíe rev (entero), tipo (material, equipo o "
    "mano_obra), el código del insumo o la descripción, la unidad y el precio de uno nuevo, la "
    "cantidad, la depreciación de un equipo y la modalidad (jornal o destajo); cada texto de "
    "hasta 500 caracteres."
)
FORMA_QUITAR_LINEA = (
    "La petición no tiene la forma esperada: envíe rev (entero), tipo (material, equipo o "
    "mano_obra) e indice (entero)."
)
FORMA_ANTES = (
    "Indique la obra (código o nombre) y, si quiere, la versión; cada uno de hasta 500 caracteres."
)
SIN_LINEA_BASE = (
    "Esta obra no tiene línea base: declárela en Control de obra para comparar el antes y el "
    "después."
)


class _RutaHoja(RutaSinCache, RutaSinEco):
    """El orden importa: `RutaSinCache` envuelve a `RutaSinEco` (diseño §1.3-7)."""

    mensaje_por_omision = MENSAJE_FORMA


router = APIRouter(prefix="/v1/hoja", tags=["hoja"], route_class=_RutaHoja)

#: F4 2b (Eugenio, 2026-10-31): quien revisa ve la Hoja en solo lectura. Las rutas que solo leen
#: (o abren y cierran el borrador propio, que vive en memoria) exigen `LEER_PROYECTO` (arma y
#: revisa); todo lo que cambia el borrador o la base sigue exigiendo `EDITAR_HOJA` (arma).
VER = Depends(exigir_clave_o_sesion(Accion.LEER_PROYECTO))
CuentaQueVe = Annotated[
    SesionActiva, Depends(cuenta_con(Accion.LEER_PROYECTO, MENSAJE_SOLO_CUENTA))
]
CuentaDeLaHoja = Annotated[
    SesionActiva, Depends(cuenta_con(Accion.EDITAR_HOJA, MENSAJE_SOLO_CUENTA))
]
CuentaQueConvierte = Annotated[
    SesionActiva, Depends(cuenta_con(Accion.CONVERTIR_Y_REAJUSTAR, MENSAJE_SOLO_CUENTA))
]
IdDeBorrador = Annotated[str, Path(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]
#: El código de una partida puede traer «/» (`EL-TUB-EMT-3/4`): se admite como segmento con barras.
CodigoDePartida = Annotated[str, Path(min_length=1, max_length=500)]


def _proyecto(sesion: Session, referencia: str) -> models.Proyecto:
    encontrado = resolver_proyecto(sesion, referencia)
    if encontrado is None:
        raise HTTPException(
            status_code=404, detail=f"La obra «{referencia}» no existe en esta carpeta."
        )
    return encontrado


def _hoy() -> date:
    """El dia de la evaluacion de los precios: hoy (las pruebas lo fijan)."""
    return date.today()


def _version_guardada(
    sesion: Session, proyecto: str, version: str
) -> tuple[str, models.ListaPrecios]:
    """El nombre del proyecto y la lista de precios de una version GUARDADA; 404 con los textos de
    la clasica si el proyecto o la version no existen (H:1572)."""
    nombre = _proyecto(sesion, proyecto).nombre
    try:
        return nombre, hoja.lista_de_version(sesion, nombre, version)
    except HojaInvalida as error:
        raise HTTPException(status_code=404, detail=str(error)) from None


def _ya_guardado(codigo: str) -> HTTPException:
    """409: el borrador ya se guardó como la versión `codigo` (E1 a E7 y S1)."""
    texto = f"Este borrador ya se guardó como la versión {codigo}; abra esa versión para seguir."
    return HTTPException(status_code=409, detail=texto)


def _vivo(request: Request, activa: SesionActiva, id_: str) -> BorradorVivo:
    """El borrador de MI ficha (404 si no existe) y abierto en el caso de ahora (409)."""
    try:
        vivo = hoja_borradores.obtener(activa.huella_ficha, id_)
    except BorradorInexistente:
        raise HTTPException(status_code=404, detail=MENSAJE_FALTA) from None
    if vivo.caso != url_de_la_peticion(request):
        raise HTTPException(status_code=409, detail=MENSAJE_OTRO_CASO)
    return vivo


def _mas_nueva(vivo: BorradorVivo, vigente: str | None) -> str | None:
    """La versión vigente si alguien guardó después de que se abrió el borrador (D-5): regla única
    de `hoja_vista.version_mas_nueva` (la vigente de ahora contra la vigente al abrir)."""
    return hoja_vista.version_mas_nueva(vivo, vigente)


def _vista_apu(
    sesion: Session, vivo: BorradorVivo, partida: str | None, buscar: str | None = None
) -> hoja_vista.VistaApu:
    """La vista del APU (R7) con el desperdicio de la base del caso y quién guardó el desglose que
    se ve (F5 vial, punto 1; DS-48g), la misma al leer y en cada edición (E6 y las líneas)."""
    trazas, guardado = partial(trazas_vigentes, sesion), partial(quien_guardo_el_desglose, sesion)
    return hoja_vista.vista_apu(vivo, partida, buscar, trazas=trazas, guardado=guardado)


class _CuerpoDeBorrador(TypedDict):
    """Lo común de `BorradorHojaRespuesta` y `BorradorAbierto` (R2 y R3)."""

    id: str
    base: BaseAbiertaRespuesta
    resumen: ResumenHojaRespuesta


def _respuesta(sesion: Session, vivo: BorradorVivo) -> _CuerpoDeBorrador:
    vigente = hoja.codigo_vigente(sesion, vivo.proyecto)
    mas_nueva = _mas_nueva(vivo, vigente)
    return {
        "id": vivo.id,
        "base": base_a_respuesta(hoja_vista.base(vivo, vigente)),
        "resumen": resumen_a_respuesta(hoja_vista.resumen(vivo, mas_nueva)),
    }


@router.get("/versiones", response_model=VersionesHojaRespuesta, dependencies=[VER])
def listar_versiones(
    sesion: SesionDep, proyecto: Annotated[str, Query(min_length=1, max_length=500)]
) -> VersionesHojaRespuesta:
    """R1: las versiones del proyecto (código de `/v1/proyectos` o nombre) y la preseleccionada."""
    try:
        encontrado = _proyecto(sesion, proyecto)
        filas = hoja.historial_de_versiones(sesion, encontrado.nombre)
        fuentes = hoja_versiones.fuentes_de_versiones(sesion, encontrado.nombre)
        moneda = moneda_del_proyecto(sesion, encontrado)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None
    return VersionesHojaRespuesta(
        proyecto=encontrado.nombre,
        moneda=moneda,
        por_omision=hoja_vista.version_por_omision(filas),
        versiones=[version_a_respuesta(f, fuentes.get(f.codigo, "")) for f in filas],
    )


@router.get("/importaciones", response_model=ImportacionesRespuesta)
def listar_importaciones(
    request: Request,
    activa: Annotated[SesionActiva | None, VER],
    sesion: SesionDep,
    proyecto: Annotated[str, Query(min_length=1, max_length=500)],
) -> ImportacionesRespuesta:
    """F4 T10: el registro de importaciones de la obra (código de `/v1/proyectos` o nombre), de la
    más nueva a la más vieja. Las guardadas salen de la base del caso, con su versión; las que
    siguen en un borrador sin guardar, de los borradores vivos de MI ficha para esa obra
    (`version: null`, `guardada: false`). Con la clave de API no hay ficha, así que solo las
    guardadas. Solo lee: no escribe ni crea la tabla."""
    try:
        encontrado = _proyecto(sesion, proyecto)
        vivos = (
            [
                v
                for v in hoja_borradores.listar(activa.huella_ficha)
                if v.caso == url_de_la_peticion(request)
            ]
            if activa is not None
            else []
        )
        filas = importaciones.importaciones_de_la_obra(sesion, encontrado.nombre, vivos)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None
    return importaciones_a_respuesta(filas)


def _pendiente_sin_guardar(vivo: BorradorVivo, cambios: int) -> JSONResponse:
    """E11: el 409 que lleva, además del texto, el id del borrador que se puede retomar."""
    cuantos = "1 cambio" if cambios == 1 else f"{cambios} cambios"
    return JSONResponse(
        status_code=409,
        content={
            "detalle": (
                f"Ya tiene un borrador de esta versión con {cuantos} sin guardar: "
                "retómelo o reemplácelo."
            ),
            "borrador_id": vivo.id,
        },
    )


@router.get("/borradores", response_model=BorradoresHojaRespuesta)
def listar_borradores(request: Request, activa: CuentaQueVe) -> BorradoresHojaRespuesta:
    """E10: los borradores de MI ficha abiertos en el caso de ahora (sin los ya guardados), el
    usado más recientemente primero: lo que se puede retomar tras recargar o cambiar de proyecto.
    Listar no renueva el plazo de ninguno."""
    return borradores_a_respuesta(
        hoja_edicion.borradores_para_retomar(activa.huella_ficha, url_de_la_peticion(request))
    )


@router.post("/borradores", response_model=BorradorAbierto, status_code=201)
def abrir_borrador(
    datos: BorradorNuevo, request: Request, activa: CuentaQueVe, sesion: SesionDep
) -> BorradorAbierto | JSONResponse:
    """R2: abre la versión como borrador vivo. Escribe la instantánea si faltaba (UC-15e).

    E11: si ya hay un borrador de esa misma versión con cambios sin guardar y `reemplazar` es
    falso, 409 con el id de ese borrador (`borrador_id`) y no se abre ni se escribe nada; con
    `reemplazar` se descartan los de esa versión y se abre uno nuevo. Un borrador sin cambios no
    estorba (se abre otro, como siempre: el tope por ficha acota). Abrir OTRA versión no descarta
    nada.

    En la firma `activa` va antes que `sesion`: FastAPI resuelve en ese orden y el acceso (401,
    403) debe responder antes de abrir la base del caso.

    F4 2b: quien solo lee (sin `EDITAR_HOJA`) abre su borrador para ver las vistas, pero no
    escribe en la base: la sesión va `sin_escribir` y una versión sin instantánea da 409
    (`MENSAJE_SIN_PREPARAR`) sin dejar nada; quien arma la prepara al abrirla una vez."""
    if permitido(activa.roles, Accion.EDITAR_HOJA):
        return _abrir_borrador(datos, request, activa, sesion)
    try:
        with sin_escribir(sesion):
            return _abrir_borrador(datos, request, activa, sesion)
    except EscrituraNegada:
        sesion.rollback()
        raise HTTPException(status_code=409, detail=MENSAJE_SIN_PREPARAR) from None


def _abrir_borrador(
    datos: BorradorNuevo, request: Request, activa: SesionActiva, sesion: Session
) -> BorradorAbierto | JSONResponse:
    """El cuerpo de R2, con la sesión que le toque a la cuenta (la normal o `sin_escribir`)."""
    try:
        con_anexos_de_cadena(sesion)  # el sello de lo que se escriba cubre los anexos (§1.2)
        encontrado = _proyecto(sesion, datos.proyecto)
        nombre = encontrado.nombre
        caso = url_de_la_peticion(request)
        if not datos.reemplazar:  # E11: antes de escribir nada (la instantánea de abajo)
            pendiente = hoja_edicion.pendiente_de_la_version(
                activa.huella_ficha, caso, nombre, datos.version
            )
            if pendiente is not None:
                return _pendiente_sin_guardar(*pendiente)
        filas = hoja.historial_de_versiones(sesion, nombre)
        # D-5: la vigente se lee ANTES de abrir; si alguien guarda entre las dos lecturas, la
        # vigente de ahora diferira de esta y se pedira confirmar (falla hacia lo seguro).
        vigente_al_abrir = hoja.codigo_vigente(sesion, nombre)
        creadas = 0
        if datos.version is None:
            if filas:
                raise HTTPException(status_code=409, detail=MENSAJE_CON_VERSIONES)
            # en blanco, en la moneda de la obra (Tarea 9, O-7); la lista con que se valora la
            # elige `lista_para_el_proyecto` al agregar partidas y al guardar
            moneda = moneda_del_proyecto(sesion, encontrado)
            borrador, abierta = hoja.Borrador(fecha=_hoy(), moneda=moneda), None
        else:
            try:
                hoja.lista_de_version(sesion, nombre, datos.version)  # el 404 de la clásica
            except HojaInvalida as error:
                raise HTTPException(status_code=404, detail=str(error)) from None
            try:
                abierta = abrir_version_del_caso(
                    sesion,
                    nombre,
                    datos.version,
                    fecha_evaluacion=_hoy(),
                    responsable=activa.usuario,
                )
            except HojaInvalida as error:
                raise HTTPException(status_code=409, detail=str(error)) from None
            borrador, creadas = abierta.borrador, len(abierta.instantanea.creadas)
        if datos.reemplazar:  # recién ahora, cuando abrir ya no puede fallar: si falla, queda
            hoja_edicion.descartar_de_la_version(activa.huella_ficha, caso, nombre, datos.version)
        vivo = hoja_borradores.crear(
            activa.huella_ficha,
            caso,
            nombre,
            datos.version,
            borrador,
            abierta,
            vigente_al_abrir=vigente_al_abrir,
        )
        cuerpo = _respuesta(sesion, vivo)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None
    return BorradorAbierto(
        **cuerpo,
        instantanea=InstantaneaHojaRespuesta(
            creadas=creadas, mensaje=hoja_vista.mensaje_instantanea(creadas)
        ),
    )


@router.get("/borradores/{id}", response_model=BorradorHojaRespuesta)
def leer_borrador(
    id: IdDeBorrador, request: Request, activa: CuentaQueVe, sesion: SesionDep
) -> BorradorHojaRespuesta:
    """R3: el estado del borrador vivo (su base y su resumen)."""
    vivo = _vivo(request, activa, id)
    try:
        return BorradorHojaRespuesta(**_respuesta(sesion, vivo))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None


@router.delete("/borradores/{id}", status_code=204, response_class=Response)
def descartar_borrador(id: IdDeBorrador, request: Request, activa: CuentaQueVe) -> Response:
    """R4: descarta el borrador. Idempotente: un id desconocido, vencido o ajeno también es 204."""
    try:
        _vivo(request, activa, id)
    except HTTPException as error:
        if error.status_code == 404:
            return Response(status_code=204)
        raise
    hoja_borradores.descartar(activa.huella_ficha, id)
    return Response(status_code=204)


# Error de la edición, estado y texto (`None`: el del error); gana el primero que coincide.
_ERRORES_DE_EDICION: tuple[tuple[type[Exception], int, str | None], ...] = (
    (BorradorInexistente, 404, MENSAJE_FALTA),
    (RevDesactualizado, 409, MENSAJE_REV),
    (hoja_edicion.BorradorYaGuardado, 409, None),
    (hoja_edicion.SinPlan, 409, MENSAJE_SIN_PLAN),
    (hoja_edicion.YaTienePlan, 409, MENSAJE_YA_TIENE_PLAN),
    (hoja_edicion.SinVersionAbierta, 409, MENSAJE_SIN_VERSION),
    (hoja_edicion.SinVersionGuardada, 409, None),
    (hoja_edicion.PartidaSinApu, 404, MENSAJE_PARTIDA),
    (hoja_edicion.PartidaFueraDelCatalogo, 404, None),
    (hoja_edicion.SinListaDeLaObra, 409, None),
    (HojaInvalida, 422, None),
)


def _respuesta_de_edicion(error: Exception) -> HTTPException:
    """El error de la edición como su respuesta HTTP."""
    if isinstance(error, hoja_edicion.BorradorYaGuardado):
        return _ya_guardado(error.codigo)
    estado, detalle = next((e, d) for c, e, d in _ERRORES_DE_EDICION if isinstance(error, c))
    return HTTPException(status_code=estado, detail=detalle or str(error))


def _editar(
    sesion: Session,
    vivo: BorradorVivo,
    editar: Callable[[], BorradorVivo],
    vista_de: Callable[[BorradorVivo], Any],
) -> tuple[Any, Any]:
    """El esqueleto común de E1 a E7: una petición a la vez por borrador (su cerrojo) y, dentro,
    la edición y las dos piezas de la respuesta (el resumen y la vista de la pestaña), de modo que
    ambas son las del `rev` que ESTA edición produjo. Los errores de la edición se traducen aquí:
    404 (ya no existe el borrador ni la partida), 409 (`rev` viejo, ya guardado, el estado del
    plan, sin versión abierta), 422 (el texto de la clásica, sin repetirlo en ningún otro lado) y
    503 (la base)."""
    try:
        with vivo.cerrojo:
            try:
                editado = editar()
            except tuple(c for c, _, _ in _ERRORES_DE_EDICION) as error:
                raise _respuesta_de_edicion(error) from None
            mas_nueva = _mas_nueva(editado, hoja.codigo_vigente(sesion, editado.proyecto))
            return hoja_vista.resumen(editado, mas_nueva), vista_de(editado)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None


@router.post("/borradores/{id}/guardar", response_model=GuardadoRespuesta)
@sin_eco(FORMA_GUARDAR)
def guardar_borrador(
    id: IdDeBorrador,
    datos: GuardarVersion,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDeEscrituraDep,
) -> GuardadoRespuesta | JSONResponse:
    """S1: guarda el borrador como versión nueva (o como la primera si el proyecto no tenía
    versiones) y lo cierra. ESCRIBE en la base del caso, en una sola transacción que empieza con
    `BEGIN IMMEDIATE` y con la cadena de sellos cubriendo el espacio (3d-B3, B7).

    El responsable es la persona de la sesión, nunca un campo del cuerpo (RF-82). Todo o nada: ante
    cualquier error no queda ninguna fila. Con una versión más nueva que la abierta, 409 (con
    `version_mas_nueva`) salvo `confirmar_version_mas_nueva`. `activa` va antes que `sesion`: el
    acceso (401, 403) responde antes de abrir la base del caso."""
    _vivo(request, activa, id)  # 404 (otra ficha), 409 (otro caso): sin tocar ninguna base
    try:
        guardado = hoja_guardado.guardar(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            fuente=datos.fuente,
            responsable=activa.usuario,
            confirmar_version_mas_nueva=datos.confirmar_version_mas_nueva,
            codigo=datos.codigo,
        )
    except BorradorInexistente:
        raise HTTPException(status_code=404, detail=MENSAJE_FALTA) from None
    except RevDesactualizado:
        raise HTTPException(status_code=409, detail=MENSAJE_REV) from None
    except hoja_guardado.BorradorYaGuardado as error:
        raise _ya_guardado(error.codigo) from None
    except hoja_guardado.VersionMasNueva as error:
        return JSONResponse(
            status_code=409, content={"detalle": str(error), "version_mas_nueva": error.vigente}
        )
    except hoja_guardado.VersionSoloLectura as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    except hoja_guardado.SinListaDeLaObra as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    except HojaInvalida as error:  # antes que ValueError: es una subclase
        raise HTTPException(status_code=422, detail=str(error)) from None
    # ValueError del núcleo: requiere expediente
    except (ValueError, CatalogoIncompleto) as error:
        raise HTTPException(status_code=409, detail=f"No se guardó nada: {error}") from None
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None
    return guardado_a_respuesta(guardado)


@router.post("/borradores/{id}/partidas", response_model=PartidaAgregadaRespuesta)
@sin_eco(FORMA_PARTIDA)
def agregar_partida(
    id: IdDeBorrador,
    datos: AgregarPartida,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> PartidaAgregadaRespuesta:
    """Tarea 9: agrega al borrador una partida del catálogo (`codigo`) con su cantidad, su cálculo
    («cómo se midió», con coma decimal) y su nota; responde la clave del renglón nuevo.

    Solo cambia el borrador en memoria. La partida que no está en el catálogo, 404; la cifra o el
    cálculo, 422 con el texto de su regla; `rev` viejo, 409; sin lista para valorar la obra (en
    blanco: sin lista para armar o, en la otra moneda, sin tasa del BCV de los últimos 7 días),
    409 con ese texto. Si queda pendiente con la lista de la versión, entra y `aviso` dice qué
    falta y qué hacer (`elaboracion.agregar`). Nada de esto deja el borrador a medias."""
    vivo = _vivo(request, activa, id)
    clave: list[str | None] = []

    def editar() -> BorradorVivo:
        editado, *nueva = elaboracion.agregar(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            codigo=datos.codigo.strip(),
            cantidad=datos.cantidad,
            calculo=datos.calculo,
            nota=datos.nota,
        )
        clave.extend(nueva)  # la clave del renglón y el aviso (o None)
        return editado

    resumen, _ = _editar(sesion, vivo, editar, lambda _editado: None)
    return PartidaAgregadaRespuesta(
        rev=resumen.rev,
        resumen=resumen_a_respuesta(resumen),
        # `cast` seguro: `elaboracion.agregar` devuelve la clave del renglón como `str`; solo el
        # aviso puede ser `None`.
        clave=cast(str, clave[0]),
        aviso=clave[1],
    )


@router.post("/borradores/{id}/partidas/quitar", response_model=PartidaQuitadaRespuesta)
@sin_eco(FORMA_QUITAR)
def quitar_partida(
    id: IdDeBorrador,
    datos: QuitarPartida,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> PartidaQuitadaRespuesta:
    """Tarea 9: quita del borrador el renglón `clave` (con su cantidad escrita y su nota). Solo los
    renglones de la versión: uno del espacio, 422 («cámbiela en Espacio y metrajes»)."""
    vivo = _vivo(request, activa, id)
    resumen, _ = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.quitar(sesion, activa.huella_ficha, id, datos.rev, datos.clave),
        lambda _editado: None,
    )
    return PartidaQuitadaRespuesta(rev=resumen.rev, resumen=resumen_a_respuesta(resumen))


@router.put("/borradores/{id}/espacio", response_model=EdicionEspacioRespuesta)
@sin_eco(MENSAJE_FORMA_ESPACIO)
def editar_espacio(
    id: IdDeBorrador,
    datos: EdicionEspacio,
    request: Request,
    activa: CuentaDeLaHoja,
    _edificacion: ModuloEdificacion,
    sesion: SesionDep,
) -> EdicionEspacioRespuesta:
    """E1: aplica las cinco tablas del editor al espacio del borrador y lo devuelve recalculado.

    Solo cambia el borrador en memoria (nada a la base: el guardado es 3d). `rev` viejo, 409; un
    dato inválido, 422 con el texto de la clásica y el borrador intacto. Una petición a la vez por
    borrador: se toma su cerrojo y la respuesta es la del `rev` que esta edición produjo."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.editar_espacio(
            sesion, activa.huella_ficha, id, datos.rev, datos.tablas.como_filas()
        ),
        hoja_vista.vista_espacio,
    )
    return EdicionEspacioRespuesta(
        rev=resumen.rev,
        resumen=resumen_a_respuesta(resumen),
        espacio=vista_espacio_a_respuesta(vista),
    )


@router.put("/borradores/{id}/cantidades", response_model=EdicionCantidadesRespuesta)
@sin_eco(FORMA_CANTIDADES)
def editar_cantidades(
    id: IdDeBorrador,
    datos: EdicionCantidades,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionCantidadesRespuesta:
    """E2: escribe a mano las cantidades de los renglones tocados (solo esas filas) y devuelve el
    presupuesto recalculado. El servidor arma la tabla completa para que `fila {n}` del error sea
    la de la clásica; un valor igual al calculado deja de ser «escrito» (3c-B3 a B5)."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.editar_cantidades(
            sesion, activa.huella_ficha, id, datos.rev, datos.como_filas()
        ),
        hoja_vista.vista_presupuesto,
    )
    return EdicionCantidadesRespuesta(
        rev=resumen.rev,
        resumen=resumen_a_respuesta(resumen),
        presupuesto=vista_presupuesto_a_respuesta(vista),
    )


@router.put("/borradores/{id}/parametros", response_model=EdicionParametrosRespuesta)
@sin_eco(FORMA_PARAMETROS)
def editar_parametros(
    id: IdDeBorrador,
    datos: EdicionParametros,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionParametrosRespuesta:
    """E3: aplica los cuatro parámetros de costo (texto exacto) y devuelve la vista de
    parámetros; un cambio válido recalcula todos los APU (3c-B1, 3c-B2)."""
    vivo = _vivo(request, activa, id)

    def vista_de(editado: BorradorVivo) -> hoja_vista.VistaParametros:
        moneda = moneda_del_proyecto(sesion, _proyecto(sesion, editado.proyecto))
        return hoja_vista.vista_parametros(
            editado, moneda, permitido(activa.roles, Accion.CONVERTIR_Y_REAJUSTAR)
        )

    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.editar_parametros(
            sesion, activa.huella_ficha, id, datos.rev, datos.como_textos()
        ),
        vista_de,
    )
    return EdicionParametrosRespuesta(
        rev=resumen.rev,
        resumen=resumen_a_respuesta(resumen),
        parametros=vista_parametros_a_respuesta(vista),
    )


@router.put("/borradores/{id}/plan", response_model=EdicionPlanRespuesta)
@sin_eco(FORMA_PLAN)
def editar_plan(
    id: IdDeBorrador,
    datos: EdicionPlan,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionPlanRespuesta:
    """E4: aplica la matriz partida por periodo (cada partida suma exactamente 1) y devuelve el
    plan y la curva recalculados. Sin plan, 409: se crea primero el secuencial (3c-B12)."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.editar_plan(
            sesion, activa.huella_ficha, id, datos.rev, datos.etiquetas, datos.como_filas()
        ),
        hoja_vista.vista_plan,
    )
    return EdicionPlanRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), plan=vista_plan_a_respuesta(vista)
    )


@router.post("/borradores/{id}/plan/secuencial", response_model=EdicionPlanRespuesta)
@sin_eco(FORMA_REV)
def crear_plan_secuencial(
    id: IdDeBorrador,
    datos: EdicionSecuencial,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionPlanRespuesta:
    """E5: crea el plan secuencial (una partida por periodo) de un borrador sin plan; con plan,
    409 (3c-B12)."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.crear_plan_secuencial(sesion, activa.huella_ficha, id, datos.rev),
        hoja_vista.vista_plan,
    )
    return EdicionPlanRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), plan=vista_plan_a_respuesta(vista)
    )


@router.post("/borradores/{id}/plan/rendimientos", response_model=EdicionRendimientosRespuesta)
@sin_eco(FORMA_RENDIMIENTOS)
def plan_desde_rendimientos(
    id: IdDeBorrador,
    datos: EdicionRendimientos,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionRendimientosRespuesta:
    """Rehace el plan del borrador desde los rendimientos (Tarea 21): duracion = cantidad ÷
    rendimiento ÷ cuadrillas, encadenadas con las paralelas, en dias habiles o semanas. Con plan o
    sin el. Devuelve el plan y la curva recalculados y los avisos; 422 con el texto de las
    cuadrillas, de una partida ajena o de un plan de mas de 500 periodos."""
    vivo = _vivo(request, activa, id)
    avisos: list[str] = []

    def editar() -> BorradorVivo:
        editado, encontrados = hoja_edicion.plan_desde_rendimientos(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            cuadrillas=datos.cuadrillas,
            paralelas=datos.paralelas,
            unidad=datos.unidad,
        )
        avisos.extend(encontrados)
        return editado

    resumen, vista = _editar(sesion, vivo, editar, hoja_vista.vista_plan)
    return EdicionRendimientosRespuesta(
        rev=resumen.rev,
        resumen=resumen_a_respuesta(resumen),
        plan=vista_plan_a_respuesta(vista),
        avisos=avisos,
    )


@router.put("/borradores/{id}/apu/{partida:path}", response_model=EdicionApuRespuesta)
@sin_eco(FORMA_APU)
def editar_apu(
    id: IdDeBorrador,
    partida: CodigoDePartida,
    datos: EdicionApu,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionApuRespuesta:
    """E6: escribe el rendimiento y la cantidad de cada línea del APU de una partida (en la copia
    de la versión, DA-SF-7) y devuelve el APU recalculado (3c-B10). Una partida sin APU en el
    borrador es 404; un APU igual al vigente no sube `rev`. Con `desperdicios`, la cantidad de un
    material con porcentaje es su neta y el servidor calcula la cantidad; la traza se escribe en la
    base al guardar la versión, no aquí (2026-11-13)."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.editar_apu(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            partida,
            datos.rendimiento,
            datos.materiales,
            datos.equipos,
            datos.mano_obra,
            datos.desperdicios,
        ),
        lambda editado: _vista_apu(sesion, editado, partida),
    )
    return EdicionApuRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), apu=vista_apu_a_respuesta(vista)
    )


@router.post("/borradores/{id}/apu/{partida:path}/insumo", response_model=EdicionApuRespuesta)
@sin_eco(FORMA_INSUMO)
def cambiar_insumo(
    id: IdDeBorrador,
    partida: CodigoDePartida,
    datos: CambioDeInsumo,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionApuRespuesta:
    """E7: la línea `indice` del rubro `tipo` pasa al insumo `insumo` (código) de la lista de
    precios de la versión: toma descripción, unidad y precio y conserva la cantidad (3c-B11).
    Sin versión abierta, 409; un insumo que la lista no valora, 422."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.cambiar_insumo_de_linea(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            partida,
            datos.tipo,
            datos.indice,
            datos.insumo,
        ),
        lambda editado: _vista_apu(sesion, editado, partida),
    )
    return EdicionApuRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), apu=vista_apu_a_respuesta(vista)
    )


@router.post("/borradores/{id}/apu/{partida:path}/lineas", response_model=EdicionApuRespuesta)
@sin_eco(FORMA_LINEA)
def agregar_linea_apu(
    id: IdDeBorrador,
    partida: CodigoDePartida,
    datos: AgregarLineaApu,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionApuRespuesta:
    """Tarea 26: agrega una línea al APU de una partida en la copia de la versión: un insumo de la
    lista de la versión (`insumo`, su código; toma su precio) o uno nuevo con su descripción, su
    unidad y su precio tecleados. Lo tecleado se lee con la regla de las cifras (422 con su texto);
    sin versión guardada, 409; la partida sin APU, 404. Devuelve el APU recalculado."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.agregar_linea_apu(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            partida,
            tipo=datos.tipo,
            insumo=datos.insumo,
            descripcion=datos.descripcion,
            unidad=datos.unidad,
            cantidad=datos.cantidad,
            precio=datos.precio,
            depreciacion=datos.depreciacion,
            modalidad=datos.modalidad,
        ),
        lambda editado: _vista_apu(sesion, editado, partida),
    )
    return EdicionApuRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), apu=vista_apu_a_respuesta(vista)
    )


@router.post(
    "/borradores/{id}/apu/{partida:path}/lineas/quitar", response_model=EdicionApuRespuesta
)
@sin_eco(FORMA_QUITAR_LINEA)
def quitar_linea_apu(
    id: IdDeBorrador,
    partida: CodigoDePartida,
    datos: QuitarLineaApu,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> EdicionApuRespuesta:
    """Tarea 26: quita la línea `indice` (desde 0) del rubro `tipo` del APU de una partida. La
    última línea de un APU no se quita (422 «Un APU necesita al menos una línea.»)."""
    vivo = _vivo(request, activa, id)
    resumen, vista = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.quitar_linea_apu(
            sesion, activa.huella_ficha, id, datos.rev, partida, datos.tipo, datos.indice
        ),
        lambda editado: _vista_apu(sesion, editado, partida),
    )
    return EdicionApuRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), apu=vista_apu_a_respuesta(vista)
    )
