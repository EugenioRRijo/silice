"""Protección de la API en el producto (RF-98; spec S5 §8.3).

Cuatro capas, ninguna sustituye a la otra: (1) la clave de acceso en cada ruta (**el control**),
(2) `TrustedHostMiddleware` contra el *DNS rebinding* (un `Host` ajeno da 400), (3) un filtro que
responde 403 a quien no llega desde el bucle local ni desde una red privada (defensa adicional al
cortafuegos: un túnel o proxy local anula esta capa y la regla «solo desde este equipo») y (4) un
tope de 20 MiB al cuerpo de la petición (413, sin leerlo entero). Además, `FirmaDeLaClave` anota a
nombre de la clave lo que se hace con ella (R5, H09).

La clave viaja en la cabecera `X-Silice-Clave: <identificador>.<secreto>` y se comprueba con
`seguridad.claves_api` contra `instalacion.db`. `exigir_clave_api` vive aquí, y no en el
`api/seguridad.py` que describe el plan de S3-4, para no pisar ese archivo: cuando S3-4 se
fusione, sus rutas pueden usar cualquiera de las dos y la clave sigue siendo la misma.
"""

from __future__ import annotations

import ipaddress
import logging
import os
from collections.abc import Awaitable, Callable, Mapping
from typing import TypedDict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api.errores import base_no_disponible
from api.limites import (
    MENSAJE_FALLOS,
    METODOS_QUE_ESCRIBEN,
    RUTA_DE_LA_CLAVE,
    exigir_sin_espera,
    ip_de,
    registrar_fallo,
    ruta_de,
)
from core import reloj
from operacion.base_datos import ErrorDeBase
from operacion.instalacion import sesion_de_instalacion
from seguridad import claves_api, eventos, limites
from seguridad.permisos import Accion

VARIABLE_DIRECCION = "SILICE_DIRECCION"
VARIABLE_PRODUCTO = "SILICE_PRODUCTO"
ANFITRIONES_BASE = ("127.0.0.1", "localhost")
LIMITE_CUERPO = 20 * 1024 * 1024  # 20 971 520 B; con un byte más, 413
MENSAJE_SIN_CLAVE = "Clave de API ausente, desconocida o revocada."
MENSAJE_SIN_ALCANCE = "Esta clave de API no tiene permiso para esta acción."
#: Clave de `request.state` donde `exigir_clave` deja `(etiqueta, "MÉTODO /ruta")`.
ACCION_CON_CLAVE = "accion_con_clave"

_registro = logging.getLogger("silice.api")


def en_producto(entorno: Mapping[str, str] | None = None) -> bool:
    return (os.environ if entorno is None else entorno).get(VARIABLE_PRODUCTO) == "1"


class OpcionesDocumentacion(TypedDict, total=False):
    """Los argumentos de `FastAPI(...)` que apagan la documentación publicada."""

    docs_url: None
    redoc_url: None
    openapi_url: None


def opciones_documentacion(entorno: Mapping[str, str] | None = None) -> OpcionesDocumentacion:
    """En el producto no se publican `/docs`, `/redoc` ni `/openapi.json` (el esquema sigue
    exportado en `docs/api.json`)."""
    if en_producto(entorno):
        return {"docs_url": None, "redoc_url": None, "openapi_url": None}
    return {}


def anfitriones_permitidos(direccion: str | None) -> list[str]:
    hosts = list(ANFITRIONES_BASE)
    try:
        ip = ipaddress.ip_address(direccion or "")
    except ValueError:
        return hosts
    if ip.version == 4 and ip.is_private and not ip.is_unspecified and str(ip) not in hosts:
        hosts.append(str(ip))
    return hosts


def ip_permitida(host: str | None) -> bool:
    try:
        ip = ipaddress.ip_address(host or "")
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip.is_private


