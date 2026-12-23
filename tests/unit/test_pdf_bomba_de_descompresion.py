"""La bomba de descompresión en un PDF (T9, hallazgo H1 de la revisión; RNF-21).

Un PDF de unos 40 KiB cuyo contenido, comprimido con `FlateDecode`, se infla a decenas de MiB:
pdfminer descomprime sin tope (el tamaño del PDF crudo no dice cuánto pesa su contenido). `_abrir`
(`adapters/hoja_empresa/pdf.py`), la puerta única de `capa_de_texto`, `leer_pdf_simple` y
`leer_totales_impresos`, recorre los flujos de contenido de cada página (y los formularios que
invocan) y los descomprime con tope: un presupuesto total fijo (`MAX_BYTES_INFLADOS`, 32 MiB).
Si se pasa, `ArchivoRechazado` (la ruta lo da como 422 con `MENSAJE_PDF`).

Oráculo: las cuentas de bytes se escriben a mano en cada caso (p. ej. 4 × 10 MiB = 40 MiB > 32 MiB).
La frontera se prueba con un presupuesto chico (monkeypatch) para no inflar 32 MiB reales.
"""

from __future__ import annotations

import time
import tracemalloc

import pytest

from adapters.hoja_empresa import pdf as modulo_pdf
from adapters.hoja_empresa.guardia import ArchivoRechazado
from adapters.hoja_empresa.pdf import (
    MAX_BYTES_INFLADOS,
    capa_de_texto,
    leer_pdf_simple,
    leer_totales_impresos,
)
from tests.fixtures.pdf_hostil import inflado, pdf_con_flujos
from tests.fixtures.pdf_paginas import pdf_con_flujo_de_objetos

NOMBRE = "cotizacion.pdf"
MIB = 1024 * 1024
LECTORES = (
    pytest.param(lambda d: capa_de_texto(d, NOMBRE, paginas_maximas=10), id="capa_de_texto"),
    pytest.param(lambda d: leer_pdf_simple(d, NOMBRE), id="leer_pdf_simple"),
    pytest.param(lambda d: leer_totales_impresos(d, NOMBRE), id="leer_totales_impresos"),
)


def test_el_presupuesto_es_de_32_mib():
    assert MAX_BYTES_INFLADOS == 32 * MIB


@pytest.mark.parametrize("leer", LECTORES)
def test_un_flujo_que_se_infla_a_50_mib_se_rechaza_con_poca_memoria_y_sin_leerlo(leer):
    datos = pdf_con_flujos([inflado(50 * MIB)])  # 50 MiB de contenido en unos 50 KiB de PDF
    assert len(datos) < 200 * 1024
    tracemalloc.start()
    try:
        desde = time.perf_counter()
        with pytest.raises(ArchivoRechazado, match="se infla"):
            leer(datos)
        duracion = time.perf_counter() - desde
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    # Antes de la defensa pdfminer inflaba los 50 MiB enteros (131 MiB de pico, 2 s).
    assert pico < 100 * MIB, f"{pico // MIB} MiB de pico"
    assert duracion < 10, f"{duracion:.1f} s"  # el objetivo es 2 s; margen 5x bajo cobertura


def test_el_mensaje_no_lleva_texto_tecnico_y_dice_el_tope():
    with pytest.raises(ArchivoRechazado) as exc:
        capa_de_texto(pdf_con_flujos([inflado(40 * MIB)]), NOMBRE, paginas_maximas=10)
    assert str(exc.value) == (
        f"El PDF «{NOMBRE}» se infla a más de 32 MiB al leerlo: no parece un presupuesto. "
        "Imprímalo de nuevo a PDF desde el programa original."
    )


def test_el_presupuesto_es_del_documento_no_de_cada_flujo():
    # Cuatro flujos de 10 MiB: cada uno pasa solo (10 < 32) y juntos no (4 x 10 = 40 > 32).
    solo = pdf_con_flujos([inflado(10 * MIB)])
    assert capa_de_texto(solo, NOMBRE, paginas_maximas=10)[1] == 1
    with pytest.raises(ArchivoRechazado, match="se infla"):
        capa_de_texto(pdf_con_flujos([inflado(10 * MIB)] * 4), NOMBRE, paginas_maximas=10)


