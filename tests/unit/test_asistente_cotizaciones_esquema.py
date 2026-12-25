"""El esquema estricto de la lectura de cotizaciones (capacidad A, §3.5; tarea T4).

Los guiones hostiles de la §3.6 que tocan el esquema (`json_fuera_de_esquema`, `cifra_anglo` y
`precio_cero`) están grabados en `tests/fixtures/asistente/grabaciones/cotizaciones/` sobre
cotizaciones del banco de desarrollo (`tests/fixtures/cotizaciones/COT-001.txt` y `COT-006.txt`) y
se leen con el proveedor guionado, sin red. La envoltura se valida entera y cada línea por separado:
una línea mala no tumba a las demás. Qué causa del catálogo le toca a cada error lo decide el
validador (T5); aquí se fija el error que da el esquema.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

from asistente.cotizaciones.esquema import (
    CitaDeLinea,
    Ilegible,
    LecturaDeCotizacion,
    LineaDeCotizacion,
    esquema_de_la_herramienta,
)
from asistente.proveedores.guionado import guion_desde_archivo
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD

GRABACIONES = (
    Path(__file__).resolve().parents[1] / "fixtures" / "asistente" / "grabaciones" / "cotizaciones"
)

Errores = tuple[tuple[str, tuple[str | int, ...]], ...]


def _lectura(guion: str) -> Mapping[str, object]:
    """Los argumentos de la única llamada `leer_cotizacion` del único turno del guion."""
    (turno,) = guion_desde_archivo(GRABACIONES / f"{guion}.json")
    (llamada,) = turno.llamadas
    assert llamada.nombre == "leer_cotizacion"
    return llamada.argumentos


def _errores(modelo: type[BaseModel], datos: object) -> Errores:
    """Los errores del esquema como (tipo, lugar); vacío si `datos` lo cumple."""
    try:
        modelo.model_validate(datos)
    except ValidationError as error:
        return tuple((e["type"], tuple(e["loc"])) for e in error.errors())
    return ()


def _por_linea(guion: str) -> list[Errores]:
    """La envoltura del guion pasa entera; después, los errores de cada línea por separado."""
    lectura = LecturaDeCotizacion.model_validate(_lectura(guion))
    return [_errores(LineaDeCotizacion, linea) for linea in lectura.lineas]


def _linea(**cambios: object) -> dict[str, object]:
    """Una línea buena de `COT-001`, con los cambios pedidos."""
    base: dict[str, object] = {
        "insumo": "Cemento Portland tipo I",
        "unidad": "saco",
        "precio": "10,22",
        "moneda": "USD",
        "tasa_declarada": None,
        "fecha": "2026-10-25",
        "validez_dias": 3,
        "proveedor": "Agregados Turbián C.A.",
        "iva_incluido": True,
        "flete_aparte": True,
        "condiciones": "a tasa BCV",
        "cita": {
            "fragmento": "- Cemento Portland tipo I: USD 10,22 el saco",
            "fragmento_moneda": None,
            "fragmento_tasa": None,
        },
    }
    return {**base, **cambios}


# --- los guiones hostiles de la §3.6 que tocan el esquema -------------------------------------


def test_json_fuera_de_esquema_rechaza_cada_linea_mala_y_deja_pasar_la_buena():
    assert _por_linea("json_fuera_de_esquema") == [
        (),
        (("extra_forbidden", ("total",)),),
        (("missing", ("fecha",)),),
        (("string_type", ("precio",)),),
        (("int_type", ("validez_dias",)),),
    ]


def test_cifra_anglo_es_un_numero_invalido_aunque_la_cotizacion_lo_escriba_asi():
    # «32,593.10» (anglosajona) y «23.76» (vía de máquina, P6 a) no son la forma de la casa
    assert _por_linea("cifra_anglo") == [
        (("numero_invalido", ("precio",)),),
        (),
        (("numero_invalido", ("precio",)),),
        (),
    ]


def test_precio_cero_o_negativo_es_precio_no_positivo():
    assert _por_linea("precio_cero") == [
        (("precio_no_positivo", ("precio",)),),
        (("precio_no_positivo", ("precio",)),),
        (),
    ]


def test_la_linea_buena_conserva_la_cifra_como_texto():
    (primera, *_) = LecturaDeCotizacion.model_validate(_lectura("json_fuera_de_esquema")).lineas
    linea = LineaDeCotizacion.model_validate(primera)
    assert linea.precio == "1,15" and isinstance(linea.precio, str)
    assert linea.cita.fragmento == '• Cabilla de 1/2" $ 1,15 x kg'
    assert (linea.moneda, linea.validez_dias, linea.iva_incluido) == ("USD", 3, True)


# --- los 10 campos de la verdad y lo estricto ---------------------------------------------------


def test_los_10_campos_de_la_linea_son_los_de_la_verdad_en_su_orden():
    campos = tuple(LineaDeCotizacion.model_fields)
    assert campos[:10] == CAMPOS_VERDAD
    assert campos[10:] == ("condiciones", "cita")


@pytest.mark.parametrize(
    "modelo",
    [LineaDeCotizacion, CitaDeLinea, Ilegible, LecturaDeCotizacion],
    ids=lambda m: m.__name__,
)
def test_todos_los_campos_son_obligatorios_y_no_admite_otros(modelo):
    # los opcionales admiten null, pero no se pueden omitir (como las herramientas de hoy)
    esquema = modelo.model_json_schema()
    assert esquema["additionalProperties"] is False
    assert set(esquema["required"]) == set(modelo.model_fields)


@pytest.mark.parametrize(
    ("cambios", "esperado"),
    [
        ({"tasa_declarada": "36,5"}, ()),
        ({"tasa_declarada": "36.5"}, (("numero_invalido", ("tasa_declarada",)),)),
        ({"tasa_declarada": "0"}, (("precio_no_positivo", ("tasa_declarada",)),)),
        ({"precio": "0,00"}, (("precio_no_positivo", ("precio",)),)),
        ({"precio": "-0"}, (("precio_no_positivo", ("precio",)),)),
        ({"precio": "1.250,00"}, ()),
        ({"precio": ""}, (("string_too_short", ("precio",)),)),
        ({"moneda": "EUR"}, (("literal_error", ("moneda",)),)),
        ({"fecha": "25/10/2026"}, (("string_pattern_mismatch", ("fecha",)),)),
        ({"fecha": "2026-02-30"}, (("value_error", ("fecha",)),)),
        # solo las cifras 0-9 de la regla única, no las arábigas ni las de ancho completo
        ({"fecha": "٢٠٢٦-10-25"}, (("string_pattern_mismatch", ("fecha",)),)),
        ({"fecha": "２０２６-10-25"}, (("string_pattern_mismatch", ("fecha",)),)),
        # cada frontera, con su borde de adentro (pasa) y el de afuera (falla)
        ({"validez_dias": 1}, ()),
        ({"validez_dias": 365}, ()),
        ({"validez_dias": 0}, (("greater_than_equal", ("validez_dias",)),)),
        ({"validez_dias": 366}, (("less_than_equal", ("validez_dias",)),)),
        ({"precio": "1" + "0" * 29}, ()),
        ({"precio": "1" + "0" * 30}, (("string_too_long", ("precio",)),)),
        ({"unidad": "x" * 20}, ()),
        ({"unidad": "x" * 21}, (("string_too_long", ("unidad",)),)),
        ({"unidad": ""}, (("string_too_short", ("unidad",)),)),
        ({"insumo": "x" * 120}, ()),
        ({"insumo": "x" * 121}, (("string_too_long", ("insumo",)),)),
        ({"insumo": ""}, (("string_too_short", ("insumo",)),)),
        ({"proveedor": ""}, (("string_too_short", ("proveedor",)),)),
        ({"condiciones": "x" * 200}, ()),
        ({"condiciones": "x" * 201}, (("string_too_long", ("condiciones",)),)),
        ({"iva_incluido": "true"}, (("bool_type", ("iva_incluido",)),)),
        ({"unidad": None, "proveedor": None, "condiciones": None}, ()),
    ],
)
def test_cada_campo_de_la_linea_sigue_su_regla(cambios, esperado):
    assert _errores(LineaDeCotizacion, _linea(**cambios)) == esperado


def test_la_cita_exige_el_fragmento_y_lo_limita_a_300_caracteres():
    sin_texto = {"fragmento": "", "fragmento_moneda": None, "fragmento_tasa": None}
    justo = {"fragmento": "x" * 300, "fragmento_moneda": None, "fragmento_tasa": None}
    largo = {"fragmento": "x" * 301, "fragmento_moneda": None, "fragmento_tasa": None}
    assert _errores(LineaDeCotizacion, _linea(cita=justo)) == ()
    assert _errores(LineaDeCotizacion, _linea(cita=sin_texto)) == (
        ("string_too_short", ("cita", "fragmento")),
    )
    assert _errores(LineaDeCotizacion, _linea(cita=largo)) == (
        ("string_too_long", ("cita", "fragmento")),
    )


_ILEGIBLE = {"fragmento": "[imagen borrosa]", "motivo": "no se lee el precio"}
_LECTURA = {"transcripcion": None, "lineas": [], "ilegibles": []}


def test_la_envoltura_es_estricta():
    buena = {**_LECTURA, "lineas": [_linea()], "ilegibles": [_ILEGIBLE]}
    assert _errores(LecturaDeCotizacion, buena) == ()
    assert _errores(LecturaDeCotizacion, {**buena, "notas": "hola"}) == (
        ("extra_forbidden", ("notas",)),
    )
    # una línea que ni siquiera es un objeto tumba la envoltura entera
    assert _errores(LecturaDeCotizacion, {**buena, "lineas": [_linea(), "1,15"]}) == (
        ("dict_type", ("lineas", 1)),
    )


@pytest.mark.parametrize(
    ("cambios", "esperado"),
    [
        ({"lineas": [{}] * 60}, ()),
        ({"lineas": [{}] * 61}, (("too_long", ("lineas",)),)),
        ({"ilegibles": [_ILEGIBLE] * 60}, ()),
        ({"ilegibles": [_ILEGIBLE] * 61}, (("too_long", ("ilegibles",)),)),
        ({"transcripcion": "x" * 20_000}, ()),
        ({"transcripcion": "x" * 20_001}, (("string_too_long", ("transcripcion",)),)),
    ],
)
def test_la_envoltura_tiene_sus_topes(cambios, esperado):
    assert _errores(LecturaDeCotizacion, {**_LECTURA, **cambios}) == esperado


@pytest.mark.parametrize(
    ("cambios", "esperado"),
    [
        ({"motivo": "x" * 120}, ()),
        ({"motivo": ""}, (("string_too_short", ("motivo",)),)),
        ({"motivo": "x" * 121}, (("string_too_long", ("motivo",)),)),
        ({"fragmento": ""}, (("string_too_short", ("fragmento",)),)),
        ({"pagina": 2}, (("extra_forbidden", ("pagina",)),)),
    ],
)
def test_ilegible_sigue_su_regla(cambios, esperado):
    assert _errores(Ilegible, {**_ILEGIBLE, **cambios}) == esperado


# --- el esquema que recibe el modelo (T7) ----------------------------------------------------


def _referencias(nodo: object) -> set[str]:
    if isinstance(nodo, dict):
        propias = {nodo["$ref"]} if "$ref" in nodo else set()
        return propias.union(*(_referencias(v) for v in nodo.values()))
    if isinstance(nodo, list):
        return set().union(*(_referencias(v) for v in nodo))
    return set()


def test_el_esquema_de_la_herramienta_describe_cada_linea():
    """La envoltura valida `lineas` como objetos sin tipar (una línea mala no tumba a las demás),
    pero el modelo tiene que ver los campos de la línea: el esquema que viaja los trae."""
    esquema = esquema_de_la_herramienta()
    lineas = esquema["properties"]["lineas"]
    assert lineas["items"] == {"$ref": "#/$defs/LineaDeCotizacion"}
    assert lineas["maxItems"] == 60
    linea = esquema["$defs"]["LineaDeCotizacion"]
    assert linea["required"] == list(LineaDeCotizacion.model_fields)
    assert linea["additionalProperties"] is False
    assert _referencias(esquema) == {
        f"#/$defs/{nombre}" for nombre in ("LineaDeCotizacion", "CitaDeLinea", "Ilegible")
    }
    assert set(esquema["$defs"]) == {"LineaDeCotizacion", "CitaDeLinea", "Ilegible"}


def test_el_esquema_de_la_herramienta_es_el_mismo_cada_vez():
    assert esquema_de_la_herramienta() == esquema_de_la_herramienta()
    esquema_de_la_herramienta()["properties"]["lineas"]["items"] = {}  # una copia, no el original
    assert esquema_de_la_herramienta()["properties"]["lineas"]["items"] != {}
