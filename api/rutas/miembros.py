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

from typing import Annotated, NoReturn

from fastapi import APIRouter, HTTPException
from fastapi import Path as EnLaRuta
from pydantic import BaseModel, Field

from api.rutas.cuentas import Administrador, RutaCuentas
from api.rutas.sesion import Detalle

MENSAJE_SIN_CONSTRUIR = "Esta ruta todavía no está construida."

router = APIRouter(prefix="/v1/casos", tags=["miembros"], route_class=RutaCuentas)

Caso = Annotated[str, EnLaRuta(max_length=200, description="El nombre de `GET /v1/casos`")]
UsuarioId = Annotated[int, EnLaRuta(gt=0, description="El `id` de `GET /v1/cuentas`")]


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
        description="Las otras carpetas con la misma identidad, por nombre; de ordinario, vacía"
    )


def _errores(conflicto: str | None) -> dict[int | str, dict]:
    errores: dict[int | str, dict] = {
        401: {"model": Detalle, "description": "Sin sesión vigente."},
        403: {"model": Detalle, "description": "Sin sesión de administrador, CSRF u origen."},
        404: {"model": Detalle, "description": "La carpeta (o la cuenta) no existe."},
        422: {"model": Detalle, "description": "El nombre lleva rutas, `..` o es reservado."},
        503: {"model": Detalle, "description": "No se pudo leer la identidad de una carpeta."},
    }
    if conflicto is not None:
        errores[409] = {"model": Detalle, "description": conflicto}
    return errores


GEMELAS = "La carpeta comparte su identidad con otra: no se cambian sus miembros."
ULTIMO = "Es el último miembro: para abrir la carpeta a todos, ábrala aparte."


def _sin_construir() -> NoReturn:
    raise HTTPException(status_code=501, detail=MENSAJE_SIN_CONSTRUIR)


@router.get("/{caso}/miembros", response_model=MiembrosRespuesta, responses=_errores(None))
def consultar_miembros(caso: Caso, activa: Administrador) -> MiembrosRespuesta:
    """El estado de la carpeta: si está restringida, sus miembros y sus gemelas."""
    del caso, activa
    _sin_construir()


@router.put(
    "/{caso}/miembros/{usuario_id}", response_model=MiembrosRespuesta, responses=_errores(GEMELAS)
)
def agregar_miembro(caso: Caso, usuario_id: UsuarioId, activa: Administrador) -> MiembrosRespuesta:
    """Agrega la cuenta a la carpeta; con el primer miembro, queda solo para sus miembros."""
    del caso, usuario_id, activa
    _sin_construir()


@router.delete(
    "/{caso}/miembros/{usuario_id}", response_model=MiembrosRespuesta, responses=_errores(ULTIMO)
)
def quitar_miembro(caso: Caso, usuario_id: UsuarioId, activa: Administrador) -> MiembrosRespuesta:
    """Quita la cuenta de la carpeta; si no era miembro, no cambia nada."""
    del caso, usuario_id, activa
    _sin_construir()


@router.delete("/{caso}/miembros", response_model=MiembrosRespuesta, responses=_errores(GEMELAS))
def abrir_carpeta(caso: Caso, activa: Administrador) -> MiembrosRespuesta:
    """Abre la carpeta a todas las cuentas: quita a todos sus miembros."""
    del caso, activa
    _sin_construir()
