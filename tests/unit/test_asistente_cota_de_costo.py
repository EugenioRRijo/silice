"""Las piezas puras de la cota de costo (diseño de la corrida, §5 y §9; capacidad A, T7, RNF-32).

`cota = fichas de entrada × tarifa de entrada + tope de salida × tarifa de salida`, por millón de
fichas. Las fichas de entrada las cuenta UNA función, `fichas_de_entrada_cota`: los bytes UTF-8 de
`a_json` aplicado a todo lo que se envía. Los oráculos se escribieron a mano: la cadena JSON exacta
de un envío mínimo y las cuentas de la cota.
"""

from __future__ import annotations

import base64
from decimal import Decimal

import pytest

from asistente import privacidad, registro
from asistente.proveedores import base
from asistente.proveedores.base import (
    Adjunto,
    EsquemaHerramienta,
    LlamadaHerramienta,
    Mensaje,
    ResultadoHerramienta,
    Tarifa,
    a_json,
    fichas_de_entrada_cota,
)

OPUS = Tarifa(Decimal(4), Decimal(20), Decimal("0.2"), Decimal(5))


# --- a_json es una sola ----------------------------------------------------------------------


def test_a_json_es_una_sola_y_la_importan_privacidad_y_registro():
    assert privacidad.a_json is base.a_json
    assert registro.a_json is base.a_json
    assert not hasattr(registro, "_json")


def test_a_json_ordena_las_claves_sin_espacios_y_sin_escapar_las_tildes():
    assert a_json({"b": 1, "a": "ñ", "c": [None, True]}) == '{"a":"ñ","b":1,"c":[null,true]}'


# --- Tarifa.cota -----------------------------------------------------------------------------


def test_la_cota_cobra_la_entrada_a_lo_mas_caro_entre_entrada_y_escritura_de_cache():
    """H2 de la revisión de T7: `claude.py` marca bloques con `cache_control`, y escribir en la
    caché (5 USD por millón en Opus) cuesta más que la entrada (4). La cota cobra cada ficha de
    entrada a lo más caro de los dos: 10 000·5/10⁶ + 4 096·20/10⁶ = 0,05 + 0,08192 = 0,13192 USD."""
    assert OPUS.cota(10_000, 4_096) == Decimal("0.13192")
    assert OPUS.cota(0, 0) == 0


def test_sin_escritura_de_cache_mas_cara_la_entrada_va_a_su_tarifa():
    # 10 000·4/10⁶ + 4 096·20/10⁶ = 0,04 + 0,08192 = 0,12192 USD; la lectura de caché (0,2) es
    # más barata que la entrada y no cuenta.
    sin_escritura = Tarifa(Decimal(4), Decimal(20), Decimal("0.2"), Decimal(0))
    assert sin_escritura.cota(10_000, 4_096) == Decimal("0.12192")


def test_la_cota_del_modelo_local_es_cero():
    assert Tarifa(Decimal(0), Decimal(0)).cota(1_000_000, 4_096) == 0


@pytest.mark.parametrize(("entrada", "salida"), [(-1, 0), (0, -1)])
def test_la_cota_no_admite_fichas_negativas(entrada: int, salida: int):
    with pytest.raises(ValueError, match="negativ"):
        OPUS.cota(entrada, salida)


# --- fichas_de_entrada_cota ------------------------------------------------------------------


def test_un_envio_minimo_cuenta_los_bytes_de_su_json_escrito_a_mano():
    escrito_a_mano = (
        '{"esquema_salida":null,"herramientas":[],'
        '"mensajes":[{"llamadas":[],"resultados":[],"rol":"usuario","texto":"c"}],'
        '"sistema":"ab"}'
    )
    assert fichas_de_entrada_cota("ab", (Mensaje("usuario", "c"),), ()) == len(escrito_a_mano)


def test_cuenta_bytes_y_no_caracteres():
    # «ñ» ocupa dos bytes en UTF-8: un byte más que «n».
    assert fichas_de_entrada_cota("ñ", (), ()) == fichas_de_entrada_cota("n", (), ()) + 1


def test_un_sistema_mas_largo_sube_la_cota():
    corto = fichas_de_entrada_cota("Lee la cotizacion.", (), ())
    largo = fichas_de_entrada_cota("Lee la cotizacion con cuidado.", (), ())
    assert largo == corto + len(" con cuidado")
    assert OPUS.cota(largo, 4_096) > OPUS.cota(corto, 4_096)


def test_cuenta_los_mensajes_las_herramientas_y_el_esquema_de_salida():
    vacio = fichas_de_entrada_cota("s", (), ())
    herramienta = EsquemaHerramienta("leer", "lee", {"type": "object"})
    llamada = LlamadaHerramienta("c1", "leer", {"precio": "1,00"})
    resultado = ResultadoHerramienta("c1", "ok")
    assert fichas_de_entrada_cota("s", (Mensaje("usuario", "x"),), ()) > vacio
    assert fichas_de_entrada_cota("s", (), (herramienta,)) > vacio
    assert fichas_de_entrada_cota("s", (), (), {"type": "object"}) > vacio
    con_llamada = fichas_de_entrada_cota("s", (Mensaje("asistente", llamadas=(llamada,)),), ())
    assert con_llamada > fichas_de_entrada_cota("s", (Mensaje("asistente"),), ())
    con_resultado = fichas_de_entrada_cota("s", (Mensaje("usuario", resultados=(resultado,)),), ())
    assert con_resultado > fichas_de_entrada_cota("s", (Mensaje("usuario"),), ())


def test_un_adjunto_suma_sus_bytes_en_base64():
    datos = b"\x89PNG" + b"x" * 296  # 300 bytes: 400 en base64
    adjunto = Adjunto("image/png", datos)
    con = fichas_de_entrada_cota("s", (Mensaje("usuario", adjuntos=(adjunto,)),), ())
    sin = fichas_de_entrada_cota("s", (Mensaje("usuario"),), ())
    assert con - sin == len(base64.b64encode(datos)) == 400
