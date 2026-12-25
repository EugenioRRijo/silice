"""La recepción de los bancos de evaluación (`scripts/medicion_ia/recibir_bancos.py`): de los tres
archivos que entrega quien los arma a las dos carpetas que sella el peldaño 3.

Se prueba por la línea de órdenes, como la usa Eugenio. Cada prueba parte de la entrega correcta de
`tests/fixtures/entrega_de_nicolaz.py` y le cambia una cosa. Los avisos se prueban en
`test_recibir_bancos_avisos.py`.
"""

from __future__ import annotations

import hashlib
import io
import itertools
import json
import re
import shutil
import tracemalloc
import zipfile
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

import openpyxl
import pypdfium2
import pytest
import xlsxwriter
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from reportlab.lib.pdfencrypt import StandardEncryption

from asistente.cotizaciones.servicio import TOPES
from scripts import medir_cotizaciones
from scripts.medicion_ia import (
    TIPO_AGREGADO,
    ErrorSembrado,
    Formato,
    TipoSentido,
    banco_sentido,
    peldano_3,
)
from scripts.medicion_ia.entrega import Revision, archivos, banco_a, hojas
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit
from tests.fixtures.entrega_de_nicolaz import (
    DUPLICADA,
    EJEMPLO_A,
    EJEMPLO_B,
    ENCABEZADO_A,
    LOS_TRES,
    RENDIMIENTO,
    UNIDAD,
    Cambio,
    Entrega,
    Mesa,
    Resultado,
    entrega_completa,
    entrega_correcta,
    excel,
    foto,
    huella,
    pdf,
    pdf_escaneado,
    tabla,
)


@pytest.fixture
def entrega() -> Entrega:
    return entrega_correcta()


@pytest.fixture
def mesa(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Mesa:
    return Mesa(tmp_path, capsys)


# --- la entrega correcta --------------------------------------------------------------------------


def test_comprobar_acepta_la_entrega_correcta_dice_sus_huellas_y_no_deja_nada(
    mesa: Mesa, entrega: Entrega
):
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida
    assert resultado.problemas == []
    assert "La entrega está lista para preparar los bancos. No se guardó nada." in resultado.salida
    assert "Las huellas de los tres archivos, para compararlas con las del correo:" in (
        resultado.salida
    )
    for nombre in LOS_TRES:
        assert f"{huella(mesa.entrega / nombre)}  {nombre}" in resultado.salida
    assert sorted(p.name for p in mesa.raiz.iterdir()) == ["bases", "entrega"]
    assert sorted(p.name for p in mesa.entrega.iterdir()) == sorted(LOS_TRES)


def test_una_huella_que_trae_las_cifras_de_un_precio_no_dice_ese_precio(
    mesa: Mesa, entrega: Entrega
):
    """Una huella son 64 cifras al azar, y una orden de cada 360 trae «1250» en una de las suyas: la
    comprobación de `Mesa` no puede confundirla con la clave."""

    def con_una_huella_asi(carpeta: Path) -> None:
        ruta = carpeta / "banco_A.zip"
        datos = ruta.read_bytes().removesuffix(b"\0\0")  # lo que mide el comentario del .zip
        comentados = (datos + b"\x08\0" + b"%08d" % n for n in itertools.count())
        ruta.write_bytes(next(d for d in comentados if "1250" in hashlib.sha256(d).hexdigest()))

    entrega.clave_a[0]["precio"] = "1250"
    resultado = mesa.comprobar(entrega, cambio=con_una_huella_asi)
    assert resultado.codigo == 0, resultado.salida
    assert "1250" in huella(mesa.entrega / "banco_A.zip")


def test_una_entrega_como_la_pide_la_carta_solo_pide_repasar_sus_fotos(mesa: Mesa):
    """Diez, que el programa no puede leer; de lo demás no dice nada."""
    resultado = mesa.comprobar(entrega_completa())
    assert (resultado.codigo, resultado.problemas) == (0, [])
    (repaso,) = resultado.avisos
    fotos = ", ".join(f"A-0{n}" for n in range(51, 60)) + " y A-060"
    assert repaso.startswith(f"{fotos}: este programa no puede leer su texto")
    assert "banco_A.zip: 60 cotizaciones, con 240 líneas que se leen y 0 ilegibles.\n" in (
        resultado.salida
    )
    assert "banco_B.zip: 7 libros, con 63 partidas y 30 errores.\n" in resultado.salida


def test_las_carpetas_preparadas_se_sellan_tal_como_quedan(mesa: Mesa, entrega: Entrega):
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    corrida = mesa.raiz / "corrida"
    sellada = peldano_3.main(
        ["sellar", "--carpeta", str(corrida),
         "--banco-a", str(mesa.bancos / "cotizaciones"),
         "--banco-b", str(mesa.bancos / "sentido"),
         "--huellas-a", str(mesa.bancos / "huellas-cotizaciones.txt"),
         "--huellas-b", str(mesa.bancos / "huellas-sentido.txt")],
        git=lambda: EstadoDeGit("c" * 40, ()), entorno={},
    )  # fmt: skip
    assert sellada == 0
    assert (corrida / TANDA).is_file()


def test_la_verdad_de_las_cotizaciones_es_la_de_la_clave(mesa: Mesa, entrega: Entrega):
    mesa.preparar(entrega)
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    assert [(e.id, e.formato, e.archivo.name, e.ilegibles) for e in entradas] == [
        ("A-001", Formato.TEXTO, "A-001.txt", 0),
        ("A-002", Formato.TEXTO, "A-002.txt", 1),
        ("A-041", Formato.PDF, "A-041.pdf", 0),
        ("A-051", Formato.IMAGEN, "A-051.jpg", 0),
    ]
    primera, segunda, _, de_la_foto = (e.verdad for e in entradas)
    assert primera == [
        {"insumo": insumo, "unidad": unidad, "precio": precio, "moneda": "USD",
         "tasa_declarada": "BCV", "fecha": "2026-12-18", "validez_dias": 5,
         "proveedor": "Ferretería Zorzal", "iva_incluido": False, "flete_aparte": None}
        for insumo, unidad, precio in (
            ("Cemento Quillón", "saco", "12,50"), ("Arena Perlada", "m3", "1234,50"),
        )
    ]  # fmt: skip
    assert segunda == [
        {"insumo": "Cabilla Corrugada Nube", "unidad": "kg", "precio": "456,75", "moneda": "Bs",
         "tasa_declarada": None, "fecha": None, "validez_dias": None,
         "proveedor": "Cabillas Turpial", "iva_incluido": None, "flete_aparte": None}
    ]  # fmt: skip
    assert [linea["precio"] for linea in de_la_foto] == ["19,75", "145,60"]
    for entrada in entradas:  # los bytes de cada cotización no se tocan
        assert entrada.archivo.read_bytes() == entrega.cotizaciones[entrada.archivo.name]


def test_la_clave_de_los_libros_es_la_de_la_hoja(mesa: Mesa, entrega: Entrega):
    mesa.preparar(entrega)
    banco = banco_sentido.cargar_banco(mesa.bancos / "sentido")
    assert list(banco.libros) == ["B-L1", "B-L2"]
    assert banco.clave == (
        ErrorSembrado("B-L1", 5, TipoSentido.RENDIMIENTO_FUERA_DE_RANGO, "10 -> 9876,5", "10",
                      ("APU-01!F19",)),
        ErrorSembrado("B-L1", 6, TipoSentido.UNIDAD_INCORRECTA, "m2 de pared -> m3 de pared",
                      "m2 de pared", ("PRESUPUESTO!E6",)),
        ErrorSembrado("B-L2", 5, TipoSentido.COMPONENTE_FALTANTE,
                      "Cemento gris tipo I -> (vacío)", "Cemento gris tipo I",
                      ("APU-01!A10", "APU-01!E10")),
        ErrorSembrado("B-L2", 7, TipoSentido.PARTIDA_DUPLICADA,
                      "Demolición de friso -> Cerramiento con bloques", "Demolición de friso",
                      ("PRESUPUESTO!D7",), par=6),
    )  # fmt: skip
    for nombre, datos in entrega.libros.items():
        assert (mesa.bancos / "sentido" / nombre).read_bytes() == datos


def test_queda_escrito_de_que_entrega_salieron_los_bancos(mesa: Mesa, entrega: Entrega):
    mesa.preparar(entrega)
    escrito = json.loads((mesa.bancos / "entrega.json").read_text(encoding="utf-8"))
    assert escrito["archivos"] == {n: huella(mesa.entrega / n) for n in LOS_TRES}


# --- los archivos de la entrega -------------------------------------------------------------------


def _negada(resultado: Resultado, *problemas: str) -> None:
    """Salió con 2 y dijo esos problemas, ni uno más."""
    assert resultado.codigo == 2, resultado.salida
    assert resultado.problemas == list(problemas)


def test_dice_de_una_vez_los_archivos_que_faltan(mesa: Mesa, entrega: Entrega):
    def quitar(carpeta: Path) -> None:
        (carpeta / "catalogos.xlsx").unlink()
        (carpeta / "banco_B.zip").rename(carpeta / "banco_B (1).zip")

    _negada(
        mesa.comprobar(entrega, cambio=quitar),
        "catalogos.xlsx: no está en la carpeta de la entrega",
        "banco_B.zip: no está en la carpeta de la entrega",
    )


def test_una_carpeta_que_no_existe_no_es_una_falla_del_programa(mesa: Mesa, entrega: Entrega):
    resultado = mesa.comprobar(entrega, cambio=shutil.rmtree)
    assert resultado.codigo == 2
    assert len(resultado.problemas) == 3


@pytest.mark.parametrize("nombre", ["banco_A.zip", "banco_B.zip"])
def test_un_archivo_que_no_es_un_zip(mesa: Mesa, entrega: Entrega, nombre: str):
    _negada(
        mesa.comprobar(entrega, cambio=lambda c: (c / nombre).write_bytes(b"Rar!\x1a\x07\x01")),
        f"{nombre}: no se puede abrir; tiene que ser un .zip sin contraseña, como el de «Comprimir "
        "en archivo ZIP» de Windows",
    )


def _con_contrasena(ruta: Path) -> None:
    """Marca como cifrada la primera pieza del `.zip`, en sus dos encabezados."""
    datos = bytearray(ruta.read_bytes())
    datos[datos.index(b"PK\x03\x04") + 6] |= 1
    datos[datos.index(b"PK\x01\x02") + 8] |= 1
    ruta.write_bytes(datos)


def _danar(ruta: Path) -> None:
    """Cambia un byte del contenido comprimido: el `.zip` abre y la pieza no."""
    datos = bytearray(ruta.read_bytes())
    datos[60] ^= 0xFF
    ruta.write_bytes(datos)


def _con_otro_metodo(ruta: Path) -> None:
    """Comprimido con LZMA, que se expande sin que se pueda poner un tope."""
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_LZMA) as comprimido:
        comprimido.writestr("A-001.txt", "Arena a 12,50")


