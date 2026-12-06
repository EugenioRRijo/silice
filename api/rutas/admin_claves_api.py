"""Administración, pestaña «Claves de API» (UC-21; RF-98; RM-3 y RM-4).

Paridad con `_pestana_api` de `ui/paginas/administracion.py`, sobre `seguridad.claves_api`:

- `GET /v1/admin/claves-api` → `[{id, etiqueta, nombre, estado, ultimo_uso, roles}]`; nunca el
  secreto.
- `POST /v1/admin/claves-api` `{nombre, roles?}` → `{id, etiqueta, secreto, roles}`: el secreto se
  muestra **una vez** (`Cache-Control: no-store`), no se guarda en claro ni se registra. `roles` es
  el alcance de la clave (R5): sin él, los tres roles (lo que una clave podía antes). El alcance no
  se edita: para acotar una clave se revoca y se crea otra con `roles`.
- `POST /v1/admin/claves-api/{id}/revocar`.

Rol: `ADMINISTRAR_RED_Y_API`, solo con sesión; crear y revocar exigen además el propio equipo
(`Sensible.CLAVE_DE_API`).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.admin_acceso import RutaDeAdministracion, administrar, administrar_en_el_equipo
from api.sesion_web import ahora
from api.sin_eco import sin_eco as _sin_eco
from operacion.instalacion import sesion_de_instalacion
from seguridad import claves_api
from seguridad.modelo import ClaveApi
from seguridad.permisos import Accion, Rol, Sensible, roles_de
from seguridad.sesiones import SesionActiva

MENSAJE_CUERPO_INVALIDO = "Indique para qué es la clave como texto."

router = APIRouter(
    prefix="/v1/admin/claves-api",
    tags=["administracion"],
    route_class=RutaDeAdministracion,
)
ADMIN = Depends(administrar(Accion.ADMINISTRAR_RED_Y_API))
EN_EL_EQUIPO = Depends(administrar_en_el_equipo(Sensible.CLAVE_DE_API))


class ClaveRespuesta(BaseModel):
    id: int
    etiqueta: str
    nombre: str
    estado: str
    ultimo_uso: str | None
    roles: list[str]


class ClaveCreada(BaseModel):
    id: int
    etiqueta: str
    secreto: str
    roles: list[str]


class NuevaClave(BaseModel):
    nombre: str
    roles: list[Rol] | None = Field(default=None, min_length=1)


def _roles(clave: ClaveApi) -> list[str]:
    """El alcance de la clave, en el orden de `Rol`."""
    alcance = roles_de(clave.roles)
    return [rol.value for rol in Rol if rol in alcance]


def _fila(clave: ClaveApi) -> ClaveRespuesta:
    return ClaveRespuesta(
        id=clave.id,
        etiqueta=claves_api.etiqueta(clave),
        nombre=clave.nombre,
        estado="revocada" if clave.revocada else "vigente",
        ultimo_uso=clave.ultimo_uso.isoformat(sep=" ") if clave.ultimo_uso else None,
        roles=_roles(clave),
    )


@router.get("", response_model=list[ClaveRespuesta], dependencies=[ADMIN])
def listar() -> list[ClaveRespuesta]:
    with sesion_de_instalacion() as bd:
        return [_fila(c) for c in claves_api.claves(bd)]


@router.post("", response_model=ClaveCreada)
@_sin_eco(MENSAJE_CUERPO_INVALIDO)
def crear(datos: NuevaClave, activa: Annotated[SesionActiva, EN_EL_EQUIPO]) -> ClaveCreada:
    """Crea la clave; el secreto sale aquí y no se vuelve a poder leer."""
    with sesion_de_instalacion() as bd:
        try:
            secreto, fila = claves_api.crear(
                bd, datos.nombre, activa.login, ahora(), roles=datos.roles or tuple(Rol)
            )
        except claves_api.ClaveSinNombre as error:
            raise HTTPException(status_code=400, detail=str(error)) from None
        return ClaveCreada(
            id=fila.id, etiqueta=claves_api.etiqueta(fila), secreto=secreto, roles=_roles(fila)
        )


@router.post("/{clave_id}/revocar", response_model=ClaveRespuesta)
def revocar(clave_id: int, activa: Annotated[SesionActiva, EN_EL_EQUIPO]) -> ClaveRespuesta:
    with sesion_de_instalacion() as bd:
        try:
            revocada = claves_api.revocar(bd, clave_id, activa.login, ahora())
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from None
        return _fila(revocada)
