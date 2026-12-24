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


# --- F9: la cuenta por imagen y por página que publica el proveedor ---------------------------
# Google, aistudio.google.com/docs/media-resolution (consultada el 2026-12-18): en Gemini 3 y 4 una
# imagen cuenta 1.120 fichas por omisión y un PDF 560 por página más su texto nativo.

GEMINI = base.FichasPorAdjunto(imagen=1_120, pagina_pdf=560)
#: Gemini Helium, nivel Standard (`asistente/precios_ia.json`): 1,50 USD por millón de entrada.
HELIUM = Tarifa(Decimal("1.50"), Decimal("7.50"), Decimal("0.075"), Decimal(0))


def _sin_pdf(_datos: bytes) -> tuple[int, str]:
    raise AssertionError("una imagen no se lee como PDF")


def _diferencia(adjunto: Adjunto, por_adjunto) -> int:
    con = fichas_de_entrada_cota(
        "s", (Mensaje("usuario", adjuntos=(adjunto,)),), (), por_adjunto=por_adjunto
    )
    return con - fichas_de_entrada_cota("s", (Mensaje("usuario"),), ())


@pytest.mark.parametrize("tipo", ["image/png", "image/jpeg"])
def test_con_la_cuenta_del_proveedor_una_imagen_de_50_kb_cuenta_1120_fichas(tipo):
    """Una imagen de 50 KB son 68.268 bytes en base64 (la cota de antes la negaba con Helium);
    con la cuenta de Google son 1.120 fichas: 1.120 · 1,50 / 10⁶ = 0,00168 USD."""
    firma = b"\x89PNG\r\n\x1a\n" if tipo == "image/png" else b"\xff\xd8\xff"
    imagen = Adjunto(tipo, firma + b"x" * (50 * 1024 - len(firma)))
    assert len(base64.b64encode(imagen.datos)) == 68_268
    assert _diferencia(imagen, lambda a: GEMINI.fichas(a, _sin_pdf)) == 1_120
    assert HELIUM.cota(1_120, 0) == Decimal("0.00168")


def test_un_pdf_cuenta_560_por_pagina_mas_los_bytes_de_su_texto_nativo():
    """3 páginas y 200 bytes de texto nativo: 3 · 560 + 200 = 1.880 fichas."""
    pdf = Adjunto("application/pdf", b"%PDF-1.7 de tres paginas")
    leidos: list[bytes] = []

    def leer(datos: bytes) -> tuple[int, str]:
        leidos.append(datos)
        return 3, "x" * 200

    assert _diferencia(pdf, lambda a: GEMINI.fichas(a, leer)) == 1_880
    assert leidos == [pdf.datos]


def test_el_texto_nativo_cuenta_sus_bytes_utf8_y_no_sus_caracteres():
    """«ñ» ocupa 2 bytes en UTF-8: 1 página y 100 «ñ» son 560 + 200 = 760."""
    pdf = Adjunto("application/pdf", b"%PDF-1.7")
    assert GEMINI.fichas(pdf, lambda _d: (1, "ñ" * 100)) == 760


def test_un_pdf_que_no_se_puede_leer_no_tiene_cota():
    pdf = Adjunto("application/pdf", b"%PDF-1.7 roto")

    def ilegible(_datos: bytes) -> tuple[int, str]:
        raise base.AdjuntoSinCota("no se puede leer")

    with pytest.raises(base.AdjuntoSinCota):
        fichas_de_entrada_cota(
            "s", (Mensaje("usuario", adjuntos=(pdf,)),), (),
            por_adjunto=lambda a: GEMINI.fichas(a, ilegible),
        )


@pytest.mark.parametrize(("imagen", "pagina_pdf"), [(0, 560), (1_120, 0), (-1, 560)])
def test_la_cuenta_declarada_es_positiva(imagen: int, pagina_pdf: int):
    with pytest.raises(ValueError, match="positiv"):
        base.FichasPorAdjunto(imagen=imagen, pagina_pdf=pagina_pdf)