@pytest.mark.parametrize("estropear", [_con_contrasena, _danar, _con_otro_metodo])
def test_un_zip_cifrado_danado_o_de_otro_metodo(mesa: Mesa, entrega: Entrega, estropear: Cambio):
    _negada(
        mesa.comprobar(entrega, cambio=lambda c: estropear(c / "banco_A.zip")),
        "banco_A.zip: no se puede abrir; tiene que ser un .zip sin contraseña, como el de "
        "«Comprimir en archivo ZIP» de Windows",
    )


def test_un_zip_que_se_expande_demasiado_no_se_lee(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(archivos, "MAXIMO_DESCOMPRIMIDO", 100)
    _negada(
        mesa.comprobar(entrega),
        "banco_A.zip: descomprimido pasa de lo que se admite; revise qué trae",
        "banco_B.zip: descomprimido pasa de lo que se admite; revise qué trae",
    )


def test_un_zip_que_miente_sobre_su_tamano_no_se_expande_entero():
    """Dice que su pieza ocupa 1.000 bytes y trae 64 MB: se lee lo que dice, y no cuadra."""
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as comprimido:
        comprimido.writestr("A-001.txt", bytes(64 * 1024 * 1024))
    datos = bytearray(salida.getvalue())
    for firma, tamano in ((b"PK\x03\x04", 22), (b"PK\x01\x02", 24)):
        desde = datos.index(firma) + tamano
        datos[desde : desde + 4] = (1000).to_bytes(4, "little")
    revision = Revision()
    tracemalloc.start()
    try:
        assert archivos.leer_zip(bytes(datos), "banco_A.zip", revision) is None
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pico < 4 * 1024 * 1024
    assert [p.split(";")[0] for p in revision.problemas] == ["banco_A.zip: no se puede abrir"]


def test_caben_sesenta_cotizaciones_del_tamano_que_admite_el_sistema():
    assert archivos.MAXIMO_DESCOMPRIMIDO >= 60 * TOPES.bytes


def test_las_carpetas_de_dentro_y_la_basura_del_sistema_no_estorban(mesa: Mesa, entrega: Entrega):
    entrega.cotizaciones = {f"banco A/{n}": d for n, d in entrega.cotizaciones.items()}
    entrega.otros_a = {
        "__MACOSX/banco A/._A-001.txt": b"\x00\x05",
        "banco A/.DS_Store": b"\x00",
        "banco A/Thumbs.db": b"\x00",
        "banco A/desktop.ini": b"[x]",
        "~$clave A.xlsx": b"\x00",
    }
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida
    assert resultado.salida.count("DS_Store") == 0


# --- la hoja de la clave --------------------------------------------------------------------------


def test_la_clave_se_encuentra_en_el_libro_entero_de_las_plantillas(mesa: Mesa, entrega: Entrega):
    entrega.hojas_a = entrega.hojas_b = entrega.plantilla()
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida


def test_un_zip_sin_la_clave(mesa: Mesa, entrega: Entrega):
    entrega.hojas_a = {"Hoja 1": [["cosa", "otra"]]}
    entrega.hojas_b = {"Hoja 1": [["cosa", "otra"]]}
    _negada(
        mesa.comprobar(entrega),
        "banco_A.zip: no trae la hoja «Clave A» de la plantilla en un .xlsx; se reconoce por sus "
        "encabezados",
        "banco_B.zip: no trae la hoja «Clave B» de la plantilla en un .xlsx; se reconoce por sus "
        "encabezados",
    )


def _con_macros(libro: bytes) -> bytes:
    """El mismo libro con un programa dentro: openpyxl lo abriría sin decir nada."""
    salida = io.BytesIO(libro)
    with zipfile.ZipFile(salida, "a") as comprimido:
        comprimido.writestr("xl/vbaProject.bin", b"x")
    return salida.getvalue()


def _con_un_espacio_al_final(libro: bytes) -> bytes:
    """Un espacio en la última fila de Excel: se ve igual, y la hoja dice que llega hasta ahí."""
    abierto = openpyxl.load_workbook(io.BytesIO(libro))
    abierto.active.cell(1_048_576, 15, " ")
    salida = io.BytesIO()
    abierto.save(salida)
    return salida.getvalue()


def _con_un_xml_cortado(libro: bytes) -> bytes:
    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(libro)) as sano, zipfile.ZipFile(salida, "w") as cortado:
        for nombre in sano.namelist():
            datos = sano.read(nombre)
            cortado.writestr(nombre, datos[:90] if nombre == "xl/workbook.xml" else datos)
    return salida.getvalue()


