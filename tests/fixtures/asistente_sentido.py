"""Una vista construida a mano para las pruebas de la capacidad B (casos ficticios).

LOSA (fila 5) tiene APU con rendimiento 1,234 y dos insumos; PINTURA (fila 6) está medida en m3
(el error S3); VACIADO (fila 7) no tiene APU y repite la losa con otra redacción (el error S4).
"""

from __future__ import annotations

from decimal import Decimal

from asistente.sentido.contrato import Componente, PartidaVista

LOSA = PartidaVista(
    fila=5,
    descripcion="Concreto f'c 210 en losa (ficticio)",
    unidad="m3",
    hoja="APU-01",
    rendimiento=Decimal("1.234"),
    componentes=(
        Componente("MT-01", "Cemento gris (ficticio)", "saco", Decimal("7.5"), "APU-01!E10"),
        Componente("MO-01", "Albañil (ficticio)", "día", Decimal("2"), "APU-01!E15"),
    ),
    celdas={
        "descripcion": "PRESUPUESTO!D5",
        "unidad": "PRESUPUESTO!E5",
        "rendimiento": "APU-01!F19",
    },
)
PINTURA = PartidaVista(
    fila=6,
    descripcion="Pintura de caucho en paredes (ficticia)",
    unidad="m3",
    hoja="APU-02",
    rendimiento=Decimal("40"),
    componentes=(Componente("MT-05", "Pintura (ficticia)", "gal", Decimal("0.25"), "APU-02!E10"),),
    celdas={
        "descripcion": "PRESUPUESTO!D6",
        "unidad": "PRESUPUESTO!E6",
        "rendimiento": "APU-02!F19",
    },
)
VACIADO = PartidaVista(
    fila=7,
    descripcion="Vaciado de losa maciza (ficticio)",
    unidad="m3",
    hoja=None,
    rendimiento=None,
    componentes=(),
    celdas={"descripcion": "PRESUPUESTO!D7", "unidad": "PRESUPUESTO!E7"},
)
VISTA = (LOSA, PINTURA, VACIADO)
