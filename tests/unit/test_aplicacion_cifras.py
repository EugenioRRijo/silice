"""El intérprete único de las cifras que teclea la persona (regla de Eugenio, 2026-10-25).

«La coma para decimales y el punto para las decenas y centenas (miles), para que no haya
equivocaciones». Los oráculos están escritos a mano en `tests/fixtures/cifras_escritas.json`, que
también lee la prueba del navegador (`frontend-desktop/src/indicadores/cifraEscrita.test.ts`): las
dos implementaciones de la regla no pueden separarse sin que una de las dos pruebas falle.
"""

from __future__ import annotations

import inspect
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from aplicacion import cifras, consulta, plan_rendimientos
from aplicacion.cifras import (
    AYUDA_CIFRAS,
    BLANCOS,
    MENSAJE_CIFRA,
    MENSAJE_CIFRA_VACIA,
    PUNTO_DECIMAL_EN_COTIZACIONES,
    CifraInvalida,
    cifra_citada,
    cifra_escrita,
    cifras_en,
    cifras_ilegibles_en,
    cifras_sueltas_en,
    decimal_de_maquina,
    texto_de_cifra,
)
from aplicacion.plan_rendimientos import Duracion, PlanDemasiadoLargo, plan_por_rendimientos

ORACULO = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "cifras_escritas.json").read_text(encoding="utf-8")
)
MENSAJES = {"vacio": MENSAJE_CIFRA_VACIA, "formato": MENSAJE_CIFRA}


def test_los_mensajes_son_los_del_oraculo_compartido():
    assert ORACULO["mensajes"] == {"vacio": MENSAJE_CIFRA_VACIA, "formato": MENSAJE_CIFRA}
    assert ORACULO["ayuda"] == AYUDA_CIFRAS
    # El mensaje lleva tildes y los dos ejemplos de la regla, en lenguaje llano.
    assert "2,5" in MENSAJE_CIFRA and "1.234,56" in MENSAJE_CIFRA
    assert "número" in MENSAJE_CIFRA_VACIA


@pytest.mark.parametrize(
    ("texto", "valor"), [(c["texto"], c["valor"]) for c in ORACULO["aceptados"]]
)
def test_una_cifra_bien_escrita_se_lee_exacta(texto, valor):
    leido = cifra_escrita(texto)

    assert isinstance(leido, Decimal)
    # `format(..., "f")`: sin exponente y con los decimales que escribio la persona (2,50 -> 2.50).
    assert format(leido, "f") == valor


@pytest.mark.parametrize(
    ("texto", "error"), [(c["texto"], c["error"]) for c in ORACULO["rechazados"]]
)
def test_lo_ambiguo_o_anglosajon_se_rechaza_con_el_mensaje_llano(texto, error):
    with pytest.raises(CifraInvalida) as excinfo:
        cifra_escrita(texto)

    assert str(excinfo.value) == MENSAJES[error]
    # Es un ValueError: las capas que ya traducen ValueError a 422 o a su propio error lo atrapan.
    assert isinstance(excinfo.value, ValueError)


def test_el_mil_con_punto_no_se_lee_como_uno():
    """El defecto que motivó la regla: Componer leía «1.000» como 1 (un precio mil veces menor)."""
    assert cifra_escrita("1.000") == Decimal(1000)
    assert cifra_escrita("1.000,00") == Decimal(1000)


@pytest.mark.parametrize(
    ("valor", "texto"), [(c["valor"], c["texto"]) for c in ORACULO["escritura"]]
)
def test_un_decimal_se_escribe_como_lo_teclearia_la_persona(valor, texto):
    assert texto_de_cifra(Decimal(valor)) == texto


def test_los_blancos_que_se_recortan_son_los_del_oraculo():
    """El mismo conjunto en el servidor y en el navegador (`str.strip()` y `String.trim()` recortan
    conjuntos distintos: «﻿2,5» y «2,5» daban resultados distintos, árbitro ronda 1)."""
    assert BLANCOS == ORACULO["blancos"]


@pytest.mark.parametrize(
    ("valor", "texto"), [(c["valor"], c["texto"]) for c in ORACULO["escritura_no_canonica"]]
)
def test_un_decimal_no_canonico_se_escribe_igual_en_los_dos_lados(valor, texto):
    assert texto_de_cifra(Decimal(valor)) == texto


# Solo el servidor: la API nunca manda exponente; el navegador lo deja como llegó (oráculo).
@pytest.mark.parametrize(
    ("valor", "texto"), [("1E+2", "100"), ("1E+3", "1.000"), ("1E-7", "0,0000001"), ("-0", "0")]
)
def test_la_escritura_nunca_usa_exponente_ni_cero_negativo(valor, texto):
    assert texto_de_cifra(Decimal(valor)) == texto