@pytest.mark.parametrize(
    "estropear",
    [lambda _: b"no soy un libro", _con_macros, _con_un_espacio_al_final, _con_un_xml_cortado],
    ids=["no-es-un-libro", "con-macros", "hasta-la-ultima-fila", "xml-cortado"],
)
def test_una_clave_que_no_se_abre_cuenta_como_que_no_esta(
    mesa: Mesa, entrega: Entrega, estropear: Callable[[bytes], bytes]
):
    """Dice de una vez todo lo que puede ser. No dice cómo se llama el libro: el nombre puede contar
    lo que trae, o cambiar la consola."""
    clave = excel({"Clave A": tabla(ENCABEZADO_A, entrega.clave_a)})
    entrega.hojas_a = {"Otra cosa": [["nada"]]}
    entrega.otros_a = {"precios de Ferretería Zorzal\x1b[2J.xlsx": estropear(clave)}
    _negada(
        mesa.comprobar(entrega),
        "banco_A.zip: su libro de Excel no se puede leer; ábralo en Excel, quítele la contraseña "
        "si tiene, borre las filas y columnas vacías del final y guárdelo como «Libro de Excel "
        "(.xlsx)»",
        "banco_A.zip: no trae la hoja «Clave A» de la plantilla en un .xlsx; se reconoce por sus "
        "encabezados",
    )


def test_la_misma_clave_dos_veces(mesa: Mesa, entrega: Entrega):
    una = tabla(ENCABEZADO_A, entrega.clave_a)
    entrega.hojas_a = {"Clave A": una, "Copia de Clave A": una}
    _negada(
        mesa.comprobar(entrega),
        "banco_A.zip: la hoja «Clave A» está más de una vez; deje una sola",
    )


def test_una_columna_que_falta_y_otra_repetida(mesa: Mesa, entrega: Entrega):
    encabezado = list(ENCABEZADO_A)
    encabezado[encabezado.index("moneda")] = "Precio"
    encabezado[encabezado.index("fecha")] = "dia"
    filas = tabla(ENCABEZADO_A, entrega.clave_a)
    entrega.hojas_a = {"Clave A": [encabezado, *filas[1:]]}
    _negada(
        mesa.comprobar(entrega),
        "Clave A: falta la columna «moneda»",
        "Clave A: falta la columna «fecha»",
        "Clave A: la columna «precio» está más de una vez",
    )


def test_sin_la_columna_de_los_codigos_no_se_mira_nada_mas(mesa: Mesa, entrega: Entrega):
    """Diría que ninguna cotización está en la clave."""
    filas = tabla(ENCABEZADO_A, entrega.clave_a)
    filas[0][0] = "código"
    entrega.hojas_a = {"Clave A": filas}
    _negada(mesa.comprobar(entrega), "Clave A: falta la columna «cotizacion_id»")


def test_el_encabezado_se_reconoce_aunque_cambie_de_fila_mayusculas_o_tildes(
    mesa: Mesa, entrega: Entrega
):
    titulos = [c.upper().replace("LINEA", " Línea ") for c in ENCABEZADO_A]
    filas = tabla(ENCABEZADO_A, entrega.clave_a)
    entrega.hojas_a = {"Hoja 1": [["Mi clave"], [], titulos, *filas[1:]]}
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida


@pytest.mark.parametrize(("fila", "columna"), [(31, 1), (1, 21)])
def test_una_celda_perdida_lejos_de_la_tabla(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch, fila: int, columna: int
):
    """Google Sheets no guarda hasta dónde llega la hoja, así que la guardia no la ve: recorrer un
    millón de filas vacías agotaría la memoria del equipo."""
    monkeypatch.setattr(hojas, "MAX_FILAS_HOJA", 30)
    monkeypatch.setattr(hojas, "MAX_COLUMNAS_HOJA", 20)
    filas = [f + [None] * (20 - len(f)) for f in tabla(ENCABEZADO_A, entrega.clave_a)]
    filas += [[None] * 20 for _ in range(30 - len(filas))]
    filas[29][0] = filas[0][19] = " "  # en el borde caben
    entrega.hojas_a = {"Clave A": filas}
    assert mesa.comprobar(entrega).codigo == 0
    if fila == 31:
        filas.append([" "])
    else:
        filas[0].append(" ")
    _negada(
        mesa.comprobar(entrega),
        "Clave A: tiene algo escrito después de la fila 30 o de la columna T; borre lo que sobra",
    )


def test_las_celdas_combinadas_se_piden_separadas(mesa: Mesa, entrega: Entrega):
    """Un código combinado sobre las líneas de su cotización se ve lleno y en el archivo no lo
    está: lo dice, en vez de decir que las celdas están vacías."""
    libro = openpyxl.load_workbook(
        io.BytesIO(excel({"Clave A": tabla(ENCABEZADO_A, entrega.clave_a)}))
    )
    libro["Clave A"].merge_cells("A2:A3")
    salida = io.BytesIO()
    libro.save(salida)
    entrega.hojas_a = {"vacía": []}
    entrega.otros_a = {"clave.xlsx": salida.getvalue()}
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert resultado.problemas[0] == (
        "Clave A: tiene celdas combinadas; sepárelas y escriba el dato en cada fila"
    )


