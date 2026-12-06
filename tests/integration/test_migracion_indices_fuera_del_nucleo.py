"""R12 (H07): `caso_0026_indices_fk` indexa las claves foráneas de `ia_*` y `paq_dictamen`.

Oráculos a mano: subir crea los cuatro índices y no cambia filas; bajar los quita y deja los datos;
se puede volver a subir. Si `paq_dictamen` ya trae el índice del modelo (`paquete/modelo.py`),
subir lo adopta sin duplicarlo y crea los otros tres; bajar salta el índice que falte. Los `ia_*`
no se prueban adoptados: no pueden traer índice antes, porque `caso_0007` crea esas tablas sin
guarda y sin índices.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine

from operacion.base_datos import Destino, aplicar_revisiones, deshacer_revisiones, leer_estado
from paquete.modelo import paq_dictamen

REVISION = "caso_0026_indices_fk"
ANTERIOR = "caso_0025_entrega_de_obra"
INDICES = {
    "ix_ia_turnos_sesion_id": "ia_turnos",
    "ix_ia_llamadas_sesion_id": "ia_llamadas",
    "ix_ia_propuestas_sesion_id": "ia_propuestas",
    "ix_paq_dictamen_paquete_id": "paq_dictamen",
}


def _indices(ruta: Path) -> dict[str, str]:
    with closing(sqlite3.connect(ruta)) as c:
        filas = c.execute("SELECT name, tbl_name FROM sqlite_master WHERE type='index'").fetchall()
    return {n: t for n, t in filas if n in INDICES}


def _indices_sobre(ruta: Path, tabla: str, columna: str) -> list[str]:
    """Los índices de `tabla` cuya única columna es `columna`, con cualquier nombre."""
    with closing(sqlite3.connect(ruta)) as c:
        nombres = [fila[1] for fila in c.execute(f"PRAGMA index_list({tabla})")]
        return [
            n for n in nombres if [f[2] for f in c.execute(f"PRAGMA index_info({n})")] == [columna]
        ]


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def test_la_cabeza_del_caso_cuelga_de_la_anterior() -> None:
    from operacion.base_datos import _guion

    guion = _guion(Destino.CASO)
    assert len(guion.get_heads()) == 1
    assert guion.get_revision(REVISION).down_revision == ANTERIOR


def test_subir_crea_los_cuatro_indices(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    assert _indices(ruta) == {}
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert leer_estado(ruta).revision == REVISION
    assert _indices(ruta) == INDICES


def test_subir_bajar_subir_conserva_los_datos(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    with closing(sqlite3.connect(ruta)) as c:
        c.execute(
            "INSERT INTO paq_recibido (id, archivo, huella_archivo, paquete_id, destinatario, "
            "ruta, empresa_declarada, empresa_verificada, huella_clave, estado, proyecto, codigo, "
            "emitido, cadena, huellas_anexos, recibido_por, fecha) VALUES (1, 'a.zip', 'h', 'p', "
            "'d', 'r', 'e', 'e', 'k', 'ok', 'P', 'C', '2026-12-01 00:00:00', 'c', '', 'Ana', "
            "'2026-12-01 00:00:00')"
        )
        c.execute(
            "INSERT INTO paq_dictamen (paquete_id, huella_archivo, resultado, notas, usuario, "
            "fecha, estado_verificacion, revisor_armo) "
            "VALUES (1, 'h', 'conforme', '', 'Ana', '2026-12-01 00:00:00', 'ok', 0)"
        )
        c.commit()
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)
    assert _indices(ruta) == {}
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _indices(ruta) == INDICES
    with closing(sqlite3.connect(ruta)) as c:
        assert c.execute("SELECT paquete_id FROM paq_dictamen").fetchall() == [(1,)]


def test_una_base_que_ya_trae_el_indice_del_dictamen_lo_adopta_sin_duplicarlo(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    motor = create_engine(_url(ruta))
    try:
        for indice in paq_dictamen.indexes:
            indice.create(motor)
    finally:
        motor.dispose()
    assert _indices(ruta) == {"ix_paq_dictamen_paquete_id": "paq_dictamen"}

    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert leer_estado(ruta).revision == REVISION
    assert _indices(ruta) == INDICES
    assert _indices_sobre(ruta, "paq_dictamen", "paquete_id") == ["ix_paq_dictamen_paquete_id"]


def test_bajar_una_base_a_la_que_le_falta_un_indice_quita_los_demas(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    with closing(sqlite3.connect(ruta)) as c:
        c.execute("DROP INDEX ix_ia_turnos_sesion_id")
        c.commit()

    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)

    assert leer_estado(ruta).revision == ANTERIOR
    assert _indices(ruta) == {}
