"""El caso de cada sesión del navegador (RM-2, plan de la sesión 2b).

Streamlit ya deja un caso por pestaña (`ui/caso.py`); la interfaz nueva hace lo mismo por ficha de
sesión: `POST /v1/casos/actual` guarda aquí, **en memoria del proceso**, la ruta del caso elegido
bajo la huella de la ficha (`seguridad.sesiones.huella_de`, nunca la ficha misma). Sin elección,
la ficha trabaja en el caso del proceso (`APU_BASE` o el por defecto de la carpeta de datos), que
es también el de quien entra con la clave de API.

La elección se olvida al salir, al expirar la ficha y al volver a entrar desde el mismo navegador;
al cambiar la contraseña pasa a la ficha nueva (es la misma persona). Al reiniciar la API todas
vuelven al caso por defecto (costo declarado en RM-2). Una ficha cerrada desde otro sitio (otro
navegador que cambió la contraseña, el administrador) deja su entrada hasta que ese navegador
vuelva: es inofensiva, porque una ficha cerrada no vuelve a validar.

Los borradores vivos de la hoja (`aplicacion.hoja_borradores`, T10) siguen la misma vida que la
elección: cambiar de caso, salir o expirar los descarta (un borrador jamás sobrevive a un cambio de
caso) y cambiar la contraseña los pasa a la ficha nueva.

Membresía por caso (R7, H11; spec 2026-12-05 §7.1): `puede_entrar(activa)` es el único sitio que
junta la cuenta, la identidad de un caso y sus miembros, y da el predicado que usan
`url_de_la_peticion` y los que eligen o listan carpetas. `fijar` no comprueba nada: sigue siendo un
registro en memoria; una ficha que queda en una carpeta ajena recibe 403 en la petición siguiente.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import TypeGuard

from fastapi import HTTPException

from api.errores import MENSAJE_BASE
from aplicacion import hoja_borradores
from operacion.base_datos import ErrorDeBase, identidad_de
from operacion.instalacion import sesion_de_instalacion
from seguridad import membresia
from seguridad.permisos import exento_de_membresia, puede_entrar_al_caso
from seguridad.sesiones import SesionActiva

#: El 403 de una carpeta ajena (§7.2 y §7.3), con el nombre del archivo. No afirma que la cuenta no
#: sea miembro: también sale si la identidad no se pudo leer (falla cerrada).
MENSAJE_SIN_ENTRADA = (
    "No puede trabajar en la carpeta de trabajo «{nombre}»: no es miembro o no se pudo comprobar. "
    "Elija otra o pida acceso al administrador."
)
_NADIE: frozenset[int] = frozenset()

_elegidos: dict[str, Path] = {}
_cerrojo = threading.Lock()


def elegido(huella: str) -> Path | None:
    """El caso que eligió la ficha de huella `huella`, o `None` si no eligió ninguno."""
    with _cerrojo:
        return _elegidos.get(huella)


def fijar(huella: str, ruta: Path) -> None:
    with _cerrojo:
        _elegidos[huella] = ruta
    hoja_borradores.olvidar(huella)  # los borradores son del caso con que se abrieron


def olvidar(huella: str) -> None:
    with _cerrojo:
        _elegidos.pop(huella, None)
    hoja_borradores.olvidar(huella)


def heredar(anterior: str, nueva: str) -> None:
    """La ficha `nueva` sigue en el caso de `anterior` (cambio de contraseña), que se olvida."""
    with _cerrojo:
        ruta = _elegidos.pop(anterior, None)
        if ruta is not None:
            _elegidos[nueva] = ruta
    hoja_borradores.heredar(anterior, nueva)


def olvidar_todo() -> None:
    """Solo para las pruebas: ninguna hereda la elección de otra."""
    with _cerrojo:
        _elegidos.clear()
    hoja_borradores.olvidar_todo()


# --- membresía por caso (R7, H11) ---------------------------------------------------------------


def restringe(activa: SesionActiva | None) -> TypeGuard[SesionActiva]:
    """Si la membresía puede restringir a quien pide: nunca a la clave de API (decisión 3) ni a
    una cuenta exenta (decisión 2, `exento_de_membresia`)."""
    return activa is not None and not exento_de_membresia(activa.roles)


def _siempre(_ruta: Path | None) -> bool:
    return True


def _miembros() -> dict[str, frozenset[int]]:
    try:
        with sesion_de_instalacion() as sesion:
            return membresia.leer(sesion)
    except ErrorDeBase as error:
        raise HTTPException(status_code=503, detail=MENSAJE_BASE) from error


def puede_entrar(activa: SesionActiva | None) -> Callable[[Path | None], bool]:
    """El predicado de `activa` (la sesión; `None` con la clave de API) sobre la ruta de un caso:
    si puede verlo, elegirlo y trabajar en él. Con la clave o una cuenta exenta dice siempre sí,
    sin leer nada. Si no, lee una vez los miembros de la instalación y, por cada ruta, su identidad
    (sin caché entre peticiones). Una ruta nula (el proceso no trabaja sobre un archivo) dice sí;
    una identidad que no se puede leer dice no (falla cerrada)."""
    if not restringe(activa):
        return _siempre
    miembros, roles, usuario_id = _miembros(), activa.roles, activa.usuario_id

    def predicado(ruta: Path | None) -> bool:
        if ruta is None:
            return True
        try:
            identificador = identidad_de(ruta)
        except ErrorDeBase:
            return False
        de_la_carpeta = _NADIE if identificador is None else miembros.get(identificador, _NADIE)
        return puede_entrar_al_caso(roles, usuario_id, de_la_carpeta)

    return predicado


def exigir_entrada(activa: SesionActiva | None, ruta: Path | None) -> None:
    """403 con `MENSAJE_SIN_ENTRADA` si `ruta` es ajena para `activa`; nada que abrir o guardar."""
    if ruta is not None and not puede_entrar(activa)(ruta):
        raise HTTPException(status_code=403, detail=MENSAJE_SIN_ENTRADA.format(nombre=ruta.name))