def _con_formula(entrega: Entrega, columna: str, guardado: object) -> None:
    """La clave A con una fórmula en la fila 3 y su resultado guardado, como la deja Excel."""
    salida = io.BytesIO()
    libro = xlsxwriter.Workbook(salida, {"in_memory": True})
    hoja = libro.add_worksheet("Clave A")
    for f, fila in enumerate(tabla(ENCABEZADO_A, entrega.clave_a)):
        for c, valor in enumerate(fila):
            if valor is not None:
                hoja.write(f, c, valor)
    hoja.write_formula(2, ENCABEZADO_A.index(columna), "=A1", None, guardado)
    libro.close()
    entrega.hojas_a = {"vacía": []}
    entrega.otros_a = {"clave.xlsx": _con_resultado_vacio(salida.getvalue())}


def _con_resultado_vacio(libro: bytes) -> bytes:
    """Un resultado que es un texto vacío, como lo guarda Excel (`t="str"`); XlsxWriter no pone el
    tipo y se leería como una fórmula sin calcular."""
    return _con_otra_hoja(libro, rb'(<c r="[A-Z]+3")(><f>A1</f><v></v>)', rb'\1 t="str"\2')


def _con_otra_hoja(libro: bytes, patron: bytes, otro: bytes) -> bytes:
    """El libro con lo que casa con `patron` en su primera hoja cambiado por `otro`."""
    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(libro)) as antes, zipfile.ZipFile(salida, "w") as despues:
        for pieza in antes.namelist():
            datos = antes.read(pieza)
            if pieza == "xl/worksheets/sheet1.xml":
                datos = re.sub(patron, otro, datos)
            despues.writestr(pieza, datos)
    return salida.getvalue()


@pytest.mark.parametrize(
    ("columna", "guardado", "leido"),
    [("precio", 1234.5, "1.234,5"), ("insumo", "Arena", "Arena"), ("unidad", "", None)],
)
def test_una_formula_se_lee_por_su_resultado_guardado(
    mesa: Mesa, entrega: Entrega, columna: str, guardado: object, leido: object
):
    _con_formula(entrega, columna, guardado)
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    assert entradas[0].verdad[1][columna] == leido


def test_una_formula_que_no_guarda_su_resultado(mesa: Mesa, entrega: Entrega):
    entrega.clave_a[1]["precio"] = "=1234+0.5"  # openpyxl escribe la fórmula y no la calcula
    _negada(
        mesa.comprobar(entrega),
        "Clave A, fila 3: «precio» es una fórmula sin su resultado; abra el libro en Excel, "
        "guárdelo y vuelva a comprimirlo",
    )


@pytest.mark.parametrize("error", ["#DIV/0!", "#N/A", "#NAME?", "#ERROR!"])
@pytest.mark.parametrize("como", [b"e", b"str"], ids=["como-excel", "como-google-sheets"])
def test_una_celda_con_un_error(mesa: Mesa, entrega: Entrega, error: str, como: bytes):
    """Google Sheets exporta el error como un texto: se leería como el nombre del insumo."""
    _con_formula(entrega, "insumo", error)
    clave = entrega.otros_a["clave.xlsx"]
    entrega.otros_a["clave.xlsx"] = _con_otra_hoja(clave, rb't="(?:e|str)"', b't="%s"' % como)
    _negada(
        mesa.comprobar(entrega), "Clave A, fila 3: «insumo» tiene un error de fórmula, como #N/A"
    )


# --- los valores de la clave A --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("columna", "escrito", "leido"),
    [
        ("precio", 12.5, "12,5"),
        ("precio", 1234.5, "1.234,5"),
        ("precio", 3, "3"),
        ("precio", 13.530000000000001, "13,53"),  # lo que Excel guarda de 12,3 x 1,1
        ("precio", "1.250,00", "1.250,00"),
        ("precio", " 12,50 ", "12,50"),
        ("moneda", "$", "USD"),
        ("moneda", "Dólares", "USD"),
        ("moneda", "bs.", "Bs"),
        ("moneda", "Bs.S", "Bs"),
        ("tasa_declarada", "bcv", "BCV"),
        ("tasa_declarada", 38.25, "38,25"),
        ("fecha", datetime(2026, 12, 21, 9, 30), "2026-12-21"),
        ("fecha", date(2026, 12, 21), "2026-12-21"),
        ("validez_dias", 5.0, 5),
        ("validez_dias", "7", 7),
        ("iva_incluido", "Sí", True),
        ("iva_incluido", True, True),
        ("flete_aparte", " SI ", True),
        ("flete_aparte", "No", False),
        ("unidad", "   ", None),
        ("insumo", 350.0, "350"),
    ],
)
def test_lo_que_se_entiende_sin_adivinar(
    mesa: Mesa, entrega: Entrega, columna: str, escrito: object, leido: object
):
    entrega.clave_a[0][columna] = escrito
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    leida = entradas[0].verdad[0][columna]
    assert leida == leido
    assert type(leida) is type(leido)


def test_el_codigo_la_linea_y_el_formato_con_otra_escritura(mesa: Mesa, entrega: Entrega):
    entrega.clave_a[0] |= {"cotizacion_id": " a-001 ", "linea": "1", "formato": "Texto"}
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    assert [linea["insumo"] for linea in entradas[0].verdad] == ["Cemento Quillón", "Arena Perlada"]


PRECIO = "no es una cifra mayor que cero con coma decimal, como 1250,00"
MONEDA = "tiene que ser Bs o USD"
TASA = "tiene que ser BCV, una cifra con coma decimal o quedar vacía"
FECHA = "tiene que ser una fecha como 2026-12-20 o quedar vacía"
DIAS = "tiene que ser un número entero de días o quedar vacía"
SI_NO = "tiene que ser sí, no o quedar vacía"
TEXTO = "tiene que ser un texto; la hoja lo cambió por otra cosa, como una fecha"


@pytest.mark.parametrize(
    ("columna", "escrito", "motivo"),
    [
        ("cotizacion_id", "COT-001", "tiene que ser un código como A-001"),
        ("cotizacion_id", "A-1", "tiene que ser un código como A-001"),
        ("cotizacion_id", None, "está vacía"),
        ("formato", "jpg", "tiene que ser texto, pdf o imagen"),
        ("formato", None, "está vacía"),
        ("linea", "una", "tiene que ser el número de la línea: 1, 2, 3"),
        ("linea", 1.5, "tiene que ser el número de la línea: 1, 2, 3"),
        ("linea", None, "está vacía"),
        ("precio", "1,250.00", PRECIO),
        ("precio", "12.50", PRECIO),
        ("precio", "a convenir", PRECIO),
        ("precio", 0, PRECIO),
        ("precio", -5.5, PRECIO),
        ("precio", True, PRECIO),
        ("moneda", "EUR", MONEDA),
        ("moneda", "Bs/USD", MONEDA),
        ("tasa_declarada", "BCV del día", TASA),
        ("tasa_declarada", "38.25", TASA),
        ("fecha", "20/12/2026", FECHA),
        ("fecha", "20261220", FECHA),
        ("fecha", 46376, FECHA),
        ("validez_dias", "48 horas", DIAS),
        ("validez_dias", 2.5, DIAS),
        ("iva_incluido", "incluido", SI_NO),
        ("flete_aparte", 1, SI_NO),
        ("ilegible", "x", SI_NO),
        ("insumo", datetime(2026, 2, 1), TEXTO),
        ("unidad", datetime(2026, 2, 1), TEXTO),
        ("insumo", None, "está vacía y la línea no dice «ilegible»"),
        ("precio", None, "está vacía y la línea no dice «ilegible»"),
        ("moneda", None, "está vacía y la línea no dice «ilegible»"),
    ],
)
def test_lo_que_no_se_entiende_se_dice_con_su_fila_y_su_columna(
    mesa: Mesa, entrega: Entrega, columna: str, escrito: object, motivo: str
):
    """En la segunda línea de la segunda cotización de dos líneas legibles: la fila 7."""
    entrega.clave_a[5][columna] = escrito
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert resultado.problemas[0] == f"Clave A, fila 7: «{columna}» {motivo}"


