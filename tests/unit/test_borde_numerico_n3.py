"""N3 (lote 17): ninguna copia de `_decimal` deja pasar NaN o infinitos (paridad de adapters)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from adapters.civil import tabular as civil
from adapters.industrial import adaptador as industrial
from adapters.sistemas import adaptador as sistemas
from adapters.telecom import adaptador as telecom

_FUENTE = Path("datos.csv")

LECTORES = {
    "civil": lambda v: civil._decimal({"id": "F1", "c": v}, "c", _FUENTE),
    "industrial": lambda v: industrial._decimal({"id_activo": "F1", "c": v}, "c", _FUENTE),
    "sistemas": lambda v: sistemas._decimal({"id": "F1", "c": v}, "c", _FUENTE),
    "telecom": lambda v: telecom._decimal({"id": "F1", "c": v}, "c", "el archivo 'datos.csv', F1"),
}


@pytest.mark.parametrize("dominio", sorted(LECTORES))
@pytest.mark.parametrize("celda", ["NaN", "Infinity", "-Infinity", "sNaN", "abc", ""])
def test_cada_copia_rechaza_lo_que_no_es_un_numero_finito(dominio, celda):
    with pytest.raises(ValueError, match="'c'"):
        LECTORES[dominio](celda)


@pytest.mark.parametrize("dominio", sorted(LECTORES))
def test_cada_copia_sigue_leyendo_un_decimal_bien_escrito(dominio):
    assert LECTORES[dominio]("12.50") == Decimal("12.50")