@pytest.mark.parametrize(
    "valor",
    [c["valor"] for c in ORACULO["escritura"]] + [c["valor"] for c in ORACULO["aceptados"]],
)
def test_ida_y_vuelta_sin_perder_nada(valor):
    """Lo que la API pone en un campo editable y la persona no toca vuelve igual: «3.000» (tres
    con tres decimales) se escribe «3,000» y se vuelve a leer 3.000, nunca 3000."""
    decimal = Decimal(valor)
    assert format(cifra_escrita(texto_de_cifra(decimal)), "f") == format(decimal, "f")


@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-Infinity"])
def test_escribir_algo_que_no_es_un_monto_es_un_error_de_programacion(valor):
    with pytest.raises(ValueError, match="finito"):
        texto_de_cifra(Decimal(valor))


def test_nunca_pasa_por_float():
    assert "float(" not in inspect.getsource(cifras)


# --- la regla del decimal de máquina (tarea 1 del plan D-1, A1) -----------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("7.5", "7.5"),
        (" 7.5 ", "7.5"),
        ("-0.5", "-0.5"),
        ("12", "12"),
        ("-0.0", "0.0"),
        ("12345678901234567890.123456789012345", "12345678901234567890.123456789012345"),
    ],
)
def test_decimal_de_maquina_lee_el_punto_exacto(texto, esperado):
    assert decimal_de_maquina(texto) == Decimal(esperado)
    assert str(decimal_de_maquina(texto)) == esperado  # sin perder la escala ni el exponente


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "  ",
        "1e3",
        "1E-7",
        "1_000",
        "+5",
        "1,5",
        "1.234,5",
        ".5",
        "5.",
        "NaN",
        "Infinity",
        "-Infinity",
        "١٢",
        "１２",
        "1 000",
        "--1",
    ],
)
def test_decimal_de_maquina_rechaza_lo_que_no_es_el_contrato(texto):
    with pytest.raises(CifraInvalida, match="punto"):
        decimal_de_maquina(texto)


# --- la cifra citada (tarea 20 del plan D-1, A1-f; ADR 16) ----------------------------------------

CITADAS = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "cifras_citadas.json").read_text(encoding="utf-8")
)["casos"]


@pytest.mark.parametrize("caso", CITADAS, ids=lambda c: repr(c["texto"]))
@pytest.mark.parametrize(("con_punto", "columna"), [(False, "sin_punto"), (True, "con_punto")])
def test_cifra_citada_cumple_la_tabla(caso, con_punto, columna):
    esperado = caso[columna]
    if esperado is None:
        with pytest.raises(CifraInvalida):
            cifra_citada(caso["texto"], con_punto_decimal=con_punto)
    else:
        assert format(cifra_citada(caso["texto"], con_punto_decimal=con_punto), "f") == esperado


def test_la_capacidad_a_no_acepta_el_punto_de_maquina():
    assert PUNTO_DECIMAL_EN_COTIZACIONES is False


def test_a_y_b_leen_las_cifras_citadas_con_la_misma_funcion_y_cada_una_con_su_via_del_punto():
    """RF-227 y RNF-36: `cifras_en` es la regla única de las cifras citadas; B «no escribe otro
    lector». Los dos validadores usan el objeto de `aplicacion.cifras`, no una copia, y solo se
    separan en la constante del punto: con la de A, «7.5» no da ningún número (RF-227) y con la de
    B es 7,5 (RNF-36)."""
    from asistente.cotizaciones import validacion as de_a
    from asistente.sentido import validacion as de_b

    assert de_a.cifras_en is cifras_en
    assert de_b.cifras_en is cifras_en
    assert (PUNTO_DECIMAL_EN_COTIZACIONES, de_b.PUNTO_DECIMAL_EN_SENTIDO) == (False, True)
    assert cifras_en("7.5 sacos", con_punto_decimal=False) == ()
    assert cifras_en("7.5 sacos", con_punto_decimal=True) == (Decimal("7.5"),)


def test_cifra_citada_exige_declarar_la_via_del_punto():
    with pytest.raises(TypeError):
        cifra_citada("7.5")  # type: ignore[call-arg]


# --- las cifras de un texto citado (tarea T1 de la capacidad A, §3.6; ADR 16) ---------------------
# Oráculos escritos a mano, de la fila T1 de la §6 de
# `docs/especificaciones/2026-12-02-capacidad-a-design.md`: el resultado va en el orden del texto.


