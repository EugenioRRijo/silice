"""Pruebas de `scripts/medicion_ia/banco_sentido.py` (banco ficticio de la capacidad B, E0-04).

El banco son libros construidos con `tests/fixtures/libros_empresa.py`, leídos con el único lector
(`adapters/hoja_empresa/lector.py`) y sembrados con errores de sentido; la vista de cada partida
(lo que C2 recibe, sin precios) y la clave de la siembra se versionan en JSON.

Los oráculos no salen del generador:
- las celdas que cita la vista se leen con `openpyxl` directamente del `.xlsx`, sin el lector;
- cada siembra se comprueba contra lo que dice su propia clave (el valor original y el nuevo), con
  una lectura de cifras propia de la prueba;
- las partidas sanas no pueden ser duplicadas una de otra (si lo fueran, el banco traería un error
  sin anotar).
"""

from __future__ import annotations

import io
import json
import re
from collections import Counter
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

import pytest

from aplicacion.cifras import texto_de_cifra
from scripts.medicion_ia import (
    Aviso,
    Componente,
    DestinoInvalido,
    ErrorSembrado,
    PartidaVista,
    Revisor,
    TipoSentido,
)
from scripts.medicion_ia import banco_sentido as bs

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sentido"
TIPOS = {
    "componente_faltante",
    "rendimiento_fuera_de_rango",
    "unidad_incorrecta",
    "partida_duplicada",
}
_CELDA = re.compile(r"^[A-Z][A-Z0-9 \-]*![A-Z]{1,3}[0-9]+$")


@pytest.fixture(scope="module")
def banco() -> bs.Banco:
    return bs.construir_banco()


def _por_fila(libro: bs.LibroSentido) -> dict[int, PartidaVista]:
    return {p.fila: p for p in libro.partidas}


def _libro(banco: bs.Banco, libro_id: str) -> bs.LibroSentido:
    return next(lib for lib in banco.libros if lib.id == libro_id)


def _cifra(texto: str) -> Decimal:
    """Lectura propia de la prueba: «1.250,5» -> 1250.5 (coma decimal, punto de miles)."""
    assert re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3})*(?:,[0-9]+)?|[0-9]+(?:,[0-9]+)?", texto), texto
    return Decimal(texto.replace(".", "").replace(",", "."))


def _firma(p: PartidaVista) -> tuple:
    return (p.unidad, p.rendimiento, Counter((c.codigo, c.cantidad) for c in p.componentes))


def _lf(ruta: Path) -> str:
    return ruta.read_bytes().decode("utf-8").replace("\r\n", "\n")


# --- tamaño (protocolo, Anexo P.4) ----------------------------------------------------------------


def test_el_banco_tiene_30_errores_o_mas_en_3_libros_o_mas_y_6_de_cada_tipo(banco) -> None:
    assert len(banco.libros) >= 3
    assert len(banco.clave) >= 30
    por_tipo = Counter(e.tipo for e in banco.clave)
    assert set(por_tipo) == TIPOS
    assert min(por_tipo.values()) >= 6


def test_al_menos_una_de_cada_cinco_partidas_tiene_un_error(banco) -> None:
    partidas = sum(len(lib.partidas) for lib in banco.libros)
    con_error = {(e.libro, e.fila) for e in banco.clave}
    assert len(con_error) * 5 >= partidas


def test_cada_libro_trae_errores_y_partidas_sanas(banco) -> None:
    for libro in banco.libros:
        sembradas = {e.fila for e in banco.clave if e.libro == libro.id}
        assert sembradas
        assert len(libro.partidas) - len(sembradas) >= 5


def test_una_partida_lleva_un_solo_error(banco) -> None:
    claves = [(e.libro, e.fila) for e in banco.clave]
    assert len(claves) == len(set(claves))


# --- reproducible -------------------------------------------------------------------------------


def test_la_misma_semilla_da_el_mismo_banco(banco) -> None:
    otro = bs.construir_banco()
    assert otro.clave == banco.clave
    assert [lib.partidas for lib in otro.libros] == [lib.partidas for lib in banco.libros]


def test_otra_semilla_da_otro_banco(banco) -> None:
    assert bs.construir_banco(semilla=bs.SEMILLA + 1).clave != banco.clave


# --- la clave apunta a celdas reales -------------------------------------------------------------


