"""R12 (H07, 2026-12-03): índices de las claves foráneas de las tablas de caso fuera de `core/`.

SQLite no indexa solo las claves foráneas. Indexa `ia_turnos.sesion_id`, `ia_llamadas.sesion_id`,
`ia_propuestas.sesion_id` y `paq_dictamen.paquete_id` (los demás ya tienen índice o llave única).
Los modelos de `core/models/` esperan el aval AUD-E2 y los índices de `instalacion.db` van aparte.
Solo estructura: ninguna fila cambia. Un índice que ya existe se adopta sin duplicarlo; solo le
puede pasar a `ix_paq_dictamen_paquete_id` (`caso_0009` adopta las tablas `paq_*` creadas con el
modelo), porque `caso_0007` crea las tablas `ia_*` sin guarda y sin índices.

Cuelga de `caso_0025_entrega_de_obra`. Bajar (`downgrade`) quita los índices que haya, salta el que
falte y no toca datos.
"""

import sqlalchemy as sa
from alembic import op

revision = "caso_0026_indices_fk"
down_revision = "caso_0025_entrega_de_obra"
branch_labels = None
depends_on = None

INDICES = (
    ("ix_ia_turnos_sesion_id", "ia_turnos", "sesion_id"),
    ("ix_ia_llamadas_sesion_id", "ia_llamadas", "sesion_id"),
    ("ix_ia_propuestas_sesion_id", "ia_propuestas", "sesion_id"),
    ("ix_paq_dictamen_paquete_id", "paq_dictamen", "paquete_id"),
)


def _existentes(tabla: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if tabla not in inspector.get_table_names():
        return set()
    return {i["name"] for i in inspector.get_indexes(tabla)}


def upgrade() -> None:
    for nombre, tabla, columna in INDICES:
        if tabla in sa.inspect(op.get_bind()).get_table_names() and nombre not in _existentes(tabla):
            op.create_index(nombre, tabla, [columna])


def downgrade() -> None:
    for nombre, tabla, _columna in INDICES:
        if nombre in _existentes(tabla):
            op.drop_index(nombre, table_name=tabla)