@pytest.mark.parametrize(
    ("texto", "con_punto", "esperado"),
    [
        ("Bs 1.250,00 c/u", False, (Decimal(1250),)),
        ("1,250.00", False, (Decimal(1250),)),  # P6 b: la forma anglosajona inequívoca
        ("1,25", False, (Decimal("1.25"),)),
        ("25 sacos a 12,5", False, (Decimal(25), Decimal("12.5"))),
        ("7.5", False, ()),  # P6 a: sin la vía del punto, «7.5» no es una cifra
        ("7.5", True, (Decimal("7.5"),)),
        ("fin de frase 30.", False, (Decimal(30),)),  # el punto de la frase no entra
        ("a 12,5, y 30", False, (Decimal("12.5"), Decimal(30))),  # ni la coma que sigue
        ("12,5 y otra vez 12,5", False, (Decimal("12.5"), Decimal("12.5"))),
        ("sin cifras", False, ()),
        ("a ,5 o .5", True, ()),  # «,5» no es cinco: la cifra no empieza tras una coma o un punto
        # El punto de una abreviatura («Bs.», §3.6) va pegado a una letra: la cifra sí empieza ahí.
        ("Bs.250", False, (Decimal(250),)),
        ("Bs.1.250,00 c/u", False, (Decimal("1250.00"),)),
        # Tras un punto que no va pegado a una letra, no: «$.5» es medio dólar, nunca 5.
        ("$.5", True, ()),
        (".5", True, ()),
        ("precio: .5 USD", True, ()),
        # Fronteras (revisión de T1, 2026-12-12): lo que no es cifra, punto ni coma separa.
        ("10-12", False, (Decimal(10), Decimal(12))),
        ("20/12/2026", False, (Decimal(20), Decimal(12), Decimal(2026))),
        ("16%", False, (Decimal(16),)),
        ("12,5kg", False, (Decimal("12.5"),)),
        ("25 sacos\na 12,5", False, (Decimal(25), Decimal("12.5"))),
        # El guion pegado a una letra se lee como signo: inocuo, porque la capa 1 rechaza el
        # precio que no es positivo (`precio_no_positivo`, §3.6), así que -1 nunca coincide.
        ("COT-001", False, (Decimal(-1),)),
    ],
)
def test_cifras_en_rastrea_y_lee_cada_cifra_del_texto(texto, con_punto, esperado):
    assert cifras_en(texto, con_punto_decimal=con_punto) == esperado


#: Lo que el rastreo encuentra dentro de los textos de `cifras_citadas.json` que no son una sola
#: cifra: lo que no es cifra, punto ni coma («e», «_», «+», el espacio) separa dos candidatos.
#: Por eso estas cuatro no coinciden al pie de la letra con la tabla: `cifra_citada` lee un texto
#: entero y `cifras_en` rastrea un texto libre. El número entero nunca aparece («1 000» da (1, 0),
#: no 1000); el riesgo aguas abajo, un precio de 1 citado con «1 000», lo cubre el guion hostil de
#: «miles con espacio» de la tarea T5 (§3.6 de la especificación de la capacidad A).
_PEDAZOS = {
    "1e3": ("1", "3"),
    "1_000": ("1", "0"),
    "+5": ("5",),
    "1 000": ("1", "0"),
}


@pytest.mark.parametrize("caso", CITADAS, ids=lambda c: repr(c["texto"]))
@pytest.mark.parametrize(("con_punto", "columna"), [(False, "sin_punto"), (True, "con_punto")])
def test_cifras_en_lee_cada_caso_de_la_tabla_como_cifra_citada(caso, con_punto, columna):
    """El contrato: la tabla de `cifra_citada` en los dos modos. Lo que la regla acepta sale solo,
    con su escala; lo que rechaza no aporta número (salvo los pedazos de `_PEDAZOS`)."""
    esperado = caso[columna]
    halladas = cifras_en(caso["texto"], con_punto_decimal=con_punto)
    if esperado is None:
        assert tuple(format(v, "f") for v in halladas) == _PEDAZOS.get(caso["texto"], ())
    else:
        assert tuple(format(v, "f") for v in halladas) == (esperado,)


def test_cifras_en_exige_declarar_la_via_del_punto():
    with pytest.raises(TypeError):
        cifras_en("7.5")  # type: ignore[call-arg]


# --- escribir los miles: una sola regla (tarea 24 del plan D-1, R11, H17) -------------------------
# Lo que escriben hoy las tres copias, fijado antes de unirlas: `_con_coma` completa a dos
# decimales y `texto_de_cifra` no, y así se quedan; solo se une el punto de miles.


@pytest.mark.parametrize(
    ("valor", "texto"),
    [
        ("1234.5", "1.234,50"),
        ("0", "0,00"),
        ("1000", "1.000,00"),
        ("1000.00", "1.000,00"),
        ("41.25", "41,25"),
        ("1234567.125", "1.234.567,125"),
        ("-1234.5", "-1.234,50"),
    ],
)
def test_la_tasa_del_bcv_se_escribe_con_miles_y_al_menos_dos_decimales(valor, texto):
    assert consulta._con_coma(Decimal(valor)) == texto


