"""R5 (H09), tarea 22 del plan D-1 (2026-12-17): `clave_api.roles`, el alcance de cada clave.

El alcance de una clave de API es un rol (o varios), guardado como los de una cuenta
(`"arma,revisa"`) y resuelto con la misma matriz de `seguridad/permisos.py`. Hasta aquí una clave
podía todo: las que ya existen reciben los tres roles, con los que toda acción está permitida, así
que pueden exactamente lo de hoy. El alcance no se edita: para acotar una clave que ya existe, el
administrador la revoca y crea otra con `roles` (el listado de claves muestra el de cada una; la
clave nueva trae otro secreto, que hay que poner en la herramienta que la usa). Columna aditiva
al final de `clave_api`, no nula, con ese valor por omisión. Una base que ya trae la columna
(creada con `create_all`) se adopta sin tocarla. Al bajar se quita la columna (DA-S5-6: la bajada
nunca se ofrece al usuario).

El respaldo previo lo hace `operacion.base_datos` antes de cualquier revisión.

`down_revision` es `ins_0016_solicitud_resuelta_por`, la cabeza de la instalación al escribirla.
"""

import sqlalchemy as sa
from alembic import op

revision = "ins_0017_clave_api_roles"
down_revision = "ins_0016_solicitud_resuelta_por"
branch_labels = None
depends_on = None

TABLA = "clave_api"
COLUMNA = "roles"
#: Los tres roles: lo que una clave podía antes de tener alcance.
TODOS = "arma,revisa,administrador"


def _tiene_columna() -> bool:
    return COLUMNA in {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLA)}


def upgrade() -> None:
    if _tiene_columna():
        return
    with op.batch_alter_table(TABLA) as lote:
        lote.add_column(sa.Column(COLUMNA, sa.String(60), nullable=False, server_default=TODOS))


def downgrade() -> None:
    if not _tiene_columna():
        return
    with op.batch_alter_table(TABLA, recreate="always") as lote:
        lote.drop_column(COLUMNA)