def test_cada_error_de_la_clave_apunta_a_una_partida_del_libro_y_a_celdas(banco) -> None:
    ids = {lib.id for lib in banco.libros}
    for e in banco.clave:
        assert e.libro in ids
        assert e.fila in _por_fila(_libro(banco, e.libro))
        assert e.celdas and all(_CELDA.match(c) for c in e.celdas), e
        assert e.cambio.strip() and e.original.strip()


def test_las_celdas_de_la_vista_dicen_lo_que_la_vista_dice(banco) -> None:
    """Oráculo independiente del lector: el `.xlsx` se abre con openpyxl."""
    from openpyxl import load_workbook

    for libro in banco.libros:
        hojas = load_workbook(io.BytesIO(libro.datos), data_only=True)

        def valor(celda: str, hojas=hojas):
            hoja, ref = celda.split("!")
            return hojas[hoja][ref].value

        for p in libro.partidas:
            assert valor(p.celdas["descripcion"]) == p.descripcion
            assert valor(p.celdas["unidad"]) == p.unidad
            assert Decimal(str(valor(p.celdas["rendimiento"]))) == p.rendimiento
            for c in p.componentes:
                assert Decimal(str(valor(c.celda))) == c.cantidad, c


def test_los_componentes_no_traen_precios(banco) -> None:
    """C2 recibe la descripción, la unidad, los insumos y sus rendimientos, SIN precios (§3)."""
    campos = {f for f in Componente.__dataclass_fields__}
    assert campos == {"codigo", "descripcion", "unidad", "cantidad", "celda"}
    texto = json.dumps(json.loads(_lf(FIXTURE / "LIB-01.json")))
    assert "precio" not in texto.casefold()


# --- cada siembra hace lo que su clave dice -----------------------------------------------------


def test_componente_faltante_quita_el_insumo_que_la_clave_nombra(banco) -> None:
    for e in (e for e in banco.clave if e.tipo == "componente_faltante"):
        partida = _por_fila(_libro(banco, e.libro))[e.fila]
        codigo = e.original.split()[0]
        assert re.fullmatch(r"(MT|MO|EQ)-[0-9]{2}", codigo), e.original
        assert codigo not in {c.codigo for c in partida.componentes}
        assert codigo in e.cambio


def test_rendimiento_fuera_de_rango_lo_multiplica_por_4_o_mas_o_lo_divide(banco) -> None:
    for e in (e for e in banco.clave if e.tipo == "rendimiento_fuera_de_rango"):
        partida = _por_fila(_libro(banco, e.libro))[e.fila]
        original = _cifra(e.original)
        assert partida.rendimiento != original
        razon = partida.rendimiento / original
        assert razon >= 4 or razon <= Decimal("0.25"), (e, partida.rendimiento)
        assert e.cambio.endswith(texto_de_cifra(partida.rendimiento))
        assert partida.celdas["rendimiento"] in e.celdas


def test_unidad_incorrecta_cambia_la_unidad_de_la_partida(banco) -> None:
    for e in (e for e in banco.clave if e.tipo == "unidad_incorrecta"):
        partida = _por_fila(_libro(banco, e.libro))[e.fila]
        assert partida.unidad != e.original
        assert e.cambio.endswith(partida.unidad)
        assert partida.celdas["unidad"] in e.celdas


def test_partida_duplicada_copia_otra_partida_con_otra_redaccion(banco) -> None:
    for e in (e for e in banco.clave if e.tipo == "partida_duplicada"):
        filas = _por_fila(_libro(banco, e.libro))
        copia, par = filas[e.fila], filas[e.par]
        assert e.par < e.fila
        assert _firma(copia) == _firma(par)
        assert copia.descripcion != par.descripcion
        assert str(e.par) in e.original
        assert {copia.celdas["descripcion"], par.celdas["descripcion"]} <= set(e.celdas)


def test_el_par_de_una_duplicada_queda_sano(banco) -> None:
    sembradas = {(e.libro, e.fila) for e in banco.clave}
    for e in (e for e in banco.clave if e.tipo == "partida_duplicada"):
        assert (e.libro, e.par) not in sembradas


def test_ninguna_partida_sana_duplica_a_otra(banco) -> None:
    """Si dos partidas sin sembrar fueran copia una de otra, el banco traería un error sin clave."""
    for libro in banco.libros:
        sembradas = {e.fila for e in banco.clave if e.libro == libro.id}
        sanas = [p for p in libro.partidas if p.fila not in sembradas]
        firmas = [_firma(p) for p in sanas]
        assert all(firmas.count(f) == 1 for f in firmas), libro.id


