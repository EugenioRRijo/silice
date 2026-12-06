"""AUD-E1 (H06): la evidencia forense no se borra en cascada.

La bitácora de cambios (`registro_cambio`) y la cadena de sellos (`eslabon_version`) son la prueba
de quién cambió qué y en qué orden. Sus cuatro claves hacia `proyecto` y `presupuesto` pasan de
`CASCADE` a `RESTRICT` en el modelo y en la revisión `caso_0028_evidencia_sin_cascada`: borrar un
proyecto o una versión con historia falla en la base en vez de llevarse la evidencia.

Oráculos a mano. El caso construido (`tests/fixtures/canonico_minimo.py`, FICTICIO) tiene dos
versiones selladas (001 y 002) y un cambio registrado (el de la 002): dos eslabones y un registro.
El borrado se hace como lo haría una función de «borrar proyecto» que no conoce la evidencia: en
una sola transacción, con las claves diferidas hasta el `COMMIT` (`PRAGMA defer_foreign_keys`),
borra lo pedido, quita después todo lo que quedó colgando (salvo la evidencia) y confirma. Con
`CASCADE` la evidencia se va en el acto y el `COMMIT` pasa; con `RESTRICT` queda y el `COMMIT`
falla, así que la transacción no deja nada.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, event

from core import models
from core.budget import cadena
from core.catalog import abrir_sesion, crear_esquema, crear_motor
from core.catalog.sesion import _activar_claves_foraneas
from operacion.base_datos import (
    Destino,
    _configuracion,
    aplicar_revisiones,
    deshacer_revisiones,
    leer_estado,
)
from tests.fixtures.canonico_minimo import guardar_otra, registro, sembrar_minimo

REVISION = "caso_0028_evidencia_sin_cascada"
ANTERIOR = "caso_0027_identidad_caso"
#: Las cuatro claves de la evidencia: (tabla, columna) -> tabla referida.
CLAVES = {
    ("registro_cambio", "proyecto_id"): "proyecto",
    ("registro_cambio", "version_resultante_id"): "presupuesto",
    ("eslabon_version", "proyecto_id"): "proyecto",
    ("eslabon_version", "presupuesto_id"): "presupuesto",
}
#: La clave que no es evidencia y no cambia: el origen de un cambio se olvida, el cambio no.
ORIGEN = ("registro_cambio", "version_origen_id")
EVIDENCIA = frozenset(tabla for tabla, _ in CLAVES)


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def _migrada(ruta: Path, revision: str = "head") -> Path:
    aplicar_revisiones(ruta, Destino.CASO, revision)
    return ruta


def _creada(ruta: Path) -> Path:
    """Una base de desarrollo hecha con el modelo (`create_all`), sin migraciones."""
    motor = create_engine(_url(ruta))
    try:
        crear_esquema(motor)
    finally:
        motor.dispose()
    return ruta


BASES: dict[str, Callable[[Path], Path]] = {"migrada": _migrada, "creada": _creada}


def _sembrar(ruta: Path) -> tuple[int, int]:
    """Dos versiones selladas y un cambio registrado; devuelve `(proyecto_id, id de la 002)`."""
    motor = crear_motor(_url(ruta))
    try:
        with abrir_sesion(motor) as sesion:
            proyecto, v1, lista = sembrar_minimo(sesion)
            sesion.commit()
            v2 = guardar_otra(
                sesion, proyecto, lista, "002", "30", version_origen=v1, motivo="edicion"
            )
            sesion.add(registro(proyecto, v1, v2))
            sesion.commit()
            return proyecto.id, v2.id
    finally:
        motor.dispose()


def _evidencia(ruta: Path) -> dict[str, list[tuple]]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return {
            "registro_cambio": conexion.execute(
                "SELECT * FROM registro_cambio ORDER BY id"
            ).fetchall(),
            "eslabon_version": conexion.execute(
                "SELECT * FROM eslabon_version ORDER BY presupuesto_id"
            ).fetchall(),
        }


def _colgando(conexion: sqlite3.Connection) -> list[tuple[str, int]]:
    """Las filas fuera de la evidencia cuya clave foránea apunta a algo ya borrado."""
    return [
        (tabla, fila)
        for tabla, fila, *_ in conexion.execute("PRAGMA foreign_key_check")
        if tabla not in EVIDENCIA
    ]


def _borrar(ruta: Path, *sentencias: tuple[str, tuple]) -> None:
    """Borra, quita lo que quedó colgando salvo la evidencia y confirma; si falla, no deja nada."""
    with closing(sqlite3.connect(ruta, isolation_level=None)) as conexion:
        conexion.execute("PRAGMA foreign_keys = ON")
        conexion.execute("BEGIN")
        conexion.execute("PRAGMA defer_foreign_keys = ON")
        try:
            for sql, parametros in sentencias:
                conexion.execute(sql, parametros)
            while colgando := _colgando(conexion):
                for tabla, fila in colgando:
                    conexion.execute(f'DELETE FROM "{tabla}" WHERE rowid = ?', (fila,))
            conexion.execute("COMMIT")
        except sqlite3.Error:
            conexion.execute("ROLLBACK")
            raise


def _al_borrar(ruta: Path) -> dict[tuple[str, str], str]:
    """La acción `ON DELETE` de cada clave foránea de las dos tablas de la evidencia."""
    with closing(sqlite3.connect(ruta)) as conexion:
        return {
            (tabla, fila[3]): fila[6]
            for tabla in ("registro_cambio", "eslabon_version")
            for fila in conexion.execute(f"PRAGMA foreign_key_list({tabla})")
        }


def _ddl(ruta: Path) -> list[tuple[str, str]]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return conexion.execute("SELECT name, sql FROM sqlite_master ORDER BY name").fetchall()


def _integra(ruta: Path) -> cadena.ResultadoCadena:
    motor = crear_motor(_url(ruta))
    try:
        with abrir_sesion(motor) as sesion:
            proyecto = sesion.query(models.Proyecto).one()
            return cadena.verificar_cadena(sesion, proyecto)
    finally:
        motor.dispose()


def _volver_a_la_anterior_sin_bajar(ruta: Path) -> None:
    """Lo que deja un corte después de reconstruir las tablas: la revisión anterior anotada."""
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("UPDATE alembic_version SET version_num = ?", (ANTERIOR,))
        conexion.commit()


# --- la base no deja borrar la evidencia ---------------------------------------------------------


@pytest.mark.parametrize("base", sorted(BASES))
def test_borrar_el_proyecto_no_se_lleva_la_evidencia(tmp_path: Path, base: str) -> None:
    ruta = BASES[base](tmp_path / "caso.db")
    proyecto_id, _ = _sembrar(ruta)
    antes = _evidencia(ruta)
    assert [len(filas) for filas in antes.values()] == [1, 2]

    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
        _borrar(
            ruta,
            ("DELETE FROM presupuesto WHERE proyecto_id = ?", (proyecto_id,)),
            ("DELETE FROM proyecto WHERE id = ?", (proyecto_id,)),
        )

    assert _evidencia(ruta) == antes


@pytest.mark.parametrize("base", sorted(BASES))
def test_borrar_una_version_sellada_no_se_lleva_su_evidencia(tmp_path: Path, base: str) -> None:
    ruta = BASES[base](tmp_path / "caso.db")
    _, version_id = _sembrar(ruta)
    antes = _evidencia(ruta)

    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY constraint failed"):
        _borrar(ruta, ("DELETE FROM presupuesto WHERE id = ?", (version_id,)))

    assert _evidencia(ruta) == antes


@pytest.mark.parametrize("base", sorted(BASES))
def test_las_cuatro_claves_de_la_evidencia_restringen_y_el_origen_no(
    tmp_path: Path, base: str
) -> None:
    acciones = _al_borrar(BASES[base](tmp_path / "caso.db"))
    assert {clave: acciones[clave] for clave in CLAVES} == dict.fromkeys(CLAVES, "RESTRICT")
    assert acciones[ORIGEN] == "SET NULL"


# --- la revisión de casos ------------------------------------------------------------------------


def test_la_revision_cuelga_de_la_cabeza_anterior() -> None:
    from operacion.base_datos import _guion

    guion = _guion(Destino.CASO)
    assert guion.get_revision(REVISION).down_revision == ANTERIOR


def test_la_cadena_verifica_igual_antes_y_despues_de_migrar(tmp_path: Path) -> None:
    ruta = _migrada(tmp_path / "caso.db", ANTERIOR)
    _sembrar(ruta)
    antes, evidencia = _integra(ruta), _evidencia(ruta)
    assert antes == cadena.ResultadoCadena(True, 2)
    assert set(_al_borrar(ruta).values()) == {"CASCADE", "SET NULL"}

    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert leer_estado(ruta).revision == REVISION
    assert _integra(ruta) == antes
    assert _evidencia(ruta) == evidencia
    assert {clave: _al_borrar(ruta)[clave] for clave in CLAVES} == dict.fromkeys(CLAVES, "RESTRICT")


def test_subir_bajar_y_volver_a_subir_conserva_las_filas(tmp_path: Path) -> None:
    ruta = _migrada(tmp_path / "caso.db", ANTERIOR)
    _sembrar(ruta)
    evidencia = _evidencia(ruta)

    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)

    assert leer_estado(ruta).revision == ANTERIOR
    assert {clave: _al_borrar(ruta)[clave] for clave in CLAVES} == dict.fromkeys(CLAVES, "CASCADE")
    assert _evidencia(ruta) == evidencia

    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert {clave: _al_borrar(ruta)[clave] for clave in CLAVES} == dict.fromkeys(CLAVES, "RESTRICT")
    assert _evidencia(ruta) == evidencia
    assert _integra(ruta) == cadena.ResultadoCadena(True, 2)


def test_correrla_de_nuevo_deja_lo_mismo(tmp_path: Path) -> None:
    ruta = _migrada(tmp_path / "caso.db", REVISION)
    _sembrar(ruta)
    ddl, evidencia = _ddl(ruta), _evidencia(ruta)

    _volver_a_la_anterior_sin_bajar(ruta)
    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert _ddl(ruta) == ddl
    assert _evidencia(ruta) == evidencia


def test_no_corre_con_las_claves_foraneas_activas(tmp_path: Path) -> None:
    """El modo batch copia la tabla y borra la vieja: con las claves activas no se intenta."""
    ruta = _migrada(tmp_path / "caso.db", ANTERIOR)
    motor = create_engine(_url(ruta))
    event.listen(motor, "connect", _activar_claves_foraneas)
    try:
        with motor.begin() as conexion:
            configuracion = _configuracion(Destino.CASO)
            configuracion.attributes["connection"] = conexion
            with pytest.raises(RuntimeError, match="foreign_keys"):
                command.upgrade(configuracion, REVISION)
    finally:
        motor.dispose()
    assert leer_estado(ruta).revision == ANTERIOR


def test_una_clave_rota_en_la_evidencia_detiene_la_revision(tmp_path: Path) -> None:
    """Comprobada al final de la copia: un registro huérfano no pasa en silencio."""
    ruta = _migrada(tmp_path / "caso.db", ANTERIOR)
    with closing(sqlite3.connect(ruta)) as conexion:  # sin `PRAGMA foreign_keys`: entra
        conexion.execute(
            "INSERT INTO registro_cambio (proyecto_id, version_resultante_id, objeto, clave, "
            "campo, valor_anterior, valor_nuevo, fuente, responsable, fecha_hora) VALUES "
            "(99, 99, 'apu', 'X', 'cantidad', '1', '2', 'prueba', 'Ana', '2026-12-06 09:00:00')"
        )
        conexion.commit()

    with pytest.raises(RuntimeError, match="registro_cambio"):
        aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert leer_estado(ruta).revision == ANTERIOR
