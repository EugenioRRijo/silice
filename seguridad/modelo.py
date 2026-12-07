"""Tablas de la base de la instalación (`instalacion.db`; spec S3 §7.4; maestro §4.2).

Base propia (`Base`, `Base.metadata`): no comparte metadatos con `core.models`. Su destino de
migración es `migraciones/instalacion/` (revisión `ins_0001_seguridad`) y su lista
`METADATAS_INSTALACION` (`migraciones/metadatos.py`). Ninguna tabla guarda una contraseña, una
ficha de sesión ni un secreto de API en claro: solo huellas (Argon2 o SHA-256) y cifrados.
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from seguridad.permisos import TODOS_LOS_ROLES

#: La identidad de un caso (R7, H11; spec de membresía §4): 32 cifras hexadecimales en minúscula,
#: 128 bits al azar. Su forma se escribe solo aquí; las revisiones copian el texto del `CHECK`,
#: porque una revisión queda fija en el tiempo.
LARGO_IDENTIFICADOR_CASO = 32
_CIFRAS_IDENTIFICADOR_CASO = "0-9a-f"
#: La misma forma en Python, para leer un identificador que no pasó por los `CHECK`.
PATRON_IDENTIFICADOR_CASO = re.compile(
    f"[{_CIFRAS_IDENTIFICADOR_CASO}]{{{LARGO_IDENTIFICADOR_CASO}}}"
)


def check_identificador_caso(columna: str) -> str:
    """El texto del `CHECK` que impide guardar en `columna` algo que no sea un identificador."""
    return (
        f"length({columna}) = {LARGO_IDENTIFICADOR_CASO} "
        f"AND {columna} NOT GLOB '*[^{_CIFRAS_IDENTIFICADOR_CASO}]*'"
    )


def nuevo_identificador_caso() -> str:
    """Un identificador al azar con esa forma (`token_hex` da dos cifras en minúscula por byte)."""
    return secrets.token_hex(LARGO_IDENTIFICADOR_CASO // 2)


class Base(DeclarativeBase):
    """Metadatos de la base de la instalación."""


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    login: Mapped[str] = mapped_column(String(60), unique=True)  # normalizado, inmutable
    nombre: Mapped[str] = mapped_column(String(120))
    huella_clave: Mapped[str] = mapped_column(String(200))  # Argon2, nunca la contraseña
    roles: Mapped[str] = mapped_column(String(60))  # "arma,revisa" ordenado
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    debe_cambiar_clave: Mapped[bool] = mapped_column(Boolean, default=False)
    restablecida_por_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    creado: Mapped[datetime] = mapped_column(DateTime)
    creado_por: Mapped[str] = mapped_column(String(120), default="")
    #: C9a (`ins_0013`): el correo de quien pidió la cuenta; vacío en las cuentas anteriores.
    correo: Mapped[str | None] = mapped_column(String(254), default="", server_default=text("''"))


#: Con nombre: `ins_0016` la agrega recreando la tabla en lote, que lo exige.
FK_SOLICITUD_RESUELTA_POR = "fk_solicitud_cuenta_resuelta_por_id"


class SolicitudCuenta(Base):
    """Una persona pide una cuenta (C9a, `ins_0013`): no es una cuenta ni da sesión hasta canjear
    el código que genera el administrador al aprobarla. Ni la contraseña ni el código se guardan:
    solo sus huellas (Argon2 y SHA-256)."""

    __tablename__ = "solicitud_cuenta"
    __table_args__ = (Index("ix_solicitud_cuenta_resuelta_por_id", "resuelta_por_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    login: Mapped[str] = mapped_column(String(60), unique=True)  # normalizado
    nombre: Mapped[str] = mapped_column(String(120))
    correo: Mapped[str] = mapped_column(String(254))
    huella_clave: Mapped[str] = mapped_column(String(200))  # Argon2, nunca la contraseña
    creada: Mapped[datetime] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(12))  # pendiente|aprobada|rechazada|usada|vencida
    papel: Mapped[str | None] = mapped_column(String(20), default=None)  # arma | revisa
    huella_codigo: Mapped[str | None] = mapped_column(String(64), default=None)  # SHA-256
    vence: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    resuelta_por: Mapped[str] = mapped_column(String(120), default="")
    #: G4 #5 (`ins_0016`): quién aprobó o rechazó, para comprobar al canjear que sigue activo y
    #: administrador; nulo en pendientes o en filas anteriores a la migración.
    resuelta_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuario.id", name=FK_SOLICITUD_RESUELTA_POR), nullable=True, default=None
    )


class IntentoAcceso(Base):
    """Contador por login normalizado; sirve igual para logins que existen y que no (S3 §5.4)."""

    __tablename__ = "intento_acceso"

    login_normalizado: Mapped[str] = mapped_column(String(60), primary_key=True)
    fallos_seguidos: Mapped[int] = mapped_column(Integer, default=0)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    ultimo_fallo: Mapped[datetime | None] = mapped_column(DateTime, default=None)


class Sesion(Base):
    __tablename__ = "sesion"
    __table_args__ = (Index("ix_sesion_usuario_id", "usuario_id"),)

    huella_ficha: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA-256 de la ficha
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    creada: Mapped[datetime] = mapped_column(DateTime)
    ultima_actividad: Mapped[datetime] = mapped_column(DateTime)
    cerrada: Mapped[bool] = mapped_column(Boolean, default=False)
    motivo_cierre: Mapped[str] = mapped_column(String(40), default="")


class EventoAcceso(Base):
    """Registro de seguridad solo-agregar. Lo lee `operacion.respaldo` (`id`, `fecha_hora`)."""

    __tablename__ = "evento_acceso"
    __table_args__ = (Index("ix_evento_acceso_usuario_id", "usuario_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime)
    login_intentado: Mapped[str] = mapped_column(String(60), default="")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"), default=None)
    ip_cliente: Mapped[str] = mapped_column(String(64), default="")
    tipo: Mapped[str] = mapped_column(String(30))
    detalle: Mapped[str] = mapped_column(Text, default="")


class CodigoInstalacion(Base):
    __tablename__ = "codigo_instalacion"

    huella: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA-256 del código
    creado: Mapped[datetime] = mapped_column(DateTime)
    usado: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    motivo: Mapped[str] = mapped_column(String(20))  # primera vez | restablecimiento


class EmpresaPropia(Base):
    """Una sola fila (`id` = 1): la empresa dueña de esta instalación (RV-6, P1)."""

    __tablename__ = "empresa_propia"
    __table_args__ = (CheckConstraint("id = 1", name="ck_empresa_propia_unica"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    rif: Mapped[str] = mapped_column(String(20))
    ciudad: Mapped[str] = mapped_column(String(80), default="")
    actualizada: Mapped[datetime] = mapped_column(DateTime)
    actualizada_por: Mapped[str] = mapped_column(String(120), default="")


class ClaveEmpresa(Base):
    """La clave de firma de la empresa propia. `privada_cifrada` es nula al retirar o revocar."""

    __tablename__ = "clave_empresa"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    publica: Mapped[bytes] = mapped_column(LargeBinary)  # 32 B crudos
    huella: Mapped[str] = mapped_column(String(64))  # SHA-256 completo de la pública
    privada_cifrada: Mapped[bytes | None] = mapped_column(LargeBinary, default=None)
    kdf: Mapped[str | None] = mapped_column(String(160), default=None)
    sal: Mapped[bytes | None] = mapped_column(LargeBinary, default=None)
    nonce: Mapped[bytes | None] = mapped_column(LargeBinary, default=None)
    estado: Mapped[str] = mapped_column(String(12))  # activa | retirada | revocada
    creada: Mapped[datetime] = mapped_column(DateTime)
    creada_por: Mapped[str] = mapped_column(String(120), default="")
    fecha_estado: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    motivo: Mapped[str] = mapped_column(String(300), default="")


class EmpresaRegistrada(Base):
    """Una empresa ajena cuya clave pública se registró (la que emite paquetes que se reciben)."""

    __tablename__ = "empresa_registrada"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa: Mapped[str] = mapped_column(String(200))
    rif: Mapped[str] = mapped_column(String(20), default="")
    publica: Mapped[bytes] = mapped_column(LargeBinary)
    huella: Mapped[str] = mapped_column(String(64))
    estado: Mapped[str] = mapped_column(String(12))  # activa | retirada | revocada
    comprobada_con: Mapped[str] = mapped_column(String(200))
    metodo: Mapped[str] = mapped_column(String(20))  # telefono | en persona | qr
    fecha_comprobacion: Mapped[datetime] = mapped_column(DateTime)
    registrada_por: Mapped[str] = mapped_column(String(120), default="")
    fecha_estado: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    motivo: Mapped[str] = mapped_column(String(300), default="")


class ClaveApi(Base):
    __tablename__ = "clave_api"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    identificador: Mapped[str] = mapped_column(String(8), unique=True)  # público, no es secreto
    huella_secreto: Mapped[str] = mapped_column(String(64))  # SHA-256 de un secreto de 256 bits
    creada: Mapped[datetime] = mapped_column(DateTime)
    creada_por: Mapped[str] = mapped_column(String(120), default="")
    ultimo_uso: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    revocada: Mapped[bool] = mapped_column(Boolean, default=False)
    #: El alcance (R5, `ins_0017`): roles como los de una cuenta; por omisión los tres (todo).
    roles: Mapped[str] = mapped_column(
        String(60), default=TODOS_LOS_ROLES, server_default=TODOS_LOS_ROLES
    )


class Notificacion(Base):
    """Notificaciones persistentes por persona durante 30 días (C11, `ins_0014`). C11b
    (`ins_0015`): las que crea el servidor por un evento llevan `clave_evento`, única por persona
    (las del front van sin clave)."""

    __tablename__ = "notificacion"
    __table_args__ = (
        CheckConstraint(
            "gravedad IN ('listo', 'info', 'advertencia', 'error')",
            name="ck_notificacion_gravedad",
        ),
        Index("ix_notificacion_usuario_creada", "usuario_id", "creada"),
        Index("ux_notificacion_usuario_clave", "usuario_id", "clave_evento", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    gravedad: Mapped[str] = mapped_column(String(12))  # listo | info | advertencia | error
    titulo: Mapped[str] = mapped_column(String(200))
    detalle: Mapped[str] = mapped_column(String(1000), default="")
    enlace_texto: Mapped[str] = mapped_column(String(120), default="")
    enlace_ruta: Mapped[str] = mapped_column(String(300), default="")
    creada: Mapped[datetime] = mapped_column(DateTime)
    leida: Mapped[bool] = mapped_column(Boolean, default=False)
    #: C11b (`ins_0015`): la clave del evento que la creó; nula en las que crea el front.
    clave_evento: Mapped[str | None] = mapped_column(String(255), default=None)


class PreferenciaNotificacion(Base):
    """Qué categorías de notificaciones por evento recibe cada persona (C11b, `ins_0015`). Sin
    fila, la categoría está encendida; la lee y escribe `aplicacion/avisos_por_evento.py`."""

    __tablename__ = "preferencia_notificacion"

    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"), primary_key=True)
    categoria: Mapped[str] = mapped_column(String(40), primary_key=True)
    activa: Mapped[bool] = mapped_column(Boolean)


#: Con nombre: el modo por lotes de Alembic lo exige (como `FK_SOLICITUD_RESUELTA_POR`).
FK_CASO_MIEMBRO_USUARIO = "fk_caso_miembro_usuario_id"


class MiembroCaso(Base):
    """Una cuenta es miembro de un caso (R7, H11; `ins_0018`). El caso se nombra por su identidad
    (`caso_identidad`, dentro de su `.db`), que sobrevive a renombrar el archivo; no hay clave
    foránea al caso, que vive en otro archivo. Un caso con al menos una fila queda para sus miembros
    y para quien revisa o administra; sin filas, abierto. Sin `ON DELETE`: las cuentas no se
    borran, se desactivan."""

    __tablename__ = "caso_miembro"
    __table_args__ = (
        CheckConstraint(
            check_identificador_caso("caso_identificador"), name="ck_caso_miembro_identificador"
        ),
        Index("ix_caso_miembro_usuario_id", "usuario_id"),
    )

    caso_identificador: Mapped[str] = mapped_column(
        String(LARGO_IDENTIFICADOR_CASO), primary_key=True
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", name=FK_CASO_MIEMBRO_USUARIO), primary_key=True
    )
