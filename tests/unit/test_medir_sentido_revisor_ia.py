"""T6 de la capacidad B: `RevisorIA` cumple `Revisor` y se mide con el banco de desarrollo.

Sin red: un proveedor guionado repite la clave de la siembra (un turno por libro, en el orden en
que `medir_sentido` los recorre). Con la clave entera, la detección es del 100 % y no hay falsos
avisos; con un guion que solo termina, es del 0 %. El guionado es una herramienta de prueba: no
entra en `REVISORES` de `scripts/medir_sentido.py`, que solo tendrá el revisor de IA real en T10.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

import pytest

from asistente.proveedores.base import FinTurno, LlamadaHerramienta, Tarifa, Turno, Uso
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.sentido.contrato import Revisor
from asistente.sentido.revisor import RevisorIA
from scripts.medicion_ia import ErrorSembrado
from scripts.medicion_ia.banco_sentido import cargar_banco
from scripts.medir_sentido import REVISORES, medir

BANCO = Path(__file__).resolve().parents[1] / "fixtures" / "sentido"
TARIFA = Tarifa(entrada=Decimal(0), salida=Decimal(0))


def _turno(errores: Sequence[ErrorSembrado]) -> Turno:
    avisos = [
        LlamadaHerramienta(
            f"c{i}",
            "avisar_sentido",
            {
                "fila": e.fila,
                "tipo": e.tipo.value,
                "evidencia": "error de sentido sembrado en esta partida",
                "celdas": list(e.celdas),
            },
        )
        for i, e in enumerate(errores, start=1)
    ]
    terminar = LlamadaHerramienta("fin", "terminar_revision", {})
    return Turno("", (*avisos, terminar), FinTurno.HERRAMIENTAS, Uso())


@pytest.fixture(scope="module")
def banco():
    return cargar_banco(BANCO)


def _medicion(banco, con_la_clave: bool):
    assert len(banco.clave) > 0  # la medición no es vacía
    guion = [
        _turno([e for e in banco.clave if e.libro == libro] if con_la_clave else [])
        for libro in banco.libros
    ]
    proveedor = ProveedorGuionado(guion)
    revisor = RevisorIA(proveedor, TARIFA)
    avisos = {libro: revisor.revisar(partidas) for libro, partidas in banco.libros.items()}
    return medir(banco.libros, banco.clave, avisos), proveedor


def test_el_revisor_de_ia_cumple_el_contrato_de_la_medicion() -> None:
    assert isinstance(RevisorIA(ProveedorGuionado([]), TARIFA), Revisor)


def test_un_guion_que_repite_la_clave_detecta_todo_sin_falsos_avisos(banco) -> None:
    medicion, proveedor = _medicion(banco, con_la_clave=True)
    sembrados = len(banco.clave)
    assert medicion.total == (sembrados, sembrados)
    assert all(detectados == total for detectados, total in medicion.por_tipo.values())
    assert (medicion.falsos, medicion.fuera_de_partida, medicion.con_otro_tipo) == (0, 0, 0)
    assert len(proveedor.recibidos) == len(banco.libros)  # un turno por libro, sin corrección


def test_un_guion_vacio_no_detecta_nada(banco) -> None:
    medicion, _ = _medicion(banco, con_la_clave=False)
    assert medicion.total == (0, len(banco.clave))
    assert (medicion.avisos, medicion.falsos) == (0, 0)


def test_el_guionado_no_entra_en_los_revisores_del_producto() -> None:
    """Desde T10, «ia» (el `RevisorIA` sobre las grabaciones) está; el guionado, nunca."""
    assert set(REVISORES) == {"palabras_clave", "ia"}