def test_lo_que_pasa_en_varias_filas_se_dice_una_vez(mesa: Mesa, entrega: Entrega):
    for n in (0, 2, 7):
        entrega.clave_a[n]["precio"] = "12.50"
    entrega.clave_a[4]["moneda"] = "euros"
    _negada(
        mesa.comprobar(entrega),
        f"Clave A, filas 2, 4 y 9: «precio» {PRECIO}",
        f"Clave A, fila 6: «moneda» {MONEDA}",
    )


def test_un_numero_con_formato_de_fecha_imposible_no_sale_en_un_aviso_de_openpyxl(
    mesa: Mesa, entrega: Entrega
):
    """openpyxl avisa citando el valor («serial value 98765432109…»): no puede verse."""
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "Clave A"
    for fila in tabla(ENCABEZADO_A, entrega.clave_a):
        hoja.append(fila)
    celda = hoja.cell(3, ENCABEZADO_A.index("precio") + 1, 98765432109)
    celda.number_format = "yyyy-mm-dd"
    salida = io.BytesIO()
    libro.save(salida)
    entrega.hojas_a = {"vacía": []}
    entrega.otros_a = {"clave.xlsx": salida.getvalue()}
    resultado = mesa.comprobar(entrega)
    assert "98765432109" not in resultado.salida
    _negada(resultado, "Clave A, fila 3: «precio» tiene un error de fórmula, como #N/A")


def test_una_linea_ilegible_no_necesita_sus_datos(mesa: Mesa, entrega: Entrega):
    entrega.clave_a[3] |= {"insumo": None, "proveedor": None, "precio": "a convenir"}
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    assert (len(entradas[1].verdad), entradas[1].ilegibles) == (1, 1)


@pytest.mark.parametrize("lineas", [(1, 1), (1, 3), (2, 3)])
def test_las_lineas_de_una_cotizacion_van_de_una_en_una(
    mesa: Mesa, entrega: Entrega, lineas: tuple[int, int]
):
    for fila, linea in zip(entrega.clave_a[4:6], lineas, strict=True):
        fila["linea"] = linea
    _negada(
        mesa.comprobar(entrega),
        "A-041: en la clave, sus líneas no van 1, 2, 3 sin repetir ni saltar ninguna",
    )


def test_las_filas_de_la_clave_pueden_venir_en_otro_orden(mesa: Mesa, entrega: Entrega):
    entrega.clave_a.reverse()
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    assert [e.id for e in entradas] == ["A-001", "A-002", "A-041", "A-051"]
    assert [linea["precio"] for linea in entradas[0].verdad] == ["12,50", "1234,50"]


def test_una_clave_sin_ninguna_fila(mesa: Mesa, entrega: Entrega):
    entrega.clave_a = []
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert resultado.problemas[0] == "Clave A: no tiene ninguna fila"


# --- la fila de ejemplo de la plantilla -----------------------------------------------------------


def test_el_ejemplo_de_la_plantilla_no_cuenta_y_lo_dice(mesa: Mesa, entrega: Entrega):
    entrega.clave_a.insert(0, dict(EJEMPLO_A))
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    assert "Clave A, fila 2: es el ejemplo de la plantilla; no se cuenta" in resultado.avisos
    _, entradas = medir_cotizaciones.cargar_banco(mesa.bancos / "cotizaciones")
    assert len(entradas[0].verdad) == 2


@pytest.mark.parametrize("cambio", [{"insumo": "Cemento Quillón"}, {"precio": "13,50"}])
def test_el_ejemplo_cambiado_que_conserva_su_nota_se_pregunta(
    mesa: Mesa, entrega: Entrega, cambio: dict[str, object]
):
    """No se sabe si es una línea de verdad escrita encima o el ejemplo a medio borrar."""
    entrega.clave_a.insert(0, {**EJEMPLO_A, **cambio})
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert resultado.problemas[0] == (
        "Clave A, fila 2: conserva la nota «EJEMPLO: borrar» y no es el ejemplo de la plantilla; "
        "si es una fila de verdad, borre la nota, y si no, bórrela entera"
    )


# --- los archivos de las cotizaciones -------------------------------------------------------------


def _poner(entrega: Entrega, nombre: str, datos: bytes) -> None:
    """El archivo de una cotización, en lugar del que traía."""
    codigo = nombre.strip().upper()[:5]
    entrega.cotizaciones = {n: d for n, d in entrega.cotizaciones.items() if n[:5] != codigo}
    entrega.cotizaciones[nombre] = datos


def test_una_cotizacion_sin_archivo_y_un_archivo_sin_clave(mesa: Mesa, entrega: Entrega):
    entrega.cotizaciones["A-060.txt"] = entrega.cotizaciones.pop("A-002.txt")
    _negada(
        mesa.comprobar(entrega),
        "A-002: está en la clave y su archivo no está en banco_A.zip",
        "A-060: su archivo está en banco_A.zip y no está en la clave",
    )


def test_dos_archivos_para_la_misma_cotizacion(mesa: Mesa, entrega: Entrega):
    entrega.cotizaciones["vieja/a-001.pdf"] = pdf("Otra cosa")
    _negada(mesa.comprobar(entrega), "A-001: tiene más de un archivo; deje uno solo")


def test_el_mismo_archivo_en_dos_cotizaciones(mesa: Mesa, entrega: Entrega):
    entrega.cotizaciones["A-002.txt"] = entrega.cotizaciones["A-001.txt"]
    _negada(
        mesa.comprobar(entrega),
        "A-001 y A-002: traen el mismo archivo; a uno de los códigos le falta el suyo",
    )


UTF8 = (
    "su texto no está en UTF-8; ábralo en el Bloc de notas y guárdelo con Guardar como, "
    "Codificación: UTF-8"
)
OTRO_TIPO = (
    "su archivo no es un .txt, un PDF, un PNG ni un JPG; una foto .heic se guarda antes como .jpg"
)
PDF_CERRADO = "su PDF no se abre; está dañado o tiene contraseña"
FOTO_DANADA = "su imagen no se abre; está dañada o es demasiado grande"