def test_un_formulario_invocado_por_la_pagina_tambien_cuenta():
    # El contenido de la página es chico; el formulario que invoca (`/Fm1 Do`) pesa 40 MiB.
    datos = pdf_con_flujos([b"BT ET\n"], formulario=inflado(40 * MIB))
    with pytest.raises(ArchivoRechazado, match="se infla"):
        capa_de_texto(datos, NOMBRE, paginas_maximas=10)


def test_la_frontera_es_el_presupuesto_justo_pasa_y_uno_mas_no(monkeypatch):
    monkeypatch.setattr(modulo_pdf, "MAX_BYTES_INFLADOS", 5000)
    # Dos flujos que suman exactamente 5000 bytes inflados: pasa. Con un byte más: se rechaza.
    justo = pdf_con_flujos([inflado(3000), inflado(2000)])
    assert capa_de_texto(justo, NOMBRE, paginas_maximas=10)[1] == 1
    uno_mas = pdf_con_flujos([inflado(3000), inflado(2001)])
    with pytest.raises(ArchivoRechazado, match="se infla"):
        capa_de_texto(uno_mas, NOMBRE, paginas_maximas=10)


def test_un_pdf_normal_se_sigue_leyendo_y_su_texto_sale():
    datos = pdf_con_flujos([inflado(1 * MIB)])  # 1 MiB inflado: un presupuesto grande pero legítimo
    texto, paginas = capa_de_texto(datos, NOMBRE, paginas_maximas=10)
    assert paginas == 1
    assert texto is not None and "Cemento 100,00 Bs" in texto


def test_un_flujo_sin_compresion_tambien_cuenta_por_su_tamano(monkeypatch):
    # Sin filtro el flujo pesa lo que dice. Con un presupuesto de 5000 bytes: 3000 + 3000 > 5000.
    monkeypatch.setattr(modulo_pdf, "MAX_BYTES_INFLADOS", 5000)
    datos = pdf_con_flujos([b" " * 3000, b" " * 3000], filtro=b"")
    with pytest.raises(ArchivoRechazado, match="se infla"):
        capa_de_texto(datos, NOMBRE, paginas_maximas=10)


def test_un_run_length_que_se_infla_64_veces_se_rechaza_antes_de_expandirlo():
    # RunLength: 2 bytes dan hasta 128; 40 MiB de espacios caben en unos 640 KiB.
    datos = pdf_con_flujos([inflado(40 * MIB)], filtro=b"RunLengthDecode")
    assert len(datos) < 1024 * 1024
    tracemalloc.start()
    try:
        with pytest.raises(ArchivoRechazado, match="se infla"):
            capa_de_texto(datos, NOMBRE, paginas_maximas=10)
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pico < 100 * MIB, f"{pico // MIB} MiB de pico"


# --- F9, C1 de la segunda revisión de seguridad: lo que pdfminer infla al abrir ------------------
# Las referencias cruzadas en flujo (`/Type /XRef`) y los flujos de objetos (`/Type /ObjStm`) los
# decodifica pdfminer al abrir el documento, antes de `vigilar_flujos`, y PDFium otra vez al contar
# las páginas. Con un presupuesto de 20.000 bytes (monkeypatch) basta una bomba de unos KiB.


@pytest.mark.parametrize("leer", LECTORES)
@pytest.mark.parametrize(
    ("relleno", "relleno_xref"), [(30_000, 0), (0, 30_000)], ids=["objstm", "xref"]
)
def test_un_flujo_estructural_que_se_infla_se_rechaza_antes_de_abrir(
    monkeypatch, leer, relleno: int, relleno_xref: int
):
    monkeypatch.setattr(modulo_pdf, "MAX_BYTES_INFLADOS", 20_000)
    datos = pdf_con_flujo_de_objetos(relleno, relleno_xref=relleno_xref)
    assert len(datos) < 2_000  # 30.000 bytes inflados en menos de 2 KB
    with pytest.raises(ArchivoRechazado, match="se infla"):
        leer(datos)


def test_un_flujo_de_objetos_dentro_del_presupuesto_se_lee(monkeypatch):
    monkeypatch.setattr(modulo_pdf, "MAX_BYTES_INFLADOS", 20_000)
    texto, paginas = capa_de_texto(pdf_con_flujo_de_objetos(10_000), NOMBRE, paginas_maximas=10)
    assert paginas == 1
    assert texto is not None and "Pagina 1" in texto
