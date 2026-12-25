"""N2 (lote 17): el lector de cifras de los planos sigue la regla de las tablas viales."""

from __future__ import annotations

from decimal import Decimal

import pytest

from adapters.espacio.planos.comun import numero


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("7,30", Decimal("7.30")),
        ("1.234,5", Decimal("1234.5")),
        ("12.345.678,9", Decimal("12345678.9")),
        ("7.30", Decimal("7.30")),
        ("0.123", Decimal("0.123")),
        ("-2,5", Decimal("-2.5")),
        (" 2,5 ", Decimal("2.5")),
        ("1.234", None),  # ¿mil doscientos treinta y cuatro o uno coma dos? Ambiguo: se rechaza
        ("1.234.567", None),
        ("1e3", None),
        ("NaN", None),
        ("Infinity", None),
        ("abc", None),
        ("", None),
        (None, None),
    ],
)
def test_el_lector_de_planos_sigue_la_regla_de_las_tablas(texto, esperado):
    assert numero(texto) == esperado
