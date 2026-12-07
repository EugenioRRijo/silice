"""AUD-E1 (H06, 2026-12-06): la evidencia forense no se borra en cascada.

`registro_cambio` (la bitácora de cambios) y `eslabon_version` (la cadena de sellos) son la prueba
de quién cambió qué y en qué orden. Sus cuatro claves hacia `proyecto` y `presupuesto` pasan de
`ON DELETE CASCADE` a `ON DELETE RESTRICT`: borrar un proyecto o una versión con historia falla en
la base en vez de llevarse la evidencia. `registro_cambio.version_origen_id` sigue en `SET NULL`.

SQLite no altera una clave foránea: el modo batch reconstruye cada tabla (copia las filas a una
nueva, borra la vieja y renombra la nueva). Las columnas de las cuatro claves se declaran aquí
(`reflect_args`); lo demás (columnas, índices y filas) se refleja tal como está. La copia corre
con las claves foráneas apagadas —el motor de `operacion.base_datos.motor_de_migracion` no las
activa, y dentro de una transacción el `PRAGMA` no se puede cambiar—: si llegan activas, la
revisión no se intenta. Al final se comprueba `PRAGMA foreign_key_check` de cada tabla
reconstruida: una fila huérfana detiene la revisión y la transacción no deja nada.

Idempotente: una tabla cuyas claves ya tienen la acción pedida no se reconstruye (una base creada
con el modelo, o un corte después de reconstruir). Solo estructura: ninguna fila cambia, las
huellas de los eslabones tampoco, y la cadena verifica igual. Bajar (`downgrade`) reconstruye las
dos tablas con `CASCADE`. Cuelga de `caso_0027_identidad_caso`.
"""

import sqlalchemy as sa
from alembic import op

revision = "caso_0028_evidencia_sin_cascada"
down_revision = "caso_0027_identidad_caso"
branch_labels = None
depends_on = None

#: Las claves de la evidencia en cada tabla: (columna, tabla referida, es la clave primaria).
CLAVES = {
    "registro_cambio": (
        ("proyecto_id", "proyecto", False),
        ("version_resultante_id", "presupuesto", False),
    ),
    "eslabon_version": (
        ("presupuesto_id", "presupuesto", True),
        ("proyecto_id", "proyecto", False),
    ),
}


def _columna(nombre: str, referida: str, primaria: bool, accion: str) -> sa.Column:
    return sa.Column(
        nombre,
        sa.Integer,
        sa.ForeignKey(f"{referida}.id", ondelete=accion),
        primary_key=primaria,
        nullable=False,
    )


def _al_borrar(tabla: str) -> dict[str, str | None]:
    claves = sa.inspect(op.get_bind()).get_foreign_keys(tabla)
    return {c["constrained_columns"][0]: c["options"].get("ondelete") for c in claves}


def _exigir_claves_apagadas() -> None:
    if op.get_bind().exec_driver_sql("PRAGMA foreign_keys").scalar():
        raise RuntimeError(
            "caso_0028 reconstruye tablas y necesita PRAGMA foreign_keys apagado; corra las "
            "migraciones desde operacion.base_datos."
        )


def _comprobar(tabla: str) -> None:
    rotas = op.get_bind().exec_driver_sql(f"PRAGMA foreign_key_check({tabla})").fetchall()
    if rotas:
        raise RuntimeError(f"{tabla}: {len(rotas)} filas con claves foráneas rotas tras copiarla.")


def _reconstruir(accion: str) -> None:
    for tabla, claves in CLAVES.items():
        actuales = _al_borrar(tabla)
        if all(actuales.get(columna) == accion for columna, _, _ in claves):
            continue
        _exigir_claves_apagadas()
        columnas = [_columna(*clave, accion) for clave in claves]
        with op.batch_alter_table(tabla, recreate="always", reflect_args=columnas):
            pass
        _comprobar(tabla)


def upgrade() -> None:
    _reconstruir("RESTRICT")


def downgrade() -> None:
    _reconstruir("CASCADE")
