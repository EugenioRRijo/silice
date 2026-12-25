"""T3 de la capacidad A (RF-231): la migración `caso_0030_ia_capacidad` (`ia_sesiones.capacidad`).

Oráculos a mano: columna aditiva `capacidad` `VARCHAR(20)` `NOT NULL` con `'armar'` por omisión en
`ia_sesiones` de la base del caso; las sesiones de antes leen `armar` sin perder nada; una fila
nueva escrita sin la columna también lee `armar`; la migrada es la del registro
(`asistente.registro.METADATA_IA`); bajar quita solo la columna, conserva las sesiones y se puede
volver a subir.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine

from asistente.registro import crear_esquema_ia
from migraciones.comun import instantanea_esquema
from operacion.base_datos import Destino, aplicar_revisiones, deshacer_revisiones, leer_estado

REVISION = "caso_0030_ia_capacidad"
ANTERIOR = "caso_0029_indices_fk_nucleo"
TABLA = "ia_sesiones"
SESION_VIEJA = (
    "INSERT INTO ia_sesiones (proyecto, version_partida, proveedor, modelo_pedido, pedido, topes, "
    "inicio, motivo_fin) VALUES ('OF', '001', 'claude', 'claude-opus-5-5', 'Bano de 2,4 x 1,5 m', "
    "'{}', '2026-10-11 09:00:00', 'terminar')"
)


def _columnas(ruta: Path) -> dict[str, tuple[str, bool, str | None]]:
    """Nombre → (tipo, anulable, valor por omisión) de `ia_sesiones`."""
    with closing(sqlite3.connect(ruta)) as conexion:
        filas = conexion.execute(f"PRAGMA table_info({TABLA})").fetchall()
    return {f[1]: (f[2], not f[3], f[4]) for f in filas}


def _sesiones(ruta: Path, columnas: str) -> list[tuple]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return conexion.execute(f"SELECT {columnas} FROM {TABLA} ORDER BY id").fetchall()


def _ejecutar(ruta: Path, sentencia: str) -> None:
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute(sentencia)
        conexion.commit()


def _instantanea(ruta: Path) -> dict:
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        with motor.connect() as conexion:
            return instantanea_esquema(conexion)
    finally:
        motor.dispose()


def test_la_cabeza_del_caso_es_esta_revision() -> None:
    from operacion.base_datos import _guion

    guion = _guion(Destino.CASO)
    assert guion.get_heads() == [REVISION]
    assert guion.get_revision(REVISION).down_revision == ANTERIOR


def test_subir_agrega_la_columna_obligatoria_con_armar_por_omision(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    assert "capacidad" not in _columnas(ruta)
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert leer_estado(ruta).revision == REVISION
    assert _columnas(ruta)["capacidad"] == ("VARCHAR(20)", False, "'armar'")


def test_las_sesiones_de_antes_leen_armar_y_no_pierden_nada(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    _ejecutar(ruta, SESION_VIEJA)
    antes = _sesiones(ruta, "id, proyecto, pedido, inicio, motivo_fin")
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _sesiones(ruta, "id, proyecto, pedido, inicio, motivo_fin") == antes
    assert _sesiones(ruta, "capacidad") == [("armar",)]


def test_una_sesion_escrita_sin_la_columna_despues_de_subir_lee_armar(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    _ejecutar(ruta, SESION_VIEJA)
    assert _sesiones(ruta, "capacidad") == [("armar",)]


def test_la_migrada_es_la_del_registro(tmp_path: Path) -> None:
    migrada = tmp_path / "migrada.db"
    aplicar_revisiones(migrada, Destino.CASO, REVISION)
    creada = tmp_path / "creada.db"
    motor = create_engine(f"sqlite:///{creada.as_posix()}")
    try:
        crear_esquema_ia(motor)
    finally:
        motor.dispose()
    assert _instantanea(migrada)[TABLA] == _instantanea(creada)[TABLA]
    assert _columnas(migrada)["capacidad"] == _columnas(creada)["capacidad"]


def test_bajar_quita_solo_la_columna_conserva_las_sesiones_y_vuelve_a_subir(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    _ejecutar(ruta, SESION_VIEJA)
    columnas_antes = _columnas(ruta)
    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)
    assert leer_estado(ruta).revision == ANTERIOR
    sin_capacidad = {k: v for k, v in columnas_antes.items() if k != "capacidad"}
    assert _columnas(ruta) == sin_capacidad
    assert _sesiones(ruta, "id, proyecto, motivo_fin") == [(1, "OF", "terminar")]
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _columnas(ruta) == columnas_antes
    assert _sesiones(ruta, "capacidad") == [("armar",)]
