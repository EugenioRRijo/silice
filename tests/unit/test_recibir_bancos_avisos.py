"""Los avisos de la recepción de los bancos (`scripts/medicion_ia/entrega`): lo que no impide
prepararlos y conviene que mire quien los armó, porque un descuido suyo en la clave contaría en la
medición como un error del sistema.

Se prueban por la línea de órdenes. La entrega correcta es chica (cuatro cotizaciones y dos libros)
y por eso da siempre los avisos de las cantidades: `_dicen` toma solo los que se prueban.
"""

from __future__ import annotations

import io
import re
import time
import zipfile
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from reportlab.lib.pdfencrypt import StandardEncryption

from tests.fixtures.entrega_de_nicolaz import (
    RENDIMIENTO,
    Entrega,
    Mesa,
    Resultado,
    entrega_correcta,
    excel,
    foto,
    pdf,
    pdf_escaneado,
)
from tests.fixtures.libros_empresa import (
    APUS_LIMPIOS,
    INSUMOS,
    ApuSint,
    Insumo,
    Siembra,
    con,
    construir_libro,
)


@pytest.fixture
def entrega() -> Entrega:
    return entrega_correcta()


@pytest.fixture
def mesa(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Mesa:
    return Mesa(tmp_path, capsys)


def _dicen(resultado: Resultado, parte: str) -> list[str]:
    """Los avisos que dicen `parte`, de una entrega que se puede preparar."""
    assert resultado.codigo == 0, resultado.salida
    return [aviso for aviso in resultado.avisos if parte in aviso]


def _reescribir(entrega: Entrega, antes: str, despues: str, nombre: str = "A-001.txt") -> None:
    """Lo que dice una cotización en texto, con `despues` en vez de `antes`."""
    texto = entrega.cotizaciones[nombre].decode("utf-8")
    assert antes in texto
    entrega.cotizaciones[nombre] = texto.replace(antes, despues).encode("utf-8")


# --- lo que la clave A copia de la cotización -----------------------------------------------------

NO_APARECE = "no aparece en el texto de su cotización"


@pytest.mark.parametrize(
    ("n", "columna", "escrito"),
    [
        (0, "insumo", "Cemento Quilón"),
        (0, "unidad", "tonelada"),
        (0, "proveedor", "Ferretería Sorzal"),
        (0, "precio", "21,50"),
        (1, "precio", "1,2345"),  # el texto dice 1.234,50
        (4, "insumo", "Piedra Ojo del Agua"),
        (4, "precio", 37.08),
    ],
    ids=["insumo", "unidad", "proveedor", "precio", "precio-corrido", "insumo-del-pdf",
         "precio-del-pdf"],
)  # fmt: skip
def test_lo_que_la_clave_copia_y_la_cotizacion_no_dice(
    mesa: Mesa, entrega: Entrega, n: int, columna: str, escrito: object
):
    """La métrica empareja cada línea por el nombre de su insumo: una errata en la clave le
    contaría al sistema la línea entera como fallada, y otra como inventada."""
    entrega.clave_a[n][columna] = escrito
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == [
        f"Clave A, fila {n + 2}: «{columna}» {NO_APARECE}"
    ]


def test_lo_que_la_cotizacion_si_dice_no_da_aviso(mesa: Mesa, entrega: Entrega):
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


@pytest.mark.parametrize(
    ("en_el_texto", "en_la_clave"),
    [
        ("12.50", "12,50"),
        ("1.250", "1250"),
        ("1,250", "1250"),
        ("1,250.00", "1250,00"),
        ("1 250,00", "1250,00"),
        ("12.500", "12,5"),
        ("Bs.250", 250),
        ("tipo 1 125.250,00", "125250,00"),
    ],
)
def test_una_cifra_se_reconoce_aunque_este_escrita_de_otra_forma(
    mesa: Mesa, entrega: Entrega, en_el_texto: str, en_la_clave: object
):
    """Cómo se escribe una cifra es lo que se examina: el aviso no puede empujar a cambiarlo."""
    _reescribir(entrega, "12,50", en_el_texto)
    entrega.clave_a[0]["precio"] = en_la_clave
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


def test_dos_cifras_seguidas_no_se_leen_como_una(mesa: Mesa, entrega: Entrega):
    """Un espacio separa miles solo delante de tres cifras: «tipo 1 2500,00» no dice 12500."""
    _reescribir(entrega, "12,50", "tipo 1 2500,00")
    entrega.clave_a[0]["precio"] = "12500,00"
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == [
        f"Clave A, fila 2: «precio» {NO_APARECE}"
    ]


def _nombrar(entrega: Entrega, en_el_texto: str, en_la_clave: str) -> None:
    """El insumo de la primera línea, con esas escrituras en la cotización y en la clave."""
    _reescribir(entrega, "Cemento Quillón", en_el_texto)
    entrega.clave_a[0]["insumo"] = en_la_clave


@pytest.mark.parametrize(
    ("en_el_texto", "en_la_clave"),
    [
        ("CEMENTO  QUILLON", "Cemento Quillón"),
        ("cemento-quillón", "Cemento Quillón"),
        ("Cemento\nQuillón", "Cemento Quillón"),
        ("Piedra Nº 1", "Piedra N° 1"),
        ("Piedra N°1", "Piedra Nº 1"),
        ("•Bloque(15x20)", "Bloque 15x20"),
    ],
)
def test_un_nombre_se_reconoce_sin_mirar_mayusculas_tildes_ni_signos(
    mesa: Mesa, entrega: Entrega, en_el_texto: str, en_la_clave: str
):
    _nombrar(entrega, en_el_texto, en_la_clave)
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


@pytest.mark.parametrize(
    ("en_el_texto", "en_la_clave"),
    [
        ("Bloque 15 x 20", "Bloque 15x20"),
        ("Malla electro soldada", "Malla electrosoldada"),
        ("Tubo 1 1/2", "Tubo 11/2"),
        ("Cementos Quillón", "Cemento Quillón"),
        ("Tubo PVC 40", "Tubo PVC 4"),
    ],
)
def test_un_insumo_que_la_metrica_no_emparejaria_se_avisa(
    mesa: Mesa, entrega: Entrega, en_el_texto: str, en_la_clave: str
):
    """La métrica compara palabra por palabra: si la clave junta o separa lo que la cotización no,
    una lectura perfecta cuenta como línea omitida y como inventada."""
    _nombrar(entrega, en_el_texto, en_la_clave)
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == [
        f"Clave A, fila 2: «insumo» {NO_APARECE}"
    ]


@pytest.mark.parametrize(
    ("columna", "antes", "en_el_texto", "en_la_clave"),
    [
        ("unidad", "el saco", "x100kg", "kg"),
        ("proveedor", "Ferretería Zorzal", "@FerreteriaElSol", "Ferretería El Sol"),
    ],
)
def test_la_unidad_y_el_proveedor_se_reconocen_aunque_vayan_pegados(  # noqa: PLR0913 (el caso)
    mesa: Mesa, entrega: Entrega, columna: str, antes: str, en_el_texto: str, en_la_clave: str
):
    """No emparejan la línea: basta con que estén, y un aviso de más haría corregir en vano."""
    _reescribir(entrega, antes, en_el_texto)
    for linea in entrega.clave_a[:2]:
        if linea[columna] in antes:
            linea[columna] = en_la_clave
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


def test_dos_precios_cruzados_en_la_clave(mesa: Mesa, entrega: Entrega):
    """Los dos están en el texto, cada uno en el renglón del otro insumo: el sistema, que los lee
    bien, quedaría con dos errores peligrosos."""
    entrega.clave_a[0]["precio"], entrega.clave_a[1]["precio"] = "1234,50", "12,50"
    assert _dicen(mesa.comprobar(entrega), "«precio»") == [
        "Clave A, filas 2 y 3: «precio» está en el renglón de otro insumo de su cotización"
    ]


@pytest.mark.parametrize(
    ("antes", "despues"),
    [
        ("Quillón $ 12,50", "Quillón\n$ 12,50"),
        ("el saco\n18/12/2026, 9:06 a. m. - Ferretería Zorzal:", "el saco;"),
        (
            "Cemento Quillón $ 12,50 el saco\n18/12/2026, 9:06 a. m. - Ferretería Zorzal:",
            "Cemento\nQuillón $ 12,50 el saco;",
        ),
    ],
    ids=["el-precio-en-otro-renglon", "todo-en-un-renglon", "el-insumo-partido-en-dos"],
)
def test_un_precio_que_no_esta_solo_en_el_renglon_de_su_insumo(
    mesa: Mesa, entrega: Entrega, antes: str, despues: str
):
    """Una tabla que se parte en renglones, o un párrafo: no dicen que esté cruzado."""
    _reescribir(entrega, antes, despues)
    assert _dicen(mesa.comprobar(entrega), "«precio»") == []


def test_un_insumo_que_sale_dos_veces_en_la_misma_cotizacion(mesa: Mesa, entrega: Entrega):
    """La métrica empareja las líneas del mismo insumo en su orden, y en una foto nada más dice
    cuál es cuál."""
    entrega.clave_a[7]["insumo"] = "BROCAL guayacan"
    assert _dicen(mesa.comprobar(entrega), "mismo insumo") == [
        "A-051: en la clave, tiene líneas del mismo insumo; van en el orden en que las trae la "
        "cotización"
    ]


# --- la moneda y la tasa: una que no es cuenta como un error peligroso del sistema ----------------

OTRA_MONEDA = "«moneda» no es la que marca el texto de su cotización"


@pytest.mark.parametrize(
    ("texto", "en_la_clave", "avisa"),
    [
        ("Cabilla Corrugada Nube Bs.S 456,75 el kg", "USD", True),
        ("Cabilla Corrugada Nube 456,75 $ el kg", "Bs", True),
        ("Precios en bolívares\nCabilla Corrugada Nube 456,75 el kg", "USD", True),
        ("Precios en bolívares\nCabilla Corrugada Nube 456,75 el kg", "Bs", False),
        ("Cabilla Corrugada Nube 456,75 el kg\nPrecios en $ a tasa BCV", "Bs", True),
        ("Cabilla Corrugada Nube 456,75 el kg\nPrecios en $ a tasa BCV", "USD", False),
        ("Precios en $\nCabilla Corrugada Nube 456,75 el kg\nTasa 36,50 Bs", "Bs", True),
        ("Precios en $\nCabilla Corrugada Nube Bs 456,75 el kg", "Bs", False),
        ("Cabilla Corrugada Nube $ 12,51 (Bs 456,75) el kg", "Bs", False),
        ("Cabilla Corrugada Nube 456,75 el kg", "USD", False),
        ("Cabilla Corrugada Nube 456,75 dls el kg", "Bs", True),
        ("Cabilla Corrugada Nube 456,75 dlls el kg", "Bs", True),
        ("Montos en Bs\nCabilla Corrugada Nube 456,75dls el kg", "USD", False),
        ("Montos en Bs\nCabilla Corrugada Nube REF 456,75 el kg", "USD", False),
        ("Precios en $\nCabilla Corrugada Nube 456,75 VES el kg", "Bs", False),
        ("Precios en $\nCabilla Corrugada Nube BsS 456,75 el kg", "Bs", False),
        ("Precios en $\nCabilla Corrugada Nube BsD 456,75 el kg", "Bs", False),
        ("Precios en $\nCabilla Corrugada Nube BsF 456,75 el kg", "Bs", False),
        ("Como ves, en $\nCabilla Corrugada Nube 456,75 el kg", "Bs", True),
        ("Precios en divisas\nCabilla Corrugada Nube 456,75 el kg\nFlete Bs 500", "USD", False),
        ("Cabilla Corrugada Nube 456,75 el kg\nAceptamos divisas\nFlete $ 5", "Bs", False),
        ("Cabilla Corrugada Nube Bs 456,75 el kg\nAceptamos divisas", "USD", True),
    ],
    ids=["en-su-renglon", "detras-del-precio", "dicha-una-vez", "dicha-una-vez-y-es",
         "solo-con-la-tasa", "solo-con-la-tasa-y-es", "la-de-la-tasa-no-cuenta",
         "manda-su-renglon", "las-dos-en-su-renglon", "sin-ninguna-marca", "dls", "dlls",
         "dls-pegado", "ref", "ves", "bss", "bsd", "bsf", "ves-de-ver",
         "en-divisas", "aceptan-divisas", "divisas-y-la-suya"],
)  # fmt: skip
def test_la_moneda_de_la_clave_es_la_que_marca_el_texto(
    mesa: Mesa, entrega: Entrega, texto: str, en_la_clave: str, avisa: bool
):
    _reescribir(entrega, "Cabilla Corrugada Nube Bs.S 456,75 el kg", texto, "A-002.txt")
    entrega.clave_a[2]["moneda"] = en_la_clave
    esperados = [f"Clave A, fila 4: {OTRA_MONEDA}"] if avisa else []
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == esperados


def test_la_moneda_que_un_pdf_dice_una_vez(mesa: Mesa, entrega: Entrega):
    for linea in entrega.clave_a[4:6]:
        linea["moneda"] = "Bs"
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == [f"Clave A, filas 6 y 7: {OTRA_MONEDA}"]


DOS_MONEDAS = "en la clave, «moneda» no es igual en todas sus líneas"


def test_dos_monedas_en_la_clave_de_una_foto(mesa: Mesa, entrega: Entrega):
    entrega.clave_a[6]["moneda"] = "Bs"
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == [f"A-051: {DOS_MONEDAS}"]


@pytest.mark.parametrize(
    ("del_cemento", "de_la_arena", "avisa"),
    [
        ("$ 12,50", "Bs 1.234,50", False),
        ("$ 12,50", "1.234,50", True),
        ("$ 12,50 (Bs 456,25)", "$ 33,82 (Bs 1.234,50)", True),
    ],
    ids=["cada-renglon-marca-la-suya", "un-renglon-no-la-marca", "cada-renglon-marca-las-dos"],
)
def test_dos_monedas_en_la_clave_de_un_texto(
    mesa: Mesa, entrega: Entrega, del_cemento: str, de_la_arena: str, avisa: bool
):
    """Una cotización puede mezclarlas de verdad, y entonces cada renglón marca la suya."""
    _reescribir(entrega, "$ 12,50", del_cemento)
    _reescribir(entrega, "$ 1.234,50", de_la_arena)
    _reescribir(entrega, "le paso los precios", "le paso los precios en $ y en Bs")
    entrega.clave_a[1]["moneda"] = "Bs"
    esperados = [f"A-001: {DOS_MONEDAS}"] if avisa else []
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == esperados


@pytest.mark.parametrize(
    ("en_la_clave", "esperado"),
    [("Bs", []), ("USD", [f"Clave A, fila 3: {OTRA_MONEDA}"])],
    ids=["la-suya", "la-del-otro-renglon"],
)
def test_la_moneda_de_un_precio_que_se_parece_a_otro(
    mesa: Mesa, entrega: Entrega, en_la_clave: str, esperado: list[str]
):
    """«12,50» leído sin la coma es también 1250: manda el renglón que nombra el insumo."""
    _reescribir(entrega, "$ 1.234,50", "Bs 1.250,00")
    entrega.clave_a[1] |= {"precio": "1250,00", "moneda": en_la_clave}
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == esperado


@pytest.mark.parametrize(
    ("en_la_clave", "esperado"),
    [("Bs", []), ("USD", [f"Clave A, fila 4: {OTRA_MONEDA}"])],
    ids=["la-suya", "la-del-flete"],
)
def test_la_moneda_de_un_insumo_con_una_medida_igual_a_su_precio(
    mesa: Mesa, entrega: Entrega, en_la_clave: str, esperado: list[str]
):
    """El renglón que nombra el insumo no marca ninguna moneda: manda el del precio, aunque nombre
    la tasa."""
    texto = "Cabilla Nube 12 mm\nBs 12,00 el kg a tasa BCV\nFlete aparte: $ 30"
    _reescribir(entrega, "Cabilla Corrugada Nube Bs.S 456,75 el kg", texto, "A-002.txt")
    entrega.clave_a[2] |= {"insumo": "Cabilla Nube 12 mm", "precio": "12,00"}
    entrega.clave_a[2]["moneda"] = en_la_clave
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == esperado


def test_dos_monedas_de_verdad_con_una_medida_igual_al_precio(mesa: Mesa, entrega: Entrega):
    _reescribir(entrega, "Cemento Quillón $ 12,50", "Cemento 42,5 kg\nBs 42,50")
    entrega.clave_a[0] |= {"insumo": "Cemento 42,5 kg", "precio": "42,50", "moneda": "Bs"}
    assert _dicen(mesa.comprobar(entrega), "«moneda»") == []


OTRA_TASA = (
    "«tasa_declarada» no es la que dice el texto de su cotización: va la cifra, si la escribe; "
    "BCV, si solo lo nombra; y vacía, si no dice ninguna de las dos"
)


@pytest.mark.parametrize(
    ("en_el_texto", "en_la_clave", "avisa"),
    [
        ("a tasa BCV", "BCV", False),
        ("a tasa BCV", None, True),
        ("BCV del día", None, True),
        ("a la tasa del B.C.V.", None, True),
        ("según el Banco Central", "BCV", False),
        ("a tasa BCV 36,50", "36,50", False),
        ("a tasa BCV 36,50", "BCV", True),
        ("a tasa BCV del lunes, 36.50", "BCV", True),
        ("a tasa BCV (Bs. 36)", "BCV", True),
        ("a tasa BCV de 36", "BCV", True),
        ("a tasa BCV de hoy 36", "BCV", True),
        ("a tasa BCV del día: 36", "BCV", True),
        ("a tasa BCV 36 de ayer", "BCV", True),
        ("a tasa BCV 36 martes", "BCV", True),
        ("a tasa 36,50 según el BCV", "BCV", True),
        ("a tasa BCV (3 % por transferencia)", "BCV", False),
        ("a tasa BCV, con 2,5% de descuento", "BCV", False),
        ("a tasa BCV, con 2,5  % de descuento", "BCV", False),
        ("a tasa BCV, con 2,5 por ciento de descuento", "BCV", False),
        ("a tasa BCV del día 25 de diciembre", "BCV", False),
        ("a tasa BCV del día 25 dic", "BCV", False),
        ("a tasa BCV de 9 a. m.", "BCV", False),
        ("a tasa BCV de las 9.30 h", "BCV", False),
        ("a tasa BCV de las 9.30 horas", "BCV", False),
        ("a tasa BCV de las 9.30 de la mañana", "BCV", False),
        ("a tasa BCV de las 9.30 a. m.", "BCV", False),
        ("a tasa BCV de las 9.30am", "BCV", False),
        ("a tasa 36,50", "36,50", False),
        ("a tasa 36,50", "35,60", True),
        ("a tasa 36,50", "BCV", True),
        ("a tasa 36,50", None, True),
        ("al cambio de 36,50", None, True),
        ("al tipo de cambio: 36", None, True),
        ("a la tasa del día", None, False),
        ("a la tasa del día", "BCV", True),
        ("sujetos a cambio sin previo aviso", None, False),
        ("sujetos a cambio sin previo aviso", "BCV", True),
        ("sujetos a cambio sin previo aviso. Flete: 35,50", None, False),
        ("a tasa BCV del 18/12/2026, 9:30 a. m.", "BCV", False),
        ("a tasa BCV 18/12/2026", "BCV", False),
        ("a tasa BCV: Cemento Quillón 12,50", "BCV", False),
        ("flete 35,50 a tasa BCV", "BCV", False),
        ("a tasa BCV, referencia " + "0102012345" * 4, "BCV", False),
    ],
)
def test_la_tasa_de_la_clave_es_la_que_dice_el_texto(
    mesa: Mesa, entrega: Entrega, en_el_texto: str, en_la_clave: str | None, avisa: bool
):
    """Es de toda la cotización: una sola equivocada contaría en cada línea."""
    _reescribir(entrega, "a tasa BCV", en_el_texto)
    for linea in entrega.clave_a[:2]:
        linea["tasa_declarada"] = en_la_clave
    esperados = [f"Clave A, filas 2 y 3: {OTRA_TASA}"] if avisa else []
    assert _dicen(mesa.comprobar(entrega), "«tasa_declarada»") == esperados


@pytest.mark.parametrize(
    "raro",
    ["1" * 40_000 + "/1", "1" * 40_000 + "%", "1.." * 20_000 + "%", "BCV " * 20_000],
    ids=["una-cifra-larguisima", "un-porcentaje-larguisimo", "una-cifra-rota", "bcv-repetido"],
)
def test_un_renglon_raro_no_deja_la_recepcion_colgada(mesa: Mesa, raro: str):
    """Lo que tardaba crecía con el cuadrado de lo largo del renglón: 60.000 dígitos seguidos, más
    de dos minutos. Uno ocho veces más largo no puede costar más de ocho veces más. Se cuenta el
    procesador gastado y no el reloj, que también corre mientras el equipo atiende otra cosa."""

    def gasto(renglon: str) -> float:
        entrega = entrega_correcta()
        _reescribir(entrega, "a tasa BCV", f"a tasa BCV {renglon}")
        antes = time.process_time()
        assert mesa.comprobar(entrega).codigo == 0
        return time.process_time() - antes

    el_corto = gasto(raro[: len(raro) // 8])
    assert gasto(raro) < 8 * el_corto


def test_la_medida_de_un_insumo_no_es_la_tasa(mesa: Mesa, entrega: Entrega):
    """«Saco de 42,5 kg», en el mismo renglón que nombra la tasa."""
    _nombrar(entrega, "a tasa BCV Cemento 42,5 kg", "Cemento 42,5 kg")
    assert _dicen(mesa.comprobar(entrega), "«tasa_declarada»") == []


# --- lo que el programa no puede comparar con la clave --------------------------------------------

SIN_COMPARAR = (
    "este programa no puede leer su texto ni compararlo con la clave; repase otra vez sus líneas, "
    "una por una: el insumo, el precio, la moneda y la tasa"
)


def test_de_lo_que_no_se_puede_comparar_se_pide_otro_repaso(mesa: Mesa, entrega: Entrega):
    """Una foto, y un PDF que se abre y que el sistema no lee (restringe copiar)."""
    entrega.clave_a[6]["precio"] = "99,99"
    entrega.cotizaciones["A-041.pdf"] = pdf("Piedra", cifrado=StandardEncryption("", "x"))
    resultado = mesa.comprobar(entrega)
    assert _dicen(resultado, NO_APARECE) == []
    assert _dicen(resultado, "repase") == [f"A-041 y A-051: {SIN_COMPARAR}"]


def test_un_pdf_escaneado_tampoco_se_puede_comparar(mesa: Mesa, entrega: Entrega):
    entrega.cotizaciones["A-041.pdf"] = pdf_escaneado(foto())
    assert _dicen(mesa.comprobar(entrega), "repase") == [f"A-041 y A-051: {SIN_COMPARAR}"]


@pytest.mark.parametrize(
    ("columna", "escrito"),
    [
        ("proveedor", None),
        ("fecha", None),
        ("fecha", "2026-12-19"),
        ("validez_dias", 8),
        ("tasa_declarada", None),
        ("iva_incluido", "sí"),
        ("flete_aparte", "no"),
    ],
)
def test_lo_que_vale_para_toda_la_cotizacion_va_en_cada_linea(
    mesa: Mesa, entrega: Entrega, columna: str, escrito: object
):
    """Con el proveedor solo en la primera línea, el acierto del sistema en las demás contaría como
    fallo."""
    entrega.clave_a[1][columna] = escrito
    assert _dicen(mesa.comprobar(entrega), "todas sus líneas") == [
        f"A-001: en la clave, «{columna}» no es igual en todas sus líneas"
    ]


@pytest.mark.parametrize(
    ("precio", "avisa"), [("35,00", True), (35, True), ("a convenir", False), (None, False)]
)
def test_una_linea_ilegible_que_trae_su_precio(
    mesa: Mesa, entrega: Entrega, precio: object, avisa: bool
):
    """«ilegible» con «sí» en una línea que se lee la saca de la medición."""
    entrega.clave_a[3]["precio"] = precio
    esperados = ["Clave A, fila 5: dice «ilegible» y trae un precio"]
    assert _dicen(mesa.comprobar(entrega), "ilegible") == (esperados if avisa else [])


@pytest.mark.parametrize("columna", ["precio", "tasa_declarada"])
@pytest.mark.parametrize(
    ("formato", "avisa"),
    [("#,##0", True), ('"$"#,##0', True), ("#,##0.00", False), ("General", False)],
)
def test_una_coma_decimal_que_la_hoja_tomo_por_miles(
    mesa: Mesa, entrega: Entrega, columna: str, formato: str, avisa: bool
):
    """La hoja muestra «38,512», que es lo que se tecleó, y guarda 38512; el texto de la cotización
    también se puede leer así, y nadie lo notaría. En las demás líneas es un texto o está vacía."""
    entrega.formatos_a = {columna: formato}
    for linea in entrega.clave_a[:2]:
        linea[columna] = 38512
    esperado = (
        f"Clave A, filas 2 y 3: «{columna}» tiene separador de miles; si su coma era decimal, la "
        "hoja cambió la cifra (0,850 queda como 850): escríbala con un apóstrofo delante, como "
        "'0,850"
    )
    assert _dicen(mesa.comprobar(entrega), "miles") == ([esperado] if avisa else [])


# --- los errores de la clave B --------------------------------------------------------------------


def test_un_tipo_del_catalogo_sin_definicion(mesa: Mesa, entrega: Entrega):
    entrega.catalogo[RENDIMIENTO] = ""
    assert _dicen(mesa.comprobar(entrega), "definición") == [
        "Catálogo B, fila 3: el tipo no tiene su definición"
    ]


def test_un_libro_sin_errores_se_cuenta_y_no_se_nombra(mesa: Mesa, entrega: Entrega):
    del entrega.clave_b[:2]
    assert _dicen(mesa.comprobar(entrega), "ningún error") == [
        "banco_B.zip: trae 1 libro sin ningún error en la clave"
    ]


# --- los libros sembrados y sus libros base -------------------------------------------------------

SIN_CAMBIO = (
    "su partida es igual a la del libro base; compruebe «fila_presupuesto»: va el número de la "
    "fila de Excel en la hoja PRESUPUESTO, no el número de la partida"
)


def test_una_fila_de_la_clave_que_nombra_una_partida_que_no_cambio(mesa: Mesa, entrega: Entrega):
    """El sistema quedaría como que no vio un error que no está ahí y, en la partida que sí cambió,
    como que dio una falsa alarma."""
    entrega.clave_b[0] |= {"fila_presupuesto": 7, "celdas": "APU-03!F16"}
    assert _dicen(mesa.comprobar(entrega), "libro base") == [
        f"Clave B, fila 2: {SIN_CAMBIO}",
        "B-L1: 1 partida distinta de la del libro base no está en la clave; si hay un error ahí, "
        "falta su fila",
    ]


def test_las_partidas_que_cambiaron_y_la_clave_no_dice(mesa: Mesa, entrega: Entrega):
    del entrega.clave_b[2:]
    assert _dicen(mesa.comprobar(entrega), "libro base") == [
        "B-L2: 2 partidas distintas de las del libro base no están en la clave; si hay un error "
        "ahí, falta su fila"
    ]


def test_en_una_duplicada_vale_cualquiera_de_las_dos_filas(mesa: Mesa, entrega: Entrega):
    """La medición acredita lo mismo el aviso sobre una que sobre la otra; las celdas son de la que
    se reescribió."""
    entrega.clave_b[3] |= {"fila_presupuesto": 6, "par (solo duplicadas)": 7}
    assert _dicen(mesa.comprobar(entrega), "libro base") == []


_CARO = tuple(replace(i, precio=Decimal(80)) if i.codigo == "MT-03" else i for i in INSUMOS)
_NOTA = {"APU-02!J5": ("otra cuadrilla", None)}


@pytest.mark.parametrize(
    ("en_el_libro", "en_la_base"),
    [
        (Siembra(parches={"PRESUPUESTO!E6": ("m3", None)}), Siembra()),
        (Siembra(insumos=_CARO), Siembra()),
        (Siembra(parches={"APU-02!E10": ("s/d", None)}), Siembra()),
        (Siembra(parches=_NOTA), Siembra()),
        (Siembra(), Siembra(parches=_NOTA)),
    ],
    ids=["solo-en-el-presupuesto", "por-un-precio-de-insumos", "un-texto-por-una-cifra",
         "una-celda-mas", "una-celda-menos"],
)  # fmt: skip
def test_donde_puede_cambiar_una_partida(
    mesa: Mesa, entrega: Entrega, en_el_libro: Siembra, en_la_base: Siembra
):
    """La fila 6 cambia en un solo sitio, y las celdas de la clave no dicen de qué partida son."""
    entrega.libros["B-L1.xlsx"] = construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), *APUS_LIMPIOS[1:]), en_el_libro
    ).datos
    entrega.bases["BASE-L1.xlsx"] = construir_libro(siembra=en_la_base).datos
    entrega.clave_b[1]["celdas"] = "INSUMOS!E6"
    resultado = mesa.comprobar(entrega)
    assert _dicen(resultado, "libro base") == []
    assert _dicen(resultado, "celdas") == []


