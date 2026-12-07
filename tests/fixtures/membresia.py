"""Membresía por caso (R7, H11): cuentas, carpetas y miembros construidos para las pruebas.

Lo comparten `tests/unit/test_api_miembros.py` y `tests/unit/test_membresia_caso.py` (INV-052: lo
compartido entre pruebas vive en `tests/fixtures/`). Oráculos propios, ninguno sale del código bajo
prueba: la identidad de un caso se lee, y los miembros se escriben y se leen, con `sqlite3` directo;
los roles de cada cuenta los fija `ROLES` a mano. Todo es ficticio.

`plantilla_de_cuentas` parte de `tests.fixtures.sesion_web.plantilla_con_cuentas` (admin, ana, rita
y tomas) y agrega beto (arma), mixta (arma y revisa) y jefa (arma y administrador), todas con su
contraseña propia y sin sesiones abiertas.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from operacion import config
from seguridad import cuentas, sesiones
from seguridad.base import abrir_sesion, crear_motor
from seguridad.modelo import Usuario
from tests.fixtures.instalacion import AHORA, CONTRASENA, persona
from tests.fixtures.sesion_web import NUEVA, cliente, entrar, ficha_de, plantilla_con_cuentas

#: Login -> roles, a mano. `admin` conserva la contraseña de la plantilla; las demás, `NUEVA`.
ROLES: dict[str, frozenset[str]] = {
    "admin": frozenset({"administrador"}),
    "ana": frozenset({"arma"}),
    "beto": frozenset({"arma"}),
    "rita": frozenset({"revisa"}),
    "mixta": frozenset({"arma", "revisa"}),
    "jefa": frozenset({"arma", "administrador"}),
}
_NUEVAS = (("beto", ("arma",)), ("mixta", ("arma", "revisa")), ("jefa", ("arma", "administrador")))
#: La forma de una identidad (spec §4.1): 32 cifras hexadecimales en minúscula.
FORMA_IDENTIDAD = re.compile(r"[0-9a-f]{32}")


def plantilla_de_cuentas(carpeta: Path) -> Path:
    """`instalacion.db` migrada con las cuentas de `ROLES` (y tomas), sin sesiones abiertas."""
    plantilla = plantilla_con_cuentas(carpeta)
    motor = crear_motor(plantilla)
    sesion = abrir_sesion(motor)
    try:
        admin = sesion.scalars(select(Usuario).where(Usuario.login == "admin")).one()
        for login, roles in _NUEVAS:
            usuario = persona(sesion, admin, login, roles)
            cuentas.cambiar_contrasena(sesion, usuario.id, CONTRASENA, NUEVA, AHORA)
        for usuario in sesion.scalars(select(Usuario)):
            sesiones.cerrar_todas(sesion, usuario.id, "plantilla")
        sesion.commit()
    finally:
        sesion.close()
        motor.dispose()  # cierra el WAL: la copia lleva todo
    return plantilla


def dentro(aplicacion: FastAPI, login: str) -> tuple[TestClient, str]:
    """Un navegador ya dentro con `login` (la cookie queda en su tarro) y su ficha."""
    navegador = cliente(aplicacion)
    respuesta = entrar(navegador, login, CONTRASENA if login == "admin" else NUEVA)
    assert respuesta.status_code == 200, respuesta.text
    return navegador, ficha_de(respuesta)


def _instalacion() -> sqlite3.Connection:
    return sqlite3.connect(config.ruta_instalacion())


def id_de(login: str) -> int:
    with closing(_instalacion()) as conexion:
        return conexion.execute("SELECT id FROM usuario WHERE login = ?", (login,)).fetchone()[0]


def identidad(caso: Path) -> str | None:
    """El identificador de `caso` leído con `sqlite3`, o `None` si no tiene la tabla o la fila."""
    with closing(sqlite3.connect(f"file:{caso.as_posix()}?mode=ro", uri=True)) as conexion:
        tablas = {fila[0] for fila in conexion.execute("SELECT name FROM sqlite_master")}
        if "caso_identidad" not in tablas:
            return None
        fila = conexion.execute("SELECT identificador FROM caso_identidad").fetchone()
    return None if fila is None else fila[0]


def dar_miembro(caso: Path, *logins: str) -> None:
    """Hace a `logins` miembros de `caso` escribiendo la fila de la instalación a mano."""
    identificador = identidad(caso)
    assert identificador is not None, caso
    with closing(_instalacion()) as conexion, conexion:
        for login in logins:
            conexion.execute(
                "INSERT INTO caso_miembro (caso_identificador, usuario_id) VALUES (?, ?)",
                (identificador, id_de(login)),
            )


def miembros_guardados() -> set[tuple[str, str]]:
    """Las filas de `caso_miembro` como (identificador, login)."""
    with closing(_instalacion()) as conexion:
        filas = conexion.execute(
            "SELECT m.caso_identificador, u.login FROM caso_miembro m "
            "JOIN usuario u ON u.id = m.usuario_id"
        ).fetchall()
    return {(identificador, login) for identificador, login in filas}


def eventos_de(*tipos: str) -> list[tuple[str, str, int | None, str]]:
    """Los eventos de acceso de esos tipos, en orden: (tipo, login, usuario_id, detalle)."""
    marcas = ", ".join("?" for _ in tipos)
    with closing(_instalacion()) as conexion:
        return conexion.execute(
            "SELECT tipo, login_intentado, usuario_id, detalle FROM evento_acceso "
            f"WHERE tipo IN ({marcas}) ORDER BY id",
            tipos,
        ).fetchall()


def identidad_mal_formada(caso: Path) -> None:
    """Rehace `caso_identidad` a mano, sin los `CHECK`, con un valor que no tiene la forma."""
    with closing(sqlite3.connect(caso)) as conexion, conexion:
        conexion.execute("DROP TABLE caso_identidad")
        conexion.execute("CREATE TABLE caso_identidad (id INTEGER, identificador TEXT)")
        conexion.execute("INSERT INTO caso_identidad VALUES (1, 'NO-ES-UNA-IDENTIDAD')")
