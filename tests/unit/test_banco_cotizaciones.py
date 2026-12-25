"""Pruebas de `scripts/medicion_ia/banco_cotizaciones.py` (banco ficticio de la capacidad A, E0-03).

El banco son cotizaciones de proveedores inventadas (texto tipo WhatsApp, PDF e imagen PNG) con su
verdad en un JSON junto a cada una. Los oráculos de estas pruebas no salen del generador: se leen
las cifras del texto con una lectura propia (coma decimal o formato anglosajón) y se exige que cada
dato de la verdad esté escrito en la cotización.
"""

from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from aplicacion.cifras import CifraInvalida, cifra_escrita
from scripts.medicion_ia import DestinoInvalido
from scripts.medicion_ia import banco_cotizaciones as bc

CAMPOS = (
    "insumo",
    "unidad",
    "precio",
    "moneda",
    "tasa_declarada",
    "fecha",
    "validez_dias",
    "proveedor",
    "iva_incluido",
    "flete_aparte",
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"


@pytest.fixture(scope="module")
def banco() -> list[bc.Cotizacion]:
    return bc.construir_banco()


def _textos(banco: list[bc.Cotizacion]) -> list[bc.Cotizacion]:
    return [c for c in banco if c.formato == "texto"]


def _lf(ruta: Path) -> str:
    # core.autocrlf del equipo de Eugenio convierte a CRLF al sacar los archivos de git.
    return ruta.read_bytes().decode("utf-8").replace("\r\n", "\n")


# --- tamaño y formatos ----------------------------------------------------------------------


def test_el_banco_tiene_40_cotizaciones_o_mas_y_la_mayoria_en_texto(banco) -> None:
    assert len(banco) >= 40
    formatos = [c.formato for c in banco]
    assert set(formatos) == {"texto", "pdf", "imagen"}
    assert formatos.count("texto") > len(banco) / 2
    assert formatos.count("pdf") >= 4
    assert formatos.count("imagen") >= 4


def test_los_identificadores_son_unicos_y_ordenados(banco) -> None:
    ids = [c.id for c in banco]
    assert ids == sorted(ids)
    assert len(set(ids)) == len(ids)


def test_varias_lineas_por_cotizacion(banco) -> None:
    assert all(len(c.lineas) >= 2 for c in banco)
    assert sum(1 for c in banco if len(c.lineas) >= 4) >= 10


# --- la verdad ------------------------------------------------------------------------------


def test_cada_linea_de_la_verdad_tiene_los_diez_campos_con_su_tipo(banco) -> None:
    for cot in banco:
        for linea in cot.lineas:
            assert tuple(linea) == CAMPOS, cot.id
            assert isinstance(linea["insumo"], str) and linea["insumo"]
            assert isinstance(linea["unidad"], str) and linea["unidad"]
            assert cifra_escrita(linea["precio"]) > 0
            assert linea["moneda"] in {"Bs", "USD"}
            tasa = linea["tasa_declarada"]
            assert tasa is None or tasa == "BCV" or cifra_escrita(tasa) > 0
            assert date.fromisoformat(linea["fecha"]).year == 2026
            assert linea["validez_dias"] is None or (
                isinstance(linea["validez_dias"], int) and linea["validez_dias"] > 0
            )
            assert isinstance(linea["proveedor"], str) and linea["proveedor"]
            assert linea["iva_incluido"] in {True, False, None}
            assert linea["flete_aparte"] in {True, False, None}


def test_los_proveedores_son_los_ficticios_declarados(banco) -> None:
    usados = {linea["proveedor"] for c in banco for linea in c.lineas}
    assert usados <= set(bc.PROVEEDORES)
    assert len(usados) >= 5


def test_cada_linea_de_una_cotizacion_comparte_fecha_y_proveedor(banco) -> None:
    for cot in banco:
        assert {linea["fecha"] for linea in cot.lineas} == {cot.fecha}
        assert {linea["proveedor"] for linea in cot.lineas} == {cot.proveedor}


def test_sin_insumos_repetidos_dentro_de_una_cotizacion(banco) -> None:
    for cot in banco:
        nombres = [linea["insumo"].casefold() for linea in cot.lineas]
        assert len(nombres) == len(set(nombres)), cot.id


# --- la verdad está escrita en la cotización (oráculo independiente) -------------------------

_NUMERO = re.compile(r"[0-9][0-9.,]*[0-9]|[0-9]")
_ANGLO = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2}")