def _sin_paginas() -> bytes:
    """Un PDF que se abre y no tiene ninguna página."""
    salida = io.BytesIO()
    documento = pypdfium2.PdfDocument.new()
    documento.save(salida)
    documento.close()
    return salida.getvalue()


@pytest.mark.parametrize(
    ("nombre", "datos", "motivo"),
    [
        ("A-001.txt", b"", "su archivo está vacío"),
        ("A-001.txt", b"\xef\xbb\xbf \r\n", "su archivo está vacío"),
        ("A-041.pdf", b"", "su archivo está vacío"),
        ("A-001.txt", "Ferretería: arena a 12,50".encode("cp1252"), UTF8),
        ("A-001.txt", "Ferretería: arena a 12,50".encode("utf-16"), UTF8),
        ("A-001.txt", "arena a 12,50".encode("utf-16-le"), UTF8),
        ("A-051.heic", b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00", OTRO_TIPO),
        ("A-051.jpg", b"RIFF\x24\x00\x00\x00WEBPVP8 ", OTRO_TIPO),
        ("A-041.docx", b"PK\x03\x04\x14\x00", OTRO_TIPO),
        ("A-041.pdf", b"%PDF-1.7\nroto", PDF_CERRADO),
        ("A-041.pdf", _sin_paginas(), PDF_CERRADO),
        ("A-041.pdf", pdf("Piedra", cifrado=StandardEncryption("clave")), PDF_CERRADO),
        ("A-051.jpg", foto()[:-120], FOTO_DANADA),
        ("A-051.png", foto("PNG")[:-60], FOTO_DANADA),
        ("A-051.jpg", b"\xff\xd8\xff\xe0 nada", FOTO_DANADA),
    ],
    ids=["texto-vacio", "texto-en-blanco", "pdf-vacio", "cp1252", "utf-16", "utf-16-sin-marca",
         "heic", "webp", "docx", "pdf-roto", "pdf-sin-paginas", "pdf-con-contrasena",
         "jpg-a-medias", "png-a-medias", "jpg-que-no-lo-es"],
)  # fmt: skip
def test_un_archivo_que_nadie_podria_leer(
    mesa: Mesa, entrega: Entrega, nombre: str, datos: bytes, motivo: str
):
    _poner(entrega, nombre, datos)
    _negada(mesa.comprobar(entrega), f"{nombre[:5]}: {motivo}")


def test_el_formato_de_la_clave_es_el_del_archivo(mesa: Mesa, entrega: Entrega):
    """El de cada línea; y el del archivo lo dicen sus bytes, no su extensión."""
    entrega.clave_a[5]["formato"] = "imagen"
    _poner(entrega, "A-001.txt", pdf("Una cotización en PDF con otra extensión"))
    _negada(
        mesa.comprobar(entrega), "A-001 y A-041: en la clave, su formato no es el de su archivo"
    )


UBICACION = {1: "N", 2: (10.0, 30.0, 0.0), 3: "W", 4: (66.0, 55.0, 0.0)}
XMP = '<rdf:Description exif:GPSLatitude="10,30.5N"/>'
COMO_SE_QUITA = (
    "en Windows se quita con clic derecho, Propiedades, Detalles, «Quitar propiedades e "
    "información personal»"
)


def _png_con_xmp(comprimido: bool) -> bytes:
    """Una PNG que guarda la ubicación en un texto, después de la imagen."""
    textos = PngInfo()
    textos.add_itxt("XML:com.adobe.xmp", XMP, zip=comprimido)
    salida = io.BytesIO()
    Image.new("RGB", (64, 48), "white").save(salida, "PNG", pnginfo=textos)
    return salida.getvalue()


@pytest.mark.parametrize(
    ("nombre", "datos"),
    [
        ("A-051.jpg", foto(gps=UBICACION)),
        ("A-051.png", foto("PNG", gps=UBICACION)),
        ("A-051.jpg", foto() + XMP.encode()),
        ("A-051.png", _png_con_xmp(comprimido=False)),
        ("A-051.png", _png_con_xmp(comprimido=True)),
    ],
    ids=["jpg", "png", "xmp", "png-xmp", "png-xmp-comprimido"],
)
def test_una_foto_que_dice_donde_se_tomo(mesa: Mesa, entrega: Entrega, nombre: str, datos: bytes):
    """La foto se envía a Google: la ubicación de una persona no viaja con ella."""
    _poner(entrega, nombre, datos)
    _negada(mesa.comprobar(entrega), f"A-051: su foto dice dónde se tomó; {COMO_SE_QUITA}")


@pytest.mark.parametrize(
    "imagen", [foto(gps=UBICACION), foto() + XMP.encode()], ids=["exif", "xmp"]
)
def test_un_pdf_con_una_foto_que_dice_donde_se_tomo(mesa: Mesa, entrega: Entrega, imagen: bytes):
    """Un escaneo viaja entero, con la foto que lleva dentro. Lo que se arregla es la foto."""
    _poner(entrega, "A-041.pdf", pdf_escaneado(imagen))
    _negada(
        mesa.comprobar(entrega),
        f"A-041: una foto de su PDF dice dónde se tomó; {COMO_SE_QUITA}, y después se hace otra "
        "vez el PDF",
    )


def _escaneo_en_blanco_y_negro() -> bytes:
    """Como el de un fax: guarda la imagen en un formato (CCITT) que Pillow no abre suelto."""
    salida = io.BytesIO()
    Image.new("1", (64, 48), 1).save(salida, "PDF")
    return salida.getvalue()


@pytest.mark.parametrize(
    ("nombre", "datos", "guardado"),
    [
        ("A-051.JPEG", foto(), "A-051.jpg"),
        ("A-051.png", foto(), "A-051.jpg"),  # una JPG con otra extensión: lo dicen sus bytes
        ("a-051.png", foto("PNG"), "A-051.png"),
        ("A-051.jpg", foto(gps={1: "N", 3: "E"}), "A-051.jpg"),  # sin coordenadas
        ("A-001.txt.txt", b"Arena a 12,50", "A-001.txt"),  # Windows oculta la segunda
        (" A-001 .TXT", b"Arena a 12,50\r\n", "A-001.txt"),
        ("A-001.txt", b"\xef\xbb\xbfArena a 12,50", "A-001.txt"),  # la marca de UTF-8
        # Se abre sin contraseña y solo restringe copiar: es de las que llegan de verdad.
        ("A-041.pdf", pdf("Piedra", cifrado=StandardEncryption("", "x")), "A-041.pdf"),
        ("A-041.pdf", pdf_escaneado(foto()), "A-041.pdf"),
        ("A-041.pdf", pdf_escaneado(foto("PNG")), "A-041.pdf"),  # dentro ya no es una PNG
        ("A-041.pdf", _escaneo_en_blanco_y_negro(), "A-041.pdf"),
    ],
    ids=["jpeg", "jpg-como-png", "minusculas", "satelite-sin-coordenadas", "doble-extension",
         "espacios", "marca-de-utf-8", "pdf-que-solo-restringe", "escaneo-de-una-jpg",
         "escaneo-de-una-png", "escaneo-en-blanco-y-negro"],
)  # fmt: skip
def test_un_archivo_que_vale_se_guarda_sin_tocar_sus_bytes(
    mesa: Mesa, entrega: Entrega, nombre: str, datos: bytes, guardado: str
):
    _poner(entrega, nombre, datos)
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    assert (mesa.bancos / "cotizaciones" / guardado).read_bytes() == datos


def test_una_foto_de_muchos_megapixeles_no_se_toma_por_danada(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch
):
    """Pillow se niega a abrir más de 179 millones de puntos, y hay teléfonos con 200."""
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10)
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida
    assert Image.MAX_IMAGE_PIXELS == 10
    assert banco_a.MAXIMO_DE_PUNTOS >= 200_000_000


