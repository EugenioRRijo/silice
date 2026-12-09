"""Criterio de COUNTIF y SUMIF del calculador (`escritor/calculos.py`), caracterizado antes de
partir la función que lo construye.

Las columnas A y B de una hoja construida aquí tienen valores de los tres tipos (números, textos,
vacíos y un lógico); cada fila de la tabla es un criterio y el número de celdas de A que cumple.
Los oráculos son literales, escritos a mano con la semántica de Excel: `=5` y `5` cuentan números
iguales (y textos que son ese número), los operadores `<`, `>`, `<=`, `>=`, `<>` comparan por tipo,
el texto no distingue mayúsculas y admite `*` y `?`. Ningún dato real.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from adapters.hoja_empresa.escritor.calculos import Err, Evaluador
from adapters.hoja_empresa.escritor.hoja import HojaSalida, LibroSalida

D = Decimal

#: Columna A (criterio) y columna B (lo que suma SUMIF), filas 1 a 9. La fila 8 queda vacía en A.
A = [D(5), D(10), "5", "abc", "ABC", "abd", D(0), None, True]
B = [D(1), D(2), D(4), D(8), D(16), D(32), D(64), D(128), D(256)]


def _evaluar(formula: str) -> object:
    hoja = HojaSalida("H", {})
    for i, (a, b) in enumerate(zip(A, B, strict=True), start=1):
        if a is not None:
            hoja.poner(i, 1, a)
        hoja.poner(i, 2, b)
    hoja.poner(1, 4, D(5))  # D1 = 5: criterio por referencia
    hoja.poner(2, 4, Err("#N/A"))  # D2 = error: el criterio lo propaga
    libro = LibroSalida({"H": hoja}, ["H"])
    return Evaluador(libro, {}).formula(formula, "H")


@pytest.mark.parametrize(
    ("criterio", "esperado"),
    [
        # Número como valor: iguala al número 5 y al texto "5". Como texto con operador compara
        # solo números; "<>" cuenta todo lo que no sea el número (textos, lógico y vacíos).
        ("5", 2),
        ('"=5"', 1),
        ('"<>5"', 8),
        ('"<10"', 2),
        ('"<=10"', 3),
        ('">5"', 1),
        ('">=5"', 2),
        ('">=0"', 3),
        # Vacío como criterio (referencia a una celda vacía) se toma como 0.
        ("D9", 1),
        # Texto: sin distinguir mayúsculas y con comodines.
        ('"abc"', 2),
        ('"ABC"', 2),
        ('"=abc"', 2),
        ('"<>abc"', 7),
        ('"ab*"', 3),
        ('"a?c"', 2),
        ('"*c"', 2),
        ('"zzz"', 0),
        # Comparación de textos con operador.
        ('">abc"', 1),
        ('"<abd"', 3),
        ('">=abd"', 1),
        ('"<=abc"', 3),
        # Texto vacío: coincide con los vacíos; "<>" cuenta las nueve celdas, también la vacía
        # (Excel descuenta las vacías; hoy el calculador no).
        ('""', 1),
        ('"="', 1),
        ('"<>"', 9),
        # Lógico: coincide solo con el mismo lógico (y compara como número).
        ("TRUE()", 1),
        # Criterio por referencia.
        ("D1", 2),
    ],
)
def test_countif_cuenta_lo_que_cumple_el_criterio(criterio, esperado):
    assert _evaluar(f"=COUNTIF(A1:A9,{criterio})") == esperado


@pytest.mark.parametrize(
    ("criterio", "esperado"),
    [
        ('"<10"', D(1 + 64)),
        ('">5"', D(2)),
        ('"abc"', D(8 + 16)),
        ('"ab*"', D(8 + 16 + 32)),
        ('"<>5"', D(2 + 4 + 8 + 16 + 32 + 64 + 128 + 256)),
        ('""', D(128)),
        ("5", D(1 + 4)),
    ],
)
def test_sumif_suma_la_columna_b_de_las_filas_que_cumplen(criterio, esperado):
    assert _evaluar(f"=SUMIF(A1:A9,{criterio},B1:B9)") == esperado


def test_un_criterio_que_es_error_se_propaga():
    assert _evaluar("=COUNTIF(A1:A9,D2)") == Err("#N/A")