_LOS_DOS, _OTROS = APUS_LIMPIOS[1].materiales[:2], APUS_LIMPIOS[1].materiales[1:]
EN_OTRO_DATO = (
    "su partida cambió, pero su descripción, su unidad, su rendimiento y sus insumos son los del "
    "libro sin errores. La descripción y la unidad se escriben en PRESUPUESTO (la unidad, también "
    "en la hoja de su APU); el rendimiento y los insumos, en la hoja de su APU"
)


@pytest.mark.parametrize(
    "en_el_libro",
    [
        Siembra(parches={"APU-02!B5": ("m3", None)}),
        Siembra(parches={"PRESUPUESTO!F6": (Decimal(800), None)}),
        Siembra(insumos=_CARO),
        Siembra(parches=_NOTA),
    ],
    ids=["la-unidad-solo-en-el-apu", "el-rendimiento-en-el-presupuesto", "un-precio", "una-nota"],
)
def test_un_error_que_no_quedo_en_los_datos_de_su_partida(
    mesa: Mesa, entrega: Entrega, en_el_libro: Siembra
):
    """Los cuatro tipos de la plantilla se ven en esos datos. Ni el sistema ni quien revisa sin
    precios (protocolo §4.1) encontrarían este, y contaría como no detectado."""
    entrega.libros["B-L1.xlsx"] = construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), *APUS_LIMPIOS[1:]), en_el_libro
    ).datos
    assert _dicen(mesa.comprobar(entrega), "su partida cambió") == [
        f"Clave B, fila 3: {EN_OTRO_DATO}"
    ]


