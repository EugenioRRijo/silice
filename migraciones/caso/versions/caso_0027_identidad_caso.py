"""R7 (H11), tarea 25 del plan D-1 (2026-12-06): `caso_identidad`, la identidad de cada caso.

Cada caso guarda su propio identificador dentro de su `.db` (decisión 1 de Eugenio, 2026-12-05):
así `caso_miembro`, en `instalacion.db`, puede nombrar un caso aunque su archivo se mueva o se
renombre. Tabla de `seguridad/membresia.py` (`METADATA_IDENTIDAD_CASO`) con una sola fila (`id` = 1)
y un `identificador` de 32 cifras hexadecimales en minúscula (`secrets.token_hex(16)`, 128 bits al
azar). Los dos `CHECK` hacen imposible una segunda fila o un identificador con otra forma. El texto
del segundo se copia aquí de `seguridad/modelo.py` en vez de importarlo: una revisión queda fija en
el tiempo.

Subir crea la tabla si no existe y, si no tiene fila, escribe una. Correrla dos veces, o sobre una
base que ya trae la tabla con su fila, deja la misma; una tabla vacía (creada con `create_all`)
recibe la suya. Esquema y dato van en la misma revisión porque es una sola fila en una base local
que se migra sobre una copia de trabajo (`operacion.base_datos._migrar`): no hay bloqueo que cuidar.

Cuelga de `caso_0026_indices_fk`.

Cuidado al bajar (`downgrade`): borra la tabla, si existe, y con ella la identidad. Al volver a
subir nace otra, y los miembros de la anterior quedan huérfanos en la instalación: la carpeta queda
abierta. Quien baje debe tener el respaldo previo que `preparar_base` deja antes de migrar
(DA-S5-6: la bajada nunca se ofrece al usuario).
"""

import secrets

import sqlalchemy as sa
from alembic import op

revision = "caso_0027_identidad_caso"
down_revision = "caso_0026_indices_fk"
branch_labels = None
depends_on = None

TABLA = "caso_identidad"
#: Copia fija de `seguridad.modelo.check_identificador_caso("identificador")`.
FORMATO = "length(identificador) = 32 AND identificador NOT GLOB '*[^0-9a-f]*'"


def _existe() -> bool:
    return TABLA in set(sa.inspect(op.get_bind()).get_table_names())


def _sin_fila() -> bool:
    return op.get_bind().execute(sa.text(f"SELECT 1 FROM {TABLA} LIMIT 1")).first() is None


def upgrade() -> None:
    if not _existe():
        op.create_table(
            TABLA,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("identificador", sa.String(32), nullable=False),
            sa.CheckConstraint("id = 1", name="ck_caso_identidad_unica"),
            sa.CheckConstraint(FORMATO, name="ck_caso_identidad_formato"),
        )
    if _sin_fila():
        op.get_bind().execute(
            sa.text(f"INSERT INTO {TABLA} (id, identificador) VALUES (1, :identificador)"),
            {"identificador": secrets.token_hex(16)},
        )


def downgrade() -> None:
    if _existe():
        op.drop_table(TABLA)
