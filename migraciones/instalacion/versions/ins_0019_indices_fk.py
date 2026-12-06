"""R12 (H07, 2026-12-06): índices de las claves foráneas de `instalacion.db`.

SQLite no indexa solo las claves foráneas. Faltaban tres: `solicitud_cuenta.resuelta_por_id`,
`sesion.usuario_id` y `evento_acceso.usuario_id` (las demás tienen índice, clave primaria o
restricción única que empieza por la foránea). Los mismos índices están declarados en
`seguridad/modelo.py`, así que una base nueva y una migrada quedan iguales. Es el par de
`caso_0026_indices_fk`, que hizo lo propio con las bases de caso fuera de `core/`.

Solo estructura: ninguna fila cambia. Un índice que ya existe se adopta sin duplicarlo. Cuelga de
`ins_0018_miembro_caso`. Bajar (`downgrade`) quita los índices que haya, salta el que falte y no
toca datos.
"""

import sqlalchemy as sa
from alembic import op

revision = "ins_0019_indices_fk"
down_revision = "ins_0018_miembro_caso"
branch_labels = None
depends_on = None

INDICES = (
    ("ix_solicitud_cuenta_resuelta_por_id", "solicitud_cuenta", "resuelta_por_id"),
    ("ix_sesion_usuario_id", "sesion", "usuario_id"),
    ("ix_evento_acceso_usuario_id", "evento_acceso", "usuario_id"),
)


def _existentes(tabla: str) -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if tabla not in inspector.get_table_names():
        return set()
    return {i["name"] for i in inspector.get_indexes(tabla)}


def upgrade() -> None:
    for nombre, tabla, columna in INDICES:
        if tabla in sa.inspect(op.get_bind()).get_table_names() and nombre not in _existentes(
            tabla
        ):
            op.create_index(nombre, tabla, [columna])


def downgrade() -> None:
    for nombre, tabla, _columna in INDICES:
        if nombre in _existentes(tabla):
            op.drop_index(nombre, table_name=tabla)