def _con_un_precio_cambiado() -> bytes:
    """El libro L1 con otro precio en la fila 6: no es un dato de su trabajo."""
    return construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), *APUS_LIMPIOS[1:]),
        Siembra(insumos=_CARO),
    ).datos


def test_de_un_error_sin_tipo_solo_se_pide_su_tipo(mesa: Mesa, entrega: Entrega):
    """Sin él no se sabe en qué dato tenía que quedar."""
    entrega.libros["B-L1.xlsx"] = _con_un_precio_cambiado()
    entrega.clave_b[1]["tipo"] = None
    resultado = mesa.comprobar(entrega)
    assert resultado.problemas == ["Clave B, fila 3: «tipo» está vacía"]
    assert [aviso for aviso in resultado.avisos if "su partida" in aviso] == []


def test_una_partida_con_solo_un_precio_cambiado_y_que_la_clave_no_dice(
    mesa: Mesa, entrega: Entrega
):
    """Puede ser un descuido al sembrar: quien lo hizo decide si era un error."""
    entrega.libros["B-L1.xlsx"] = _con_un_precio_cambiado()
    del entrega.clave_b[1]
    assert _dicen(mesa.comprobar(entrega), "libro base") == [
        "B-L1: 1 partida distinta de la del libro base no está en la clave; si hay un error ahí, "
        "falta su fila"
    ]


