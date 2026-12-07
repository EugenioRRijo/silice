"""AUD-E4 (H03, forma a): el mismo hallazgo se reconoce entre versiones por su huella.

Cada guardado vuelve a crear los hallazgos con un `id` nuevo; la huella (SHA-256 de la regla y los
origenes ordenados, sin descripcion ni valores) es lo que no cambia. Caso construido: la linea base
de la suite, sin datos de la empresa. Oraculo independiente: la huella se calcula aqui a mano con
`hashlib`, no con la funcion probada.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date, datetime
from decimal import Decimal

import pytest

from aplicacion.huella_hallazgo import huella_de
from core import models
from core.budget.edicion import guardar_edicion
from core.catalog import Catalogo
from core.verification.precios import InstantaneaPrecios, PrecioAuditado, reglas_precios
from scripts.seed import NOMBRE_PROYECTO, sembrar
from tests.fixtures import apu_linea_base as linea_base
from tests.fixtures.versiones import (
    CAMBIO_CEMENTO,
    CODIGO_CONCRETO,
    FUENTE,
    RESPONSABLE,
    con_cemento,
    elaborar_001,
    elaborar_editada,
    guardar_001,
)

CODIGO = linea_base.CODIGO_PRESUPUESTO


def _a_mano(regla: str, origenes: list[str]) -> str:
    return hashlib.sha256(json.dumps([regla, sorted(origenes)]).encode()).hexdigest()


def _hallazgo(regla="R1", origenes=("computo:X",), descripcion="d", impacto=None):
    return models.Hallazgo(
        regla=regla,
        severidad=1,
        descripcion=descripcion,
        impacto=impacto,
        origen_ids=json.dumps(list(origenes)),
    )


@pytest.fixture
def dos_versiones(sesion):
    """La 001 y la 002 (el cemento sube de 7,5 a 9: cambian los montos, no los hallazgos)."""
    guardar_001(sesion, sembrar(sesion), elaborar_001(sesion))
    sesion.commit()
    composiciones = dict(
        Catalogo(sesion).composiciones(
            list(linea_base.CODIGOS_LINEA_BASE), fecha=linea_base.FECHA_LINEA_BASE
        )
    )
    composiciones[CODIGO_CONCRETO] = con_cemento(composiciones[CODIGO_CONCRETO])
    nueva = guardar_edicion(
        sesion,
        NOMBRE_PROYECTO,
        CODIGO,
        elaborar_editada(sesion, composiciones, "002"),
        linea_base.PARAMETROS_LINEA_BASE,
        [CAMBIO_CEMENTO],
        fuente=FUENTE,
        responsable=RESPONSABLE,
        ahora=datetime(2026, 10, 5, 9, 30, 15),
    )
    sesion.commit()
    v001 = sesion.query(models.Presupuesto).filter_by(codigo=CODIGO).one()
    return v001, nueva


def test_dos_versiones_sin_tocar_la_partida_dan_las_mismas_huellas(dos_versiones) -> None:
    v001, v002 = dos_versiones
    huellas_001 = Counter(huella_de(h) for h in v001.hallazgos)
    huellas_002 = Counter(huella_de(h) for h in v002.hallazgos)

    assert v001.hallazgos and v001.hallazgos[0].id != v002.hallazgos[0].id
    assert huellas_001 == huellas_002


def test_el_origen_se_conserva_entre_versiones(dos_versiones) -> None:
    v001, v002 = dos_versiones
    origenes = lambda v: sorted(h.origen_ids for h in v.hallazgos)  # noqa: E731
    assert origenes(v001) == origenes(v002)


def test_en_la_linea_base_ningun_par_de_hallazgos_comparte_huella(dos_versiones) -> None:
    v001, _ = dos_versiones
    huellas = [huella_de(h) for h in v001.hallazgos]
    assert len(set(huellas)) == len(huellas)


def test_la_huella_es_la_regla_y_los_origenes_ordenados() -> None:
    assert huella_de(_hallazgo("R6", ("B", "A"))) == _a_mano("R6", ["A", "B"])


def test_cambiar_el_monto_o_la_descripcion_no_cambia_la_huella() -> None:
    base = _hallazgo(descripcion="falta 10", impacto=Decimal("10"))
    otro = _hallazgo(descripcion="falta 99", impacto=Decimal("99"))
    assert huella_de(base) == huella_de(otro)


def test_cambiar_el_origen_o_la_regla_cambia_la_huella() -> None:
    base = _hallazgo("R1", ("computo:A",))
    assert huella_de(base) != huella_de(_hallazgo("R1", ("computo:B",)))
    assert huella_de(base) != huella_de(_hallazgo("R3", ("computo:A",)))


def test_sin_origen_la_huella_es_la_de_la_regla() -> None:
    assert huella_de(_hallazgo("R2", ())) == _a_mano("R2", [])


def test_limitacion_conocida_r12_dos_insumos_mismas_partidas_comparten_huella() -> None:
    """Limitacion conocida de la forma (a): se corrige con un expediente nuevo antes de P2.

    R11 y R12 ponen en `origen_ids` las partidas que usan el insumo, no el insumo. Dos insumos
    distintos usados por las mismas partidas dan hallazgos R12 distintos con la misma huella; una
    decision atada a (proyecto, huella) se veria en los dos. Caso construido; es una prueba de
    caracterizacion: si la huella algun dia los distingue, esta prueba se reescribe.
    """
    partidas = ("P-01", "P-02")
    arena = _hallazgo("R12", partidas, descripcion="Arena lavada [X1]: precio con 63 dias")
    cemento = _hallazgo("R12", partidas, descripcion="Cemento gris [X2]: precio con 63 dias")

    assert arena.descripcion != cemento.descripcion
    assert huella_de(arena) == huella_de(cemento)


def test_limitacion_conocida_un_insumo_da_varios_r12_en_una_version_con_la_misma_huella() -> None:
    """Segunda limitacion: dentro de UNA version, un insumo vencido y con tasa sin fecha da dos R12
    con igual regla y origen (aqui, sin partidas que lo usen: origen vacio). Caso construido; es
    una prueba de caracterizacion: si la huella algun dia los distingue, se reescribe.
    """
    precio = PrecioAuditado(
        1, "MAT-1", "CODO", Decimal("4530"), "Bs", "Bs", Decimal("4530"),
        date(2026, 1, 1), Decimal("633.3644"), None, "", None,
        Decimal("4530"), "Bs", Decimal("633.3644"), "PLO035", Decimal(0), None,
    )  # fmt: skip
    inst = InstantaneaPrecios(
        date(2026, 10, 1), "Bs", (precio,), Decimal("860.18"), Decimal("-0.20"), Decimal("0.30"), 30
    )
    hallazgos = [h for r in reglas_precios(inst) for h in r.evaluar(None) if h.regla == "R12"]

    assert len(hallazgos) >= 2
    assert len({h.descripcion for h in hallazgos}) == len(hallazgos)
    assert len({huella_de(h) for h in hallazgos}) == 1
