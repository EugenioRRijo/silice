"""Los avisos de la recepción de los bancos (`scripts/medicion_ia/entrega`): lo que no impide
prepararlos y conviene que mire quien los armó, porque un descuido suyo en la clave contaría en la
medición como un error del sistema.

Se prueban por la línea de órdenes. La entrega correcta es chica (cuatro cotizaciones y dos libros)
y por eso da siempre los avisos de las cantidades: `_dicen` toma solo los que se prueban.
"""

from __future__ import annotations

import io
import re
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
    pdf,
)
from tests.fixtures.libros_empresa import APUS_LIMPIOS, INSUMOS, Siembra, con, construir_libro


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
        (0, "tasa_declarada", "40,25"),
        (4, "insumo", "Piedra Ojo del Agua"),
        (4, "precio", 37.08),
    ],
    ids=["insumo", "unidad", "proveedor", "precio", "precio-corrido", "tasa", "insumo-del-pdf",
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
    ],
)
def test_una_cifra_se_reconoce_aunque_este_escrita_de_otra_forma(
    mesa: Mesa, entrega: Entrega, en_el_texto: str, en_la_clave: object
):
    """Cómo se escribe una cifra es lo que se examina: el aviso no puede empujar a cambiarlo."""
    texto = entrega.cotizaciones["A-001.txt"].decode("utf-8")
    entrega.cotizaciones["A-001.txt"] = texto.replace("12,50", en_el_texto).encode("utf-8")
    entrega.clave_a[0]["precio"] = en_la_clave
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


def _nombrar(entrega: Entrega, en_el_texto: str, en_la_clave: str) -> None:
    """El insumo de la primera línea, con esas escrituras en la cotización y en la clave."""
    texto = entrega.cotizaciones["A-001.txt"].decode("utf-8")
    entrega.cotizaciones["A-001.txt"] = texto.replace("Cemento Quillón", en_el_texto).encode()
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
    texto = entrega.cotizaciones["A-001.txt"].decode("utf-8")
    entrega.cotizaciones["A-001.txt"] = texto.replace(antes, en_el_texto).encode()
    for linea in entrega.clave_a[:2]:
        if linea[columna] in antes:
            linea[columna] = en_la_clave
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


def test_lo_que_no_se_puede_comparar_no_da_aviso(mesa: Mesa, entrega: Entrega):
    """Una foto, y un PDF que se abre y que el sistema no lee (restringe copiar)."""
    entrega.clave_a[6]["precio"] = "99,99"
    entrega.cotizaciones["A-041.pdf"] = pdf("Piedra", cifrado=StandardEncryption("", "x"))
    assert _dicen(mesa.comprobar(entrega), NO_APARECE) == []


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
    """Los únicos avisos de la entrega correcta, que es chica."""
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0
    assert resultado.avisos == [
        "banco_A.zip: trae 2 cotizaciones en texto, 1 en PDF y 1 en imagen; la carta pide 40, 10 "
        "y 10",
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