def test_una_imagen_con_mas_puntos_que_ningun_telefono_no_se_expande(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch
):
    """Unos pocos bytes pueden decir que la imagen ocupa más que la memoria del equipo."""
    monkeypatch.setattr(banco_a, "MAXIMO_DE_PUNTOS", 64 * 48 - 2)
    _negada(mesa.comprobar(entrega), f"A-051: {FOTO_DANADA}")


# --- el catálogo de errores -----------------------------------------------------------------------


@pytest.mark.parametrize("nombre", [None, "Rendimiento imposible"])
def test_los_cuatro_tipos_de_la_plantilla_siguen_en_el_catalogo(
    mesa: Mesa, entrega: Entrega, nombre: str | None
):
    """Quitado o con otro nombre. El nombre nuevo es de quien siembra: no se dice."""
    entrega.clave_b[0]["tipo"] = UNIDAD
    del entrega.catalogo[RENDIMIENTO]
    if nombre is not None:
        entrega.catalogo[nombre] = "Una definición"
    _negada(
        mesa.comprobar(entrega),
        "Catálogo B: falta el tipo «Rendimiento fuera de rango» de la plantilla; se pueden agregar "
        "tipos, no quitarlos ni cambiarles el nombre",
    )


def test_un_tipo_agregado_al_catalogo_vale(mesa: Mesa, entrega: Entrega):
    entrega.catalogo["Precio de otro rubro"] = "Una definición inventada"
    entrega.clave_b[0]["tipo"] = " precio de otro RUBRO"
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    banco = banco_sentido.cargar_banco(mesa.bancos / "sentido")
    assert [e.tipo for e in banco.clave] == [
        TIPO_AGREGADO, TipoSentido.UNIDAD_INCORRECTA, TipoSentido.COMPONENTE_FALTANTE,
        TipoSentido.PARTIDA_DUPLICADA,
    ]  # fmt: skip


def test_un_catalogo_que_no_se_lee_no_culpa_a_la_clave(mesa: Mesa, entrega: Entrega):
    def sin_la_hoja(carpeta: Path) -> None:
        (carpeta / "catalogos.xlsx").write_bytes(excel({"Hoja 1": [["cosa", "otra"]]}))

    _negada(
        mesa.comprobar(entrega, cambio=sin_la_hoja),
        "catalogos.xlsx: no trae la hoja «Catálogo B» de la plantilla en un .xlsx; se reconoce por "
        "sus encabezados",
    )


# --- los libros -----------------------------------------------------------------------------------


def test_un_libro_de_la_clave_sin_su_archivo(mesa: Mesa, entrega: Entrega):
    del entrega.libros["B-L2.xlsx"]
    _negada(mesa.comprobar(entrega), "B-L2: está en la clave y su archivo no está en banco_B.zip")


def test_dos_archivos_para_el_mismo_libro(mesa: Mesa, entrega: Entrega):
    entrega.libros["viejo/b-l1.XLSX"] = entrega.libros["B-L2.xlsx"]
    _negada(mesa.comprobar(entrega), "B-L1: tiene más de un archivo; deje uno solo")


def test_el_mismo_archivo_en_dos_libros(mesa: Mesa, entrega: Entrega):
    entrega.libros["B-L3.xlsx"] = entrega.libros["B-L1.xlsx"]
    _negada(
        mesa.comprobar(entrega),
        "B-L1 y B-L3: traen el mismo archivo; a uno de los códigos le falta el suyo",
    )


@pytest.mark.parametrize(
    "datos", [b"no soy un libro", excel({"PRESUPUESTO": [["nada"]]})], ids=["roto", "otro"]
)
def test_un_libro_que_no_se_puede_leer(mesa: Mesa, entrega: Entrega, datos: bytes):
    """Sus filas de la clave no se culpan: no se pueden comprobar."""
    entrega.libros["B-L1.xlsx"] = datos
    _negada(
        mesa.comprobar(entrega),
        "B-L1: no se puede leer; tiene que ser su libro base con los cambios, guardado en Excel "
        "como .xlsx",
    )


# --- los valores de la clave B --------------------------------------------------------------------

FILA = (
    "no es la fila de una partida de ese libro; va el número de la fila de Excel en la hoja "
    "PRESUPUESTO, no el número de la partida"
)
PAR = FILA.replace("una partida", "otra partida")


@pytest.mark.parametrize(
    ("n", "columna", "escrito", "problema"),
    [
        (0, "libro", "L1", "«libro» tiene que ser un código como B-L1"),
        (0, "libro", None, "«libro» está vacía"),
        (0, "fila_presupuesto", "la cinco", "«fila_presupuesto» tiene que ser un número de fila"),
        (0, "fila_presupuesto", 5.5, "«fila_presupuesto» tiene que ser un número de fila"),
        (0, "fila_presupuesto", None, "«fila_presupuesto» está vacía"),
        (0, "fila_presupuesto", 1, f"«fila_presupuesto» {FILA}"),
        (0, "fila_presupuesto", 8, f"«fila_presupuesto» {FILA}"),
        (0, "celdas", None, "«celdas» está vacía"),
        (0, "celdas", "el rendimiento", "«celdas» no dice ninguna celda como APU-03!C8"),
        (0, "celdas", "F19", "«celdas» no dice ninguna celda como APU-03!C8"),
        (0, "celdas", "APU-01!F1:F9999", "«celdas» no dice ninguna celda como APU-03!C8"),
        (0, "celdas", "APU-01!A19:ZZZ19", "«celdas» no dice ninguna celda como APU-03!C8"),
        (0, "celdas", "APU-01!A1:CV100", "«celdas» no dice ninguna celda como APU-03!C8"),
        (0, "tipo", "Rendimiento raro", "«tipo» no es uno de los de «Catálogo B»"),
        (0, "tipo", None, "«tipo» está vacía"),
        (0, "par (solo duplicadas)", 6, "«par» va solo en las partidas duplicadas"),
        (3, "par (solo duplicadas)", None, "«par» está vacía y la partida es una duplicada"),
        (3, "par (solo duplicadas)", "la seis", "«par» tiene que ser un número de fila"),
        (3, "par (solo duplicadas)", 7, f"«par» {PAR}"),
        (3, "par (solo duplicadas)", 2, f"«par» {PAR}"),
        (0, "valor_original", True, "«valor_original» tiene que ser un texto o una cifra"),
    ],
)
def test_lo_que_no_se_entiende_o_no_cuadra_en_la_clave_b(
    mesa: Mesa, entrega: Entrega, n: int, columna: str, escrito: object, problema: str
):
    entrega.clave_b[n][columna] = escrito
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert resultado.problemas == [f"Clave B, fila {n + 2}: {problema}"]


