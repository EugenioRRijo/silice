"""Pruebas para matar los mutantes sobrevivientes de `core/verification/texto.py` (pasada 2).

Cada prueba fija un valor esperado calculado a mano (el número mixto `1 1/2` vale 1 + 1/2 = 1,5;
`3/4` vale 0,75), nunca recalculado con la función que se prueba, y nombra en su docstring el
mutante de mutator que mata (línea y operador de la pasada 1).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from core.verification.texto import (
    Componente,
    Magnitud,
    componentes,
    formatear_decimal,
    magnitudes,
    magnitudes_de,
    valor_numerico,
)

D = Decimal


# --- valor_numerico ---------------------------------------------------------------------------


def test_una_fraccion_vale_numerador_entre_denominador():
    """Mata 105 (`/ -> *`): 3/4 = 0,75 y no 3 x 4 = 12; 1/8 = 0,125 y no 8."""
    assert valor_numerico("3/4") == D("0.75")
    assert valor_numerico("1/8") == D("0.125")
    assert valor_numerico("0/5") == D("0")


def test_el_denominador_cero_no_es_una_cantidad_y_el_uno_si():
    """Mata 103 (`0 -> 1`): `3/0` es None; `7/1` = 7 (con la mutación sería None) y `3/0` ya no
    devolvería None sino que lanzaría la división entre cero."""
    assert valor_numerico("3/0") is None
    assert valor_numerico("7/1") == D("7")
    assert valor_numerico("1/1") == D("1")


# --- componentes: numero mixto ----------------------------------------------------------------


def test_un_entero_y_una_fraccion_propia_separados_por_espacio_son_un_mixto():
    """Mata 151 (`delete not`, `0 -> 1`), 153 (`/ -> *`), 158 (`or -> and`), 186 (`+ -> -`,
    `1 -> 0`) y 190 (`+ -> -`): `1 1/2` = 1 + 0,5 = 1,5 y es UN componente; `2 3/4 pulg` = 2,75."""
    assert componentes("tubo 1 1/2 pulg") == [
        Componente("tubo"),
        Componente("1 1/2", D("1.5")),
        Componente("pulg"),
    ]
    assert componentes("2 3/4 pulg") == [Componente("2 3/4", D("2.75")), Componente("pulg")]


def test_un_guion_entre_el_entero_y_la_fraccion_tambien_los_une():
    """Mata 158 (`== -> !=`, `or -> and`): `1-1/2"` y `1 - 1/2` son 1,5 (separación `-` y ` - `)."""
    assert componentes('1-1/2"') == [Componente("1 1/2", D("1.5")), Componente("pulg")]
    assert componentes("1 - 1/2 pulg") == [Componente("1 1/2", D("1.5")), Componente("pulg")]


def test_otro_signo_entre_el_entero_y_la_fraccion_los_separa():
    """Mata 158 (`== -> !=`): `90° 1/2"` es 90 (grados) y 1/2 pulg, no 90,5; el `°` no es ni
    espacio ni guion."""
    assert componentes('codo 90° 1/2"') == [
        Componente("codo"),
        Componente("90", D("90")),
        Componente("1/2", D("0.5")),
        Componente("pulg"),
    ]


def test_una_fraccion_impropia_o_nula_no_forma_mixto():
    """Mata 151 (`< -> <=` dos veces): `3/2` (n > d), `2/2` (n = d) y `0/2` (n = 0) no son
    fracciones propias; el entero y la fracción quedan como dos componentes."""
    assert componentes("1 3/2") == [Componente("1", D("1")), Componente("3/2", D("1.5"))]
    assert componentes("1 2/2") == [Componente("1", D("1")), Componente("2/2", D("1"))]
    assert componentes("1 0/2") == [Componente("1", D("1")), Componente("0/2", D("0"))]


def test_solo_un_entero_puro_abre_un_mixto():
    """Mata 183 (`and -> or`): `2.5 1/2` son dos cantidades (2,5 y 0,5), no un mixto de 3."""
    assert componentes("2.5 1/2") == [Componente("2.5", D("2.5")), Componente("1/2", D("0.5"))]


def test_una_palabra_antes_de_una_fraccion_no_abre_un_mixto():
    """Mata 184 (`and -> or`): `tubo 1/2 pulg` -> palabra, 0,5, palabra (con la mutación sumaría
    None + 0,5 y lanzaría TypeError)."""
    assert componentes("tubo 1/2 pulg") == [
        Componente("tubo"),
        Componente("1/2", D("0.5")),
        Componente("pulg"),
    ]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("4", [Componente("4", D("4"))]),
        ("tubo 4", [Componente("tubo"), Componente("4", D("4"))]),
    ],
)
def test_un_entero_al_final_no_busca_una_fraccion_siguiente(texto, esperado):
    """Mata 184 (`+ -> -`, `1 -> 0`, `< -> <=`, `and -> or`): con el entero en la última pieza no
    hay siguiente; las mutaciones leerían `piezas[indice + 1]` fuera de rango (IndexError)."""
    assert componentes(texto) == esperado


def test_un_punto_inicial_seguido_de_digito_es_cero_punto():
    """Mata 141 (`1 -> 0`): `.5` es 0,5 (con `[0:2]` el segundo carácter sería el punto y el
    token quedaría `5`); `.a` pierde el punto y queda la palabra `a`."""
    assert componentes(".5") == [Componente("0.5", D("0.5"))]
    assert componentes("tubo .a") == [Componente("tubo"), Componente("a")]


# --- magnitudes -------------------------------------------------------------------------------


def test_una_magnitud_es_una_cantidad_seguida_de_una_palabra_y_nada_mas():
    """Mata 207 (`and -> or`): en `tubo pvc 4 pulg` solo `4 pulg` es magnitud; `tubo pvc`
    (palabra-palabra) y un número seguido de otro número no lo son."""
    assert magnitudes("tubo pvc 4 pulg") == [Magnitud("4", D("4"), "pulg")]
    assert magnitudes("2 1/2 pulg x 3 m") == [
        Magnitud("2 1/2", D("2.5"), "pulg"),
        Magnitud("3", D("3"), "m"),
    ]
    assert magnitudes_de([Componente("4", D("4")), Componente("5", D("5"))]) == []


# --- formatear_decimal ------------------------------------------------------------------------


def test_con_decimales_redondea_half_up_a_esa_cantidad():
    """Mata 224 (`delete -`): cuantizar a 10^+2 en vez de 10^-2 daría `0E+2`; 1234,5678 a 2
    decimales es 1234,57 y 0,125 es 0,13 (HALF_UP, no 0,12 de HALF_EVEN)."""
    assert formatear_decimal(D("1234.5678"), 2) == "1234.57"
    assert formatear_decimal(D("0.125"), 2) == "0.13"
    assert formatear_decimal(D("2.5"), 0) == "3"
    assert formatear_decimal(D("7"), 2) == "7.00"


def test_sin_decimales_conserva_el_valor_y_recorta_los_ceros_finales():
    """Mata 229 (`or -> and`): con `and` todo texto no vacío se volvería `"0"`."""
    assert formatear_decimal(D("1.500")) == "1.5"
    assert formatear_decimal(D("100")) == "100"
    assert formatear_decimal(D("0.000")) == "0"
    assert formatear_decimal(D("1E+3")) == "1000"
    assert formatear_decimal(D("-0.250")) == "-0.25"