@pytest.mark.parametrize(
    "en_el_libro",
    [
        (con(APUS_LIMPIOS[1], descripcion="Pared de vidrio"), APUS_LIMPIOS[2]),
        (con(APUS_LIMPIOS[1], unidad="m3"), APUS_LIMPIOS[2]),
        (con(APUS_LIMPIOS[1], rendimiento=Decimal(80)), APUS_LIMPIOS[2]),
        (con(APUS_LIMPIOS[1], materiales=(("MT-01", Decimal("0.9")), *_OTROS)), APUS_LIMPIOS[2]),
    ],
    ids=["la-descripcion", "la-unidad", "el-rendimiento", "la-cantidad-de-un-insumo"],
)
def test_un_error_en_cualquiera_de_los_datos_de_su_partida(
    mesa: Mesa, entrega: Entrega, en_el_libro: tuple[ApuSint, ...]
):
    """Una unidad que no corresponde se siembra también cambiando la descripción: no se pide que
    cambie el dato que nombra el tipo."""
    entrega.libros["B-L1.xlsx"] = construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), *en_el_libro)
    ).datos
    assert _dicen(mesa.comprobar(entrega), "su partida cambió") == []


@pytest.mark.parametrize(
    "bloque",
    [
        replace(INSUMOS[2], descripcion="Vidrio"),
        replace(INSUMOS[2], unidad="m3"),
        replace(INSUMOS[2], codigo="MT-99"),
    ],
    ids=["su-nombre", "su-unidad", "su-codigo"],
)
def test_lo_que_dice_un_insumo_es_un_dato_de_su_partida(
    mesa: Mesa, entrega: Entrega, bloque: Insumo
):
    """Se escribe en INSUMOS y a la partida le llega por una fórmula."""
    pared = con(APUS_LIMPIOS[1], materiales=(*_LOS_DOS, (bloque.codigo, Decimal("12.5"))))
    entrega.libros["B-L1.xlsx"] = construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), pared, APUS_LIMPIOS[2]),
        Siembra(insumos=(*INSUMOS[:2], bloque, *INSUMOS[3:])),
    ).datos
    assert _dicen(mesa.comprobar(entrega), "su partida cambió") == []