def _cifras_del_texto(texto: str) -> set[Decimal]:
    """Cada número del texto leído como lo escribiría una persona: con coma decimal y punto de
    miles, o en formato anglosajón («1,250.00»)."""
    halladas: set[Decimal] = set()
    for pieza in _NUMERO.findall(texto):
        try:
            halladas.add(cifra_escrita(pieza))
        except CifraInvalida:
            pass
        if _ANGLO.fullmatch(pieza):  # «1,250.00» se lee como «1.250,00»: una sola regla de cifras
            halladas.add(cifra_escrita(pieza.translate(str.maketrans(",.", ".,"))))
    return halladas


def test_el_precio_de_la_verdad_esta_escrito_en_el_texto(banco) -> None:
    for cot in banco:
        cifras = _cifras_del_texto(cot.texto)
        for linea in cot.lineas:
            assert cifra_escrita(linea["precio"]) in cifras, (cot.id, linea["insumo"])


def test_el_insumo_y_el_proveedor_estan_escritos_en_el_texto(banco) -> None:
    for cot in banco:
        bajo = cot.texto.casefold()
        assert cot.proveedor.casefold() in bajo, cot.id
        for linea in cot.lineas:
            assert linea["insumo"].casefold() in bajo, (cot.id, linea["insumo"])


def test_la_tasa_numerica_de_la_verdad_esta_escrita_en_el_texto(banco) -> None:
    for cot in banco:
        tasas = {linea["tasa_declarada"] for linea in cot.lineas}
        assert len(tasas) == 1
        (tasa,) = tasas
        if tasa is None:
            assert "tasa" not in cot.texto.casefold() and "bcv" not in cot.texto.casefold()
        elif tasa == "BCV":
            assert "bcv" in cot.texto.casefold()
        else:
            assert tasa in cot.texto


def test_la_fecha_de_la_verdad_esta_escrita_en_el_texto(banco) -> None:
    meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
             "septiembre", "octubre", "noviembre", "diciembre")  # fmt: skip
    for cot in banco:
        f = date.fromisoformat(cot.fecha)
        escrituras = (
            f"{f.day:02d}/{f.month:02d}/{f.year}",
            f"{f.day:02d}/{f.month:02d}/{f.year % 100:02d}",
            f"{f.day:02d}-{f.month:02d}-{f.year}",
            f"{f.day} de {meses[f.month - 1]} de {f.year}",
        )
        assert any(e in cot.texto for e in escrituras), cot.id


# --- las variaciones que pide el encargo ----------------------------------------------------


def test_cubre_las_variaciones_de_moneda_tasa_y_cifras(banco) -> None:
    todo = "\n".join(c.texto for c in _textos(banco))
    for marca in ("$", "USD", "Bs.S", "a tasa BCV", "a BCV del día", "tasa 36,5"):
        assert marca in todo, marca
    assert re.search(r"Bs\.? [0-9]", todo)
    assert re.search(r"[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{2}", todo), "punto de miles y coma"
    assert re.search(r"[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{2}", todo), "formato anglosajón"


def test_cubre_iva_flete_y_validez(banco) -> None:
    todo = "\n".join(c.texto for c in _textos(banco))
    assert "IVA incluido" in todo
    assert re.search(r"(\+ IVA|más IVA|no incluye IVA)", todo)
    assert "flete aparte" in todo
    assert "válido por 3 días" in todo
    lineas = [linea for c in banco for linea in c.lineas]
    for campo in ("iva_incluido", "flete_aparte"):
        assert {linea[campo] for linea in lineas} == {True, False, None}, campo
    assert None in {linea["validez_dias"] for linea in lineas}
    assert {linea["moneda"] for linea in lineas} == {"Bs", "USD"}
    tasas = {linea["tasa_declarada"] for linea in lineas}
    assert None in tasas and "BCV" in tasas and "36,5" in tasas


# --- determinismo y fixture versionada -------------------------------------------------------


