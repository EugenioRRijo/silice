"""T2 de la capacidad B (especificación de B, §3.4): el registro `ia_*` también en `instalacion.db`.

La revisión de un libro no tiene caso (corre en memoria y su historial vive en `instalacion.db`),
así que B guarda su registro en la instalación con **el mismo** `METADATA_IA`, sin tabla nueva. La
especificación nombra la revisión `ins_0013_ia`; la cabeza real de la instalación era
`ins_0019_indices_fk` (lo dice Alembic), así que la revisión es `ins_0020_ia`.

Oráculos, sin el modelo: `PRAGMA table_info`, `index_list` y `foreign_key_list` de SQLite. Cada
tabla `ia_*` de una instalación migrada es igual, columna por columna, a la de un caso migrado
(nombre, tipo, obligatoriedad, valor por omisión y clave primaria, en el mismo orden), con los
mismos índices y las mismas claves foráneas. Si una cambia en un lado, la prueba se pone roja.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine, select

from asistente.registro import CapacidadIA, RegistroIA, crear_esquema_ia, ia_sesiones
from operacion.base_datos import Destino, aplicar_revisiones, deshacer_revisiones, leer_estado

REVISION = "ins_0020_ia"
ANTERIOR = "ins_0019_indices_fk"
TABLAS_IA = ("ia_sesiones", "ia_turnos", "ia_llamadas", "ia_propuestas")


def _forma(ruta: Path, tabla: str) -> dict[str, object]:
    """La forma de `tabla` según SQLite: columnas en orden, índices y claves foráneas."""
    with closing(sqlite3.connect(ruta)) as conexion:
        columnas = conexion.execute(f"PRAGMA table_info({tabla})").fetchall()
        indices = sorted(
            (nombre, unico, tuple(c[2] for c in conexion.execute(f"PRAGMA index_info({nombre})")))
            for _, nombre, unico, *_ in conexion.execute(f"PRAGMA index_list({tabla})")
        )
        foraneas = sorted(f[2:5] for f in conexion.execute(f"PRAGMA foreign_key_list({tabla})"))
    return {"columnas": columnas, "indices": indices, "foraneas": foraneas}


def _tablas(ruta: Path) -> set[str]:
    return set(leer_estado(ruta).tablas)


def test_la_cabeza_de_la_instalacion_es_esta_revision_y_cuelga_de_la_ultima() -> None:
    from operacion.base_datos import _guion

    guion = _guion(Destino.INSTALACION)
    assert guion.get_heads() == [REVISION]
    assert guion.get_revision(REVISION).down_revision == ANTERIOR


def test_subir_crea_las_cuatro_tablas_ia_con_la_capacidad(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    assert not _tablas(ruta) & set(TABLAS_IA)
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    assert leer_estado(ruta).revision == REVISION
    assert set(TABLAS_IA) <= _tablas(ruta)
    capacidad = [c for c in _forma(ruta, "ia_sesiones")["columnas"] if c[1] == "capacidad"]
    assert [c[2:5] for c in capacidad] == [("VARCHAR(20)", 1, "'armar'")]


def test_el_esquema_ia_es_igual_columna_por_columna_en_el_caso_y_en_la_instalacion(
    tmp_path: Path,
) -> None:
    caso = tmp_path / "caso.db"
    instalacion = tmp_path / "instalacion.db"
    aplicar_revisiones(caso, Destino.CASO)
    aplicar_revisiones(instalacion, Destino.INSTALACION)
    for tabla in TABLAS_IA:
        assert _forma(instalacion, tabla) == _forma(caso, tabla), tabla
    assert _forma(instalacion, "ia_turnos")["indices"] == [
        ("ix_ia_turnos_sesion_id", 0, ("sesion_id",))
    ]


def test_una_revision_de_sentido_queda_con_su_marca_en_la_instalacion(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION)
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        with motor.begin() as conexion:
            sesion = RegistroIA(conexion).iniciar(
                capacidad=CapacidadIA.SENTIDO,
                proyecto="libro:0123456789abcdef",
                version_partida="",
                proveedor="guionado",
                modelo="guion",
                pedido="revisar_sentido; instrucciones=1; vista=0",
                topes={"turnos": 2},
            )
        with motor.connect() as conexion:
            fila = conexion.execute(
                select(ia_sesiones.c.capacidad).where(ia_sesiones.c.id == sesion)
            ).one()
    finally:
        motor.dispose()
    assert fila.capacidad == "sentido"


def test_una_instalacion_que_ya_trae_las_tablas_ia_se_adopta_sin_duplicarlas(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        crear_esquema_ia(motor)
    finally:
        motor.dispose()
    antes = {tabla: _forma(ruta, tabla) for tabla in TABLAS_IA}
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    assert {tabla: _forma(ruta, tabla) for tabla in TABLAS_IA} == antes


def test_bajar_quita_solo_las_tablas_ia_y_vuelve_a_subir(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    sin_ia = _tablas(ruta)
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    deshacer_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    assert leer_estado(ruta).revision == ANTERIOR
    assert _tablas(ruta) == sin_ia
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    assert _tablas(ruta) == sin_ia | set(TABLAS_IA)