def test_un_tipo_agregado_puede_ir_en_cualquier_dato(mesa: Mesa, entrega: Entrega):
    """Un precio fuera de mercado, por ejemplo: quien siembra lo definió antes de ver los libros."""
    entrega.catalogo["Precio fuera de mercado"] = "Una definición inventada"
    entrega.clave_b[1]["tipo"] = "Precio fuera de mercado"
    entrega.libros["B-L1.xlsx"] = construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), *APUS_LIMPIOS[1:]),
        Siembra(insumos=_CARO),
    ).datos
    assert _dicen(mesa.comprobar(entrega), "su partida cambió") == []


@pytest.mark.parametrize(
    ("la_otra", "avisa"),
    [(APUS_LIMPIOS[1], True), (con(APUS_LIMPIOS[1], descripcion="Muro de bloque"), False)],
    ids=["ninguna-de-las-dos", "la-otra-si"],
)
def test_en_una_duplicada_basta_que_se_vea_en_una_de_las_dos(
    mesa: Mesa, entrega: Entrega, la_otra: ApuSint, avisa: bool
):
    """La fila 7 solo tiene una nota de más."""
    entrega.libros["B-L2.xlsx"] = construir_libro(
        (con(APUS_LIMPIOS[0], rendimiento=Decimal("9876.5")), la_otra, APUS_LIMPIOS[2]),
        Siembra(parches={"APU-03!J5": ("otra cuadrilla", None)}),
    ).datos
    esperados = [f"Clave B, fila 5: {EN_OTRO_DATO}"] if avisa else []
    assert _dicen(mesa.comprobar(entrega), "su partida cambió") == esperados


