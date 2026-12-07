"""Caracterizacion del orden de validacion de `registrar_receta` (mensajes exactos a mano).

Cada caso arrastra TODAS las fallas siguientes; la primera en el orden documentado es la unica que
se informa. Tambien fija que nada se escribe al fallar y que lo registrado conserva el orden.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from produccion.modelo import METADATA_PRODUCCION, RecetaComponente, RecetaRegistrada
from produccion.receta import Componente, ErrorDeReceta, receta_vigente, registrar_receta

D = Decimal
AHORA = datetime(2026, 11, 20, 9, 0, 0)
FECHA = date(2026, 10, 1)


@pytest.fixture
def sesion() -> Iterator[Session]:
    motor = create_engine("sqlite://")
    METADATA_PRODUCCION.create_all(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


def _c(codigo: str, cantidad: str, unidad: str = "t", tipo: str = "propio", lig: bool = False):
    return Componente(codigo, D(cantidad), unidad, tipo, lig)


def _llamar(sesion: Session, producto="MZ-1", componentes=None, **kw) -> int:
    datos = {"fuente": "f", "vigente_desde": FECHA, "usuario": "ana", "ahora": AHORA, **kw}
    return registrar_receta(sesion, producto, componentes, **datos)


def _filas(sesion: Session) -> int:
    return sesion.scalar(select(func.count()).select_from(RecetaRegistrada)) or 0


def test_el_orden_de_las_validaciones_es_el_documentado(sesion: Session) -> None:
    _llamar(sesion, "MZ-2", [_c("MZ-1", "1")])  # MZ-2 lleva MZ-1: sirve para el ciclo
    previas = _filas(sesion)
    malos = [_c("MZ-1", "0.30", tipo="comprado", lig=True), _c("MZ-1", "0.30", lig=False)]

    def esperar(mensaje: str, **kw) -> None:
        with pytest.raises(ErrorDeReceta) as error:
            _llamar(sesion, **kw)
        assert str(error.value) == mensaje

    todo_mal = {
        "producto": " ",
        "componentes": [],
        "fuente": " ",
        "usuario": " ",
        "vigente_desde": "2026-10-01",
    }
    esperar("Indique el producto de la receta.", **todo_mal)
    todo_mal["producto"] = "MZ-1"
    esperar("Indique la fuente de la receta (por ejemplo, la dosificación).", **todo_mal)
    todo_mal["fuente"] = "f"
    esperar("Falta el usuario que registra la receta.", **todo_mal)
    todo_mal["usuario"] = "ana"
    esperar("La fecha desde la que rige la receta debe ser una fecha.", **todo_mal)
    todo_mal["vigente_desde"] = datetime(2026, 10, 1, 8)  # un datetime no es una fecha
    esperar("La fecha desde la que rige la receta debe ser una fecha.", **todo_mal)
    todo_mal["vigente_desde"] = FECHA
    esperar("La receta necesita al menos un componente.", **todo_mal)
    todo_mal["componentes"] = malos
    esperar("Componente repetido en la receta: MZ-1.", **todo_mal)
    todo_mal["componentes"] = [_c("MZ-1", "0.30"), _c("B", "0.30"), _c("A", "0.30"), _c("A", "1")]
    esperar("Componente repetido en la receta: A.", **todo_mal)
    todo_mal["componentes"] = [_c("B", "0.30"), _c("A", "0.30"), _c("B", "0.1"), _c("A", "1")]
    esperar("Componente repetido en la receta: A, B.", **todo_mal)
    todo_mal["componentes"] = [_c("MZ-1", "0.30"), _c("X", "0.30", lig=True)]
    esperar(
        "La receta de MZ-1 no puede llevar MZ-1: un producto no puede ser componente de sí "
        "mismo. Quítelo de los componentes.",
        **todo_mal,
    )
    todo_mal["producto"] = "MZ-1"
    todo_mal["componentes"] = [_c("MZ-2", "0.30", lig=True), _c("X", "0.30", lig=True)]
    esperar(
        "La receta de MZ-1 no puede llevar MZ-2: MZ-2 lleva MZ-1 (MZ-2 → MZ-1) y un producto "
        "no puede contenerse a sí mismo.",
        **todo_mal,
    )
    todo_mal["componentes"] = [_c("X", "0.30", lig=True), _c("Y", "0.30", lig=True)]
    esperar("Marque un solo ligante en la receta; están marcados: X, Y.", **todo_mal)
    todo_mal["componentes"] = [_c("X", "0.30"), _c("Y", "0.30"), _c("G", "5", "l", "comprado")]
    esperar(
        "Los componentes en toneladas deben sumar 1 t por t de mezcla (con 0,02 de tolerancia); "
        "suman 0,60 t.",
        **todo_mal,
    )
    assert _filas(sesion) == previas


def test_lo_registrado_conserva_orden_fuente_recortada_y_numero(sesion: Session) -> None:
    componentes = [_c("B", "0.50", lig=True), _c("A", "0.50"), _c("G", "8", "l", "comprado")]
    numero = _llamar(sesion, " MZ-1 ", componentes, fuente="  dosificacion  ")
    assert numero == 1
    receta = receta_vigente(sesion, "MZ-1", FECHA)
    assert receta is not None
    assert (receta.id, receta.producto, receta.fuente, receta.vigente_desde) == (
        1,
        "MZ-1",
        "dosificacion",
        FECHA,
    )
    assert [
        (c.codigo, c.cantidad_por_t, c.unidad, c.tipo, c.es_ligante) for c in receta.componentes
    ] == [
        ("B", D("0.50"), "t", "propio", True),
        ("A", D("0.50"), "t", "propio", False),
        ("G", D("8"), "l", "comprado", False),
    ]
    ordenes = sesion.scalars(
        select(RecetaComponente.orden)
        .where(RecetaComponente.receta_id == 1)
        .order_by(RecetaComponente.id)
    ).all()
    assert list(ordenes) == [0, 1, 2]


def test_la_masa_en_el_borde_de_la_tolerancia_se_acepta(sesion: Session) -> None:
    assert _llamar(sesion, "MZ-1", [_c("A", "0.98")]) == 1
    assert _llamar(sesion, "MZ-3", [_c("A", "1.02")]) == 2
    with pytest.raises(ErrorDeReceta, match="suman 1,021 t"):
        _llamar(sesion, "MZ-4", [_c("A", "1.021")])
