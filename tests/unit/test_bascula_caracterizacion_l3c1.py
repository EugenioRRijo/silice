"""Caracterizacion de la lectura de cifras y de la evaluacion de filas del lector de bascula.

Casos CONSTRUIDOS; los valores esperados estan escritos a mano (no salen de la funcion bajo
prueba). Fijan la conducta antes de partir `_numero_de_texto` y `_evaluar` en piezas.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from produccion.conectores import bascula
from produccion.conectores.bascula import PesajeDudoso, PesajeLeido, leer

HOY = date(2026, 10, 18)
D = Decimal


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("5", D("5")),
        ("+5", D("5")),
        ("-5", D("-5")),
        ("  7  ", D("7")),
        ("1.234,56", D("1234.56")),
        ("1,234.56", D("1234.56")),
        ("1.234.567", D("1234567")),
        ("1,234,567", D("1234567")),
        ("1.234.567,5", D("1234567.5")),
        ("12,5", D("12.5")),
        ("12.5", D("12.5")),
        ("0,500", D("0.500")),
        ("0.123", D("0.123")),
        ("1234,567", D("1234.567")),
        ("123456789012345678", D("123456789012345678")),
        ("-1.000,5", D("-1000.5")),
        ("12.345,67", D("12345.67")),
        ("0.123.456,7", D("123456.7")),
    ],
)
def test_numero_de_texto_valores(texto: str, esperado: Decimal) -> None:
    valor = bascula._numero_de_texto(texto)
    assert valor == esperado
    assert str(valor) == str(esperado)


@pytest.mark.parametrize("texto", ["1.234", "1,234", "999,999", "100.000", "5,123", "-1,234"])
def test_numero_de_texto_ambiguo(texto: str) -> None:
    with pytest.raises(bascula._NumeroAmbiguoError):
        bascula._numero_de_texto(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "+",
        "-",
        "abc",
        "1e5",
        ".5",
        "5.",
        ",5",
        "5,",
        "1.,2",
        "1.23.4",
        "12,3,4",
        "1,2.3,4",
        "1.234,56,7",
        "1.234.56,7",
        "1,234.56.7",
        "1234.567,5",
        "1234.567.890",
        "1.2345.678",
        "1234567890123456789",
        "1 000",
        "--5",
    ],
)
def test_numero_de_texto_ilegible(texto: str) -> None:
    with pytest.raises(bascula._NumeroIlegibleError):
        bascula._numero_de_texto(texto)


@pytest.mark.parametrize(
    ("celda", "esperado"),
    [
        (5, D("5")),
        (2.5, D("2.5")),
        (D("3.25"), D("3.25")),
        ("1.234,5", D("1234.5")),
    ],
)
def test_numero_de_celda_valida(celda: object, esperado: Decimal) -> None:
    assert bascula._numero(celda) == esperado


@pytest.mark.parametrize(
    "celda",
    [True, float("inf"), float("nan"), D("NaN"), D("Infinity"), 10**15, "1" + "0" * 15, [1], b"5"],
)
def test_numero_de_celda_ilegible(celda: object) -> None:
    with pytest.raises(bascula._NumeroIlegibleError):
        bascula._numero(celda)


def _evaluar(fila, columnas, unidad="kg", vistos=None, numero=9):
    return bascula._evaluar(
        fila,
        columnas,
        unidad=unidad,
        fecha_referencia=HOY,
        vistos=set() if vistos is None else vistos,
        numero_de_fila=numero,
    )


TODAS = {
    "ticket": 0,
    "fecha": 1,
    "placa": 2,
    "cliente": 3,
    "material": 4,
    "bruto": 5,
    "tara": 6,
    "neto": 7,
}


def test_evaluar_fila_completa_en_kg_y_en_t() -> None:
    fila = ["T-1", "2026-10-15", "P1", "C1", "ARENA", "40000", "15000", "25000"]
    esperado_kg = PesajeLeido(
        9, "T-1", date(2026, 10, 15), "P1", "C1", "ARENA", D("40"), D("15"), D("25")
    )
    assert _evaluar(fila, TODAS) == esperado_kg
    fila_t = ["T-1", "2026-10-15", "P1", "C1", "ARENA", "40", "15", "25"]
    assert _evaluar(fila_t, TODAS, unidad="t") == esperado_kg


def test_evaluar_reclama_el_ticket_aunque_la_fila_sea_dudosa() -> None:
    vistos: set[str] = set()
    fila = ["T-1", "x", "", "", "ARENA", "1", "1", "1"]
    assert _evaluar(fila, TODAS, vistos=vistos).motivo == "fecha ilegible"
    assert vistos == {"T-1"}
    assert _evaluar(fila, TODAS, vistos=vistos).motivo == "ticket repetido en el archivo"
    sin_ticket = _evaluar(["", "x"], TODAS, vistos=vistos)
    assert sin_ticket.motivo == "falta el ticket"
    assert vistos == {"T-1"}


def test_evaluar_dudoso_conserva_los_textos_de_la_fila() -> None:
    fila = ["T-5", "2026-10-15", " P5 ", "C5", "ARENA", 40000.0, "45000", None]
    assert _evaluar(fila, TODAS) == PesajeDudoso(
        fila=9,
        ticket="T-5",
        fecha_texto="2026-10-15",
        placa="P5",
        material="ARENA",
        bruto_texto="40000",
        tara_texto="45000",
        neto_texto="",
        motivo="tara mayor o igual que el bruto",
    )


def test_evaluar_neto_vacio_con_bruto_y_tara_se_calcula() -> None:
    fila = ["T-1", "2026-10-15", "P", "C", "ARENA", "40000", "15000", ""]
    assert _evaluar(fila, TODAS).neto_t == D("25")
    fila_corta = ["T-1", "2026-10-15", "P", "C", "ARENA", "40000", "15000"]
    assert _evaluar(fila_corta, TODAS).neto_t == D("25")


@pytest.mark.parametrize("vacio", ["bruto", "tara"])
def test_evaluar_bruto_o_tara_vacios_son_peso_ilegible(vacio: str) -> None:
    fila = ["T-1", "2026-10-15", "P", "C", "ARENA", "40000", "15000", "25000"]
    fila[TODAS[vacio]] = "  "
    assert _evaluar(fila, TODAS).motivo == "peso ilegible"


def test_evaluar_solo_neto_vacio_es_peso_ilegible() -> None:
    columnas = {"ticket": 0, "fecha": 1, "material": 2, "neto": 3}
    assert _evaluar(["T-1", "2026-10-15", "ARENA", ""], columnas).motivo == "peso ilegible"
    assert (
        _evaluar(["T-1", "2026-10-15", "ARENA"], {**columnas, "neto": 9}).motivo == "peso ilegible"
    )


def test_evaluar_solo_neto_y_solo_tara_o_bruto() -> None:
    solo_neto = {"ticket": 0, "fecha": 1, "material": 2, "neto": 3}
    leido = _evaluar(["T-1", "2026-10-15", "ARENA", "28300"], solo_neto)
    assert (leido.bruto_t, leido.tara_t, leido.neto_t) == (D(0), D(0), D("28.3"))
    assert _evaluar(["T-1", "2026-10-15", "ARENA", "-1"], solo_neto).motivo == "peso negativo"
    solo_bruto = {"ticket": 0, "fecha": 1, "material": 2, "bruto": 3}
    leido = _evaluar(["T-1", "2026-10-15", "ARENA", "5000"], solo_bruto)
    assert (leido.bruto_t, leido.tara_t, leido.neto_t) == (D("5"), D(0), D("5"))
    solo_tara = {"ticket": 0, "fecha": 1, "material": 2, "tara": 3}
    assert _evaluar(["T-1", "2026-10-15", "ARENA", "-5"], solo_tara).motivo == "peso negativo"


def test_evaluar_tolerancia_del_neto_en_el_borde() -> None:
    base = ["T-1", "2026-10-15", "P", "C", "ARENA", "40000", "15000"]
    tolerancia_kg = bascula.TOLERANCIA_NETO_T * 1000
    dentro = str(D(25000) + tolerancia_kg)
    fuera = str(D(25000) + tolerancia_kg + D("0.001"))
    ok = _evaluar([*base, dentro], TODAS)
    assert isinstance(ok, PesajeLeido) and ok.neto_t == D(dentro) / 1000
    assert _evaluar([*base, fuera], TODAS).motivo == "neto distinto de bruto − tara"
    menos = str(D(25000) - tolerancia_kg - D("0.001"))
    assert _evaluar([*base, menos], TODAS).motivo == "neto distinto de bruto − tara"


def test_evaluar_neto_ambiguo_o_ilegible_gana_sobre_el_resto() -> None:
    base = ["T-1", "2026-10-15", "P", "C", "ARENA", "40000", "15000"]
    assert _evaluar([*base, "1,234"], TODAS).motivo == "número ambiguo"
    assert _evaluar([*base, "x"], TODAS).motivo == "peso ilegible"
    # Con bruto y tara, un neto negativo no es «peso negativo»: lo atrapa la regla del neto.
    assert _evaluar([*base, "-5"], TODAS).motivo == "neto distinto de bruto − tara"


def test_evaluar_fecha_de_hoy_se_lee_y_la_celda_corta_no_falla() -> None:
    columnas = {"ticket": 0, "fecha": 1, "material": 2, "neto": 3}
    assert isinstance(_evaluar(["T-1", "2026-10-18", "ARENA", "1000"], columnas), PesajeLeido)
    assert _evaluar(["T-1"], columnas).motivo == "fecha ilegible"
    assert _evaluar(["T-1", "2026-10-19", "ARENA", "1000"], columnas).motivo == "fecha futura"


def test_leer_ignora_filas_vacias_y_cuenta_en_la_numeracion_con_unidad_dada() -> None:
    datos = "Ticket;Fecha;Material;Neto\nT-1;2026-10-15;ARENA;28,3\n;;;\nT-2;2026-10-15;ARENA;5\n"
    lectura = leer(datos.encode(), "r.csv", fecha_referencia=HOY, unidad_peso="t")
    assert [(p.fila, p.ticket, p.neto_t) for p in lectura.pesajes] == [
        (2, "T-1", D("28.3")),
        (4, "T-2", D("5")),
    ]
    assert lectura.dudosos == ()
