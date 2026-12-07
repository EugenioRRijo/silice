"""R7 (H11), tarea 25 del plan D-1 (2026-12-06): `caso_miembro`, quién es miembro de cada caso.

Una fila por miembro: `caso_identificador` es la identidad del caso (`caso_identidad`, dentro de su
`.db`, revisión `caso_0027_identidad_caso`) y `usuario_id` la cuenta. La clave primaria
`(caso_identificador, usuario_id)` hace que una persona sea miembro una sola vez. El `CHECK` del
identificador copia el texto de `seguridad/modelo.py` (una revisión queda fija en el tiempo). La
clave foránea a `usuario.id` lleva nombre (`fk_caso_miembro_usuario_id`), como exige el modo por
lotes, y no lleva `ON DELETE`: las cuentas no se borran, se desactivan. No hay clave foránea al
caso, que vive en otro archivo. El índice `ix_caso_miembro_usuario_id` cumple la regla de R12
(H07): toda clave foránea con un índice que empieza por ella. Modelo: `MiembroCaso`.

No siembra filas (decisión 1 de Eugenio, 2026-12-05): tras migrar toda carpeta está abierta, como
antes. Una base que ya trae la tabla y el índice (creada con `create_all`) se adopta sin tocarla.

El respaldo previo lo hace `operacion.base_datos` antes de cualquier revisión.

`down_revision` es `ins_0017_clave_api_roles`, la cabeza de la instalación al escribirla.

Cuidado al bajar (`downgrade`): borra el índice y la tabla, si existen, y con ellos los miembros:
toda carpeta vuelve a quedar abierta (DA-S5-6: la bajada nunca se ofrece al usuario).
"""

import sqlalchemy as sa
from alembic import op

revision = "ins_0018_miembro_caso"
down_revision = "ins_0017_clave_api_roles"
branch_labels = None
depends_on = None

TABLA = "caso_miembro"
INDICE = "ix_caso_miembro_usuario_id"
#: Copia fija de `seguridad.modelo.check_identificador_caso("caso_identificador")`.
FORMATO = "length(caso_identificador) = 32 AND caso_identificador NOT GLOB '*[^0-9a-f]*'"


def _existe() -> bool:
    return TABLA in set(sa.inspect(op.get_bind()).get_table_names())


def _tiene_indice() -> bool:
    return _existe() and INDICE in {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(TABLA)}


def upgrade() -> None:
    if not _existe():
        op.create_table(
            TABLA,
            sa.Column("caso_identificador", sa.String(32), primary_key=True),
            sa.Column(
                "usuario_id",
                sa.Integer,
                sa.ForeignKey("usuario.id", name="fk_caso_miembro_usuario_id"),
                primary_key=True,
            ),
            sa.CheckConstraint(FORMATO, name="ck_caso_miembro_identificador"),
        )
    if not _tiene_indice():
        op.create_index(INDICE, TABLA, ["usuario_id"])


def downgrade() -> None:
    if _tiene_indice():
        op.drop_index(INDICE, table_name=TABLA)
    if _existe():
        op.drop_table(TABLA)
