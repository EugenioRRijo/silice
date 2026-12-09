"""RF-197 (hueco de la ronda 3): Reajuste sigue ofreciendo UNA opción por código de partida, aunque
Control ofrezca una por renglón.

La versión OB-003 de la obra ficticia OB-S2 repite OB-A en el renglón 3 (otro frente), como la de
`test_api_control.py` (un código en dos renglones se ofrece una vez por renglón). Oráculo a mano:
tres renglones (OB-A, OB-B, OB-A) y dos códigos distintos. Control lista los tres (OB-A dos veces,
con su número de renglón); Reajuste, que mide por código (el núcleo reconoce por código), lista dos
y en el orden en que aparece cada código por primera vez: OB-A y OB-B.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from api import caso_web, dependencias
from core.budget import elaborar, guardar_presupuesto
from core.budget.valuaciones import registrar_linea_base
from core.catalog import abrir_sesion, crear_motor
from core.models import Presupuesto
from operacion.base_datos import preparar_base
from tests.fixtures import control_ob_s2 as ob
from tests.fixtures.claves_api import cliente_de_prueba
from tests.fixtures.sesion_web import copiar_instalacion, plantilla_con_cuentas


@pytest.fixture
def caso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """OB-S2 con su versión OB-001 y una OB-003 que repite OB-A en otro frente."""
    copiar_instalacion(plantilla_con_cuentas(tmp_path / "instalacion"))
    ruta = tmp_path / "caso.db"
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            ob.sembrar(sesion)
            primera = sesion.scalars(
                select(Presupuesto).where(Presupuesto.codigo == ob.CODIGO)
            ).one()
            a, b, _ = ob.items()
            otra = replace(
                a,
                descripcion="Excavacion de zanja, frente 2 (ficticio)",
                origen_id="frente-2:OB-A",
                especificaciones={**a.especificaciones, "_frente": "Frente 2 (ficticio)"},
            )
            plan = [("Semana 1", (("OB-A", Decimal(1)), ("OB-B", Decimal(1))))]
            resultado = elaborar(
                [a, b, otra], ob.composiciones(), ob.PARAMETROS, codigo="OB-003",
                fecha=ob.FECHA, moneda=ob.MONEDA, plan=plan,
            )  # fmt: skip
            guardar_presupuesto(
                sesion, resultado.presupuesto, resultado.informe, proyecto=primera.proyecto,
                lista=primera.lista_precios, parametros=ob.PARAMETROS, plan=plan,
            )  # fmt: skip
            registrar_linea_base(
                sesion, ob.NOMBRE, "OB-003", desde=date(2026, 11, 25), perspectiva="costo",
                calendario=ob.CALENDARIO, fuente=ob.FUENTE, responsable=ob.RESPONSABLE,
            )  # fmt: skip
            sesion.commit()
    finally:
        motor.dispose()
    monkeypatch.setenv(dependencias.VARIABLE_BASE, f"sqlite:///{ruta.as_posix()}")
    dependencias.cerrar_motores()
    caso_web.olvidar_todo()
    yield ruta
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def test_reajuste_ofrece_una_opcion_por_codigo_aunque_el_codigo_este_en_dos_renglones(caso) -> None:
    with cliente_de_prueba() as cliente:
        reajuste = cliente.get(
            "/v1/reajuste/partidas", params={"proyecto": ob.NOMBRE, "version": "OB-003"}
        )
        control_ = cliente.get("/v1/control/partidas", params={"proyecto": ob.NOMBRE})
    assert reajuste.status_code == 200, reajuste.text
    assert [(p["codigo"], p["unidad"]) for p in reajuste.json()["partidas"]] == [
        ("OB-A", "m3"),
        ("OB-B", "m"),
    ]
    # Reajuste no habla de renglones: sin el número ni el frente de Control.
    assert all(set(p) == {"codigo", "descripcion", "unidad"} for p in reajuste.json()["partidas"])
    # Contraste: Control, sobre la misma versión, ofrece los tres renglones.
    assert control_.status_code == 200, control_.text
    assert [(p["codigo"], p["renglon"]) for p in control_.json()["partidas"]] == [
        ("OB-A", 1),
        ("OB-B", 2),
        ("OB-A", 3),
    ]
