"""AUD-E2, parte 1 (H07): `caso_0029_indices_fk_nucleo` indexa las claves foráneas de `core/models`.

Oráculos a mano: las 42 claves foráneas de `core/models` que no tenían un índice que empezara por
ellas (listadas aquí, no derivadas del modelo ni de la revisión), cada una con el índice de un solo
campo que da `index=True` (`ix_<tabla>_<columna>`). Subir crea los 42 y no cambia filas; bajar los
quita y deja los datos y los índices de antes; se puede volver a subir. Una base que ya trae alguno
(creada con el modelo) lo adopta sin duplicarlo; bajar salta el que falte. FICTICIO.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine

from core import models
from core.catalog import abrir_sesion, crear_motor
from operacion.base_datos import Destino, aplicar_revisiones, deshacer_revisiones, leer_estado
from tests.fixtures.canonico_minimo import sembrar_minimo

REVISION = "caso_0029_indices_fk_nucleo"
ANTERIOR = "caso_0028_evidencia_sin_cascada"
#: (tabla, columna) de cada clave foránea sin índice en `core/models` antes de AUD-E2.
CLAVES = (
    ("cambio_precio", "insumo_id"),
    ("cambio_precio", "lista_anterior_id"),
    ("cita_valuacion", "valuacion_id"),
    ("clausula_reajuste", "presupuesto_id"),
    ("componente_clausula", "clausula_id"),
    ("componente_clausula", "serie_id"),
    ("composicion_apu", "insumo_id"),
    ("costo_real", "valuacion_id"),
    ("cotizacion", "insumo_id"),
    ("decision_recuperacion", "linea_base_id"),
    ("decision_recuperacion", "version_resultante_id"),
    ("ejecucion", "proyecto_id"),
    ("ejecutado_periodo", "periodo_id"),
    ("estudio_reajuste", "clausula_id"),
    ("estudio_reajuste", "presupuesto_id"),
    ("hallazgo", "presupuesto_id"),
    ("incidencia_cambio", "cambio_id"),
    ("incidencia_cambio", "partida_id"),
    ("item_computo", "presupuesto_id"),
    ("linea_base_control", "presupuesto_id"),
    ("linea_composicion_version", "composicion_id"),
    ("linea_composicion_version", "insumo_id"),
    ("lista_empresa", "lista_base_id"),
    ("lista_empresa", "lista_referencia_id"),
    ("lista_precios_origen", "lista_base_id"),
    ("lista_precios_origen", "proyecto_id"),
    ("moneda_proyecto", "proyecto_id"),
    ("moneda_proyecto", "version_id"),
    ("partida_presupuestada", "item_computo_id"),
    ("partida_presupuestada", "partida_id"),
    ("partida_presupuestada", "presupuesto_id"),
    ("periodo_reajuste", "estudio_id"),
    ("periodo_reajuste", "version_comprobacion_id"),
    ("plan_version", "presupuesto_id"),
    ("precio_insumo", "insumo_id"),
    ("presupuesto", "lista_precios_id"),
    ("punto_curva", "presupuesto_id"),
    ("registro_cambio", "proyecto_id"),
    ("registro_cambio", "version_origen_id"),
    ("rendimiento", "ejecucion_id"),
    ("valor_indice", "importacion_id"),
    ("version_origen", "origen_id"),
)
INDICES = {f"ix_{tabla}_{columna}": (tabla, (columna,)) for tabla, columna in CLAVES}


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def _todos_los_indices(ruta: Path) -> dict[str, tuple[str, tuple[str, ...]]]:
    with closing(sqlite3.connect(ruta)) as c:
        filas = c.execute(
            "SELECT name, tbl_name FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"
        ).fetchall()
        return {
            nombre: (tabla, tuple(f[2] for f in c.execute(f"PRAGMA index_info({nombre})")))
            for nombre, tabla in filas
        }


def _indices(ruta: Path) -> dict[str, tuple[str, tuple[str, ...]]]:
    return {n: d for n, d in _todos_los_indices(ruta).items() if n in INDICES}


def _sembrar(ruta: Path) -> None:
    motor = crear_motor(_url(ruta))
    try:
        with abrir_sesion(motor) as sesion:
            sembrar_minimo(sesion)
            sesion.commit()
    finally:
        motor.dispose()


def _filas(ruta: Path) -> dict[str, int]:
    with closing(sqlite3.connect(ruta)) as c:
        return {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t, _ in CLAVES}


def test_son_las_42_claves_sin_indice() -> None:
    assert len(INDICES) == len(CLAVES) == 42


def test_la_revision_cuelga_de_la_cabeza_anterior() -> None:
    from operacion.base_datos import _guion

    guion = _guion(Destino.CASO)
    assert len(guion.get_heads()) == 1
    assert guion.get_revision(REVISION).down_revision == ANTERIOR


def test_subir_crea_los_42_indices(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    assert _indices(ruta) == {}

    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert leer_estado(ruta).revision == REVISION
    assert _indices(ruta) == INDICES


def test_subir_bajar_y_subir_conserva_las_filas_y_los_demas_indices(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    _sembrar(ruta)
    filas, antes = _filas(ruta), _todos_los_indices(ruta)
    assert filas["presupuesto"] == filas["item_computo"] == 1

    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    assert _filas(ruta) == filas
    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)

    assert leer_estado(ruta).revision == ANTERIOR
    assert _todos_los_indices(ruta) == antes
    assert _filas(ruta) == filas

    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert _indices(ruta) == INDICES
    assert _filas(ruta) == filas


def test_una_base_que_ya_trae_un_indice_del_modelo_lo_adopta_sin_duplicarlo(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR)
    motor = create_engine(_url(ruta))
    try:
        for indice in models.RegistroCambio.__table__.indexes:
            if indice.name == "ix_registro_cambio_proyecto_id":
                indice.create(motor)
    finally:
        motor.dispose()
    assert set(_indices(ruta)) == {"ix_registro_cambio_proyecto_id"}

    aplicar_revisiones(ruta, Destino.CASO, REVISION)

    assert _indices(ruta) == INDICES
    sobre_proyecto = [
        n for n, d in _todos_los_indices(ruta).items() if d == ("registro_cambio", ("proyecto_id",))
    ]
    assert sobre_proyecto == ["ix_registro_cambio_proyecto_id"]


def test_bajar_una_base_a_la_que_le_falta_un_indice_quita_los_demas(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    aplicar_revisiones(ruta, Destino.CASO, REVISION)
    with closing(sqlite3.connect(ruta)) as c:
        c.execute("DROP INDEX ix_hallazgo_presupuesto_id")
        c.commit()

    deshacer_revisiones(ruta, Destino.CASO, ANTERIOR)

    assert leer_estado(ruta).revision == ANTERIOR
    assert _indices(ruta) == {}