def test_el_banco_trae_partidas_parecidas_que_no_son_duplicadas(banco) -> None:
    """Trampa de falsos avisos: dos partidas sanas con los mismos insumos y otro rendimiento."""
    trampas = 0
    for libro in banco.libros:
        sembradas = {e.fila for e in banco.clave if e.libro == libro.id}
        sanas = [p for p in libro.partidas if p.fila not in sembradas]
        insumos = [Counter((c.codigo, c.cantidad) for c in p.componentes) for p in sanas]
        trampas += sum(1 for i, x in enumerate(insumos) if x in insumos[:i])
    assert trampas >= len(banco.libros)


# --- forma de los datos -------------------------------------------------------------------------


def test_los_contratos_de_la_medicion_viven_en_un_solo_lugar() -> None:
    """El contrato de B (lo que comparten el banco, la línea base, la medición y el revisor con IA)
    vive en `asistente.sentido.contrato` (especificación de B, §2.3 y T0), porque la API no puede
    importar `scripts`; la clave de la siembra y el contrato del extractor de A siguen en
    `scripts.medicion_ia`."""
    import scripts.medicion_ia as mi

    for tipo in (Aviso, Componente, PartidaVista, Revisor, TipoSentido):
        assert tipo.__module__ == "asistente.sentido.contrato", tipo
    for tipo in (ErrorSembrado, mi.Extractor):
        assert tipo.__module__ == "scripts.medicion_ia", tipo


def test_el_tipo_de_un_aviso_y_de_un_error_es_un_enum_cerrado() -> None:
    assert issubclass(TipoSentido, StrEnum)
    assert set(TipoSentido) == TIPOS
    aviso = Aviso(fila=5, tipo="unidad_incorrecta", evidencia="x", celdas=("PRESUPUESTO!E5",))
    assert aviso.tipo is TipoSentido.UNIDAD_INCORRECTA
    error = ErrorSembrado("LIB-01", 5, "unidad_incorrecta", "x", "y", ("PRESUPUESTO!E5",))
    assert error.tipo is TipoSentido.UNIDAD_INCORRECTA


@pytest.mark.parametrize(
    ("hoja", "rendimiento", "celdas"),
    [("APU-01", Decimal("6"), {"descripcion": "PRESUPUESTO!D5", "unidad": "PRESUPUESTO!E5"}),
     (None, None, {"descripcion": "PRESUPUESTO!D5", "unidad": "PRESUPUESTO!E5",
                   "rendimiento": "APU-01!F19"}),
     (None, None, {"descripcion": "PRESUPUESTO!D5"})],
    ids=["apu-sin-celda-de-rendimiento", "sin-apu-con-celda-de-rendimiento", "sin-celda-de-unidad"],
)  # fmt: skip
def test_una_partida_sin_las_celdas_que_exige_su_hoja_no_se_puede_escribir(
    hoja, rendimiento, celdas
) -> None:
    with pytest.raises(ValueError, match="celdas"):
        PartidaVista(5, "Concreto en losa", "m3", hoja, rendimiento, (), celdas)


def test_un_aviso_de_tipo_desconocido_no_se_puede_escribir() -> None:
    with pytest.raises(ValueError, match="tipo"):
        Aviso(fila=5, tipo="ortografia", evidencia="x", celdas=("PRESUPUESTO!D5",))


def test_una_duplicada_sin_par_no_se_puede_escribir() -> None:
    with pytest.raises(ValueError, match="par"):
        ErrorSembrado("LIB-01", 5, "partida_duplicada", "x", "y", ("PRESUPUESTO!D5",), None)
    with pytest.raises(ValueError, match="par"):
        ErrorSembrado("LIB-01", 5, "unidad_incorrecta", "x", "y", ("PRESUPUESTO!E5",), 6)


@pytest.mark.parametrize(
    ("libros", "por_tipo"), [(0, 8), (6, 0), (1, 40)], ids=["sin-libros", "sin-errores", "no-cabe"]
)
def test_construir_rechaza_un_banco_vacio_o_que_no_cabe(libros: int, por_tipo: int) -> None:
    with pytest.raises(bs.BancoInvalido):
        bs.construir_banco(libros=libros, por_tipo=por_tipo)


