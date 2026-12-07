"""AUD-E3 (H02): el tipo de los montos segun el motor de base.

SQLite sigue guardando el texto de siempre (ni un byte distinto); PostgreSQL recibe `NUMERIC` sin
precision fija (exacto y de escala libre). Se compila el tipo sin necesitar un servidor. El `insert`
de `aplicacion.eleccion` se elige con el dialecto de la sesion.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import Column, MetaData, Table, create_engine, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.dialects.postgresql import Insert as InsertPostgres
from sqlalchemy.dialects.sqlite import Insert as InsertSqlite
from sqlalchemy.schema import CreateTable

from aplicacion import eleccion
from core.models.tipos import DecimalExacto

GRANDE = "12345678901234567890.123456789012345"


def test_en_postgresql_el_tipo_es_numeric_sin_precision_fija() -> None:
    assert DecimalExacto().compile(dialect=postgresql.dialect()) == "NUMERIC"


def test_en_sqlite_el_tipo_sigue_siendo_el_texto_de_hoy() -> None:
    assert DecimalExacto().compile(dialect=sqlite.dialect()) == "VARCHAR(40)"


def test_la_tabla_en_postgresql_declara_la_columna_numeric() -> None:
    tabla = Table("t", MetaData(), Column("monto", DecimalExacto))
    ddl = str(CreateTable(tabla).compile(dialect=postgresql.dialect()))
    assert "monto NUMERIC" in ddl


def test_ida_y_vuelta_en_sqlite_conserva_el_texto_exacto() -> None:
    motor = create_engine("sqlite://")
    tabla = Table("t", MetaData(), Column("monto", DecimalExacto))
    tabla.metadata.create_all(motor)
    with motor.begin() as conexion:
        conexion.execute(tabla.insert().values(monto=Decimal(GRANDE)))
        valor = conexion.execute(select(tabla.c.monto)).scalar_one()
        crudo = conexion.exec_driver_sql("SELECT monto FROM t").scalar_one()
    motor.dispose()
    assert str(valor) == GRANDE
    assert crudo == GRANDE


def _sesion_de(dialecto: str):
    return SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name=dialecto)))


def test_el_insert_de_eleccion_es_el_del_dialecto_de_la_sesion() -> None:
    tabla = Table("e", MetaData(), Column("id", DecimalExacto, primary_key=True))
    assert isinstance(eleccion._insert_de(_sesion_de("postgresql"))(tabla), InsertPostgres)
    assert isinstance(eleccion._insert_de(_sesion_de("sqlite"))(tabla), InsertSqlite)
