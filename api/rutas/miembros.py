"""`/v1/casos/{caso}/miembros`: quién entra en cada carpeta de trabajo (R7, H11; tarea 25 de D-1).

Especificación `docs/especificaciones/2026-12-05-membresia-por-caso-design.md` §8. Una carpeta con
miembros queda para ellos y para quien revisa o administra; una sin miembros sigue abierta. Las
reglas viven en `seguridad.membresia` (leer, agregar, quitar, abrir) y las gemelas en
`aplicacion.casos.gemelas_de`: aquí solo se traduce a HTTP.

- Acceso como `/v1/cuentas`: sesión de administrador con `ADMINISTRAR_CUENTAS`; la clave de API da
  403 (quién entra en una carpeta lo decide una persona). CSRF y `Origin` en las que escriben;
  `Cache-Control: no-store` en toda respuesta y errores `{"detalle": ...}` (`RutaCuentas`).
- `{caso}` es el nombre de la carpeta como lo da `GET /v1/casos` (con `.db`): 422 si trae rutas,
  `..`, `:` o un nombre reservado; 404 si no está en la carpeta de casos. `{usuario_id}` es el `id`
  de la cuenta en `GET /v1/cuentas`, entero positivo.
- Ninguna lleva cuerpo; todas responden 200 con el estado de la carpeta (`MiembrosRespuesta`). Las
  tres que escriben son idempotentes: repetirlas deja el mismo estado y no escribe otro evento.
  Escriben con `SesionInstalacionEscrituraDep` (`BEGIN IMMEDIATE`): dos administradores a la vez no
  se pisan y la comprobación del último miembro no tiene carrera.

Contrato (§8.2):

- `GET /v1/casos/{caso}/miembros`: el estado; no prepara la carpeta.
- `PUT /v1/casos/{caso}/miembros/{usuario_id}`: agrega la cuenta (prepara antes la carpeta para que
  tenga identidad). 409 si la carpeta tiene gemelas; 404 si la cuenta no existe.
- `DELETE /v1/casos/{caso}/miembros/{usuario_id}`: quita la cuenta; 200 sin cambios si no era
  miembro; 409 si es el último miembro (abrirla se pide aparte).
- `DELETE /v1/casos/{caso}/miembros`: abre la carpeta (quita a todos). 409 si tiene gemelas.
- 503 con el mensaje fijo de la API si una identidad no se puede leer.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi import Path as EnLaRuta
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api import caso_web
from api.dependencias import (
    MAYOR_ID,
    SesionInstalacionDep,
    SesionInstalacionEscrituraDep,
    obtener_motor,
    url_de_ruta,
)
from api.errores import MENSAJE_BASE
from api.rutas.casos import carpeta_pedida
from api.rutas.cuentas import Administrador, RutaCuentas
from api.rutas.sesion import Detalle
from api.sesion_web import ahora
from aplicacion import casos as carpetas
from operacion.base_datos import ErrorDeBase, identidad_de
from seguridad import membresia
from seguridad.modelo import Usuario
from seguridad.sesiones import SesionActiva

_registro = logging.getLogger("silice.miembros")

router = APIRouter(prefix="/v1/casos", tags=["miembros"], route_class=RutaCuentas)

Caso = Annotated[str, EnLaRuta(max_length=200, description="El nombre de `GET /v1/casos`")]
UsuarioId = Annotated[int, EnLaRuta(gt=0, le=MAYOR_ID, description="El `id` de `GET /v1/cuentas`")]


class MiembroRespuesta(BaseModel):
    id: int
    login: str
    nombre: str
    activa: bool


class MiembrosRespuesta(BaseModel):
    caso: str = Field(description="El nombre de la carpeta, con `.db`, como en `GET /v1/casos`")
    restringida: bool = Field(
        description="Si tiene al menos un miembro: queda para ellos y para quien revisa o "
        "administra. Una cuenta desactivada sigue contando"
    )
    miembros: list[MiembroRespuesta] = Field(description="Por `login`")
    gemelas: list[str] = Field(
        description="Las otras carpetas con la misma identidad, por nombre; de ordinario, vacía. "
        "Quitar a un miembro (`DELETE .../miembros/{usuario_id}`) no las busca y la da siempre "
        "vacía: las de verdad las da el `GET`"
    )


def _errores(conflicto: str | None) -> dict[int | str, dict[str, object]]:
    errores: dict[int | str, dict[str, object]] = {
        401: {"model": Detalle, "description": "Sin sesión vigente."},
        403: {"model": Detalle, "description": "Sin sesión de administrador, CSRF u origen."},
        404: {"model": Detalle, "description": "La carpeta (o la cuenta) no existe."},
        422: {"model": Detalle, "description": "El nombre lleva rutas, `..` o es reservado."},
        503: {"model": Detalle, "description": "No se pudo leer la identidad de una carpeta."},
    }
    if conflicto is not None:
        errores[409] = {"model": Detalle, "description": conflicto}
    return errores


DESCRIPCION_409_GEMELAS = "La carpeta comparte su identidad con otra: no se cambian sus miembros."
DESCRIPCION_409_ULTIMO = "Es el último miembro: para abrir la carpeta a todos, ábrala aparte."


@contextmanager
def _ilegible_es_503() -> Iterator[None]:
    """Una identidad que no se puede leer (la de la carpeta o la de otra al buscar gemelas): 503
    con el mensaje fijo; el tipo del error va al registro, sin rutas ni texto de SQLite."""
    try:
        yield
    except ErrorDeBase as error:
        _registro.warning("no se pudo leer la identidad de una carpeta: %s", type(error).__name__)
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from None


def _carpeta(caso: str, activa: SesionActiva) -> Path:
    """`{caso}` con el predicado del administrador, que está exento y siempre dice sí."""
    return carpeta_pedida(caso, accesible=caso_web.puede_entrar(activa))


def _identidad(ruta: Path) -> str | None:
    with _ilegible_es_503():
        return identidad_de(ruta)


def _identidad_y_gemelas(ruta: Path) -> tuple[str | None, list[str]]:
    with _ilegible_es_503():
        identificador = identidad_de(ruta)
        gemelas = [] if identificador is None else carpetas.gemelas_de(ruta, identificador)
    return identificador, gemelas


def _sin_gemelas(ruta: Path, gemelas: list[str]) -> None:
    """409 mientras haya gemelas: agregar a una le daría también la otra (§8.3)."""
    if gemelas:
        detalle = carpetas.MENSAJE_GEMELAS.format(caso=ruta.name, otras=", ".join(gemelas))
        raise HTTPException(status_code=409, detail=detalle)


def _miembro(usuario: Usuario) -> MiembroRespuesta:
    return MiembroRespuesta(
        id=usuario.id, login=usuario.login, nombre=usuario.nombre, activa=usuario.activo
    )


def _estado(
    sesion: Session, ruta: Path, identificador: str | None, gemelas: list[str]
) -> MiembrosRespuesta:
    """El estado de la carpeta después de la operación; sin identidad no puede tener miembros."""
    miembros = [] if identificador is None else membresia.miembros_de(sesion, identificador)
    return MiembrosRespuesta(
        caso=ruta.name,
        restringida=bool(miembros),
        miembros=[_miembro(usuario) for usuario in miembros],
        gemelas=gemelas,
    )


@router.get("/{caso}/miembros", response_model=MiembrosRespuesta, responses=_errores(None))
def consultar_miembros(
    caso: Caso, activa: Administrador, instalacion: SesionInstalacionDep
) -> MiembrosRespuesta:
    """El estado de la carpeta: si está restringida, sus miembros y sus gemelas. No la prepara:
    sin identidad, abierta y sin miembros."""
    ruta = _carpeta(caso, activa)
    identificador, gemelas = _identidad_y_gemelas(ruta)
    return _estado(instalacion, ruta, identificador, gemelas)


@router.put(
    "/{caso}/miembros/{usuario_id}",
    response_model=MiembrosRespuesta,
    responses=_errores(DESCRIPCION_409_GEMELAS),
)
def agregar_miembro(
    caso: Caso,
    usuario_id: UsuarioId,
    activa: Administrador,
    instalacion: SesionInstalacionEscrituraDep,
) -> MiembrosRespuesta:
    """Agrega la cuenta; con el primer miembro, la carpeta queda solo para sus miembros. Antes
    prepara la carpeta para que tenga identidad: sin ella no se dan miembros (503)."""
    ruta = _carpeta(caso, activa)
    obtener_motor(url_de_ruta(ruta))  # la prepara una vez por proceso (503 si no se puede)
    identificador, gemelas = _identidad_y_gemelas(ruta)
    if identificador is None:  # el archivo cambió por debajo, con el motor ya en caché
        raise HTTPException(status_code=503, detail=MENSAJE_BASE)
    _sin_gemelas(ruta, gemelas)
    try:
        membresia.agregar(instalacion, activa, ruta.name, identificador, usuario_id, ahora())
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from None
    return _estado(instalacion, ruta, identificador, gemelas)


@router.delete(
    "/{caso}/miembros/{usuario_id}",
    response_model=MiembrosRespuesta,
    responses=_errores(DESCRIPCION_409_ULTIMO),
)
def quitar_miembro(
    caso: Caso,
    usuario_id: UsuarioId,
    activa: Administrador,
    instalacion: SesionInstalacionEscrituraDep,
) -> MiembrosRespuesta:
    """Quita la cuenta; si no era miembro (o no existe), 200 sin cambios. Solo reduce el acceso,
    así que no busca gemelas (§8.3): `gemelas` sale vacía y el estado completo lo da el `GET`."""
    ruta = _carpeta(caso, activa)
    identificador = _identidad(ruta)
    if identificador is not None:
        try:
            membresia.quitar(instalacion, activa, ruta.name, identificador, usuario_id, ahora())
        except membresia.UltimoMiembro as error:
            raise HTTPException(status_code=409, detail=str(error)) from None
    return _estado(instalacion, ruta, identificador, [])


@router.delete(
    "/{caso}/miembros",
    response_model=MiembrosRespuesta,
    responses=_errores(DESCRIPCION_409_GEMELAS),
)
def abrir_carpeta(
    caso: Caso, activa: Administrador, instalacion: SesionInstalacionEscrituraDep
) -> MiembrosRespuesta:
    """Abre la carpeta a todas las cuentas: quita a todos sus miembros (un solo evento)."""
    ruta = _carpeta(caso, activa)
    identificador, gemelas = _identidad_y_gemelas(ruta)
    if identificador is not None:
        _sin_gemelas(ruta, gemelas)
        membresia.abrir(instalacion, activa, ruta.name, identificador, ahora())
    return _estado(instalacion, ruta, identificador, gemelas)
