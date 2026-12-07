"""Membresía por caso: quién entra en cada carpeta de trabajo (R7, H11; tarea 25 de D-1).

Especificación `docs/especificaciones/2026-12-05-membresia-por-caso-design.md`. Una carpeta con
miembros queda para ellos y para quien revisa o administra; una sin miembros sigue abierta.

`caso_identidad` vive en la base de **cada caso** (revisión `caso_0027_identidad_caso`): una sola
fila (`id` = 1) con el `identificador` del caso, que sobrevive a mover o renombrar el archivo. Se
declara aquí, con su `MetaData` propia (`METADATA_IDENTIDAD_CASO`, en `METADATAS_CASO`), porque la
identidad es materia de acceso y la importan `operacion` (que la lee y la renueva) y `migraciones`
(que reúne las `MetaData`). La forma del identificador está en `seguridad/modelo.py`, junto a
`caso_miembro`, la tabla de la instalación que guarda los miembros.

Las consultas y escrituras de `caso_miembro` viven aquí (§8.1): `leer`, `miembros_de`, `agregar`,
`quitar` y `abrir`, con su evento (§8.5) y la regla del último miembro. Ninguna confirma: confirma
la dependencia de la ruta (`SesionInstalacionEscrituraDep`, con el bloqueo de escritura tomado). El
identificador lo resuelve quien llama, que lee la identidad del caso; `caso` es el nombre del
archivo, solo para el evento.

Este módulo no importa `operacion`: cerraría el ciclo `operacion.base_datos` →
`migraciones.metadatos` → `seguridad.membresia`.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    delete,
    func,
    select,
)
from sqlalchemy.orm import Session

from seguridad import eventos
from seguridad.cuentas import cuenta_existente
from seguridad.modelo import (
    LARGO_IDENTIFICADOR_CASO,
    MiembroCaso,
    Usuario,
    check_identificador_caso,
)
from seguridad.sesiones import SesionActiva

MENSAJE_ULTIMO_MIEMBRO = (
    "Si quita a la última persona, «{caso}» queda abierta a todas las cuentas que arman. Si es lo "
    "que quiere, ábrala a todos; si no, agregue antes a otra persona."
)
_PRIMER_MIEMBRO = "; primer miembro: la carpeta queda solo para sus miembros"

METADATA_IDENTIDAD_CASO = MetaData()

caso_identidad = Table(
    "caso_identidad",
    METADATA_IDENTIDAD_CASO,
    Column("id", Integer, primary_key=True),
    Column("identificador", String(LARGO_IDENTIFICADOR_CASO), nullable=False),
    CheckConstraint("id = 1", name="ck_caso_identidad_unica"),
    CheckConstraint(check_identificador_caso("identificador"), name="ck_caso_identidad_formato"),
)


class UltimoMiembro(ValueError):  # noqa: N818
    """Quitar a la última persona abriría la carpeta a toda cuenta que arma: eso se pide aparte
    (`abrir`). Nombre propio para que la ruta lo traduzca a 409 sin otro `except ValueError`."""


def leer(sesion: Session) -> dict[str, frozenset[int]]:
    """Por identificador de caso, las cuentas que son sus miembros, en una sola consulta."""
    miembros: dict[str, set[int]] = {}
    filas = sesion.execute(select(MiembroCaso.caso_identificador, MiembroCaso.usuario_id))
    for identificador, usuario_id in filas:
        miembros.setdefault(identificador, set()).add(usuario_id)
    return {identificador: frozenset(cuentas) for identificador, cuentas in miembros.items()}


def miembros_de(sesion: Session, identificador: str) -> list[Usuario]:
    """Las cuentas miembros del caso, por `login`; también las desactivadas."""
    return list(
        sesion.scalars(
            select(Usuario)
            .join(MiembroCaso, MiembroCaso.usuario_id == Usuario.id)
            .where(MiembroCaso.caso_identificador == identificador)
            .order_by(Usuario.login)
        )
    )


def _fila(sesion: Session, identificador: str, usuario_id: int) -> MiembroCaso | None:
    return sesion.get(MiembroCaso, {"caso_identificador": identificador, "usuario_id": usuario_id})


def _cuantos(sesion: Session, identificador: str) -> int:
    consulta = select(func.count()).where(MiembroCaso.caso_identificador == identificador)
    return sesion.scalar(consulta) or 0


def _carpeta(caso: str, identificador: str) -> str:
    """Cómo nombra el evento a la carpeta: el identificador completo separa dos que tuvieron el
    mismo nombre (no es secreto)."""
    return f"{caso} [{identificador}]"


def agregar(
    sesion: Session,
    actor: SesionActiva,
    caso: str,
    identificador: str,
    usuario_id: int,
    ahora: datetime,
) -> bool:
    """Hace miembro a la cuenta; `True` si la agregó (y escribe su evento), `False` si ya lo era.
    `LookupError` si la cuenta no existe."""
    usuario = cuenta_existente(sesion, usuario_id)
    if _fila(sesion, identificador, usuario_id) is not None:
        return False
    primero = _cuantos(sesion, identificador) == 0
    sesion.add(MiembroCaso(caso_identificador=identificador, usuario_id=usuario_id))
    detalle = f"{_carpeta(caso, identificador)}; por {actor.login}"
    eventos.registrar(
        sesion,
        "miembro agregado",
        ahora,
        login=usuario.login,
        usuario_id=usuario.id,
        detalle=detalle + _PRIMER_MIEMBRO if primero else detalle,
    )
    return True


def quitar(
    sesion: Session,
    actor: SesionActiva,
    caso: str,
    identificador: str,
    usuario_id: int,
    ahora: datetime,
) -> bool:
    """Quita a la cuenta; `True` si la quitó (y escribe su evento), `False` si no era miembro.
    `UltimoMiembro` si es la última: la carpeta no se abre por quitar a alguien."""
    fila = _fila(sesion, identificador, usuario_id)
    if fila is None:
        return False
    if _cuantos(sesion, identificador) == 1:
        raise UltimoMiembro(MENSAJE_ULTIMO_MIEMBRO.format(caso=caso))
    usuario = cuenta_existente(sesion, usuario_id)
    sesion.delete(fila)
    eventos.registrar(
        sesion,
        "miembro quitado",
        ahora,
        login=usuario.login,
        usuario_id=usuario.id,
        detalle=f"{_carpeta(caso, identificador)}; por {actor.login}",
    )
    return True


def abrir(
    sesion: Session, actor: SesionActiva, caso: str, identificador: str, ahora: datetime
) -> list[str]:
    """Quita a todos los miembros: la carpeta queda abierta. Los logins quitados, por login (y un
    evento); vacía, sin evento, si ya estaba abierta."""
    logins = [usuario.login for usuario in miembros_de(sesion, identificador)]
    if not logins:
        return []
    sesion.execute(delete(MiembroCaso).where(MiembroCaso.caso_identificador == identificador))
    eventos.registrar(
        sesion,
        "carpeta abierta",
        ahora,
        detalle=f"{_carpeta(caso, identificador)}: quitó a {', '.join(logins)}; por {actor.login}",
    )
    return logins
