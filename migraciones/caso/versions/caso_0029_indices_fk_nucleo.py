"""AUD-E2, parte 1 (H07, 2026-12-06): índices de las claves foráneas de `core/models`.

SQLite no indexa solo las claves foráneas: sin índice, cada lectura por proyecto o por versión, y
cada borrado del padre, recorre la tabla hija entera. Las 42 claves de `core/models` que no tenían un
índice que empezara por ellas lo ganan aquí, de un solo campo y con el nombre que da `index=True`
(`ix_<tabla>_<columna>`). Es la regla de `caso_0026_indices_fk` (R12, tarea 23 de D-1), que indexó las
tablas de caso fuera del núcleo; esta revisión no repite ninguno de los suyos.

Solo estructura: ninguna fila cambia. Un índice que ya existe con su nombre se adopta sin duplicarlo
(una base creada con el modelo ya los trae; la revisión base `caso_0001` la acepta porque un índice
que no es único no cambia la forma de la tabla). La lista se copia aquí en vez de derivarla del
modelo: una revisión queda fija en el tiempo.

Cuelga de `caso_0028_evidencia_sin_cascada`. Bajar (`downgrade`) quita los índices de esta lista
que haya, salta el que falte y no toca datos ni otros índices.
"""

import sqlalchemy as sa
from alembic import op

revision = "caso_0029_indices_fk_nucleo"
down_revision = "caso_0028_evidencia_sin_cascada"
branch_labels = None
depends_on = None

#: (tabla, columna) de cada clave foránea indexada aquí; el índice es `ix_<tabla>_<columna>`.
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


def _existentes(inspector: sa.Inspector, tabla: str) -> set[str]:
    if tabla not in inspector.get_table_names():
        return set()
    return {i["name"] for i in inspector.get_indexes(tabla)}


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tablas = set(inspector.get_table_names())
    for tabla, columna in CLAVES:
        nombre = f"ix_{tabla}_{columna}"
        if tabla in tablas and nombre not in _existentes(inspector, tabla):
            op.create_index(nombre, tabla, [columna])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for tabla, columna in CLAVES:
        nombre = f"ix_{tabla}_{columna}"
        if nombre in _existentes(inspector, tabla):
            op.drop_index(nombre, table_name=tabla)
