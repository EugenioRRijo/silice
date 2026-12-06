"""El registro de accesos (`evento_acceso`): solo-agregar y sin secretos (spec S3 §7.4)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from seguridad.modelo import EventoAcceso

TIPOS = (
    "entrada", "fallo", "bloqueo", "salida", "expiracion", "cambio de clave", "alta", "baja",
    "alta de clave", "cambio de roles", "desbloqueo", "restablecimiento", "firma",
    "paquete exportado", "clave de api", "retiro", "revocacion", "codigo de instalacion",
    "empresa", "clave registrada",
    # S4 §8.3: la contraseña no abrió el respaldo cifrado de la clave de IA (ruta, sesión 1)
    "clave de ia no reactivada",
    # C9a: el registro con código (spec 2026-11-26-registro-con-codigo §4)
    "solicitud", "solicitud aprobada", "solicitud rechazada", "codigo canjeado",
    "codigo rechazado",
    # revisión de seguridad de C9a: el 409 (login en uso) deja rastro y gasta cupo
    "solicitud fallida",
    # revisión de seguridad T5: quién cambió la fecha de entrega al cliente de una obra
    "fecha de entrega",
    # R5 (H09): lo que escribe una clave de API queda a su nombre (`api:<identificador>`)
    "accion con clave de api",
    # R7 (H11): quién entra en cada carpeta de trabajo (spec de membresía por caso §8.5)
    "miembro agregado", "miembro quitado", "carpeta abierta",
)


def registrar(
    session: Session,
    tipo: str,
    ahora: datetime,
    *,
    login: str = "",
    usuario_id: int | None = None,
    ip: str = "",
    detalle: str = "",
) -> EventoAcceso:
    """Agrega un evento. `detalle` no lleva secretos: lo escribe quien llama, y una prueba
    busca contraseñas y fichas en toda la tabla."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo de evento desconocido: {tipo!r}")
    evento = EventoAcceso(
        fecha_hora=ahora, login_intentado=login, usuario_id=usuario_id, ip_cliente=ip,
        tipo=tipo, detalle=detalle,
    )
    session.add(evento)
    session.flush()
    return evento


def ultimos(session: Session, cuantos: int = 200) -> list[EventoAcceso]:
    return list(
        session.scalars(select(EventoAcceso).order_by(EventoAcceso.id.desc()).limit(cuantos))
    )
