"""T2 de la capacidad B (2026-12-14): el registro `ia_*` del asistente también en `instalacion.db`.

La revisión del sentido de un libro no tiene caso: corre en memoria y su historial vive en la
instalación (especificación de B, §3.4). Por eso B guarda su registro aquí, con **el mismo**
`asistente.registro.METADATA_IA` que el caso y sin tabla nueva: las cuatro tablas de
`caso_0007_s4_asistente`, con la columna `capacidad` de `caso_0030_ia_capacidad` ya incluida (al
final, donde la deja el caso) y los índices de las claves foráneas de `caso_0026_indices_fk`. Una
prueba compara el esquema de `ia_*` del caso y de la instalación columna por columna.

La especificación la llamaba `ins_0013_ia` sobre `ins_0012_conteo_anulado`; la cabeza real de la
instalación (Alembic) era `ins_0019_indices_fk`, de la que cuelga.

Tablas aditivas: nada existente cambia, y una base que ya las trae (creada con `create_all`) se
adopta sin duplicarlas. El respaldo previo lo hace `operacion.base_datos` antes de cualquier
revisión. Bajar (`downgrade`) borra las cuatro tablas y con ellas el registro de las revisiones de
sentido: quien baje debe tener ese respaldo.
"""

import sqlalchemy as sa
from alembic import op

revision = "ins_0020_ia"
down_revision = "ins_0019_indices_fk"
branch_labels = None
depends_on = None

TABLAS = ("ia_sesiones", "ia_turnos", "ia_llamadas", "ia_propuestas")
#: Las claves foráneas a `ia_sesiones`, con el nombre que les da el modelo (`index=True`).
INDICES = tuple((f"ix_{tabla}_sesion_id", tabla) for tabla in TABLAS[1:])


def _tablas() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _indices(tabla: str) -> set[str]:
    return {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(tabla) if i.get("name")}


def _sesion_id() -> sa.Column:
    return sa.Column("sesion_id", sa.Integer, sa.ForeignKey("ia_sesiones.id"), nullable=False)


def _crear(tabla: str) -> None:
    if tabla == "ia_sesiones":
        op.create_table(
            tabla,
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            sa.Column("proyecto", sa.String(120), nullable=False),
            sa.Column("version_partida", sa.String(20), nullable=False),
            sa.Column("version_guardada", sa.String(20)),
            sa.Column("proveedor", sa.String(40), nullable=False),
            sa.Column("modelo_pedido", sa.String(80), nullable=False),
            sa.Column("pedido", sa.Text, nullable=False),
            sa.Column("topes", sa.Text, nullable=False),
            sa.Column("inicio", sa.DateTime, nullable=False),
            sa.Column("fin", sa.DateTime),
            sa.Column("motivo_fin", sa.String(40)),
            sa.Column("capacidad", sa.String(20), nullable=False, server_default="armar"),
        )
    elif tabla == "ia_turnos":
        op.create_table(
            tabla,
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            _sesion_id(),
            sa.Column("orden", sa.Integer, nullable=False),
            sa.Column("modelo_respondio", sa.String(80), nullable=False),
            sa.Column("fin", sa.String(20), nullable=False),
            sa.Column("entrada", sa.Integer, nullable=False),
            sa.Column("salida", sa.Integer, nullable=False),
            sa.Column("cache_lectura", sa.Integer, nullable=False),
            sa.Column("cache_escritura", sa.Integer, nullable=False),
            sa.Column("costo", sa.String(40), nullable=False),
            sa.Column("texto", sa.Text, nullable=False),
        )
    elif tabla == "ia_llamadas":
        op.create_table(
            tabla,
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            _sesion_id(),
            sa.Column("turno", sa.Integer, nullable=False),
            sa.Column("herramienta", sa.String(40), nullable=False),
            sa.Column("argumentos", sa.Text, nullable=False),
            sa.Column("resultado", sa.String(40), nullable=False),
            sa.Column("motivo", sa.Text, nullable=False),
            sa.Column("respuesta", sa.Text),
        )
    else:
        op.create_table(
            tabla,
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            _sesion_id(),
            sa.Column("propuesta", sa.String(20), nullable=False),
            sa.Column("tipo", sa.String(20), nullable=False),
            sa.Column("estado", sa.String(20), nullable=False),
            sa.Column("citas", sa.Text, nullable=False),
            sa.Column("supuestos", sa.Text, nullable=False),
            sa.Column("filas", sa.Text, nullable=False),
            sa.Column("decidida_por", sa.String(80)),
            sa.Column("decidida_en", sa.DateTime),
        )


def upgrade() -> None:
    existentes = _tablas()
    for tabla in TABLAS:
        if tabla not in existentes:
            _crear(tabla)
    for nombre, tabla in INDICES:
        if nombre not in _indices(tabla):
            op.create_index(nombre, tabla, ["sesion_id"])


def downgrade() -> None:
    existentes = _tablas()
    for tabla in reversed(TABLAS):
        if tabla in existentes:
            op.drop_table(tabla)
