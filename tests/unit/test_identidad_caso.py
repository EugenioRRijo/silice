"""La vida de la identidad de un caso en las órdenes de `operacion` (R7, H11; spec de membresía §5).

Oráculos a mano: la forma de un identificador (32 cifras hexadecimales en minúscula) escrita aquí
como expresión regular, y las tablas hechas a mano, sin los `CHECK`, con SQL literal. La identidad
que deja cada orden se lee con `sqlite3` (`tests.fixtures.membresia.identidad`), nunca con
`identidad_de`, que se prueba aparte: un lector roto no puede tapar una orden rota. Crear un caso
le da una identidad; subir y adoptar le dan siempre una nueva, también a un `.db` que ya trae otra
(aunque traiga dos filas), y adoptar no toca el original; renombrar y restaurar la conservan.
`identidad_de` da `None` sin archivo, sin la tabla o con la tabla vacía, y `BaseIlegible` con un
valor mal formado o con más de una fila. `renovar_identidad` deja una sola fila y la devuelve; sin
la tabla, o con un archivo que no es una base, falla con `MigracionFallida`. Que `_publicar` (crear,
subir y la demostración por la API) renueve la identidad se prueba en la fase 3 de la spec (§10,
(l)). FICTICIO.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from operacion import config, respaldo
from operacion.base_datos import (
    BaseIlegible,
    Destino,
    MigracionFallida,
    adoptar_base,
    aplicar_revisiones,
    crear_caso,
    identidad_de,
    renovar_identidad,
    respaldar_todo,
    restaurar_juego,
    subir_caso,
)
from tests.fixtures.membresia import identidad

IDENTIFICADOR = re.compile(r"[0-9a-f]{32}")
UNO = "0123456789abcdef0123456789abcdef"
OTRO = "fedcba9876543210fedcba9876543210"
SIN_IDENTIDAD = "caso_0026_indices_fk"  # la revisión anterior a `caso_0027_identidad_caso`


def _valida(ruta: Path) -> str:
    """La identidad guardada en `ruta`, leída con `sqlite3` (no con `identidad_de`, que se
    prueba aquí), y con la forma de un identificador."""
    identificador = identidad(ruta)
    assert identificador is not None and IDENTIFICADOR.fullmatch(identificador), identificador
    return identificador


def _filas(ruta: Path) -> list[tuple[int, str]]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return conexion.execute(
            "SELECT id, identificador FROM caso_identidad ORDER BY id"
        ).fetchall()


def _en_head_fuera_de_casos(tmp_path: Path, nombre: str = "origen.db") -> Path:
    ruta = tmp_path / "fuera" / nombre
    ruta.parent.mkdir(exist_ok=True)
    aplicar_revisiones(ruta, Destino.CASO)
    return ruta


def _identidad_a_mano(ruta: Path, *filas: tuple[int, str]) -> None:
    """Cambia la tabla por una hecha a mano, sin los `CHECK`, con esas filas."""
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("DROP TABLE IF EXISTS caso_identidad")
        conexion.execute("CREATE TABLE caso_identidad (id INTEGER, identificador VARCHAR(32))")
        conexion.executemany("INSERT INTO caso_identidad VALUES (?, ?)", filas)
        conexion.commit()


def _sin_la_tabla(ruta: Path) -> None:
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("DROP TABLE caso_identidad")
        conexion.commit()


# --- la vida de la identidad ------------------------------------------------------------------


def test_crear_un_caso_le_da_una_identidad() -> None:
    ruta = crear_caso("norte").ruta
    identificador = _valida(ruta)
    assert _filas(ruta) == [(1, identificador)]


def test_subir_dos_veces_el_mismo_archivo_da_dos_identidades_nuevas(tmp_path: Path) -> None:
    origen = _en_head_fuera_de_casos(tmp_path)
    del_archivo = _valida(origen)
    contenido = origen.read_bytes()

    primera = _valida(subir_caso("obra-a.db", contenido).ruta)
    segunda = _valida(subir_caso("obra-b.db", contenido).ruta)

    assert len({del_archivo, primera, segunda}) == 3


def test_subir_un_db_en_head_con_dos_filas_deja_una_sola_identidad_nueva(tmp_path: Path) -> None:
    origen = _en_head_fuera_de_casos(tmp_path)
    _identidad_a_mano(origen, (1, UNO), (2, OTRO))

    ruta = subir_caso("dos-filas.db", origen.read_bytes()).ruta

    [(uno, nueva)] = _filas(ruta)
    assert uno == 1 and IDENTIFICADOR.fullmatch(nueva) and nueva not in {UNO, OTRO}


def test_subir_un_db_en_head_sin_la_tabla_no_lo_deja_en_la_carpeta(tmp_path: Path) -> None:
    origen = _en_head_fuera_de_casos(tmp_path)
    _sin_la_tabla(origen)

    with pytest.raises(MigracionFallida):
        subir_caso("sin-tabla.db", origen.read_bytes())

    assert not (config.carpeta_casos() / "sin-tabla.db").exists()


def test_adoptar_da_una_identidad_nueva_y_no_toca_el_original(tmp_path: Path) -> None:
    origen = _en_head_fuera_de_casos(tmp_path)
    del_original = _valida(origen)
    huella = respaldo.huella(origen)

    copia = adoptar_base(origen, "adoptada").ruta

    assert _valida(copia) != del_original
    assert respaldo.huella(origen) == huella
    assert identidad(origen) == del_original


def test_adoptar_una_base_en_head_sin_la_tabla_no_deja_la_copia(tmp_path: Path) -> None:
    origen = _en_head_fuera_de_casos(tmp_path)
    _sin_la_tabla(origen)
    huella = respaldo.huella(origen)

    with pytest.raises(MigracionFallida):
        adoptar_base(origen, "sin-tabla")

    assert not (config.carpeta_casos() / "sin-tabla.db").exists()
    assert respaldo.huella(origen) == huella


def test_renombrar_y_restaurar_conservan_la_identidad() -> None:
    """Restaurar un juego después de renombrar el original deja dos gemelas (spec §5 y §8.3)."""
    norte = crear_caso("norte").ruta
    identificador = _valida(norte)
    juego = respaldar_todo()

    sur = norte.rename(norte.with_name("sur.db"))
    assert identidad(sur) == identificador

    restaurar_juego(juego, solo_caso="norte")
    assert identidad(norte) == identificador
    assert identidad(sur) == identificador


# --- identidad_de ---------------------------------------------------------------------------------


def test_sin_archivo_no_hay_identidad_y_no_lo_crea(tmp_path: Path) -> None:
    ruta = tmp_path / "no-existe.db"
    assert identidad_de(ruta) is None
    assert not ruta.exists()


def test_sin_la_tabla_no_hay_identidad(tmp_path: Path) -> None:
    ruta = tmp_path / "vieja.db"
    aplicar_revisiones(ruta, Destino.CASO, SIN_IDENTIDAD)
    assert identidad_de(ruta) is None


def test_con_la_tabla_vacia_hecha_con_create_all_no_hay_identidad(tmp_path: Path) -> None:
    from seguridad.membresia import METADATA_IDENTIDAD_CASO

    ruta = tmp_path / "vacia.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        METADATA_IDENTIDAD_CASO.create_all(motor)
    finally:
        motor.dispose()
    assert identidad_de(ruta) is None


def test_leer_la_identidad_no_escribe_en_el_archivo(tmp_path: Path) -> None:
    ruta = _en_head_fuera_de_casos(tmp_path)
    huella = respaldo.huella(ruta)
    leida = identidad_de(ruta)
    assert respaldo.huella(ruta) == huella
    assert leida == _valida(ruta)


@pytest.mark.parametrize("mal_formado", ["no-es-una-identidad", UNO.upper(), UNO[:-1]])
def test_un_identificador_mal_formado_es_ilegible(tmp_path: Path, mal_formado: str) -> None:
    ruta = _en_head_fuera_de_casos(tmp_path)
    _identidad_a_mano(ruta, (1, mal_formado))
    with pytest.raises(BaseIlegible):
        identidad_de(ruta)


def test_una_fila_que_no_es_la_1_es_ilegible(tmp_path: Path) -> None:
    """Falla cerrada (M3): con filas y ninguna con `id` = 1 (solo sale a mano, sin los `CHECK`),
    la carpeta no queda abierta como si no tuviera identidad."""
    ruta = _en_head_fuera_de_casos(tmp_path)
    _identidad_a_mano(ruta, (2, UNO))
    with pytest.raises(BaseIlegible):
        identidad_de(ruta)


def test_mas_de_una_fila_es_ilegible(tmp_path: Path) -> None:
    ruta = _en_head_fuera_de_casos(tmp_path)
    _identidad_a_mano(ruta, (1, UNO), (2, OTRO))
    with pytest.raises(BaseIlegible):
        identidad_de(ruta)


# --- renovar_identidad ----------------------------------------------------------------------------


def test_renovar_deja_una_sola_fila_nueva_y_la_devuelve(tmp_path: Path) -> None:
    ruta = _en_head_fuera_de_casos(tmp_path)
    vieja = _valida(ruta)

    nueva = renovar_identidad(ruta)

    assert nueva != vieja
    assert _filas(ruta) == [(1, nueva)]
    assert identidad_de(ruta) == nueva


def test_renovar_sin_la_tabla_falla(tmp_path: Path) -> None:
    ruta = tmp_path / "vieja.db"
    aplicar_revisiones(ruta, Destino.CASO, SIN_IDENTIDAD)
    with pytest.raises(MigracionFallida):
        renovar_identidad(ruta)


def test_renovar_un_archivo_que_no_es_una_base_falla(tmp_path: Path) -> None:
    ruta = tmp_path / "notas.db"
    ruta.write_bytes(b"esto no es una base de SQLite, aunque lo parezca por el nombre")
    with pytest.raises(MigracionFallida):
        renovar_identidad(ruta)