# --- la fixture versionada ----------------------------------------------------------------------


def test_la_fixture_es_la_salida_del_generador_sin_libros(tmp_path: Path) -> None:
    bs.generar_banco(tmp_path / "b", binarios=False)
    generados = sorted(p.name for p in (tmp_path / "b").iterdir())
    versionados = sorted(p.name for p in FIXTURE.iterdir() if p.name != "README.md")
    assert generados == versionados
    for nombre in generados:
        assert _lf(FIXTURE / nombre) == _lf(tmp_path / "b" / nombre), nombre


def test_la_fixture_no_trae_libros_de_excel() -> None:
    assert not [p for p in FIXTURE.iterdir() if p.suffix.lower() in {".xlsx", ".xls", ".pdf"}]


def test_cargar_la_fixture_devuelve_el_banco_del_generador(banco) -> None:
    cargado = bs.cargar_banco(FIXTURE)
    assert cargado.semilla == bs.SEMILLA
    assert cargado.clave == banco.clave
    assert cargado.libros == {lib.id: lib.partidas for lib in banco.libros}


# --- escribir el banco completo (con los .xlsx) -------------------------------------------------


def test_generar_con_libros_los_escribe_fuera_del_repositorio(tmp_path: Path) -> None:
    bs.generar_banco(tmp_path / "b", libros=1, por_tipo=2)
    nombres = sorted(p.name for p in (tmp_path / "b").iterdir())
    assert nombres == ["LIB-01.json", "LIB-01.xlsx", "clave.json", "indice.json"]


def test_generar_con_libros_dentro_del_repositorio_se_niega() -> None:
    with pytest.raises(DestinoInvalido):
        bs.generar_banco(FIXTURE.parent / "sentido_nuevo", libros=1, por_tipo=2)
    assert not (FIXTURE.parent / "sentido_nuevo").exists()


def test_generar_no_sobrescribe_un_banco(tmp_path: Path) -> None:
    bs.generar_banco(tmp_path / "b", libros=1, por_tipo=2)
    with pytest.raises(DestinoInvalido):
        bs.generar_banco(tmp_path / "b", libros=1, por_tipo=2)


def test_main_devuelve_2_si_el_destino_cae_en_el_repositorio(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert bs.main(["--destino", str(FIXTURE.parent / "sentido_nuevo"), "--libros", "1"]) == 2
    assert "repositorio" in capsys.readouterr().out


def test_main_escribe_el_banco_y_devuelve_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert bs.main(["--destino", str(tmp_path / "b"), "--libros", "1", "--por-tipo", "2"]) == 0
    salida = capsys.readouterr().out
    assert "8 errores" in salida and "1 libro" in salida


# --- cargar valida la entrada --------------------------------------------------------------------


@pytest.fixture
def copia(tmp_path: Path) -> Path:
    destino = tmp_path / "copia"
    destino.mkdir()
    for ruta in FIXTURE.iterdir():
        (destino / ruta.name).write_bytes(ruta.read_bytes())
    return destino


def _editar(ruta: Path, cambio) -> None:
    datos = json.loads(ruta.read_bytes().decode("utf-8"))
    cambio(datos)
    ruta.write_bytes(json.dumps(datos, ensure_ascii=False).encode("utf-8"))


def test_cargar_sin_indice_se_niega(tmp_path: Path) -> None:
    with pytest.raises(bs.BancoInvalido, match="indice.json"):
        bs.cargar_banco(tmp_path)


def test_cargar_un_banco_vacio_se_niega(copia: Path) -> None:
    _editar(copia / "indice.json", lambda i: i.update(libros=[]))
    with pytest.raises(bs.BancoInvalido, match="ningún libro"):
        bs.cargar_banco(copia)


def test_cargar_una_clave_vacia_se_niega(copia: Path) -> None:
    _editar(copia / "clave.json", lambda c: c.update(errores=[]))
    with pytest.raises(bs.BancoInvalido, match="ningún error"):
        bs.cargar_banco(copia)


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        (lambda e: e.update(tipo="ortografia"), "tipo"),
        (lambda e: e.update(fila=999), "fila 999"),
        (lambda e: e.update(libro="LIB-99"), "LIB-99"),
        (lambda e: e.pop("original"), "original"),
        (lambda e: e.update(celdas=[]), "celdas"),
        (lambda e: e.update(celdas=["D5"]), "celdas"),
        (lambda e: e.update(fila="5"), "fila"),
    ],
    ids=[
        "tipo",
        "fila-inexistente",
        "libro-inexistente",
        "sin-original",
        "sin-celdas",
        "celda-sin-hoja",
        "fila-texto",
    ],
)
def test_cargar_rechaza_una_clave_mal_formada(copia: Path, cambio, mensaje: str) -> None:
    _editar(copia / "clave.json", lambda c: cambio(c["errores"][0]))
    with pytest.raises(bs.BancoInvalido, match=mensaje):
        bs.cargar_banco(copia)