def test_lo_que_cambia_el_programa_al_guardar_no_es_un_cambio(mesa: Mesa, entrega: Entrega):
    """Excel guarda cada resultado con otro último decimal y LibreOffice acorta alguna fórmula."""
    guardado = Siembra(parches={"APU-03!G15": (Decimal("30.000000000000004"), "=SUM(G14)")})
    entrega.bases["BASE-L1.xlsx"] = construir_libro(siembra=guardado).datos
    assert _dicen(mesa.comprobar(entrega), "libro base") == []


def test_un_libro_que_paso_por_google_sheets(mesa: Mesa, entrega: Entrega):
    """Escribe de otra forma las fórmulas de cada partida, y valen lo mismo: distintas siguen siendo
    solo las que dice la clave."""
    for nombre, datos in entrega.libros.items():
        entrega.libros[nombre] = _como_lo_exporta_google(datos)
    assert _dicen(mesa.comprobar(entrega), "libro base") == []


def _como_lo_exporta_google(libro: bytes) -> bytes:
    """`INDIRECT`, como fórmula de matriz, y `SUM(G26:G26)`, como `SUM(G26)`: visto el 2026-12-25 en
    un `.xlsx` descargado de Google Sheets."""
    salida, cambios = io.BytesIO(), 0
    with zipfile.ZipFile(io.BytesIO(libro)) as antes, zipfile.ZipFile(salida, "w") as despues:
        for pieza in antes.namelist():
            datos = antes.read(pieza)
            if pieza.startswith("xl/worksheets/"):
                datos, n = re.subn(
                    rb'(<c r="([A-Z]+[0-9]+)"[^>]*>)<f>(?=INDIRECT)',
                    rb'\1<f t="array" ref="\2">',
                    datos,
                )
                datos, m = re.subn(rb"SUM\(([A-Z]+[0-9]+):\1\)", rb"SUM(\1)", datos)
                cambios += n + m
            despues.writestr(pieza, datos)
    assert cambios, "el libro de prueba ya no trae esas fórmulas"
    return salida.getvalue()