def test_el_numero_de_la_partida_en_vez_de_su_fila_se_descubre_por_las_celdas(
    mesa: Mesa, entrega: Entrega
):
    """El ejemplo de la plantilla (fila 12, hoja «APU 12») invita a confundirlos, y el número de una
    partida puede ser la fila de otra."""
    entrega.clave_b[0]["celdas"] = "APU-03!F16"
    entrega.clave_b[1]["celdas"] = "PRESUPUESTO!E5"
    _negada(
        mesa.comprobar(entrega),
        "Clave B, filas 2 y 3: «celdas» son de otra partida que «fila_presupuesto»; va el número "
        "de la fila de Excel en la hoja PRESUPUESTO, no el número de la partida",
    )


def test_una_partida_lleva_un_solo_error(mesa: Mesa, entrega: Entrega):
    entrega.clave_b[1] |= {"fila_presupuesto": 5, "celdas": "PRESUPUESTO!E5"}
    _negada(
        mesa.comprobar(entrega),
        "Clave B, filas 2 y 3: son varios errores en la misma partida; va uno por partida",
    )


def _duplicada(fila: int, par: int) -> dict[str, object]:
    return {
        "libro": "B-L2", "fila_presupuesto": fila, "celdas": f"PRESUPUESTO!D{fila}",
        "tipo": DUPLICADA, "valor_original": "Uno", "valor_sembrado": "Otro",
        "par (solo duplicadas)": par,
    }  # fmt: skip


def test_dos_duplicadas_no_comparten_su_par(mesa: Mesa, entrega: Entrega):
    entrega.clave_b[2] = _duplicada(5, 6)
    _negada(
        mesa.comprobar(entrega),
        "Clave B, filas 4 y 5: son duplicadas con el mismo «par»; cada una va con el suyo",
    )


def test_una_pareja_duplicada_se_dice_una_vez(mesa: Mesa, entrega: Entrega):
    """La fila 7 copia a la 6: decir también que la 6 copia a la 7 contaría dos errores."""
    entrega.clave_b.append(_duplicada(6, 7))
    _negada(
        mesa.comprobar(entrega),
        "Clave B, filas 5 y 6: son la misma pareja duplicada dicha dos veces; deje la fila de la "
        "partida que cambió",
    )


def test_la_misma_duplicada_dos_veces_da_un_solo_problema(mesa: Mesa, entrega: Entrega):
    """También comparten su «par» y son la misma pareja: decirlo tres veces solo confunde."""
    entrega.clave_b.append(dict(entrega.clave_b[3]))
    _negada(
        mesa.comprobar(entrega),
        "Clave B, filas 5 y 6: son varios errores en la misma partida; va uno por partida",
    )


@pytest.mark.parametrize(
    ("escritas", "leidas"),
    [
        ("APU-01!F19", ["APU-01!F19"]),
        ("apu 1!f19", ["APU-01!F19"]),
        ("APU 01!F19; APU01!F20", ["APU-01!F19", "APU-01!F20"]),
        ("APU-01!F19, F20", ["APU-01!F19", "APU-01!F20"]),
        ("'APU-01'!$F$19", ["APU-01!F19"]),
        ("APU-01!F19 y F20", ["APU-01!F19", "APU-01!F20"]),
        ("APU-01!F19\nPRESUPUESTO!D5", ["APU-01!F19", "PRESUPUESTO!D5"]),
        ("APU-01!E19:F20", ["APU-01!E19", "APU-01!F19", "APU-01!E20", "APU-01!F20"]),
        ("INSUMOS!C4, APU-01!F19", ["INSUMOS!C4", "APU-01!F19"]),
        ("PRESUPUESTO!E5", ["PRESUPUESTO!E5"]),
    ],
)
def test_las_celdas_se_entienden_escritas_de_varias_formas(
    mesa: Mesa, entrega: Entrega, escritas: str, leidas: list[str]
):
    entrega.clave_b[0]["celdas"] = escritas
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida
    banco = banco_sentido.cargar_banco(mesa.bancos / "sentido")
    assert list(banco.clave[0].celdas) == leidas


def test_una_duplicada_puede_nombrar_las_celdas_de_su_par(mesa: Mesa, entrega: Entrega):
    entrega.clave_b[3]["celdas"] = "PRESUPUESTO!D7, APU-03!E10, PRESUPUESTO!D6"
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida


def test_el_ejemplo_de_la_clave_b_no_cuenta_y_cambiado_se_pregunta(mesa: Mesa, entrega: Entrega):
    entrega.clave_b.insert(0, dict(EJEMPLO_B))
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida
    assert "Clave B, fila 2: es el ejemplo de la plantilla; no se cuenta" in resultado.avisos
    entrega.clave_b[0]["valor_sembrado"] = "3,50"
    _negada(
        mesa.comprobar(entrega),
        "Clave B, fila 2: conserva la nota «EJEMPLO: borrar» y no es el ejemplo de la plantilla; "
        "si es una fila de verdad, borre la nota, y si no, bórrela entera",
    )


def test_lo_que_no_cuadra_en_los_dos_bancos_sale_de_una_vez(mesa: Mesa, entrega: Entrega):
    entrega.clave_a[0]["moneda"] = "euros"
    entrega.clave_b[0]["fila_presupuesto"] = 1
    entrega.cotizaciones["A-001.txt"] = b""
    _negada(
        mesa.comprobar(entrega),
        "A-001: su archivo está vacío",
        f"Clave A, fila 2: «moneda» {MONEDA}",
        f"Clave B, fila 2: «fila_presupuesto» {FILA}",
    )


# --- las huellas del correo -----------------------------------------------------------------------


def test_un_archivo_que_no_es_el_del_correo_no_se_prepara(mesa: Mesa, entrega: Entrega):
    resultado = mesa.preparar(entrega, huellas={"banco_A.zip": "a" * 64, "banco_B.zip": "b" * 64})
    _negada(
        resultado,
        "banco_A.zip: su huella no es la del correo; se descargó mal o cambió después de "
        "sellarse. No siga y avise a Claude",
        "banco_B.zip: su huella no es la del correo; se descargó mal o cambió después de "
        "sellarse. No siga y avise a Claude",
    )
    assert not mesa.bancos.exists()


def test_una_huella_mal_copiada(mesa: Mesa, entrega: Entrega):
    _negada(
        mesa.preparar(entrega, huellas={"catalogos.xlsx": "3F2A"}),
        "catalogos.xlsx: la huella que escribió no está completa; son 64 letras y números",
    )