def test_la_misma_semilla_da_el_mismo_banco_y_otra_semilla_otro() -> None:
    uno = bc.construir_banco(semilla=bc.SEMILLA)
    dos = bc.construir_banco(semilla=bc.SEMILLA)
    otro = bc.construir_banco(semilla=bc.SEMILLA + 1)
    assert [(c.id, c.texto, c.lineas) for c in uno] == [(c.id, c.texto, c.lineas) for c in dos]
    assert [c.texto for c in uno] != [c.texto for c in otro]


def test_la_fixture_versionada_es_la_salida_del_generador(tmp_path: Path) -> None:
    bc.generar_banco(tmp_path, binarios=False)
    generados = sorted(p.name for p in tmp_path.iterdir())
    versionados = sorted(p.name for p in FIXTURE.iterdir() if p.name != "README.md")
    assert versionados == generados
    for nombre in generados:
        assert _lf(FIXTURE / nombre) == _lf(tmp_path / nombre), nombre


def test_generar_banco_sin_binarios_escribe_texto_verdad_e_indice(tmp_path: Path) -> None:
    banco = bc.generar_banco(tmp_path, binarios=False)
    indice = json.loads(_lf(tmp_path / "indice.json"))
    assert indice["semilla"] == bc.SEMILLA
    assert [e["id"] for e in indice["cotizaciones"]] == [c.id for c in banco]
    for entrada, cot in zip(indice["cotizaciones"], banco, strict=True):
        assert set(entrada) == {"id", "formato", "archivo", "verdad"}
        verdad = json.loads(_lf(tmp_path / entrada["verdad"]))
        assert verdad == {
            "id": cot.id,
            "formato": cot.formato,
            "archivo": entrada["archivo"],
            "lineas": list(cot.lineas),
        }
        if cot.formato == "texto":
            assert _lf(tmp_path / entrada["archivo"]) == cot.texto
        else:
            assert not (tmp_path / entrada["archivo"]).exists()
    assert not list(tmp_path.glob("*.pdf")) and not list(tmp_path.glob("*.png"))


def test_los_textos_se_escriben_con_fin_de_linea_lf(tmp_path: Path) -> None:
    bc.generar_banco(tmp_path, binarios=False)
    for ruta in tmp_path.glob("*.txt"):
        assert b"\r\n" not in ruta.read_bytes()


# --- PDF e imagen ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def banco_completo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    destino = tmp_path_factory.mktemp("banco_completo")
    bc.generar_banco(destino, binarios=True, raiz_repo=destino.parent / "otro_repo")
    return destino