@pytest.mark.parametrize("base", [None, b"no es un libro"], ids=["no-esta", "no-se-lee"])
def test_un_libro_sin_su_libro_base(mesa: Mesa, entrega: Entrega, base: bytes | None):
    del entrega.bases["BASE-L2.xlsx"]
    if base is not None:
        entrega.bases["BASE-L2.xlsx"] = base
    assert _dicen(mesa.comprobar(entrega), "libro base") == [
        "B-L2: sin comparar con su libro base, que no está en la carpeta de --bases o no se puede "
        "leer"
    ]


def test_la_carpeta_de_los_libros_base_tiene_que_existir(mesa: Mesa, entrega: Entrega):
    mesa.comprobar(entrega)
    otra = mesa.raiz / "otra"
    resultado = mesa.correr(
        entrega, "comprobar", "--entrega", str(mesa.entrega), "--bases", str(otra)
    )
    assert resultado.codigo == 2
    assert resultado.salida == (
        f"No se hizo nada. No existe la carpeta de los libros base «{otra}».\n"
    )


# --- lo que pide la carta -------------------------------------------------------------------------


def test_las_cantidades_que_no_son_las_de_la_carta(mesa: Mesa, entrega: Entrega):
    """Los únicos avisos de la entrega correcta, que es chica y trae una foto."""
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0
    assert resultado.avisos == [
        "banco_A.zip: trae 2 cotizaciones en texto, 1 en PDF y 1 en imagen; la carta pide 40, 10 "
        "y 10",
        f"A-051: {SIN_COMPARAR}",
        "banco_B.zip: trae 2 libros; la carta pide 7",
        "Clave B: trae 4 errores; la carta pide 30 o más",
        "Clave B: algún tipo del catálogo tiene menos de 6 errores; la carta pide 6 o más de cada "
        "uno",
    ]