@pytest.mark.parametrize(("dias", "texto"), [(1234, "1.234"), (12345678, "12.345.678")])
def test_el_plan_demasiado_largo_dice_los_periodos_con_punto_de_miles(dias, texto):
    with pytest.raises(PlanDemasiadoLargo, match=rf"tendría {re.escape(texto)} períodos"):
        plan_por_rendimientos([Duracion("OBRA-01", Decimal(dias), "")])


def test_escribir_miles_es_una_sola_regla():
    """El punto de miles vive en `aplicacion/cifras.py`; las otras dos copias lo toman de allí."""
    from aplicacion.cifras import entero_con_miles

    assert [entero_con_miles(n) for n in (0, 999, 1000, 1234567, -1234567)] == [
        "0",
        "999",
        "1.000",
        "1.234.567",
        "-1.234.567",
    ]
    for modulo in (consulta, plan_rendimientos):
        assert ":,}" not in inspect.getsource(modulo), modulo.__name__


# --- cifras_ilegibles_en: lo que parece cifra y la regla no lee (capacidad B, revisión de T3) -----


@pytest.mark.parametrize(
    ("texto", "con_punto", "esperado"),
    [
        ("rinde 1,234 m3", True, ()),
        ("rinde 7.5", True, ()),
        ("rinde 7.5", False, ("7.5",)),
        ("pintura en m² y m³", True, ()),  # superíndices: no son cifras decimales (Nd)
        ("rinde \uff11\uff12", True, ("\uff11", "\uff12")),  # ancho completo
        ("rinde \u0661\u0662", True, ("\u0661", "\u0662")),  # arábigo-índicas
        ("rinde ,5", True, ("5",)),
        ("rinde .5", True, ("5",)),
        ("rinde 1..5", True, ("1..5",)),
        ("rinde 12,5,3", True, ("12,5,3",)),
        ("rinde 1.2.3", True, ("1.2.3",)),
        ("rinde 25.000.5", True, ("25.000.5",)),
        ("rinde 1,234 y deberia ser 1.2345,6", True, ("1.2345,6",)),
        ("USD \uff1110,22", True, ("\uff11",)),  # el tramo ASCII se lee; el dígito ancho queda
    ],
    ids=[
        "legible",
        "punto-con-la-via",
        "punto-sin-la-via",
        "superindices",
        "ancho-completo",
        "arabigas",
        "coma-inicial",
        "punto-inicial",
        "dos-puntos",
        "dos-comas",
        "dos-puntos-de-miles-mal",
        "miles-y-punto",
        "miles-y-coma-mal",
        "mezcla-ancho-y-ascii",
    ],
)
def test_cifras_ilegibles_en_da_los_candidatos_descartados_y_los_digitos_sueltos(
    texto, con_punto, esperado
):
    assert cifras_ilegibles_en(texto, con_punto_decimal=con_punto) == esperado


def test_cifras_ilegibles_en_y_cifras_en_se_reparten_el_texto():
    """Lo que `cifras_en` lee no sale como ilegible, y al revés: un solo rastreo."""
    texto = "12 sacos, 1..5 kg y 7,5 m"
    assert cifras_en(texto, con_punto_decimal=True) == (Decimal("12"), Decimal("7.5"))
    assert cifras_ilegibles_en(texto, con_punto_decimal=True) == ("1..5",)


# --- revisión de seguridad (2026-12-14): cifras_sueltas_en (A) y H7 en cifras_ilegibles_en (B) --


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Cemento 42.5 kg a 10,22", ()),
        ("ref. 12.3456 y 1..5", ()),
        ("1 m\u00b2, \u00bd pulgada, N\u00b0 4, \u2163", ()),
        ("rinde ,5", ("5",)),
        ("USD \uff1110,22", ("\uff11",)),
        ("USD 10\u00bd", ("\u00bd",)),
        ("USD \u00b910,22", ("\u00b9",)),
        ("USD 10,22\u00b2", ("\u00b2",)),
    ],
    ids=["punto-ascii", "candidatos-ascii", "simbolos-sueltos", "coma-inicial", "ancho",
         "medio-pegado", "superindice-delante", "superindice-detras"],
)  # fmt: skip
def test_cifras_sueltas_en_solo_cuenta_lo_que_el_rastreo_no_toma(texto, esperado):
    assert cifras_sueltas_en(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("rinde 10\u00bd", ("\u00bd",)),
        ("rinde \u00b91,234", ("\u00b9",)),
        ("rinde 1,234\u00b2", ("\u00b2",)),
        ("rinde 1.2.3 en m\u00b2", ("1.2.3",)),
    ],
)
def test_cifras_ilegibles_en_cuenta_tambien_los_numericos_pegados(texto, esperado):
    assert cifras_ilegibles_en(texto, con_punto_decimal=True) == esperado
