"""La frontera de errores a HTTP: un solo lugar decide qué error es del usuario y cuál del programa
(plan de la deuda D-1, tareas 6 y 7; hallazgos A2 y A4 de la auditoría de código limpio).

Un error del usuario es 422 con su mensaje tal cual. Cualquier otro es un defecto del programa:
500 con un mensaje fijo, sin traza en el cuerpo (RNF del ERS), y la traza va al registro
`silice.api`. Las rutas traducen sus errores con `rechazo`; lo que no traducen lo atrapan los
manejadores globales que `instalar_manejadores` pone en la aplicación (`api/main.py`), todos con
el mismo cuerpo `{"detalle": ...}`.

`api/rutas/libros.py` y `api/rutas/libros_informe.py` también traducen con `rechazo`: su `_rechazo`,
que el sello de `reglas-congeladas-2026-11-24` dejó hasta la medición, solo pasa sus errores del
usuario a esta función desde `medicion-v1` (plan D-1, cierre de la Ola 2; decisión de Eugenio del
2026-12-06, «Adelantar ya»).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from aplicacion.errores_del_nucleo import CatalogoIncompleto
from operacion.base_datos import BaseMasNueva, BaseNoAdoptable, RespaldoFallido
from seguridad.cuentas import BaseOcupada

LOG = logging.getLogger("silice.api")

#: El 503 de un fallo de la base que la ruta no tradujo con su propio texto (`MENSAJE_BASE` de cada
#: router): fijo, sin SQL, tablas ni rutas del servidor.
MENSAJE_BASE = "No se pudo leer o guardar en la carpeta de trabajo. Intente de nuevo."

#: Lo que arma un manejador global no se guarda en el navegador: las rutas con `RutaSinCache` no
#: alcanzan estas respuestas, y al dejarles la traducción (plan D-1, tareas 8 a 10) no deben
#: perder la cabecera que antes ponía su `HTTPException`.
SIN_CACHE = {"Cache-Control": "no-store"}


def rechazo(
    error: Exception,
    *,
    del_usuario: tuple[type[Exception], ...],
    mensaje_fijo: str,
    que: str,
) -> HTTPException:
    """Traduce `error` a la respuesta: 422 con su mensaje si es de `del_usuario`; si no, registra
    el fallo con su traza (`que` dice la ruta) y responde 500 con `mensaje_fijo`.

    Revisión de calidad V5: responder 422 a un defecto propio lo hacía pasar por error del cliente.
    """
    if isinstance(error, del_usuario):
        return HTTPException(422, str(error))
    LOG.error("%s: fallo inesperado (%s)", que, type(error).__name__, exc_info=error)
    return HTTPException(500, mensaje_fijo)


#: Lo que la persona puede hacer ante dos fallos de la base, con textos escritos a mano: no se
#: interpola nada de la excepcion, que mezcla rutas del equipo y texto de SQLite (revision del
#: lote 16). Cualquier otro `ErrorDeBase` responde `MENSAJE_BASE`.
MENSAJES_DE_LA_BASE: tuple[tuple[type[Exception], str], ...] = (
    (
        BaseMasNueva,
        "Esta base es de una versión más nueva de Sílice. Instale esa versión o restaure el "
        "respaldo previo; no se modificó.",
    ),
    (
        RespaldoFallido,
        "No se pudo crear el respaldo. Revise el espacio libre y los permisos de la carpeta de "
        "datos.",
    ),
    (
        BaseNoAdoptable,
        "La base de la carpeta de trabajo no es de Sílice o está dañada. Restaure un respaldo.",
    ),
)


def base_no_disponible(error: Exception, que: str) -> HTTPException:
    """El 503 de una base que no se pudo abrir, preparar o respaldar (`ErrorDeBase` y sus hijas):
    el cuerpo es `MENSAJE_BASE`, sin rutas del equipo ni texto de SQLite, y el detalle va al
    registro con su traza (`que` dice dónde; lote 16, A6). `BaseOcupada` conserva su mensaje:
    ya es fijo y le pide a la persona que reintente."""
    if isinstance(error, BaseOcupada):
        return HTTPException(503, str(error))
    LOG.error("%s: la base no está disponible (%s)", que, type(error).__name__, exc_info=error)
    for clase, mensaje in MENSAJES_DE_LA_BASE:
        if isinstance(error, clase):
            return HTTPException(503, mensaje)
    return HTTPException(503, MENSAJE_BASE)


def manejar_catalogo_incompleto(_request: Request, exc: CatalogoIncompleto) -> JSONResponse:
    """Falta un dato imprescindible en el catalogo (precio o rendimiento vigente)."""
    return JSONResponse(status_code=409, content={"detalle": str(exc)})


def manejar_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
    """Un conflicto o error explicito de una ruta (ej. codigo de presupuesto ambiguo entre
    proyectos, o UC-02 sin nada que confirmar): mismo formato `{"detalle": ...}` que el resto de
    la API, en vez del `{"detail": ...}` que usa FastAPI por defecto.
    """
    # Las cabeceras de la excepcion (p. ej. `Retry-After` del 429) viajan con la respuesta.
    return JSONResponse(
        status_code=exc.status_code, content={"detalle": exc.detail}, headers=exc.headers
    )


def _dejar_traza(request: Request, exc: Exception) -> None:
    """Un `ValueError` o un `LookupError` que llega aquí puede ser un dato del usuario o un defecto
    del programa (el núcleo no los distingue: «Fuera del plan» de D-1). Se responde igual que antes,
    pero queda una línea WARNING con la ruta y la traza. `exc_info=exc` porque el manejador corre
    fuera del `except` (en el threadpool)."""
    LOG.warning("dato rechazado en %s (%s)", request.url.path, type(exc).__name__, exc_info=exc)


def manejar_lookup_error(request: Request, exc: LookupError) -> JSONResponse:
    """El recurso pedido (partida, insumo...) no existe en el catalogo."""
    _dejar_traza(request, exc)
    return JSONResponse(status_code=404, content={"detalle": str(exc)}, headers=SIN_CACHE)


def manejar_value_error(request: Request, exc: ValueError) -> JSONResponse:
    """Datos de entrada invalidos segun las reglas del nucleo."""
    _dejar_traza(request, exc)
    return JSONResponse(status_code=422, content={"detalle": str(exc)}, headers=SIN_CACHE)


def manejar_error_de_base(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Un fallo de la base (ocupada, ilegible, una restriccion) en una ruta que no lo traduce: 503
    con un texto fijo en vez de un 500 con la traza. El detalle va al registro, no al cuerpo, y la
    respuesta no se guarda en el navegador (la arma este manejador, no la ruta: `RutaSinCache` no
    la alcanza). Las rutas que ya capturan `SQLAlchemyError` conservan su propio mensaje.
    `exc_info=exc` porque este manejador corre fuera del `except` (en el threadpool): sin ella el
    registro decia «NoneType: None» en vez de la traza."""
    LOG.error("fallo de la base en %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=503,
        content={"detalle": MENSAJE_BASE},
        headers=SIN_CACHE,
    )


