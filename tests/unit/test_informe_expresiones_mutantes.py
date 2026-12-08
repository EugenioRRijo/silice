"""Pruebas para matar los mutantes sobrevivientes de `core/verification/informe.py` y
`core/verification/expresiones.py` (pasada 2). Valores esperados escritos a mano."""

from __future__ import annotations

from decimal import Decimal

import pytest

from core.contracts import Hallazgo, Severidad
from core.verification import InformeAuditoria, auditar
from core.verification.expresiones import ExpresionInvalida, evaluar
from tests.fixtures.mutantes_nucleo import partida, presupuesto

D = Decimal


def test_la_tabla_del_informe_numera_los_hallazgos_desde_uno():
    """Mata informe 167 (`1 -> 0`). El ERROR va primero (mayor gravedad): fila 1; la ADVERTENCIA,
    fila 2. Montos a dos decimales (12,5 -> 12,50; 3 -> 3,00) y `-` si no hay partida."""
    informe = InformeAuditoria(
        "PRE-1",
        hallazgos=(
            Hallazgo("R4", Severidad.ADVERTENCIA, "segundo"),
            Hallazgo("R3", Severidad.ERROR, "primero", impacto=D("12.5"), valor_esperado=D("3")),
        ),
    )
    filas = [linea for linea in informe.a_markdown().splitlines() if linea.startswith("| ")]
    assert filas[-2:] == [
        "| 1 | R3 | ERROR | - | primero | 12.50 |  | 3.00 |",
        "| 2 | R4 | ADVERTENCIA | - | segundo |  |  |  |",
    ]


def test_un_origen_compartido_por_dos_partidas_no_entra_al_indice():
    """Mata informe 232 (`== -> !=`, `1 -> 0`). `O-S` lo citan B y C: no se registra (INV-095);
    `O-A` pertenece solo a A y sí. Además cada código se registra a sí mismo."""
    informe = auditar(
        presupuesto(
            partida("A", "1", origen_id="O-A"),
            partida("B", "1", origen_id="O-S"),
            partida("C", "1", origen_id="O-S"),
        ),
        reglas=(),
    )
    assert dict(informe.partida_por_origen) == {"O-A": "A", "A": "A", "B": "B", "C": "C"}


@pytest.mark.parametrize("expresion", ["True", "'x'"])
def test_una_constante_booleana_o_de_texto_se_rechaza_como_no_numerica(expresion):
    """Mata expresiones 158 (`or -> and`): con `and`, `True` y `'x'` pasarían el filtro y
    fallarían después con otro mensaje («no convertible a Decimal»)."""
    with pytest.raises(ExpresionInvalida, match="constante no numerica"):
        evaluar(expresion, {})


def test_una_constante_numerica_se_lee_del_texto_sin_perder_digitos():
    """Contraste de 158: `2.50` y `7` siguen siendo constantes válidas y el resultado conserva
    los dos decimales del texto (se compara la cadena, no solo el valor)."""
    assert str(evaluar("2.50 + 7", {})) == "9.50"
