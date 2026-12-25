"""La tabla de marcas de moneda de las cotizaciones (capacidad A, §3.6; tarea T5).

Una prueba por marca: cada una, sola y dentro de una línea de cotización, da su moneda. La tabla
vive en un solo lugar (`asistente/cotizaciones/monedas.py`); la línea base congelada tiene la suya
y no se toca (protocolo §3.7).
"""

from __future__ import annotations

import pytest

from asistente.cotizaciones.monedas import MARCAS, monedas_en

USD = frozenset({"USD"})
BS = frozenset({"Bs"})


def test_la_tabla_es_la_de_la_especificacion():
    assert dict(MARCAS) == {
        "$": "USD",
        "US$": "USD",
        "USD": "USD",
        "dólar": "USD",
        "dólares": "USD",
        "Bs": "Bs",
        "Bs.": "Bs",
        "Bs.S": "Bs",
        "bolívar": "Bs",
        "bolívares": "Bs",
    }


@pytest.mark.parametrize(
    ("marca", "linea", "moneda"),
    [
        ("$", "Cemento asfáltico AC-20 (kilo) ..... $1,00", USD),
        ("US$", "Cabilla de 1/2 a US$ 1,15 el kg", USD),
        ("USD", "Tubo de concreto de 36 a 114,35 USD por metro lineal", USD),
        ("dólar", "precio en dólar: 10,22 el saco", USD),
        ("dólares", "son 91,90 dólares la tonelada", USD),
        ("Bs", "Gasoil lt: Bs 23,76", BS),
        ("Bs.", "Piedra picada 3/4 (m3) ..... Bs. 1.574,64", BS),
        ("Bs.S", "Alquiler de motoniveladora Bs.S 32.593,10 x día", BS),
        ("bolívar", "precio fijado en bolívar: 370,00 el saco", BS),
        ("bolívares", "Arena lavada: 1.250,00 bolívares el m3", BS),
    ],
)
def test_cada_marca_da_su_moneda(marca: str, linea: str, moneda: frozenset[str]):
    assert monedas_en(marca) == moneda
    assert monedas_en(linea) == moneda


@pytest.mark.parametrize(
    ("texto", "moneda"),
    [
        ("DÓLARES", USD),  # sin importar mayúsculas
        ("son 90 dolares", USD),  # ni la tilde, que en un chat se omite
        ("bolivares", BS),
        ("bs 370,00", BS),
        ("Bs.250", BS),  # la abreviatura pegada a la cifra
        ("Bs.S. 32,593.10", BS),
        ("Calculado a tasa 47,33 Bs/$.", frozenset({"Bs", "USD"})),  # las dos
    ],
)
def test_la_marca_se_lee_sin_mayusculas_ni_tildes(texto: str, moneda: frozenset[str]):
    assert monedas_en(texto) == moneda


@pytest.mark.parametrize(
    "texto",
    [
        "- Cemento asfáltico AC-20: 0,82 el kg",  # sin marca
        "Precio en USDT 10",  # otra moneda que empieza como «USD»
        "Bsf 10",  # el bolívar fuerte, retirado: no es la marca «Bs»
        "abs 10",  # «bs» dentro de una palabra
        "dolarizado",  # «dólar» dentro de una palabra
        "",
    ],
)
def test_sin_marca_no_hay_moneda(texto: str):
    assert monedas_en(texto) == frozenset()
