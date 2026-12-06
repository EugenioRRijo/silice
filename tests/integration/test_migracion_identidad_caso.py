"""`caso_0027_identidad_caso`: la identidad de cada caso (R7, H11; tarea 25 de D-1, 2026-12-06).

Oráculos a mano: la tabla `caso_identidad` tiene `id` (clave primaria, solo el 1) e `identificador`
(32 cifras hexadecimales en minúscula, escritas aquí como expresión regular). Subir sobre una base
en `caso_0026` escribe una sola fila; correrla de nuevo, o sobre una base que ya trae la fila, no la
cambia; una tabla vacía (hecha con `create_all`) recibe la suya. Los `CHECK` rechazan una segunda
fila y un identificador mal formado. Bajar quita solo la tabla, salta la que falte, y al volver a
subir nace otra identidad. FICTICIO.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from migraciones.comun import instantanea_esquema
from operacion.base_datos import Destino, aplicar_revisiones, deshacer_revisiones, leer_estado

REVISION = "caso_0027_identidad_caso"
ANTERIOR = "caso_0026_indices_fk"
TABLA = "caso_identidad"
IDENTIFICADOR = re.compile(r"[0-9a-f]{32}")
UNO = "0123456789abcdef0123456789abcdef"
MAL_FORMADOS = [
    "0123456789ABCDEF0123456789ABCDEF",  # mayúsculas
    "0123456789abcdef0123456789abcde",  # 31 cifras
    "0123456789abcdef0123456789abcdef0",  # 33 cifras
    "0123456789abcdef0123456789abcdeg",  # una letra que no es hexadecimal
]


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def _tablas(ruta: Path) -> set[str]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return {f[0] for f in conexion.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _filas(ruta: Path) -> list[tuple[int, str]]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return conexion.execute(f"SELECT id, identificador FROM {TABLA} ORDER BY id").fetchall()


def _identidad(ruta: Path) -> str:
    [(uno, identificador)] = _filas(ruta)
    assert uno == 1
    assert IDENTIFICADOR.fullmatch(identificador), identificador
    return identificador


def _volver_a_la_anterior_sin_bajar(ruta: Path) -> None:
    """Lo que deja un corte después de crear la tabla: la versión anterior y la tabla ya escrita."""
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("UPDATE alembic_version SET version_num = ?", (ANTERIOR,))
        conexion.commit()


def _con_la_tabla_del_modelo(ruta: Path) -> None:
    from seguridad.membresia import METADATA_IDENTIDAD_CASO

    motor = create_engine(_url(ruta))
    try:
        METADATA_IDENTIDAD_CASO.create_all(motor)
    finally:
        motor.dispose()


def _instantanea(ruta: Path) -> dict:
    motor = create_engine(_url(ruta))
    try:
        with motor.connect() as conexion:
            return instantanea_esquema(conexion)
    finally:
        motor.dispose()


def test_la_revision_cuelga_de_la_cabeza_anterior() -> None:
    from operacion.base_datos import _guion

    guion = _guion(Destino.CASO)
    assert len(guion.get_heads()) == 1
    assert guion.get_revision(REVISION).down_revision == ANTERIOR


def test_subir_escribe_una_sola_identidad_de_32_cifras_hexadecimales(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    assert TABLA not in _tablas(ruta)
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert leer_estado(ruta).revision == REVISION
    _identidad(ruta)


def test_dos_casos_nacen_con_identidades_distintas(tmp_path: Path) -> None:
    norte, sur = tmp_path / "norte.db", tmp_path / "sur.db"
    aplicar_revisiones(norte, Destino.CASO, REVISION)
    aplicar_revisiones(sur, Destino.CASO, REVISION)
    assert _identidad(norte) != _identidad(sur)


def test_correrla_de_nuevo_no_cambia_la_identidad(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    antes = _identidad(ruta)
    _volver_a_la_anterior_sin_bajar(ruta)
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _filas(ruta) == [(1, antes)]


def test_una_base_que_ya_trae_la_tabla_con_su_fila_la_conserva(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    _con_la_tabla_del_modelo(ruta)
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute(f"INSERT INTO {TABLA} (id, identificador) VALUES (1, ?)", (UNO,))
        conexion.commit()
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _filas(ruta) == [(1, UNO)]


def test_una_tabla_vacia_hecha_con_create_all_recibe_su_identidad(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    _con_la_tabla_del_modelo(ruta)
    assert _filas(ruta) == []
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    _identidad(ruta)


def test_el_check_rechaza_una_segunda_fila(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    with closing(sqlite3.connect(ruta)) as conexion:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conexion.execute(f"INSERT INTO {TABLA} (id, identificador) VALUES (2, ?)", (UNO,))


@pytest.mark.parametrize("mal_formado", MAL_FORMADOS)
def test_el_check_rechaza_un_identificador_mal_formado(tmp_path: Path, mal_formado: str) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    with closing(sqlite3.connect(ruta)) as conexion:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conexion.execute(f"UPDATE {TABLA} SET identificador = ? WHERE id = 1", (mal_formado,))


def test_la_migrada_es_la_del_modelo(tmp_path: Path) -> None:
    migrada = tmp_path / "migrada.db"
    aplicar_revisiones(migrada, Destino.CASO, REVISION)
    creada = tmp_path / "creada.db"
    _con_la_tabla_del_modelo(creada)
    assert _instantanea(migrada)[TABLA] == _instantanea(creada)[TABLA]


def test_subir_bajar_y_subir_quita_solo_la_tabla_y_nace_otra_identidad(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    primera = _identidad(ruta)
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute(
            "INSERT INTO entrega_de_obra (proyecto_codigo, fecha_entrega, actualizada, "
            "actualizada_por) VALUES ('1', '2026-12-15', '2026-12-06 09:00:00', 'Ana <ana>')"
        )
        conexion.commit()
    antes = _tablas(ruta) - {TABLA}

    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)

    assert leer_estado(ruta).revision == ANTERIOR
    assert _tablas(ruta) == antes
    with closing(sqlite3.connect(ruta)) as conexion:
        assert conexion.execute("SELECT proyecto_codigo FROM entrega_de_obra").fetchall() == [
            ("1",)
        ]
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _identidad(ruta) != primera


def test_bajar_una_base_sin_la_tabla_no_falla(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute(f"DROP TABLE {TABLA}")
        conexion.commit()

    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)

    assert leer_estado(ruta).revision == ANTERIOR
    assert TABLA not in _tablas(ruta)
