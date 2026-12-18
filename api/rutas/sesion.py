"""`/v1/sesion`: entrar, consultar y salir desde el navegador (RT-9, RF-113; plan sesión 2, 2.3a).

Estas rutas **no** llevan la clave de API (`CON_CLAVE`): son la puerta de la interfaz nueva, que
no tiene secretos. Las protege lo mismo que a la interfaz clásica: `seguridad.cuentas.autenticar`
con el límite de fallos por equipo (`seguridad.limites`), el bloqueo de 15 minutos tras cinco
fallos y el mismo mensaje exista o no el usuario; la IP del cliente queda en el registro de accesos.

- `POST` `{login, contrasena}` → 200 `{login, nombre, roles, csrf, debe_cambiar_clave, acciones,
  modo_entrega}` y la cookie de sesión; 401 credenciales malas, 423 bloqueada, 403
  si un `Origin` presente no es el de la instalación (CSRF de acceso), 429 con `Retry-After` si el
  equipo debe esperar por sus fallos en esta ruta (R6; la API no duerme en su hilo y el intento
  frenado no llega a verificar la contraseña) y 422 con un mensaje fijo, sin repetir lo enviado,
  si el cuerpo no es válido. Si el navegador trae la cookie de una ficha anterior, se cierra (y se
  olvida su caso).
- `GET` → 200 con el mismo cuerpo, o 401 (y borra la cookie que ya no sirve).
- `DELETE` (exige CSRF y `Origin`) → 204, cierra la ficha, olvida su caso y borra la cookie.
- `POST /contrasena` `{actual, nueva}` (exige la ficha, CSRF y `Origin`) → 200 con el cuerpo de
  una ficha nueva y su cookie: `seguridad.cuentas.cambiar_contrasena` aplica la política de
  siempre, cierra **todas** las fichas de la cuenta y abre otra (como `ui/acceso.py`); el caso
  elegido pasa a la ficha nueva. 403 si la actual no es la correcta, 422 con el motivo de la
  política o, si el cuerpo no es válido, con un mensaje fijo que no repite lo enviado.

Ola 0a (sesión 2b): la cuenta con la contraseña temporal ya no recibe un 403 al entrar («cámbiela
en la interfaz clásica»): entra con `debe_cambiar_clave: true`, `acciones: []` y una ficha que
`api.sesion_web.exigir_sesion` rechaza en toda otra ruta (la «cookie restringida»). `acciones` son
las `Accion` que su rol permite (`seguridad.permisos.permitido`), en el orden de la matriz, para que
el menú no repita la matriz; `modo_entrega` es `SILICE_MODO_ENTREGA` (de `aplicacion.entorno`).

MOD-0 (plan de módulos; absorbe la Tarea 5 del plan de montar un presupuesto): lo que la cuenta
recuerda entre sesiones y reinicios vive en `mp_eleccion` de la instalación (`aplicacion.eleccion`).

- El cuerpo de `POST`/`GET /v1/sesion` (y de `POST /contrasena` y del reclamo del primer arranque,
  que usan `_cuerpo`) gana `eleccion: {caso, proyecto, aviso}` y `preferencias: {modulo,
  sidebar_fijado}`. Si la ficha no eligió carpeta y la recordada sigue en la carpeta de casos, se
  fija para la ficha (`caso_web.fijar`): así vuelve tras salir y entrar, y tras reiniciar la API.
  Solo si la cuenta tiene `ABRIR_CARPETA` (§12.2; antes `CAMBIAR_CASO`): sin él, `caso: null` y la
  fila no se toca (vuelve si recupera el permiso); la obra solo se devuelve si se recordó para la
  carpeta por omisión (`caso` nulo en la fila), porque un código de obra es de su carpeta, y
  `PUT /proyecto` sin el permiso la recuerda así. La memoria de la ficha cambia solo después de
  confirmar la instalación.
  Una carpeta recordada que ya no existe da `caso: null` y el aviso `MENSAJE_CARPETA_PERDIDA`
  **una vez**: se olvida en la tabla (y en la ficha, para que nadie la recree vacía). Una obra que
  ya no está en la carpeta de la ficha da `proyecto: null` y también se olvida. Sin nada recordado,
  `eleccion` viene con los tres campos nulos. Con la contraseña temporal, `eleccion: null` y las
  preferencias por omisión.
- `PUT /proyecto` `{proyecto}` y `PUT /preferencias` `{modulo?, sidebar_fijado?}` (sesión completa,
  CSRF y `Origin`; la clave de API no tiene cuenta a la que recordar: 401) → 204. `PUT /proyecto`
  con una obra que no existe en la carpeta de la petición → 404 «Esa obra ya no existe», sin repetir
  lo enviado y sin guardar la elección (D1, plan de decisiones 2026-10-27); si la carpeta no se
  puede abrir o consultar → 503 con un texto fijo (`MENSAJE_OBRA_NO_COMPROBABLE`), sin guardar
  («el servidor debe aprobar»; `_restaurar`, en cambio, sigue conservando lo recordado). Una obra no
  nula exige además `LEER_PROYECTO` → 403: quien solo puede cambiar de carpeta (administrador) no
  sondea qué códigos existen. Lo que no viene
  (o viene `null`) en las preferencias no cambia. 422 sin repetir lo enviado: `MENSAJE_MODULO` si
  el módulo no existe; un mensaje fijo si el cuerpo no tiene la forma.
- Membresía por caso (R7, H11; spec 2026-12-05 §7.3): una carpeta recordada ajena se trata como
  sin `ABRIR_CARPETA` (`caso: null` y la fila intacta) y ninguna carpeta ajena se lee para buscar
  la obra recordada (`proyecto: null`). `PUT /proyecto` con una obra y la carpeta de la ficha (o
  la del proceso, sin elección) ajena → 403 `MENSAJE_SIN_ENTRADA`, sin abrirla ni guardar nada.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, NamedTuple, cast

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, StrictStr
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api import caso_web
from api.dependencias import (
    SesionInstalacionDep,
    ruta_de_url,
    sesion_de_la_carpeta,
    url_de_ruta,
    url_del_proceso,
)
from api.errores import base_no_disponible
from api.limites import (
    MENSAJE_FALLOS,
    demasiadas,
    exigir_sin_espera,
    ip_de,
    registrar_fallo,
    ruta_de,
)
from api.origen import origen_ajeno
from api.sesion_web import (
    COOKIE,
    MENSAJE_ORIGEN,
    MENSAJE_SIN_SESION,
    ahora,
    borrar_cookie,
    csrf_de,
    exigir_csrf_y_origen,
    exigir_sesion,
    poner_cookie,
    sesion_vigente,
)
from api.sin_eco import RutaSinEco, sin_eco
from aplicacion.eleccion import (
    MENSAJE_MODULO,
    MODULOS,
    Eleccion,
    ModuloDesconocido,
    eleccion_de,
    recordar_caso,
    recordar_preferencias,
    recordar_proyecto,
)
from aplicacion.entorno import modo_entrega_activo
from aplicacion.proyectos import resolver_proyecto
from operacion.base_datos import ErrorDeBase, RutaDeCasoRechazada, listar_casos, resolver_caso
from operacion.instalacion import sesion_de_instalacion
from seguridad import cuentas, eventos, limites, sesiones
from seguridad.modelo import Usuario
from seguridad.permisos import Accion, PermisoDenegado, Rol, exigir, permitido
from seguridad.sesiones import SesionActiva

MENSAJE_CUERPO_INVALIDO = (
    "Escriba el usuario y la contraseña como texto (la contraseña admite hasta "
    f"{cuentas.MAXIMO_CONTRASENA} caracteres)."
)
MENSAJE_CONTRASENAS_INVALIDAS = (
    "Escriba la contraseña actual y la nueva como texto (cada una admite hasta "
    f"{cuentas.MAXIMO_CONTRASENA} caracteres)."
)
MENSAJE_FRENO = MENSAJE_FALLOS
MENSAJE_CARPETA_PERDIDA = "La carpeta de trabajo «{nombre}» ya no existe; se abrió la de siempre."
MENSAJE_OBRA_BORRADA = "Esa obra ya no existe"
MENSAJE_OBRA_NO_COMPROBABLE = (
    "No se pudo comprobar la obra en la carpeta de trabajo; no se guardó la elección."
)
MENSAJE_OBRA_INVALIDA = "Indique la obra por su código, como texto de hasta 120 caracteres, o null."
MENSAJE_PREFERENCIAS_INVALIDAS = (
    "Indique el módulo (auditoria, obras o produccion) y si el sidebar queda fijado (true o false)."
)


class _RutaSesion(RutaSinEco):
    mensaje_por_omision = MENSAJE_CUERPO_INVALIDO


router = APIRouter(prefix="/v1/sesion", tags=["sesion"], route_class=_RutaSesion)


class Credenciales(BaseModel):
    login: str = Field(max_length=120)
    contrasena: str = Field(max_length=cuentas.MAXIMO_CONTRASENA)


class CambioDeContrasena(BaseModel):
    actual: str = Field(max_length=cuentas.MAXIMO_CONTRASENA)
    nueva: str = Field(max_length=cuentas.MAXIMO_CONTRASENA)


Modulo = Literal["auditoria", "obras", "produccion"]


class EleccionRespuesta(BaseModel):
    caso: str | None = Field(description="La carpeta recordada; `null` = la de la instalación")
    proyecto: str | None = Field(description="El código de la obra recordada en esa carpeta")
    aviso: str | None = Field(description="Qué se perdió de lo recordado (se dice una vez)")


class PreferenciasRespuesta(BaseModel):
    modulo: Modulo | None = Field(description="El último módulo abierto")
    sidebar_fijado: bool


SIN_PREFERENCIAS = PreferenciasRespuesta(modulo=None, sidebar_fijado=False)


class SesionRespuesta(BaseModel):
    login: str
    nombre: str
    roles: list[str]
    csrf: str
    debe_cambiar_clave: bool = Field(
        description="La contraseña es temporal: hasta cambiarla, la ficha solo sirve para "
        "`POST /v1/sesion/contrasena` y para salir"
    )
    acciones: list[str] = Field(
        description="Las acciones que permite su rol (vacía con la contraseña temporal)"
    )
    modo_entrega: bool = Field(description="`SILICE_MODO_ENTREGA` está encendido")
    eleccion: EleccionRespuesta | None = Field(
        description="La carpeta y la obra recordadas (`null` con la contraseña temporal)"
    )
    preferencias: PreferenciasRespuesta


class ObraElegida(BaseModel):
    proyecto: StrictStr | None = Field(max_length=120, description="El `codigo` de la obra")


class Preferencias(BaseModel):
    modulo: StrictStr | None = Field(default=None, description="auditoria, obras o produccion")
    sidebar_fijado: StrictBool | None = None


class Detalle(BaseModel):
    detalle: str


def _carpeta_en_la_lista(caso: str) -> Path | None:
    """La ruta de la carpeta recordada si sigue en la carpeta de casos; `None` si no."""
    try:
        ruta = resolver_caso(caso)
    except RutaDeCasoRechazada:
        return None
    return ruta if ruta in {c.resolve() for c in listar_casos()} else None


def _buscar_obra(carpeta: Path | None, proyecto: str) -> bool:
    """La obra está en `carpeta` (`None` = la del proceso). Levanta lo que impida abrirla."""
    url = url_del_proceso() if carpeta is None else url_de_ruta(carpeta)
    with sesion_de_la_carpeta(url) as sesion:  # prepara la carpeta (503 si no se puede)
        return resolver_proyecto(sesion, proyecto) is not None


def _obra_sigue(carpeta: Path | None, proyecto: str) -> bool:
    """La obra está en `carpeta` (`None` = la del proceso), con la que trabajará la ficha. Si esa
    carpeta no se puede abrir no se sabe: se conserva lo recordado."""
    try:
        return _buscar_obra(carpeta, proyecto)
    except HTTPException:
        return True


def _en_uso(carpeta: Path | None) -> Path | None:
    """La carpeta con que trabaja la ficha: la elegida o, sin ella (`None`), la del proceso."""
    return carpeta if carpeta is not None else ruta_de_url(url_del_proceso())


def _ajena(caso: str | None, accesible: Callable[[Path | None], bool]) -> bool:
    """La carpeta recordada `caso` sigue en la lista y es ajena para la cuenta (R7, H11)."""
    ruta = None if caso is None else _carpeta_en_la_lista(caso)
    return ruta is not None and not accesible(ruta)


def _obra_recordada(
    sesion: Session,
    activa: SesionActiva,
    efectiva: Path | None,
    proyecto: str | None,
    *,
    puede_elegir: bool,
    accesible: Callable[[Path | None], bool],
) -> str | None:
    """La obra recordada si sigue en `efectiva`, la carpeta con que trabajará la ficha (`None` = la
    del proceso); si ya no está, se olvida (solo quien puede elegir carpeta). Una carpeta ajena no
    se lee para buscarla (R7, H11): `None` y la fila no cambia."""
    if proyecto is None or not accesible(_en_uso(efectiva)):
        return None
    if _obra_sigue(efectiva, proyecto):
        return proyecto
    if puede_elegir:
        recordar_proyecto(sesion, activa.usuario_id, None, ahora())
    return None


def _obra_existe(carpeta: Path | None, proyecto: str) -> bool:
    """Como `_obra_sigue`, pero para aceptar una elección nueva: si no se puede comprobar, 503 con
    un texto fijo (el error de la base puede traer rutas o SQL) y no se guarda nada."""
    try:
        return _buscar_obra(carpeta, proyecto)
    except (HTTPException, SQLAlchemyError):
        raise HTTPException(status_code=503, detail=MENSAJE_OBRA_NO_COMPROBABLE) from None


class _Carpeta(NamedTuple):
    """Lo que la ficha hace con la carpeta recordada: lo que se devuelve, la carpeta efectiva
    (`None` = la del proceso) y si la memoria de la ficha la fija o la olvida tras confirmar."""

    caso: str | None
    proyecto: str | None
    aviso: str | None
    efectiva: Path | None
    fijar: bool = False
    olvidar: bool = False


def _carpeta_recordada(
    sesion: Session,
    activa: SesionActiva,
    recordada: Eleccion,
    elegida: Path | None,
    *,
    puede_elegir: bool,
    accesible: Callable[[Path | None], bool],
) -> _Carpeta:
    """Decide qué pasa con la carpeta recordada (y avisa si ya no está)."""
    caso, proyecto = recordada.caso, recordada.proyecto
    if not puede_elegir or _ajena(caso, accesible):
        # §12.2: sin `abrir_carpeta` (o con la recordada ajena: R7, H11) no se vuelve a una
        # carpeta que ya no podría elegir. La fila no se toca (vuelve si recupera el
        # permiso o la membresía). Un código de obra es de su carpeta: la de otra no se
        # mira en la de la ficha (el «7» de s1 no es el de aquí)
        return _Carpeta(None, None if caso is not None else proyecto, None, elegida)
    if caso is None:
        return _Carpeta(None, proyecto, None, elegida)
    ruta = _carpeta_en_la_lista(caso)
    if ruta is None:
        aviso = MENSAJE_CARPETA_PERDIDA.format(nombre=Path(caso).stem)
        # que nadie abra (y recree vacía) la que ya no está
        olvidar = elegida is not None and elegida.name == caso
        recordar_caso(sesion, activa.usuario_id, None, ahora())
        return _Carpeta(None, None, aviso, None if olvidar else elegida, olvidar=olvidar)
    if elegida is None:
        return _Carpeta(caso, proyecto, None, ruta, fijar=True)
    return _Carpeta(caso, proyecto, None, elegida)


def _restaurar(activa: SesionActiva) -> tuple[EleccionRespuesta | None, PreferenciasRespuesta]:
    """Lo que recuerda la cuenta, ya aplicado a la ficha (ver la cabecera del módulo)."""
    if activa.debe_cambiar_clave:
        return None, SIN_PREFERENCIAS
    huella = activa.huella_ficha
    puede_elegir = permitido(activa.roles, Accion.ABRIR_CARPETA)
    accesible = caso_web.puede_entrar(activa)
    try:
        with sesion_de_instalacion() as sesion:
            recordada = eleccion_de(sesion, activa.usuario_id)
            if recordada is None:
                return EleccionRespuesta(caso=None, proyecto=None, aviso=None), SIN_PREFERENCIAS
            carpeta = _carpeta_recordada(
                sesion,
                activa,
                recordada,
                caso_web.elegido(huella),
                puede_elegir=puede_elegir,
                accesible=accesible,
            )
            proyecto = _obra_recordada(
                sesion,
                activa,
                carpeta.efectiva,
                carpeta.proyecto,
                puede_elegir=puede_elegir,
                accesible=accesible,
            )
            sesion.commit()
    except ErrorDeBase as error:
        raise base_no_disponible(error, "_restaurar") from error
    # la memoria de la ficha cambia solo después de confirmar la instalación (C2)
    if carpeta.olvidar:
        caso_web.olvidar(huella)
    elif carpeta.fijar and carpeta.efectiva is not None:
        caso_web.fijar(huella, carpeta.efectiva)
    # `cast` seguro: `MODULOS` (aplicacion.eleccion) son justo los tres literales de `Modulo`, y
    # mypy no estrecha un `str` por pertenencia a una tupla.
    modulo = cast(Modulo, recordada.modulo) if recordada.modulo in MODULOS else None
    return (
        EleccionRespuesta(caso=carpeta.caso, proyecto=proyecto, aviso=carpeta.aviso),
        PreferenciasRespuesta(modulo=modulo, sidebar_fijado=recordada.sidebar_fijado),
    )


def _cuerpo(ficha: str, activa: SesionActiva) -> SesionRespuesta:
    eleccion, preferencias = _restaurar(activa)
    acciones = (
        []
        if activa.debe_cambiar_clave
        else [accion.value for accion in Accion if permitido(activa.roles, accion)]
    )
    return SesionRespuesta(
        login=activa.login,
        nombre=activa.nombre,
        roles=[rol.value for rol in Rol if rol in activa.roles],
        csrf=csrf_de(ficha),
        debe_cambiar_clave=activa.debe_cambiar_clave,
        acciones=acciones,
        modo_entrega=modo_entrega_activo(),
        eleccion=eleccion,
        preferencias=preferencias,
    )


@router.post(
    "",
    response_model=SesionRespuesta,
    responses={
        401: {"model": Detalle, "description": "Usuario o contraseña incorrectos."},
        403: {"model": Detalle, "description": "Un `Origin` presente y ajeno."},
        422: {"model": Detalle, "description": "Cuerpo inválido (no repite lo enviado)."},
        423: {"model": Detalle, "description": "Cuenta bloqueada por intentos fallidos."},
        429: {"model": Detalle, "description": "Fallos del equipo: reintentar tras `Retry-After`."},
    },
)
def entrar(
    datos: Credenciales, request: Request, response: Response
) -> SesionRespuesta | JSONResponse:
    """Entra con la cuenta de la instalación y deja la cookie de sesión. Con la contraseña
    temporal la ficha queda restringida hasta `POST /v1/sesion/contrasena`."""

    def verificar(sesion: Session, momento: datetime, ip: str) -> Usuario:
        return cuentas.autenticar(sesion, datos.login, datos.contrasena, momento, ip=ip)

    return abrir_sesion_web(request, response, datos.login, verificar)


def frenar_fallos(sesion: Session, request: Request, momento: datetime, login: str) -> None:
    """429 con `Retry-After` (y el evento `bloqueo` con lo tecleado como `login`) si el equipo debe
    esperar por sus fallos en esta ruta. Corre antes de verificar: el intento frenado no paga
    Argon2 ni cuenta como fallo."""
    espera = limites.FALLOS.espera(ip_de(request), ruta_de(request), momento)
    if not espera:
        return
    ip = ip_de(request)
    eventos.registrar(sesion, "bloqueo", momento, ip=ip, detalle="freno del equipo", login=login)
    sesion.commit()
    raise demasiadas(espera, MENSAJE_FRENO)


#: Comprueba quién entra con la sesión de la instalación, el momento y la IP; devuelve la cuenta o
#: lanza `cuentas.ErrorDeAcceso` (401) o `cuentas.CuentaBloqueada` (423), con su propio mensaje.
Verificar = Callable[[Session, datetime, str], Usuario]


def abrir_sesion_web(
    request: Request, response: Response, login: str, verificar: Verificar
) -> SesionRespuesta | JSONResponse:
    """La puerta de entrada de la interfaz: la de `POST /v1/sesion` y la del canje del código
    (`POST /v1/solicitudes/canjear`), que abre la sesión igual. 403 con un `Origin` presente y
    ajeno; 429 con `Retry-After` si el equipo debe esperar por sus fallos en esta ruta (`login` es
    lo tecleado, para el registro); 401 y 423 con el mensaje de `verificar`, y el fallo cuenta para
    el equipo; si el navegador trae la cookie de una ficha anterior, se cierra (y se olvida su
    caso); y deja la cookie de la ficha nueva."""
    if origen_ajeno(request):
        raise HTTPException(status_code=403, detail=MENSAJE_ORIGEN)
    momento = ahora()
    try:
        with sesion_de_instalacion() as sesion:
            frenar_fallos(sesion, request, momento, cuentas.clave_de_intento(login))
            try:
                usuario = verificar(sesion, momento, ip_de(request))
            except cuentas.ErrorDeAcceso as error:  # el mensaje fijo de quien verifica
                registrar_fallo(request, momento)
                codigo = 423 if isinstance(error, cuentas.CuentaBloqueada) else 401
                raise HTTPException(status_code=codigo, detail=str(error)) from None
            anterior = request.cookies.get(COOKIE)
            if anterior:  # volver a entrar desde el mismo navegador cierra la ficha anterior
                sesiones.cerrar(sesion, anterior, "salida", momento)
                caso_web.olvidar(sesiones.huella_de(anterior))  # puede ser otra persona
            ficha = sesiones.abrir(sesion, usuario, momento)
            activa = sesiones.validar(sesion, ficha, momento)
    except (ErrorDeBase, cuentas.BaseOcupada) as error:
        raise base_no_disponible(error, "abrir_sesion_web") from error
    if activa is None:  # la cuenta cambió entre las dos lecturas: no hay sesión que dar
        raise HTTPException(status_code=401, detail=MENSAJE_SIN_SESION)
    poner_cookie(response, ficha)
    return _cuerpo(ficha, activa)


@router.get(
    "",
    response_model=SesionRespuesta,
    responses={401: {"model": Detalle, "description": "Sin sesión vigente."}},
)
def consultar(request: Request) -> SesionRespuesta | JSONResponse:
    """La sesión vigente del navegador, con su token anti-CSRF (también la restringida, que
    informa `debe_cambiar_clave: true`)."""
    vigente = sesion_vigente(request)
    if vigente is None:
        respuesta = JSONResponse(status_code=401, content={"detalle": MENSAJE_SIN_SESION})
        if COOKIE in request.cookies:
            borrar_cookie(respuesta)
        return respuesta
    ficha, activa = vigente
    return _cuerpo(ficha, activa)


@router.delete(
    "",
    status_code=204,
    response_class=Response,
    responses={
        401: {"model": Detalle, "description": "Sin sesión vigente."},
        403: {"model": Detalle, "description": "Falta el CSRF o el origen no es propio."},
    },
)
def salir(request: Request) -> Response:
    """Cierra la sesión del navegador (exige CSRF y `Origin`) y borra la cookie."""
    vigente = sesion_vigente(request)
    if vigente is None:
        raise HTTPException(status_code=401, detail=MENSAJE_SIN_SESION)
    ficha, _ = vigente
    exigir_csrf_y_origen(request, ficha)
    try:
        with sesion_de_instalacion() as sesion:
            sesiones.cerrar(sesion, ficha, "salida", ahora())
    except ErrorDeBase as error:
        raise base_no_disponible(error, "salir") from error
    caso_web.olvidar(sesiones.huella_de(ficha))
    respuesta = Response(status_code=204)
    borrar_cookie(respuesta)
    return respuesta


def _ficha_aunque_temporal(request: Request) -> tuple[str, SesionActiva]:
    """La ficha vigente (también la de una contraseña temporal), con CSRF y `Origin`: 401/403.
    Es la dependencia de `POST /contrasena`, que corre antes de validar el cuerpo."""
    vigente = sesion_vigente(request)
    if vigente is None:
        raise HTTPException(status_code=401, detail=MENSAJE_SIN_SESION)
    exigir_csrf_y_origen(request, vigente[0])
    return vigente


@router.post(
    "/contrasena",
    response_model=SesionRespuesta,
    responses={
        401: {"model": Detalle, "description": "Sin sesión vigente."},
        403: {"model": Detalle, "description": "Contraseña actual errada, o sin CSRF u origen."},
        422: {"model": Detalle, "description": "La política la rechaza, o cuerpo inválido."},
        423: {"model": Detalle, "description": "Cuenta bloqueada por intentos fallidos."},
        429: {"model": Detalle, "description": "Fallos del equipo: reintentar tras `Retry-After`."},
    },
)
@sin_eco(MENSAJE_CONTRASENAS_INVALIDAS)
def cambiar_contrasena(
    datos: CambioDeContrasena,
    vigente: Annotated[tuple[str, SesionActiva], Depends(_ficha_aunque_temporal)],
    request: Request,
    response: Response,
) -> SesionRespuesta:
    """Cambia la contraseña propia: cierra todas las fichas de la cuenta y deja la cookie de una
    nueva, ya sin restricción (el cambio obligatorio de la temporal, o uno voluntario). La actual
    errada cuenta como un fallo de acceso, igual que al entrar: 429 si el equipo debe esperar
    (antes de verificar), 403 y, al quinto fallo de la cuenta, 423 (lote 16, A4)."""
    ficha, activa = vigente
    momento = ahora()
    exigir_sin_espera(request, limites.FALLOS, momento, MENSAJE_FRENO)
    try:
        with sesion_de_instalacion() as sesion:
            try:
                nueva = cuentas.cambiar_contrasena(
                    sesion, activa.usuario_id, datos.actual, datos.nueva, momento
                )
            except cuentas.ContrasenaInvalida as error:
                raise HTTPException(status_code=422, detail=str(error)) from None
            except cuentas.ErrorDeAcceso as error:  # mensaje fijo de `seguridad.cuentas`
                registrar_fallo(request, momento)
                codigo = 423 if isinstance(error, cuentas.CuentaBloqueada) else 403
                raise HTTPException(status_code=codigo, detail=str(error)) from None
            nueva_activa = sesiones.validar(sesion, nueva, momento)
    except (ErrorDeBase, cuentas.BaseOcupada) as error:
        raise base_no_disponible(error, "cambiar_contrasena") from error
    caso_web.heredar(sesiones.huella_de(ficha), sesiones.huella_de(nueva))
    if nueva_activa is None:  # la cuenta cambió entre las dos lecturas: no hay sesión que dar
        raise HTTPException(status_code=401, detail=MENSAJE_SIN_SESION)
    poner_cookie(response, nueva)
    return _cuerpo(nueva, nueva_activa)


# --- MOD-0: lo que la cuenta recuerda ------------------------------------------------------------


def _sesion_completa(request: Request) -> SesionActiva:
    """Sesión completa (401 sin ella, 403 con la contraseña temporal), con CSRF y `Origin` (403).
    La clave de API no cuenta: no tiene cuenta a la que recordar."""
    ficha, activa = exigir_sesion(request)
    exigir_csrf_y_origen(request, ficha)
    return activa


_RESPUESTAS_DE_LO_RECORDADO: dict[int | str, dict[str, object]] = {
    401: {"model": Detalle, "description": "Sin sesión vigente (la clave de API no sirve)."},
    403: {"model": Detalle, "description": "Contraseña temporal, o sin CSRF u origen propio."},
    422: {"model": Detalle, "description": "Cuerpo inválido (no repite lo enviado)."},
}


@router.put(
    "/proyecto",
    status_code=204,
    response_class=Response,
    responses={
        **_RESPUESTAS_DE_LO_RECORDADO,
        403: {
            "model": Detalle,
            "description": "Contraseña temporal, sin CSRF u origen propio, o (con una obra) sin "
            "permiso para leer proyectos.",
        },
        404: {"model": Detalle, "description": "La obra no existe en la carpeta de la petición."},
        503: {"model": Detalle, "description": "No se pudo comprobar la obra; no se guardó."},
    },
)
@sin_eco(MENSAJE_OBRA_INVALIDA)
def recordar_obra(
    datos: ObraElegida,
    activa: Annotated[SesionActiva, Depends(_sesion_completa)],
    sesion: SesionInstalacionDep,
) -> Response:
    """Recuerda la obra elegida (`null` = ninguna) para la carpeta recordada de la cuenta. Sin
    `ABRIR_CARPETA` la ficha trabaja en la carpeta por omisión: la obra se recuerda con ella
    (`caso` nulo), para que no vuelva pegada a otra carpeta si recupera el permiso. La obra debe
    existir en la carpeta de la petición (la de la ficha o la por omisión): si no, 404 con un
    mensaje fijo y no se guarda nada; si la carpeta no se puede comprobar, 503 con un texto fijo y
    tampoco se guarda. Una obra no nula exige `LEER_PROYECTO` (403): el administrador puro, que sí
    puede cambiar de carpeta, no debe poder sondear qué códigos existen."""
    if datos.proyecto is not None:
        try:
            exigir(activa.roles, Accion.LEER_PROYECTO)  # sin él no se sondea qué obras existen
        except PermisoDenegado as error:
            raise HTTPException(status_code=403, detail=str(error)) from None
        carpeta = caso_web.elegido(activa.huella_ficha)
        caso_web.exigir_entrada(activa, _en_uso(carpeta))  # ajena: 403 sin abrirla (R7, H11)
        if not _obra_existe(carpeta, datos.proyecto):
            raise HTTPException(status_code=404, detail=MENSAJE_OBRA_BORRADA)
    if not permitido(activa.roles, Accion.ABRIR_CARPETA):
        recordar_caso(sesion, activa.usuario_id, None, ahora())
    recordar_proyecto(sesion, activa.usuario_id, datos.proyecto, ahora())
    return Response(status_code=204)


@router.put(
    "/preferencias",
    status_code=204,
    response_class=Response,
    responses=_RESPUESTAS_DE_LO_RECORDADO,
)
@sin_eco(MENSAJE_PREFERENCIAS_INVALIDAS)
def guardar_preferencias(
    datos: Preferencias,
    activa: Annotated[SesionActiva, Depends(_sesion_completa)],
    sesion: SesionInstalacionDep,
) -> Response:
    """Recuerda el último módulo y si el sidebar queda fijado; lo que no viene no cambia."""
    try:
        recordar_preferencias(
            sesion,
            activa.usuario_id,
            modulo=datos.modulo,
            sidebar_fijado=datos.sidebar_fijado,
            ahora=ahora(),
        )
    except ModuloDesconocido:
        raise HTTPException(status_code=422, detail=MENSAJE_MODULO) from None
    return Response(status_code=204)
