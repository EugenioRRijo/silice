"""`ins_0018_miembro_caso`: quién es miembro de cada caso (R7, H11; tarea 25 de D-1, 2026-12-06).

Oráculos a mano: `caso_miembro` tiene `(caso_identificador, usuario_id)` como clave primaria, el
`CHECK` de 32 cifras hexadecimales en minúscula sobre el identificador, la clave foránea con nombre
`fk_caso_miembro_usuario_id` a `usuario.id` (sin `ON DELETE`) y el índice
`ix_caso_miembro_usuario_id (usuario_id)`. Nace vacía: la migración no siembra miembros, así que
toda carpeta queda abierta como antes. Bajar quita el índice y la tabla, salta lo que falte y deja
las cuentas; se puede volver a subir. Una base que ya la trae (creada con `create_all`) se adopta
sin tocarla. FICTICIO.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from migraciones.comun import instantanea_esquema
from operacion.base_datos import (
    Destino,
    aplicar_revisiones,
    deshacer_revisiones,
    leer_estado,
    revision_head,
)

REVISION = "ins_0018_miembro_caso"
ANTERIOR = "ins_0017_clave_api_roles"
TABLA = "caso_miembro"
INDICE = "ix_caso_miembro_usuario_id"
UNO = "0123456789abcdef0123456789abcdef"
OTRO = "fedcba9876543210fedcba9876543210"
CUENTA = (
    "INSERT INTO usuario (login, nombre, huella_clave, roles, activo, debe_cambiar_clave, "
    "restablecida_por_admin, creado, creado_por) VALUES ('arma1', 'Persona de prueba', 'h', "
    "'arma', 1, 0, 0, '2026-12-06 08:00:00', 'admin')"
)
MIEMBRO = f"INSERT INTO {TABLA} (caso_identificador, usuario_id) VALUES (?, ?)"


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def _tablas(conexion: sqlite3.Connection) -> set[str]:
    return {n for (n,) in conexion.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _indices(conexion: sqlite3.Connection) -> dict[str, list[str]]:
    """Los índices de la tabla con nombre propio (sin los automáticos de SQLite) y sus columnas."""
    nombres = [f[1] for f in conexion.execute(f"PRAGMA index_list({TABLA})")]
    return {
        n: [f[2] for f in conexion.execute(f"PRAGMA index_info({n})")]
        for n in nombres
        if not n.startswith("sqlite_autoindex")
    }


def _base_en_la_anterior_con_una_cuenta(tmp_path: Path) -> Path:
    base = tmp_path / "instalacion.db"
    aplicar_revisiones(base, Destino.INSTALACION, ANTERIOR)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute(CUENTA)
        conexion.commit()
    return base


def _con_la_tabla_del_modelo(ruta: Path) -> None:
    from seguridad.modelo import MiembroCaso

    motor = create_engine(_url(ruta))
    try:
        MiembroCaso.__table__.create(motor)
    finally:
        motor.dispose()


def _instantanea(ruta: Path) -> dict:
    motor = create_engine(_url(ruta))
    try:
        with motor.connect() as conexion:
            return instantanea_esquema(conexion)
    finally:
        motor.dispose()


def test_la_cabeza_de_la_instalacion_cuelga_de_la_anterior() -> None:
    from operacion.base_datos import _guion

    assert revision_head(Destino.INSTALACION) == REVISION
    assert _guion(Destino.INSTALACION).get_revision(REVISION).down_revision == ANTERIOR


def test_subir_crea_la_tabla_vacia_con_su_clave_su_foranea_y_su_indice(tmp_path: Path) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    assert leer_estado(base).revision == REVISION
    with closing(sqlite3.connect(base)) as conexion:
        columnas = [
            (f[1], f[2], bool(f[3]), f[5]) for f in conexion.execute(f"PRAGMA table_info({TABLA})")
        ]
        foraneas = [
            (f[3], f[2], f[4], f[6]) for f in conexion.execute(f"PRAGMA foreign_key_list({TABLA})")
        ]
        assert columnas == [
            ("caso_identificador", "VARCHAR(32)", True, 1),
            ("usuario_id", "INTEGER", True, 2),
        ]
        assert foraneas == [("usuario_id", "usuario", "id", "NO ACTION")]
        assert _indices(conexion) == {INDICE: ["usuario_id"]}
        assert conexion.execute(f"SELECT count(*) FROM {TABLA}").fetchone() == (0,)


def test_la_clave_foranea_lleva_su_nombre(tmp_path: Path) -> None:
    base = tmp_path / "instalacion.db"
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        [(ddl,)] = conexion.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (TABLA,)
        ).fetchall()
    assert "CONSTRAINT fk_caso_miembro_usuario_id FOREIGN KEY" in ddl


def test_la_tabla_guarda_una_fila_valida(tmp_path: Path) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute("PRAGMA foreign_keys = ON")
        conexion.execute(MIEMBRO, (UNO, 1))
        conexion.execute(MIEMBRO, (OTRO, 1))
        assert conexion.execute(
            f"SELECT caso_identificador, usuario_id FROM {TABLA} ORDER BY caso_identificador"
        ).fetchall() == [(UNO, 1), (OTRO, 1)]


@pytest.mark.parametrize(
    "mal_formado",
    [
        "0123456789ABCDEF0123456789ABCDEF",
        "0123456789abcdef0123456789abcde",
        "0123456789abcdef0123456789abcdef0",
        "0123456789abcdef0123456789abcdeg",
    ],
)
def test_el_check_rechaza_un_identificador_mal_formado(tmp_path: Path, mal_formado: str) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conexion.execute(MIEMBRO, (mal_formado, 1))


def test_la_clave_primaria_rechaza_una_fila_repetida(tmp_path: Path) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute(MIEMBRO, (UNO, 1))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            conexion.execute(MIEMBRO, (UNO, 1))


def test_la_clave_foranea_rechaza_una_cuenta_que_no_existe(tmp_path: Path) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            conexion.execute(MIEMBRO, (UNO, 99))


def test_la_migrada_es_la_del_modelo(tmp_path: Path) -> None:
    migrada = tmp_path / "migrada.db"
    aplicar_revisiones(migrada, Destino.INSTALACION, REVISION)
    creada = tmp_path / "creada.db"
    aplicar_revisiones(creada, Destino.INSTALACION, ANTERIOR)
    _con_la_tabla_del_modelo(creada)
    assert _instantanea(migrada)[TABLA] == _instantanea(creada)[TABLA]


def test_subir_bajar_y_subir_quita_solo_la_tabla_y_deja_las_cuentas(tmp_path: Path) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    with closing(sqlite3.connect(base)) as conexion:
        antes = _tablas(conexion)
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute(MIEMBRO, (UNO, 1))
        conexion.commit()

    deshacer_revisiones(base, Destino.INSTALACION, ANTERIOR)

    assert leer_estado(base).revision == ANTERIOR
    with closing(sqlite3.connect(base)) as conexion:
        assert _tablas(conexion) == antes
        assert (
            conexion.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name=?", (INDICE,)
            ).fetchall()
            == []
        )
        assert conexion.execute("SELECT login FROM usuario").fetchall() == [("arma1",)]
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        assert _indices(conexion) == {INDICE: ["usuario_id"]}
        assert conexion.execute(f"SELECT count(*) FROM {TABLA}").fetchone() == (0,)


def test_bajar_una_base_sin_el_indice_quita_la_tabla(tmp_path: Path) -> None:
    base = tmp_path / "instalacion.db"
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute(f"DROP INDEX {INDICE}")
        conexion.commit()

    deshacer_revisiones(base, Destino.INSTALACION, ANTERIOR)

    assert leer_estado(base).revision == ANTERIOR
    with closing(sqlite3.connect(base)) as conexion:
        assert TABLA not in _tablas(conexion)


def test_bajar_una_base_sin_la_tabla_no_falla(tmp_path: Path) -> None:
    base = tmp_path / "instalacion.db"
    aplicar_revisiones(base, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute(f"DROP TABLE {TABLA}")
        conexion.commit()

    deshacer_revisiones(base, Destino.INSTALACION, ANTERIOR)

    assert leer_estado(base).revision == ANTERIOR


def test_una_base_que_ya_la_trae_se_adopta_sin_tocarla(tmp_path: Path) -> None:
    base = _base_en_la_anterior_con_una_cuenta(tmp_path)
    _con_la_tabla_del_modelo(base)
    with closing(sqlite3.connect(base)) as conexion:
        conexion.execute(MIEMBRO, (UNO, 1))
        conexion.commit()
    antes = _instantanea(base)[TABLA]

    aplicar_revisiones(base, Destino.INSTALACION, REVISION)

    assert leer_estado(base).revision == REVISION
    assert _instantanea(base)[TABLA] == antes
    with closing(sqlite3.connect(base)) as conexion:
        assert conexion.execute(
            f"SELECT caso_identificador, usuario_id FROM {TABLA}"
        ).fetchall() == [(UNO, 1)]