def manejar_error_aritmetico(_request: Request, _exc: ArithmeticError) -> JSONResponse:
    """Un importe mal formado o fuera de rango (`decimal.InvalidOperation`, `Overflow`)."""
    return JSONResponse(
        status_code=422,
        content={"detalle": "un importe esta mal formado o fuera de rango"},
        headers=SIN_CACHE,
    )


#: Los seis manejadores globales, cada uno con la excepción que atiende, en el orden de registro.
#: Starlette tipa el manejador como `(Request, Exception)`, aunque solo lo llama con la subclase
#: registrada; el `Any` del segundo argumento dice eso mismo a mypy sin silenciarlo.
_MANEJADORES: tuple[tuple[type[Exception], Callable[[Request, Any], JSONResponse]], ...] = (
    (CatalogoIncompleto, manejar_catalogo_incompleto),
    (HTTPException, manejar_http_exception),
    (LookupError, manejar_lookup_error),
    (ValueError, manejar_value_error),
    (SQLAlchemyError, manejar_error_de_base),
    (ArithmeticError, manejar_error_aritmetico),
)


def instalar_manejadores(app: FastAPI) -> None:
    """Registra en `app` los seis manejadores globales (mismo estado y mismo cuerpo que tenían en
    `api/main.py`)."""
    for excepcion, manejador in _MANEJADORES:
        app.add_exception_handler(excepcion, manejador)