def exigir_clave_api(request: Request) -> None:
    """Dependencia de toda ruta menos `/salud`: sin clave vigente, 401 con `{"detalle": ...}`.
    El mismo mensaje para clave ausente, mal formada, desconocida o revocada."""
    exigir_clave(request, None)


def exigir_clave(request: Request, accion: Accion | None) -> None:
    """`exigir_clave_api` con el alcance de la clave (R5, H09): 403 si su rol no permite `accion`
    (con `None`, cualquier rol). En un método que escribe deja en la solicitud la etiqueta de la
    clave, el método y la ruta, para que `FirmaDeLaClave` los anote si la acción se hace.

    Los fallos cuentan en `limites.FALLOS`, juntos en todas las rutas (lote 16, A1): pasado el
    tope, 429 antes de verificar y sin escribir otro evento, como el acceso con contraseña."""
    ahora = reloj.ahora_sin_zona()
    exigir_sin_espera(request, limites.FALLOS, ahora, MENSAJE_FALLOS, ruta=RUTA_DE_LA_CLAVE)
    try:
        with sesion_de_instalacion() as sesion:
            fila = claves_api.verificar(sesion, request.headers.get(claves_api.CABECERA), ahora)
            if fila is None:
                registrar_fallo(request, ahora, ruta=RUTA_DE_LA_CLAVE)
                eventos.registrar(
                    sesion, "fallo", ahora, login="(api)", ip=ip_de(request), detalle="clave de api"
                )
                sesion.commit()
                raise HTTPException(status_code=401, detail=MENSAJE_SIN_CLAVE)
            if accion is not None and not claves_api.permite(fila, accion):
                raise HTTPException(status_code=403, detail=MENSAJE_SIN_ALCANCE)
            if request.method in METODOS_QUE_ESCRIBEN:
                setattr(
                    request.state,
                    ACCION_CON_CLAVE,
                    (claves_api.etiqueta(fila), f"{request.method} {ruta_de(request)}"),
                )
    except ErrorDeBase as error:
        raise base_no_disponible(error, "exigir_clave") from error


def _anotar_accion_con_clave(etiqueta: str, ip: str, detalle: str) -> None:
    """De mejor esfuerzo: la acción ya se hizo y un 500 haría que la persona la repitiera. Si el
    evento no se escribe, queda un ERROR con su traza en `silice.api` y la respuesta sigue."""
    try:
        with sesion_de_instalacion() as sesion:
            eventos.registrar(
                sesion,
                "accion con clave de api",
                reloj.ahora_sin_zona(),
                login=etiqueta,
                ip=ip,
                detalle=detalle,
            )
            sesion.commit()
    except Exception:  # noqa: BLE001
        _registro.error(
            "no se pudo anotar en la bitácora la acción de %s: %s", etiqueta, detalle, exc_info=True
        )


class FirmaDeLaClave:
    """Middleware ASGI: lo que una clave de API hace queda en `evento_acceso` a su nombre
    (`api:<identificador>`), con el método y la ruta (R5, H09). Se anota al empezar una respuesta
    de éxito (menos de 400) y antes de enviarla: lo que una puerta posterior rechaza (la de la
    ruta tras la del router) o lo que falla (409) no se hizo y no se anota. La anotación es de
    mejor esfuerzo (`_anotar_accion_con_clave`): si falla, la respuesta de éxito sale igual."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start" and mensaje["status"] < 400:
                hecha = scope.get("state", {}).get(ACCION_CON_CLAVE)
                if hecha is not None:
                    cliente = scope.get("client")
                    ip = cliente[0] if cliente else ""
                    await run_in_threadpool(_anotar_accion_con_clave, hecha[0], ip, hecha[1])
            await send(mensaje)

        await self.app(scope, receive, enviar)


class SoloRedesPrivadas:
    """Middleware ASGI: 403 (o cierre del websocket) a quien no es de bucle local ni privada."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            cliente = scope.get("client")
            if not ip_permitida(cliente[0] if cliente else None):
                if scope["type"] == "http":
                    respuesta = JSONResponse(
                        {"detalle": "Acceso denegado: Sílice solo atiende a la red local."},
                        status_code=403,
                    )
                    await respuesta(scope, receive, send)
                else:
                    await send({"type": "websocket.close", "code": 1008})
                return
        await self.app(scope, receive, send)


