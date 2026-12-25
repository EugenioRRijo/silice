"""N1 (lote 17): el porcentaje de un texto visible redondea HALF_UP."""

from __future__ import annotations

from decimal import Decimal

import pytest

from aplicacion import atipicos


@pytest.mark.parametrize(
    ("fraccion", "esperado"),
    [
        ("0.00125", "0.13"),  # 0,125 %: HALF_EVEN daba 0.12
        ("0.00375", "0.38"),
        ("0.00390625", "0.39"),
        ("0.5", "50.00"),
        ("0", "0.00"),
    ],
)
def test_el_porcentaje_del_texto_redondea_half_up(fraccion, esperado):
    assert atipicos._porcentaje(Decimal(fraccion)) == esperado