def test_sin_cuenta_declarada_se_cuenta_en_base64_y_un_atributo_que_no_es_cuenta_no_vale():
    """Ollama y el guionado por omisión no declaran cuenta (no admiten adjuntos): la cota los cuenta
    en base64, como antes. Un `fichas_por_adjunto` que no es una `FichasPorAdjunto` (un entero que
    alguien escribió a mano) no se toma por cuenta. Gemini y Claude: `test_proveedor_gemini.py`."""
    from asistente.proveedores.guionado import ProveedorGuionado
    from asistente.proveedores.ollama_local import ProveedorOllama

    class DeclaraUnEntero:
        fichas_por_adjunto = 1_120

    local = ProveedorOllama("m", version_minima=(0, 35, 0), resolver=lambda *_: [])
    assert base.fichas_por_adjunto(local) is None
    assert base.fichas_por_adjunto(ProveedorGuionado([])) is None
    assert base.fichas_por_adjunto(DeclaraUnEntero()) is None
    imagen = Adjunto("image/png", b"\x89PNG" + b"x" * 296)
    assert _diferencia(imagen, base.fichas_en_base64) == 400


def test_dos_imagenes_suman_dos_veces_1120():
    """Cada adjunto suma lo suyo: dos imágenes son 2 · 1.120 = 2.240 fichas."""
    a = Adjunto("image/png", b"\x89PNG\r\n\x1a\n a")
    b = Adjunto("image/jpeg", b"\xff\xd8\xff b")
    mensaje = Mensaje("usuario", adjuntos=(a, b))
    con = fichas_de_entrada_cota(
        "s", (mensaje,), (), por_adjunto=lambda x: GEMINI.fichas(x, _sin_pdf)
    )
    assert con - fichas_de_entrada_cota("s", (Mensaje("usuario"),), ()) == 2_240


@pytest.mark.parametrize("tipo", ["text/plain", "Application/PDF", "image/gif", ""])
def test_un_tipo_fuera_de_la_lista_cerrada_no_tiene_cota(tipo: str):
    """B1 de la revisión de seguridad: solo `image/png` e `image/jpeg` cuentan como imagen y solo
    `application/pdf` como PDF; cualquier otro tipo no se cuenta como imagen."""
    raro = Adjunto(tipo, b"%PDF-1.7")  # type: ignore[arg-type]
    with pytest.raises(base.AdjuntoSinCota):
        GEMINI.fichas(raro, _sin_pdf)


@pytest.mark.parametrize("paginas", [0, -1])
def test_un_pdf_sin_paginas_no_tiene_cota(paginas: int):
    """A1 de la revisión de seguridad: 0 páginas darían una cota de 0 fichas."""
    pdf = Adjunto("application/pdf", b"%PDF-1.7")
    with pytest.raises(base.AdjuntoSinCota):
        GEMINI.fichas(pdf, lambda _d: (paginas, ""))


@pytest.mark.parametrize(
    ("tipo", "datos"),
    [
        ("image/png", b"%PDF-1.7 un PDF que dice ser PNG"),
        ("image/jpeg", b"\x89PNG\r\n\x1a\n una PNG que dice ser JPEG"),
        ("application/pdf", b"\x89PNG\r\n\x1a\n una PNG que dice ser PDF"),
        ("image/png", b"\x89PNG"),  # la firma a medias
    ],
)
def test_un_adjunto_cuya_firma_no_es_la_de_su_tipo_no_tiene_cota(tipo: str, datos: bytes):
    """Segunda línea de defensa (opcional de la segunda revisión): los bytes iniciales tienen que
    ser los del tipo declarado; la primera es `CasoConstruido` y `entrada.py`."""
    with pytest.raises(base.AdjuntoSinCota):
        GEMINI.fichas(Adjunto(tipo, datos), lambda _d: (1, ""))  # type: ignore[arg-type]


def test_las_firmas_de_la_cota_son_las_de_la_entrada():
    """Una sola tabla de firmas: la de `base.py`, que `entrada.py` usa para reconocer el archivo."""
    from asistente.cotizaciones import entrada

    assert entrada.FIRMAS is base.FIRMAS
