"""La recepción de los bancos de evaluación (`scripts/medicion_ia/recibir_bancos.py`): de los tres
archivos que entrega quien los arma a las dos carpetas que sella el peldaño 3.

Se prueba por la línea de órdenes, como la usa Eugenio. Cada prueba parte de la entrega correcta de
`tests/fixtures/entrega_de_nicolaz.py` y le cambia una cosa. `Mesa.correr` comprueba siempre lo que
no puede pasar nunca: que la salida diga algo del contenido de las claves (las reglas del ciego) o
que traiga un carácter que la consola de Windows no escribe.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import pytest
import xlsxwriter
from PIL import Image
from reportlab.lib.pdfencrypt import StandardEncryption

from scripts import medir_cotizaciones
from scripts.medicion_ia import (
    TIPO_AGREGADO,
    ErrorSembrado,
    Formato,
    TipoSentido,
    banco_sentido,
    peldano_3,
    recibir_bancos,
)
from scripts.medicion_ia.entrega import archivos
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit
from tests.fixtures.entrega_de_nicolaz import (
    CUATRO_TIPOS,
    DUPLICADA,
    EJEMPLO_A,
    EJEMPLO_B,
    ENCABEZADO_A,
    ENCABEZADO_B,
    ENCABEZADO_DEL_CATALOGO_B,
    RENDIMIENTO,
    UNIDAD,
    Entrega,
    entrega_correcta,
    excel,
    foto,
    pdf,
    tabla,
)

LOS_TRES = ("catalogos.xlsx", "banco_A.zip", "banco_B.zip")


@pytest.fixture
def entrega() -> Entrega:
    return entrega_correcta()


def _huella(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Resultado:
    """Con qué salió la orden y lo que dijo."""

    codigo: int
    salida: str

    @property
    def problemas(self) -> list[str]:
        return self._lista("que corregir")

    @property
    def avisos(self) -> list[str]:
        return self._lista("aviso")

    def _lista(self, titulo: str) -> list[str]:
        """Los renglones con guion que siguen al título, hasta el renglón en blanco."""
        renglones = self.salida.splitlines()
        desde = next((n for n, r in enumerate(renglones) if titulo in r), len(renglones))
        lista = []
        for renglon in renglones[desde + 1 :]:
            if not renglon.startswith("- "):
                break
            lista.append(renglon.removeprefix("- "))
        return lista


Cambio = Callable[[Path], object]


class Mesa:
    """La carpeta de la entrega y la de los bancos, y las órdenes que se dan sobre ellas."""

    def __init__(self, raiz: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.raiz = raiz
        self.entrega = raiz / "entrega"
        self.bancos = raiz / "bancos"
        self._capsys = capsys

    def comprobar(self, entrega: Entrega, *mas: str, cambio: Cambio | None = None) -> Resultado:
        """`cambio` toca la carpeta de la entrega ya escrita."""
        entrega.escribir(self.entrega)
        if cambio is not None:
            cambio(self.entrega)
        return self.correr(entrega, "comprobar", "--entrega", str(self.entrega), *mas)

    def preparar(
        self, entrega: Entrega, *mas: str, huellas: Mapping[str, str] | None = None
    ) -> Resultado:
        """`huellas`: las que no son las de los archivos (las del correo, por omisión, sí)."""
        entrega.escribir(self.entrega)
        del_correo = {n: _huella(self.entrega / n).upper() for n in LOS_TRES} | dict(huellas or {})
        opciones = ("--huella-catalogos", "--huella-a", "--huella-b")
        return self.correr(
            entrega, "preparar", "--entrega", str(self.entrega), "--carpeta", str(self.bancos),
            *(p for o, n in zip(opciones, LOS_TRES, strict=True) for p in (o, del_correo[n])),
            *mas,
        )  # fmt: skip

    def correr(self, entrega: Entrega, *argumentos: str) -> Resultado:
        self._capsys.readouterr()
        codigo = recibir_bancos.main(argumentos, entorno={})
        capturado = self._capsys.readouterr()
        salida = capturado.out + capturado.err
        dicho = sorted(texto for texto in entrega.contenido() if texto in salida)
        assert not dicho, f"la salida dice el contenido de la clave: {dicho}"
        salida.encode("cp1252")
        return Resultado(codigo, salida)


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
    for nombre in LOS_TRES:
        assert f"{_huella(mesa.entrega / nombre)}  {nombre}" in resultado.salida
    assert [p.name for p in mesa.raiz.iterdir()] == ["entrega"]
    assert sorted(p.name for p in mesa.entrega.iterdir()) == sorted(LOS_TRES)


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
    assert escrito["archivos"] == {n: _huella(mesa.entrega / n) for n in LOS_TRES}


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
    resultado = mesa.correr(entrega, "comprobar", "--entrega", str(mesa.raiz / "otra"))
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


@pytest.mark.parametrize("estropear", [_con_contrasena, _danar])
def test_un_zip_cifrado_o_danado(mesa: Mesa, entrega: Entrega, estropear: Cambio):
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


def _plantilla_entera(entrega: Entrega) -> dict[str, list[list[object]]]:
    """Las dos claves y los catálogos en un solo libro, como lo exporta la hoja de plantillas."""
    return {
        "Léeme": [["Plantillas de los bancos de evaluación"]],
        "Catálogo A": [["N.º", "Variación", "Notas"], [1.0, "Moneda con «$»", None]],
        "Catálogo B": [list(ENCABEZADO_DEL_CATALOGO_B), *([t, "x"] for t in CUATRO_TIPOS)],
        "Clave A": tabla(ENCABEZADO_A, entrega.clave_a),
        "Clave B": tabla(ENCABEZADO_B, entrega.clave_b),
        "Sello": [["Archivo", "Huella SHA-256"]],
    }


def test_la_clave_se_encuentra_en_el_libro_entero_de_las_plantillas(mesa: Mesa, entrega: Entrega):
    entrega.hojas_a = entrega.hojas_b = _plantilla_entera(entrega)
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


def test_una_clave_que_no_es_un_excel_cuenta_como_que_no_esta(mesa: Mesa, entrega: Entrega):
    entrega.otros_a = {"clave A.xlsx": b"no soy un libro"}
    _negada(
        mesa.comprobar(entrega),
        "clave A.xlsx: no se puede abrir como un libro de Excel (.xlsx)",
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


def test_el_encabezado_se_reconoce_aunque_cambie_de_fila_mayusculas_o_tildes(
    mesa: Mesa, entrega: Entrega
):
    titulos = [c.upper().replace("LINEA", " Línea ") for c in ENCABEZADO_A]
    filas = tabla(ENCABEZADO_A, entrega.clave_a)
    entrega.hojas_a = {"Hoja 1": [["Mi clave"], [], titulos, *filas[1:]]}
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 0, resultado.salida


def test_las_celdas_combinadas_se_piden_separadas(mesa: Mesa, entrega: Entrega):
    """Un código combinado sobre las líneas de su cotización se ve lleno y en el archivo no lo
    está: lo dice, en vez de decir que las celdas están vacías."""
    import openpyxl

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
    salida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(libro)) as antes, zipfile.ZipFile(salida, "w") as despues:
        for pieza in antes.namelist():
            datos = antes.read(pieza)
            if pieza == "xl/worksheets/sheet1.xml":
                datos = re.sub(rb'(<c r="[A-Z]+3")(><f>A1</f><v></v>)', rb'\1 t="str"\2', datos)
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


def test_una_celda_con_un_error_de_excel(mesa: Mesa, entrega: Entrega):
    _con_formula(entrega, "precio", "#DIV/0!")
    _negada(mesa.comprobar(entrega), "Clave A, fila 3: «precio» tiene un error de Excel, como #N/A")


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
TEXTO = "tiene que ser un texto; Excel lo cambió por otra cosa, como una fecha"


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
    import openpyxl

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
    _negada(resultado, "Clave A, fila 3: «precio» tiene un error de Excel, como #N/A")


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
FOTO_DANADA = "su imagen está dañada y no se abre"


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
        ("A-041.pdf", pdf("Piedra", cifrado=StandardEncryption("clave")), PDF_CERRADO),
        ("A-051.jpg", foto()[:-120], FOTO_DANADA),
        ("A-051.png", foto("PNG")[:-60], FOTO_DANADA),
        ("A-051.jpg", b"\xff\xd8\xff\xe0 nada", FOTO_DANADA),
    ],
    ids=["texto-vacio", "texto-en-blanco", "pdf-vacio", "cp1252", "utf-16", "utf-16-sin-marca",
         "heic", "webp", "docx", "pdf-roto", "pdf-con-contrasena", "jpg-a-medias", "png-a-medias",
         "jpg-que-no-lo-es"],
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


@pytest.mark.parametrize(
    ("nombre", "datos"),
    [
        ("A-051.jpg", foto(gps=UBICACION)),
        ("A-051.png", foto("PNG", gps=UBICACION)),
        ("A-051.jpg", foto() + b'<rdf:Description exif:GPSLatitude="10,30.5N"/>'),
    ],
    ids=["jpg", "png", "xmp"],
)
def test_una_foto_que_dice_donde_se_tomo(mesa: Mesa, entrega: Entrega, nombre: str, datos: bytes):
    """La foto se envía a Google: la ubicación de una persona no viaja con ella."""
    _poner(entrega, nombre, datos)
    _negada(
        mesa.comprobar(entrega),
        "A-051: su foto dice dónde se tomó; en Windows se quita con clic derecho, Propiedades, "
        "Detalles, «Quitar propiedades e información personal»",
    )


@pytest.mark.parametrize(
    ("nombre", "datos", "guardado"),
    [
        ("A-051.JPEG", foto(), "A-051.jpg"),
        ("A-051.png", foto(), "A-051.jpg"),  # una JPG con otra extensión: lo dicen sus bytes
        ("a-051.png", foto("PNG"), "A-051.png"),
        ("A-051.jpg", foto(gps={0: b"\x02\x03\x00\x00"}), "A-051.jpg"),  # sin coordenadas
        ("A-001.txt.txt", b"Arena a 12,50", "A-001.txt"),  # Windows oculta la segunda
        (" A-001 .TXT", b"Arena a 12,50\r\n", "A-001.txt"),
        ("A-001.txt", b"\xef\xbb\xbfArena a 12,50", "A-001.txt"),  # la marca de UTF-8
        # Se abre sin contraseña y solo restringe copiar: es de las que llegan de verdad.
        ("A-041.pdf", pdf("Piedra", cifrado=StandardEncryption("", "x")), "A-041.pdf"),
    ],
    ids=["jpeg", "jpg-como-png", "minusculas", "satelite-sin-coordenadas", "doble-extension",
         "espacios", "marca-de-utf-8", "pdf-que-solo-restringe"],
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