def test_un_archivo_danado_no_cambia_la_cuenta_de_las_cotizaciones(mesa: Mesa, entrega: Entrega):
    entrega.cotizaciones["A-041.pdf"] = b"%PDF-1.7 roto"
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert resultado.avisos[0].startswith("banco_A.zip: trae 2 cotizaciones en texto, 1 en PDF y 1")


def test_una_cotizacion_con_muy_pocas_o_demasiadas_lineas(mesa: Mesa, entrega: Entrega):
    del entrega.clave_a[5]
    entrega.clave_a += [dict(entrega.clave_a[0], linea=n) for n in range(3, 8)]
    assert _dicen(mesa.comprobar(entrega), "entre 2 y 6") == [
        "A-001 y A-041: su número de líneas no está entre 2 y 6"
    ]


def test_los_archivos_que_no_se_usan_se_cuentan_y_no_se_nombran(mesa: Mesa, entrega: Entrega):
    """El nombre puede decir lo que trae, y «A-001 (1).txt» puede ser la versión buena."""
    entrega.otros_a = {"A-001 (1).txt": b"Otra", "Nota de Zorzal.docx": b"x", "vieja.xlsx": excel({
        "Hoja 1": [["cosa"]]
    })}  # fmt: skip
    entrega.otros_b = {"BASE-L1.xlsx": entrega.libros["B-L1.xlsx"]}
    resultado = mesa.comprobar(entrega)
    assert _dicen(resultado, "no se usa") == [
        "banco_A.zip: trae 3 archivos que no se usan, además de la clave; los que se usan se "
        "llaman como A-001.txt",
        "banco_B.zip: trae 1 archivo que no se usa, además de la clave; los que se usan se llaman "
        "como B-L1.xlsx",
    ]
    assert "Zorzal" not in resultado.salida


def test_los_avisos_salen_junto_con_los_problemas(mesa: Mesa, entrega: Entrega):
    """Quien arma los bancos corrige todo de una vez."""
    entrega.clave_a[0]["insumo"] = "Cemento Quilón"
    entrega.clave_a[2]["moneda"] = "euros"
    entrega.clave_b[0]["fila_presupuesto"] = 1
    entrega.clave_b[1] |= {"fila_presupuesto": 7, "celdas": "INSUMOS!C4"}
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert len(resultado.problemas) == 2
    assert f"Clave A, fila 2: «insumo» {NO_APARECE}" in resultado.avisos
    assert f"Clave B, fila 3: {SIN_CAMBIO}" in resultado.avisos
    assert [a for a in resultado.avisos if "la carta pide" in a] == [
        "banco_A.zip: trae 2 cotizaciones en texto, 1 en PDF y 1 en imagen; la carta pide 40, 10 "
        "y 10",
        "banco_B.zip: trae 2 libros; la carta pide 7",
        "Clave B: trae 4 errores; la carta pide 30 o más",
        "Clave B: algún tipo del catálogo tiene menos de 6 errores; la carta pide 6 o más de cada "
        "uno",
    ]
