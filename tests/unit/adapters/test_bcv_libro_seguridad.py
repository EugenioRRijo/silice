"""Caracterizacion de la guardia `_verificar_xlsx_seguro` (SEG-2): cada rechazo, su mensaje y el
orden en que se comprueban. Los contenedores se construyen a mano; los topes se bajan con
monkeypatch para no fabricar archivos grandes."""

import io
import zipfile

import pytest

from adapters.bcv import libro as modulo
from adapters.bcv.informe import FormatoNoReconocido

N = "t.xlsx"


def _zip(piezas, metodo=zipfile.ZIP_STORED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", metodo) as zf:
        for nombre, datos in piezas:
            zf.writestr(nombre, datos)
    return buf.getvalue()


def _rechazo(contenido):
    with pytest.raises(FormatoNoReconocido) as error:
        modulo._verificar_xlsx_seguro(contenido, N)
    return str(error.value)


def test_un_libro_minimo_valido_pasa():
    assert modulo._verificar_xlsx_seguro(_zip([("xl/workbook.xml", b"<a/>")]), N) is None


def test_basura_no_es_un_zip():
    assert _rechazo(b"esto no es un zip") == (
        f"{N}: no es un libro .xlsx valido (esta danado o no es de Excel)"
    )


def test_demasiadas_piezas(monkeypatch):
    monkeypatch.setattr(modulo, "MAX_ENTRADAS", 2)
    piezas = [("xl/workbook.xml", b"a"), ("b", b"b"), ("c", b"c")]
    assert _rechazo(_zip(piezas)) == f"{N}: tiene 3 piezas internas; supera el maximo de 2"


def test_compresion_anomala_se_dice_con_la_pieza():
    contenido = _zip([("xl/workbook.xml", b"\0" * 100_000)], zipfile.ZIP_DEFLATED)
    assert _rechazo(contenido) == (
        f"{N}: la pieza xl/workbook.xml tiene compresion anomala (mas de 200 a 1)"
    )


def test_pieza_demasiado_grande(monkeypatch):
    monkeypatch.setattr(modulo, "MAX_PIEZA", 2**20)
    contenido = _zip([("xl/workbook.xml", b"a" * (2**20 + 1))])
    assert _rechazo(contenido) == f"{N}: la pieza xl/workbook.xml supera el limite de 1 MB"


def test_la_compresion_anomala_se_comprueba_antes_que_el_tamano_de_la_pieza(monkeypatch):
    monkeypatch.setattr(modulo, "MAX_PIEZA", 1000)
    contenido = _zip([("xl/workbook.xml", b"\0" * 100_000)], zipfile.ZIP_DEFLATED)
    assert "compresion anomala" in _rechazo(contenido)


def test_tamano_descomprimido_total(monkeypatch):
    monkeypatch.setattr(modulo, "MAX_DESCOMPRIMIDO", 2**20)
    contenido = _zip([("xl/workbook.xml", b"a" * 600_000), ("otra", b"b" * 600_000)])
    assert _rechazo(contenido) == f"{N}: tamano descomprimido supera el limite de 1 MB"


def test_la_pieza_grande_se_rechaza_antes_que_el_total(monkeypatch):
    monkeypatch.setattr(modulo, "MAX_PIEZA", 1000)
    monkeypatch.setattr(modulo, "MAX_DESCOMPRIMIDO", 1000)
    assert "supera el limite de 0 MB" in _rechazo(_zip([("xl/workbook.xml", b"a" * 2000)]))


@pytest.mark.parametrize(
    "nombre",
    ["xl/vbaProject.bin", "VBAPROJECT.BIN", chr(92).join(["xl", "macros", "vbaproject.bin"])],
)
def test_macros_en_cualquier_ruta_o_mayuscula(nombre):
    contenido = _zip([("xl/workbook.xml", b"a"), (nombre, b"x")])
    assert _rechazo(contenido) == f"{N}: contiene macros (vbaProject.bin)"


def test_las_macros_se_rechazan_antes_que_la_falta_de_workbook():
    assert "macros" in _rechazo(_zip([("xl/vbaProject.bin", b"x")]))


def test_sin_workbook_no_es_un_libro_de_excel():
    assert _rechazo(_zip([("otra.xml", b"a")])) == (
        f"{N}: no tiene la estructura de un libro de Excel"
    )


def test_pieza_corrupta_por_crc():
    datos = bytearray(_zip([("xl/workbook.xml", b"abcdefghij")]))
    datos[datos.index(b"abcdefghij")] ^= 0xFF
    # FormatoNoReconocido es un ValueError: el `except` lo envuelve en «error de descompresion».
    assert _rechazo(bytes(datos)) == (
        f"{N}: error de descompresion ({N}: archivo corrupto en la pieza xl/workbook.xml)"
    )


def test_flujo_deflate_roto_es_error_de_descompresion():
    base = _zip([("xl/workbook.xml", bytes(range(256)) * 8)], zipfile.ZIP_DEFLATED)
    inicio = base.index(b"xl/workbook.xml") + len(b"xl/workbook.xml")
    datos = bytearray(base)
    for i in range(inicio + 2, inicio + 60):
        datos[i] = 0xFF
    texto = _rechazo(bytes(datos))
    assert texto.startswith(f"{N}: error de descompresion (") or "archivo corrupto" in texto