def test_con_binarios_escribe_pdf_y_png_validos(banco_completo: Path, banco) -> None:
    for cot in banco:
        if cot.formato == "pdf":
            assert (banco_completo / f"{cot.id}.pdf").read_bytes().startswith(b"%PDF-")
        elif cot.formato == "imagen":
            assert (banco_completo / f"{cot.id}.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_el_pdf_lleva_el_proveedor_y_es_determinista(banco_completo: Path, banco, tmp_path) -> None:
    cot = next(c for c in banco if c.formato == "pdf")
    datos = (banco_completo / f"{cot.id}.pdf").read_bytes()
    otra = tmp_path / "otra"
    bc.generar_banco(otra, binarios=True, raiz_repo=tmp_path / "repo")
    assert (otra / f"{cot.id}.pdf").read_bytes() == datos
    assert cot.proveedor.split()[0].encode("latin-1") in datos


def test_no_escribe_pdf_dentro_del_repositorio(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "sub").mkdir(parents=True)
    with pytest.raises(ValueError, match="repositorio"):
        bc.generar_banco(repo / "sub", binarios=True, raiz_repo=repo)
    assert not list((repo / "sub").iterdir())
    bc.generar_banco(repo / "sub", binarios=False, raiz_repo=repo)  # el texto y la verdad sí


def test_no_escribe_pdf_en_el_checkout_principal_de_un_worktree(tmp_path: Path) -> None:
    # La misma regla que las demás mediciones: tampoco vale el checkout principal de un worktree.
    principal, worktree = tmp_path / "principal", tmp_path / "wt"
    (principal / ".git" / "worktrees" / "wt").mkdir(parents=True)
    worktree.mkdir()
    (worktree / ".git").write_text(f"gitdir: {principal / '.git' / 'worktrees' / 'wt'}\n")
    with pytest.raises(DestinoInvalido, match="repositorio"):
        bc.generar_banco(principal / "banco", binarios=True, raiz_repo=worktree)
    assert not (principal / "banco").exists()


def test_no_escribe_pdf_dentro_de_otro_repositorio(tmp_path: Path) -> None:
    (tmp_path / "otro" / ".git").mkdir(parents=True)
    with pytest.raises(DestinoInvalido, match="repositorio"):
        bc.generar_banco(tmp_path / "otro" / "banco", binarios=True, raiz_repo=tmp_path / "r")


def test_no_sobrescribe_un_banco_completo(tmp_path: Path) -> None:
    destino = tmp_path / "banco"
    bc.generar_banco(destino, binarios=True, raiz_repo=tmp_path / "r")
    with pytest.raises(DestinoInvalido, match="ya existe"):
        bc.generar_banco(destino, binarios=True, raiz_repo=tmp_path / "r")


# --- línea de órdenes -----------------------------------------------------------------------


def test_main_sin_binarios_devuelve_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert bc.main(["--destino", str(tmp_path / "b"), "--sin-binarios"]) == 0
    salida = capsys.readouterr().out
    salida.encode("cp1252")
    assert "cotizaciones" in salida
    assert (tmp_path / "b" / "indice.json").is_file()


def test_main_con_binarios_dentro_del_repo_devuelve_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    codigo = bc.main(["--destino", str(repo / "b"), "--raiz-repo", str(repo)])
    assert codigo == 2
    assert "repositorio" in capsys.readouterr().out


# --- la forma de una línea de la verdad (una sola regla, la usan el generador y la medición) ----


def _verdad_valida() -> dict:
    return {
        "insumo": "Arena lavada", "unidad": "m3", "precio": "1.250,00", "moneda": "Bs",
        "tasa_declarada": "36,5", "fecha": "2026-11-14", "validez_dias": 3,
        "proveedor": "Agregados Turbián C.A.", "iva_incluido": None, "flete_aparte": True,
    }  # fmt: skip


def test_una_linea_de_la_verdad_bien_formada_pasa() -> None:
    bc.validar_linea_verdad(_verdad_valida())
    bc.validar_linea_verdad({**_verdad_valida(), "tasa_declarada": "BCV", "validez_dias": None})


@pytest.mark.parametrize(
    "campo",
    ["unidad", "tasa_declarada", "fecha", "validez_dias", "proveedor", "iva_incluido",
     "flete_aparte"],
)  # fmt: skip
def test_lo_que_la_cotizacion_no_dice_va_en_null(campo: str) -> None:
    """La regla de oro de la carta a Nicolaz: «si la cotización no lo dice, la celda queda vacía».
    Sin insumo, precio o moneda no hay línea que leer: esa va como ilegible."""
    bc.validar_linea_verdad({**_verdad_valida(), campo: None})


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("insumo", ""), ("insumo", None), ("unidad", ""), ("precio", "1,250.00"), ("precio", "-5"),
     ("precio", 1250), ("precio", None), ("moneda", "EUR"), ("moneda", None),
     ("tasa_declarada", "36.5"), ("tasa_declarada", "bcv"), ("fecha", "14/11/2026"), ("fecha", ""),
     ("validez_dias", "3"), ("validez_dias", 0), ("validez_dias", True), ("proveedor", ""),
     ("iva_incluido", 1), ("flete_aparte", "sí")],
)  # fmt: skip
def test_una_linea_mal_formada_se_rechaza_nombrando_el_campo(campo: str, valor: object) -> None:
    with pytest.raises(bc.VerdadInvalida, match=campo):
        bc.validar_linea_verdad({**_verdad_valida(), campo: valor})


def test_una_linea_con_campos_de_mas_o_de_menos_se_rechaza() -> None:
    sin_moneda = {k: v for k, v in _verdad_valida().items() if k != "moneda"}
    with pytest.raises(bc.VerdadInvalida, match="moneda"):
        bc.validar_linea_verdad(sin_moneda)
    with pytest.raises(bc.VerdadInvalida, match="cantidad"):
        bc.validar_linea_verdad({**_verdad_valida(), "cantidad": "3"})
