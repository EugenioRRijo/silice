"""T3 de la capacidad A (RF-231, 2026-12-12): `ia_sesiones.capacidad`, la marca de cada sesión de IA.

Columna aditiva de `asistente.registro` (`CapacidadIA`): `VARCHAR(20)`, `NOT NULL` y `'armar'` por
omisión, así que las sesiones de antes, todas de «armar con IA», leen `armar` sin reescribir nada.
Ninguna otra tabla ni fila cambia. La especificación de A la llamaba `caso_0025_ia_capacidad`; ese
número ya lo usaba `caso_0025_entrega_de_obra`, y la cabeza era `caso_0029_indices_fk_nucleo`.

Cuelga de `caso_0029_indices_fk_nucleo`.

Cuidado al bajar (`downgrade`): quita la columna y con ella la capacidad de cada sesión registrada,
y al volver a subir todas leen `armar`. Quien baje debe tener el respaldo previo que `preparar_base`
deja antes de migrar.
"""

import sqlalchemy as sa
from alembic import op

revision = "caso_0030_ia_capacidad"
down_revision = "caso_0029_indices_fk_nucleo"
branch_labels = None
depends_on = None

TABLA = "ia_sesiones"
COLUMNA = "capacidad"


def _existe() -> bool:
    columnas = sa.inspect(op.get_bind()).get_columns(TABLA)
    return any(columna["name"] == COLUMNA for columna in columnas)


def upgrade() -> None:
    if not _existe():
        op.add_column(
            TABLA,
            sa.Column(COLUMNA, sa.String(20), nullable=False, server_default="armar"),
        )


def downgrade() -> None:
    if _existe():
        with op.batch_alter_table(TABLA) as tabla:
            tabla.drop_column(COLUMNA)
