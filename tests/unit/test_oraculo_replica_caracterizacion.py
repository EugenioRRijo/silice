"""Caracterización de `tests/fixtures/replica/oraculo.py::diferencias` (lote 5, ronda 3).

Cada caso trae dos estructuras pequeñas y las líneas exactas que el comparador debe decir.
"""

from __future__ import annotations

import pytest

from tests.fixtures.replica.oraculo import diferencias


@pytest.mark.parametrize(
    ("esperado", "obtenido", "salida"),
    [
        # iguales
        ({"a": 1, "b": [1, 2]}, {"a": 1, "b": [1, 2]}, []),
        ([], [], []),
        (None, None, []),
        # escalares
        (1, 2, ["libro: esperado 1, obtenido 2"]),
        ("a", "b", ["libro: esperado 'a', obtenido 'b'"]),
        # el tipo cuenta: true no es 1, 1 no es 1.0
        (True, 1, ["libro: esperado True, obtenido 1"]),
        (1, 1.0, ["libro: esperado 1, obtenido 1.0"]),
        (None, 0, ["libro: esperado None, obtenido 0"]),
        # un dict contra una lista cae en la comparación final
        ({"a": 1}, [1], ["libro: esperado {'a': 1}, obtenido [1]"]),
        # dicts: claves faltantes y sobrantes, en orden alfabético
        (
            {"b": 1, "a": 2, "c": 3},
            {"d": 4, "a": 2, "c": 9},
            [
                "libro.b: falta en lo obtenido (esperado 1)",
                "libro.c: esperado 3, obtenido 9",
                "libro.d: sobra en lo obtenido (4)",
            ],
        ),
        # dicts anidados con la ruta punteada
        ({"x": {"y": {"z": 1}}}, {"x": {"y": {"z": 2}}}, ["libro.x.y.z: esperado 1, obtenido 2"]),
        # listas sin identidad: por posición, con el largo
        (
            [1, 2, 3],
            [1, 5],
            ["libro: largo esperado 3, obtenido 2", "libro[1]: esperado 2, obtenido 5"],
        ),
        ([1], [1, 2, 3], ["libro: largo esperado 1, obtenido 3"]),
        # listas de dicts sin nombre ni ref: por posición
        ([{"k": 1}, {"k": 2}], [{"k": 1}, {"k": 3}], ["libro[1].k: esperado 2, obtenido 3"]),
        # listas con identidad por nombre
        (
            [{"nombre": "A", "v": 1}, {"nombre": "B", "v": 2}],
            [{"nombre": "A", "v": 1}, {"nombre": "B", "v": 3}],
            ["libro['B'].v: esperado 2, obtenido 3"],
        ),
        # identidad por ref
        (
            [{"ref": "A1", "m": "x"}],
            [{"ref": "A1", "m": "y"}],
            ["libro['A1'].m: esperado 'x', obtenido 'y'"],
        ),
        # el nombre manda sobre la ref
        (
            [{"nombre": "H", "ref": "A1", "m": 1}],
            [{"nombre": "H", "ref": "Z9", "m": 1}],
            ["libro['H'].ref: esperado 'A1', obtenido 'Z9'"],
        ),
        # la identidad solo cuenta si es texto
        (
            [{"nombre": 1, "v": 1}],
            [{"nombre": 1, "v": 2}],
            ["libro[0].v: esperado 1, obtenido 2"],
        ),
        # orden distinto de los mismos nombres: lo dice, y compara por nombre
        (
            [{"nombre": "A", "v": 1}, {"nombre": "B", "v": 2}],
            [{"nombre": "B", "v": 2}, {"nombre": "A", "v": 1}],
            [
                "libro: el orden o el conjunto difiere: esperado ['A', 'B'], obtenido ['B', 'A']",
            ],
        ),
        # conjunto distinto: falta una y sobra otra
        (
            [{"nombre": "A", "v": 1}, {"nombre": "B", "v": 2}],
            [{"nombre": "A", "v": 1}, {"nombre": "C", "v": 2}],
            [
                "libro: el orden o el conjunto difiere: esperado ['A', 'B'], obtenido ['A', 'C']",
                "libro['B']: falta en lo obtenido",
            ],
        ),
        # una lista con un elemento sin identidad cae a la comparación por posición
        (
            [{"nombre": "A"}, 5],
            [{"nombre": "A"}, 6],
            ["libro[1]: esperado 5, obtenido 6"],
        ),
        # nombres repetidos en lo esperado: también por posición
        (
            [{"nombre": "A", "v": 1}, {"nombre": "A", "v": 2}],
            [{"nombre": "A", "v": 1}, {"nombre": "A", "v": 3}],
            ["libro[1].v: esperado 2, obtenido 3"],
        ),
        # la ruta se hereda
        (
            {"hojas": [{"nombre": "PLAN", "celdas": [{"ref": "F12", "mostrado": "1"}]}]},
            {"hojas": [{"nombre": "PLAN", "celdas": [{"ref": "F12", "mostrado": "2"}]}]},
            ["libro.hojas['PLAN'].celdas['F12'].mostrado: esperado '1', obtenido '2'"],
        ),
    ],
)
def test_diferencias_dice_exactamente_esto(esperado, obtenido, salida):
    assert diferencias(esperado, obtenido) == salida


def test_diferencias_usa_la_ruta_que_se_le_da():
    assert diferencias({"a": 1}, {"a": 2}, "otra.raiz") == ["otra.raiz.a: esperado 1, obtenido 2"]
