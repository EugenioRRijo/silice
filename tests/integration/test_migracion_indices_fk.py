"""R12 (H07): `ins_0019_indices_fk` indexa las claves foráneas de la instalación.

Oráculos a mano. Hoy faltan tres: `solicitud_cuenta.resuelta_por_id`, `sesion.usuario_id` y
`evento_acceso.usuario_id` (las demás ya tienen índice, clave primaria o restricción única que
empieza por la foránea). Subir crea los tres y no cambia filas; bajar quita solo esos y salta el
que falte; se puede volver a subir. Una base que ya trae un índice lo adopta sin duplicarlo. Una
base migrada indexa toda clave foránea, igual que el modelo. FICTICIO.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine

from migraciones.comun import instantanea_esquema
from migraciones.metadatos import METADATAS_INSTALACION
from operacion.base_datos import (
    Destino,
    aplicar_revisiones,
    deshacer_revisiones,
    leer_estado,
    revision_head,
)

REVISION = "ins_0019_indices_fk"
ANTERIOR = "ins_0018_miembro_caso"
INDICES = {
    "ix_solicitud_cuenta_resuelta_por_id": ("solicitud_cuenta", "resuelta_por_id"),
    "ix_sesion_usuario_id": ("sesion", "usuario_id"),
    "ix_evento_acceso_usuario_id": ("evento_acceso", "usuario_id"),
}
CUENTA = (
    "INSERT INTO usuario (login, nombre, huella_clave, roles, activo, debe_cambiar_clave, "
    "restablecida_por_admin, creado, creado_por) VALUES ('arma1', 'Persona de prueba', 'h', "
    "'arma', 1, 0, 0, '2026-12-06 08:00:00', 'admin')"
)


def _presentes(ruta: Path) -> dict[str, tuple[str, str]]:
    """Los índices de INDICES que hay: nombre -> (tabla, columnas)."""
    with closing(sqlite3.connect(ruta)) as c:
        filas = c.execute("SELECT name, tbl_name FROM sqlite_master WHERE type='index'").fetchall()
        return {
            n: (t, ",".join(f[2] for f in c.execute(f"PRAGMA index_info({n})")))
            for n, t in filas
            if n in INDICES
        }


def _indices_sobre(ruta: Path, tabla: str, columna: str) -> list[str]:
    with closing(sqlite3.connect(ruta)) as c:
        nombres = [f[1] for f in c.execute(f"PRAGMA index_list({tabla})")]
        return [
            n for n in nombres if [f[2] for f in c.execute(f"PRAGMA index_info({n})")] == [columna]
        ]


def _foraneas_sin_indice(ruta: Path) -> list[str]:
    faltan: list[str] = []
    with closing(sqlite3.connect(ruta)) as c:
        tablas = [n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for tabla in tablas:
            if tabla.startswith("sqlite_") or tabla == "alembic_version":
                continue
            primeras = {
                [f[2] for f in c.execute(f"PRAGMA index_info({i[1]})")][0]
                for i in c.execute(f"PRAGMA index_list({tabla})")
            }
            clave = sorted(
                (f for f in c.execute(f"PRAGMA table_info({tabla})") if f[5]), key=lambda f: f[5]
            )
            if clave:
                primeras.add(clave[0][1])
            faltan += [
                f"{tabla}.{f[3]}"
                for f in c.execute(f"PRAGMA foreign_key_list({tabla})")
                if f[3] not in primeras
            ]
    return sorted(faltan)


def _instantanea(ruta: Path, *, crear_con_modelo: bool = False) -> dict:
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        if crear_con_modelo:
            for metadata in METADATAS_INSTALACION:
                metadata.create_all(motor)
        with motor.connect() as conexion:
            return instantanea_esquema(conexion)
    finally:
        motor.dispose()


def test_la_cabeza_de_la_instalacion_cuelga_de_la_anterior() -> None:
    from operacion.base_datos import _guion

    assert _guion(Destino.INSTALACION).get_revision(REVISION).down_revision == ANTERIOR
    # de ella cuelga la del registro de IA de la capacidad B, que es la cabeza
    assert _guion(Destino.INSTALACION).get_revision("ins_0020_ia").down_revision == REVISION
    assert revision_head(Destino.INSTALACION) == "ins_0020_ia"


def test_subir_crea_los_tres_indices_y_deja_las_filas(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    with closing(sqlite3.connect(ruta)) as c:
        c.execute(CUENTA)
        c.commit()
    assert _presentes(ruta) == {}
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    assert leer_estado(ruta).revision == REVISION
    assert _presentes(ruta) == INDICES
    with closing(sqlite3.connect(ruta)) as c:
        assert c.execute("SELECT count(*) FROM usuario").fetchone() == (1,)


def test_una_base_migrada_indexa_toda_clave_foranea(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, revision_head(Destino.INSTALACION))
    assert _foraneas_sin_indice(ruta) == []


def test_la_migrada_es_la_del_modelo(tmp_path: Path) -> None:
    migrada = _instantanea(_con_revision(tmp_path / "migrada.db"))
    creada = _instantanea(tmp_path / "creada.db", crear_con_modelo=True)
    for tabla, _columna in INDICES.values():
        assert migrada[tabla] == creada[tabla]


def _con_revision(ruta: Path) -> Path:
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    return ruta


def test_subir_bajar_subir(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    deshacer_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    assert leer_estado(ruta).revision == ANTERIOR
    assert _presentes(ruta) == {}
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    assert _presentes(ruta) == INDICES


def test_una_base_que_ya_trae_un_indice_lo_adopta_sin_duplicarlo(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    with closing(sqlite3.connect(ruta)) as c:
        c.execute("CREATE INDEX ix_sesion_usuario_id ON sesion (usuario_id)")
        c.commit()
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    assert _presentes(ruta) == INDICES
    assert _indices_sobre(ruta, "sesion", "usuario_id") == ["ix_sesion_usuario_id"]


def test_bajar_una_base_a_la_que_le_falta_un_indice_quita_los_demas(tmp_path: Path) -> None:
    ruta = tmp_path / "instalacion.db"
    aplicar_revisiones(ruta, Destino.INSTALACION, REVISION)
    with closing(sqlite3.connect(ruta)) as c:
        c.execute("DROP INDEX ix_sesion_usuario_id")
        c.commit()
    deshacer_revisiones(ruta, Destino.INSTALACION, ANTERIOR)
    assert leer_estado(ruta).revision == ANTERIOR
    assert _presentes(ruta) == {}