class _CuerpoExcedido(Exception):  # noqa: N818
    pass


class _Medidor:
    """Cuenta los bytes del cuerpo a medida que llegan y, si pasan del tope, sustituye lo que la
    aplicación conteste por el 413 fijo (siempre que su respuesta no haya empezado)."""

    def __init__(
        self,
        limite: int,
        receive: Receive,
        send: Send,
        rechazar: Callable[[Send], Awaitable[None]],
    ) -> None:
        self.limite = limite
        self._receive = receive
        self._send = send
        self._rechazar = rechazar
        self.total = 0
        self.empezo = False
        self.excedido = False

    async def recibir(self) -> Message:
        mensaje = await self._receive()
        if mensaje["type"] == "http.request":
            self.total += len(mensaje.get("body", b""))
            if self.total > self.limite:
                self.excedido = True
                raise _CuerpoExcedido
        return mensaje

    async def enviar(self, mensaje: Message) -> None:
        if self.excedido:
            # FastAPI convierte la excepcion del tope en un 400 al leer un cuerpo JSON: lo que
            # la aplicacion conteste despues de exceder el tope se sustituye por el 413 fijo
            if not self.empezo:
                self.empezo = True
                await self._rechazar(self._send)
            return
        self.empezo = self.empezo or mensaje["type"] == "http.response.start"
        await self._send(mensaje)


class LimiteDeCuerpo:
    """Middleware ASGI puro: 413 sin leer el cuerpo entero. Mira `Content-Length` y, si falta o
    miente, cuenta los bytes a medida que llegan."""

    def __init__(self, app: ASGIApp, limite: int = LIMITE_CUERPO) -> None:
        self.app = app
        self.limite = limite

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if self._declara_de_mas(scope):
            await self._rechazar(send)
            return
        medidor = _Medidor(self.limite, receive, send, self._rechazar)
        try:
            await self.app(scope, medidor.recibir, medidor.enviar)
        except _CuerpoExcedido:
            if not medidor.empezo:
                await self._rechazar(send)

    def _declara_de_mas(self, scope: Scope) -> bool:
        declarado = dict(scope["headers"]).get(b"content-length")
        return declarado is not None and declarado.isdigit() and int(declarado) > self.limite

    async def _rechazar(self, send: Send) -> None:
        cuerpo = '{"detalle":"El envío pasa del máximo de 20 MB."}'.encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(cuerpo)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": cuerpo})


def _es_filtro_de_hosts(middleware: Middleware) -> bool:
    """Si la capa es un `TrustedHostMiddleware`. Starlette tipa `cls` como una fábrica genérica que
    mypy no ve solaparse con la clase; como `object`, la identidad se compara sin más."""
    fabrica: object = middleware.cls
    return fabrica is TrustedHostMiddleware


def proteger(app: FastAPI, entorno: Mapping[str, str] | None = None) -> None:
    """Instala la firma de la clave, el tope de cuerpo, el filtro de redes y el de hosts. Si S3 ya
    había puesto un `TrustedHostMiddleware` con su lista, se reemplaza por el de la IP elegida (uno
    solo)."""
    fuente = os.environ if entorno is None else entorno
    app.user_middleware = [m for m in app.user_middleware if not _es_filtro_de_hosts(m)]
    app.add_middleware(FirmaDeLaClave)
    app.add_middleware(LimiteDeCuerpo)
    app.add_middleware(SoloRedesPrivadas)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=anfitriones_permitidos(fuente.get(VARIABLE_DIRECCION))
    )