def test_cargar_acepta_un_error_de_un_tipo_que_agrego_quien_sembro(copia: Path) -> None:
    """Protocolo §4.3: el catálogo mínimo son cuatro tipos, y quien siembra puede agregar otros
    antes del sello. Los avisos siguen con los cuatro: ningún sistema conoce los demás."""

    def agregar(clave: dict) -> None:
        uno = next(e for e in clave["errores"] if e["tipo"] != "partida_duplicada")
        uno.update(tipo="agregado")

    _editar(copia / "clave.json", agregar)
    assert [e.tipo for e in bs.cargar_banco(copia).clave].count("agregado") == 1
    with pytest.raises(ValueError, match="tipo"):
        Aviso(fila=5, tipo="agregado", evidencia="x", celdas=("PRESUPUESTO!D5",))


def test_cargar_rechaza_dos_duplicadas_del_mismo_par(copia: Path) -> None:
    """Dos copias de la misma partida: el emparejamiento no sabría a cuál acreditar un aviso sobre
    el original. La clave se rechaza al entrar."""

    def repetir(c: dict) -> None:
        dup = next(e for e in c["errores"] if e["tipo"] == "partida_duplicada")
        otra = next(
            e for e in c["errores"]
            if e["libro"] == dup["libro"] and e["tipo"] != "partida_duplicada"
        )  # fmt: skip
        otra.update(tipo="partida_duplicada", par=dup["par"])

    _editar(copia / "clave.json", repetir)
    with pytest.raises(bs.BancoInvalido, match="mismo par"):
        bs.cargar_banco(copia)


def test_cargar_rechaza_una_duplicada_cuyo_par_no_existe(copia: Path) -> None:
    def romper(c: dict) -> None:
        dup = next(e for e in c["errores"] if e["tipo"] == "partida_duplicada")
        dup["par"] = 999

    _editar(copia / "clave.json", romper)
    with pytest.raises(bs.BancoInvalido, match="par"):
        bs.cargar_banco(copia)


def test_cargar_rechaza_dos_errores_en_la_misma_partida(copia: Path) -> None:
    _editar(copia / "clave.json", lambda c: c["errores"].append(dict(c["errores"][0])))
    with pytest.raises(bs.BancoInvalido, match="dos veces"):
        bs.cargar_banco(copia)


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        (lambda p: p.update(rendimiento="diez"), "rendimiento"),
        (lambda p: p.update(descripcion=""), "descripcion"),
        (lambda p: p["componentes"][0].update(cantidad="0.2"), "cantidad"),
        (lambda p: p.update(hoja=None), "rendimiento"),
    ],
    ids=["rendimiento-ilegible", "sin-descripcion", "cantidad-anglosajona", "sin-hoja-con-rend"],
)
def test_cargar_rechaza_una_partida_mal_formada(copia: Path, cambio, mensaje: str) -> None:
    _editar(copia / "LIB-01.json", lambda lib: cambio(lib["partidas"][0]))
    with pytest.raises(bs.BancoInvalido, match=mensaje):
        bs.cargar_banco(copia)


def test_cargar_acepta_una_partida_sin_componentes(copia: Path) -> None:
    _editar(copia / "LIB-01.json", lambda lib: lib["partidas"][0].update(componentes=[]))
    cargado = bs.cargar_banco(copia)
    assert cargado.libros["LIB-01"][0].componentes == ()


def test_cargar_rechaza_un_libro_que_sale_de_la_carpeta(copia: Path) -> None:
    _editar(copia / "indice.json", lambda i: i["libros"][0].update(vista="../afuera.json"))
    with pytest.raises(bs.BancoInvalido, match="fuera del banco"):
        bs.cargar_banco(copia)
