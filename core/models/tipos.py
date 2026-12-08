"""Tipos de columna propios del modelo. Justificación en docs/modelo_datos.md §7.1."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Dialect, Numeric, String
from sqlalchemy.types import TypeDecorator, TypeEngine

from core.reloj import sin_zona

LONGITUD_DECIMAL = 40


class DecimalExacto(TypeDecorator[Decimal]):
    """`Decimal` persistido como texto, sin pasar nunca por `float`.

    SQLite no tiene tipo decimal nativo: con `Numeric` el valor viaja como `REAL` y SQLAlchemy lo
    reconvierte a `Decimal` a través de `float`, lo que emite `SAWarning` y admite pérdida de
    precisión. El texto conserva exactamente los dígitos y la escala del original
    (`Decimal("0.415")` vuelve como `Decimal("0.415")`), que es lo que exige NORMAS.md §2.

    AUD-E3 (H02): en PostgreSQL la columna es `NUMERIC` sin precision fija (exacto, escala libre),
    para que ordenar y sumar en SQL sea numerico; en SQLite no cambia ni un byte.
    Los modelos no se tocan.
    """

    impl = String(LONGITUD_DECIMAL)
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Numeric())
        return dialect.type_descriptor(self.impl)

    def process_bind_param(self, value: Any, dialect: Dialect) -> str | None:
        if value is None:
            return None
        if not isinstance(value, Decimal):
            raise TypeError(f"se esperaba Decimal, no {type(value).__name__}: {value!r}")
        return str(value)

    def process_result_value(self, value: Any, dialect: Dialect) -> Decimal | None:
        if value is None:
            return None
        return Decimal(str(value))


class FechaHora(TypeDecorator[datetime]):
    """AUD-E2 (H07): una fecha y hora del núcleo, guardada en hora de Caracas.

    En la base queda la hora de Caracas con el texto de siempre (`DATETIME` de SQLite, sin zona): la
    zona la declara este tipo, no cada valor. Por eso no hay migración, las consultas por fecha
    comparan igual y lo guardado antes se lee igual. Al guardar, una fecha con zona pasa a Caracas
    sin cambiar el instante (`core.reloj.sin_zona`); una sin zona se toma como hora de Caracas. Al
    leer sale sin zona, como siempre: leerla con zona espera una decisión (docs/modelo_datos.md
    §17.3).
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> datetime | None:
        return None if value is None else sin_zona(value)
