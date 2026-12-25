"""La recepción de los bancos (`scripts/medicion_ia/recibir_bancos.py`): dónde los deja, qué dice al
terminar y qué pasa cuando algo falla.

`preparar` se puede repetir: con la misma entrega no cambia nada y con otra se niega. La carpeta
aparece entera o no aparece. Un error inesperado se dice sin su mensaje, que puede citar el banco.
"""

from __future__ import annotations

import logging
import os
import re
import shlex
import tempfile
import time
import warnings
from pathlib import Path

import pytest
from reportlab.lib.pdfencrypt import StandardEncryption

from scripts.medicion_ia import peldano_3, recibir_bancos
from scripts.medicion_ia.entrega import banco_a, banco_b
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit, huellas_crudas
from tests.fixtures.entrega_de_nicolaz import Entrega, Mesa, entrega_correcta, pdf
from tests.fixtures.libros_empresa import APUS_LIMPIOS, con, construir_libro
from tests.fixtures.subproceso import importar_en_limpio

HUELLAS_DEL_CORREO = ("--huella-catalogos", "--huella-a", "--huella-b")


@pytest.fixture
def entrega() -> Entrega:
    return entrega_correcta()


@pytest.fixture
def mesa(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Mesa:
    return Mesa(tmp_path, capsys)


def _carpetas(mesa: Mesa) -> list[str]:
    return sorted(p.name for p in mesa.raiz.iterdir())


# --- dónde quedan ---------------------------------------------------------------------------------


def test_de_los_mismos_archivos_salen_los_mismos_bytes(mesa: Mesa, entrega: Entrega):
    mesa.preparar(entrega)
    primera = huellas_crudas(mesa.bancos)
    mesa.bancos = mesa.raiz / "otra vez" / "los bancos"  # la carpeta de encima no existe
    resultado = mesa.preparar(entrega, otra_vez=True)
    assert resultado.codigo == 0, resultado.salida
    assert huellas_crudas(mesa.bancos) == primera
    assert "Los bancos quedaron en " + str(mesa.bancos) in resultado.salida


def test_una_carpeta_vacia_vale(mesa: Mesa, entrega: Entrega):
    mesa.bancos.mkdir()
    assert mesa.preparar(entrega).codigo == 0
    assert (mesa.bancos / "entrega.json").is_file()
    assert _carpetas(mesa) == ["bancos", "bases", "entrega"]


def test_repetir_la_orden_no_cambia_nada(mesa: Mesa, entrega: Entrega):
    mesa.preparar(entrega)
    antes = {p: p.stat().st_mtime_ns for p in mesa.bancos.rglob("*")}
    resultado = mesa.preparar(entrega, otra_vez=True)
    assert resultado.codigo == 0, resultado.salida
    assert "ya estaban preparados" in resultado.salida
    assert {p: p.stat().st_mtime_ns for p in mesa.bancos.rglob("*")} == antes
    assert _carpetas(mesa) == ["bancos", "bases", "entrega"]


def test_los_bancos_de_otra_entrega_no_se_tocan(mesa: Mesa, entrega: Entrega):
    mesa.preparar(entrega)
    antes = huellas_crudas(mesa.bancos)
    entrega.cotizaciones["A-001.txt"] += b"Gracias\n"
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 2
    assert "no son los de esta entrega" in resultado.salida
    assert huellas_crudas(mesa.bancos) == antes
    assert _carpetas(mesa) == ["bancos", "bases", "entrega"]


def test_unos_bancos_que_cambiaron_no_se_dan_por_buenos(mesa: Mesa, entrega: Entrega):
    """Abrir un libro con Excel y guardarlo cambia su huella."""
    mesa.preparar(entrega)
    with (mesa.bancos / "sentido" / "B-L1.xlsx").open("ab") as libro:
        libro.write(b"x")
    resultado = mesa.preparar(entrega, otra_vez=True)
    assert resultado.codigo == 2
    assert "algo cambió" in resultado.salida


def _en(mesa: Mesa, entrega: Entrega, bancos: Path, **mas: object) -> tuple[int, str]:
    """Prepara en `bancos`, con otro entorno o con otra raíz del repositorio."""
    mesa.bancos = bancos
    resultado = mesa.preparar(entrega, **mas)  # type: ignore[arg-type]
    return resultado.codigo, resultado.salida


def test_los_bancos_no_van_al_repositorio(mesa: Mesa, entrega: Entrega):
    (mesa.raiz / "repo" / ".git").mkdir(parents=True)
    codigo, salida = _en(mesa, entrega, mesa.raiz / "repo" / "bancos")
    assert codigo == 2
    assert "está dentro del repositorio" in salida
    assert not (mesa.raiz / "repo" / "bancos").exists()


def test_los_bancos_no_van_a_onedrive(mesa: Mesa, entrega: Entrega):
    """Y la carpeta que propone no es la de la corrida: un banco dentro de ella no se sella."""
    nube = mesa.raiz / "Mi nube"
    codigo, salida = _en(mesa, entrega, nube / "bancos", entorno={"OneDrive": str(nube)})
    assert codigo == 2
    assert "C:\\SiliceCorridas\\bancos" in salida
    assert "peldano-3" not in salida
    assert not nube.exists()


def test_una_carpeta_con_otras_cosas_no_se_toca(mesa: Mesa, entrega: Entrega):
    mesa.bancos.mkdir()
    (mesa.bancos / "foto.jpg").write_bytes(b"x")
    resultado = mesa.preparar(entrega)
    assert resultado.codigo == 2
    assert "ya tiene archivos que no son de esta prueba" in resultado.salida
    assert [p.name for p in mesa.bancos.iterdir()] == ["foto.jpg"]


def test_la_entrega_no_se_lee_dentro_del_repositorio(mesa: Mesa, entrega: Entrega):
    """Un `git add` de más subiría los bancos a internet."""
    (mesa.entrega / ".git").mkdir(parents=True)
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 2
    assert "está dentro del repositorio" in resultado.salida


# --- lo que dice al terminar ----------------------------------------------------------------------


def test_la_orden_de_sellar_se_copia_tal_cual(mesa: Mesa, entrega: Entrega):
    mesa.bancos = mesa.raiz / "los bancos de Nico"
    resultado = mesa.preparar(entrega)
    assert "Para sellarlos, copie esta orden en una sola línea:" in resultado.salida
    (orden,) = (r for r in resultado.salida.splitlines() if " sellar " in r)
    uv, run, python, menos_m, modulo, *argumentos = shlex.split(orden)
    assert [uv, run, python, menos_m] == ["uv", "run", "python", "-m"]
    assert modulo == peldano_3.__name__
    donde = argumentos.index("--carpeta") + 1
    assert argumentos[donde] == "C:\\SiliceCorridas\\peldano-3"
    argumentos[donde] = str(mesa.raiz / "corrida")
    assert peldano_3.main(argumentos, git=lambda: EstadoDeGit("c" * 40, ()), entorno={}) == 0
    assert (mesa.raiz / "corrida" / TANDA).is_file()


@pytest.mark.parametrize("comilla", ["'", "‘", "’", "‚"])
def test_una_comilla_en_la_carpeta_no_corta_la_orden_de_sellar(
    mesa: Mesa, entrega: Entrega, comilla: str
):
    """PowerShell cierra el texto con cualquiera de ellas; doblada, es la comilla."""
    mesa.bancos = mesa.raiz / f"los bancos d{comilla}Nico"
    resultado = mesa.preparar(entrega)
    escrita = str(mesa.bancos / "sentido").replace(comilla, 2 * comilla)
    assert f" --banco-b '{escrita}' " in resultado.salida


@pytest.mark.parametrize("orden", ["comprobar", "preparar"])
def test_dice_lo_que_trae_la_entrega(mesa: Mesa, entrega: Entrega, orden: str):
    resultado = getattr(mesa, orden)(entrega)
    assert resultado.codigo == 0
    assert "banco_A.zip: 4 cotizaciones, con 7 líneas que se leen y 1 ilegible" in resultado.salida
    assert "banco_B.zip: 2 libros, con 6 partidas y 4 errores" in resultado.salida
    assert "negaría" not in resultado.salida


def test_lo_que_el_sistema_negaria_se_cuenta_y_no_se_pide_cambiar(mesa: Mesa, entrega: Entrega):
    """Un PDF que restringe copiar, un texto de más de 20.000 caracteres y un libro con algo que
    parece una clave: el sistema no los lee, y eso es parte de lo que se mide."""
    entrega.cotizaciones["A-041.pdf"] = pdf("Piedra", cifrado=StandardEncryption("", "x"))
    entrega.cotizaciones["A-001.txt"] += b"Gracias por su compra\n" * 1000
    clave = con(APUS_LIMPIOS[2], descripcion="Acarreo sk-ant-api03-" + "a1B2" * 12)
    entrega.libros["B-L1.xlsx"] = construir_libro((APUS_LIMPIOS[0], APUS_LIMPIOS[1], clave)).datos
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 0, resultado.salida
    (renglon,) = (r for r in resultado.salida.splitlines() if "negaría" in r)
    assert renglon == (
        "Por sus límites, el sistema negaría 2 cotizaciones y 1 libro sin enviarlos a Google. Es "
        "parte de lo que se mide: no pida que los cambien."
    )


# --- lo que pide cada orden -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("orden", "opciones"),
    [
        ("comprobar", ("--entrega", "--bases")),
        ("preparar", ("--entrega", "--bases", "--carpeta", *HUELLAS_DEL_CORREO)),
    ],
)
def test_una_orden_a_la_que_le_falta_un_dato_no_corre(
    capsys: pytest.CaptureFixture[str], orden: str, opciones: tuple[str, ...]
):
    """Sin `--bases` no se compararía ningún libro y sin una huella no se sabría si el archivo es el
    del correo: en vez de seguir y avisar, se pide."""
    for falta in opciones:
        otras = [pieza for opcion in opciones if opcion != falta for pieza in (opcion, "x")]
        with pytest.raises(SystemExit) as corte:
            recibir_bancos.main([orden, *otras])
        assert corte.value.code == 2
        assert capsys.readouterr().err.rstrip().endswith(f": {falta}")


# --- cuando algo falla ----------------------------------------------------------------------------


@pytest.mark.parametrize("componente", ["PIL", "pypdfium2"])
def test_sin_lo_que_abre_las_fotos_o_los_pdf_la_orden_no_empieza(tmp_path: Path, componente: str):
    """`uv sync --extra ia` los quita. Si se cargaran al mirar cada archivo, su falta se leería como
    una foto dañada, y se pediría hacerla otra vez."""
    (tmp_path / f"{componente}.py").write_text("raise ImportError('falta')")
    al_empezar = importar_en_limpio(["scripts.medicion_ia.recibir_bancos"], cwd=tmp_path)
    assert al_empezar.returncode == 1
    assert al_empezar.stderr.rstrip().endswith("ImportError: falta")


def test_un_error_inesperado_no_dice_su_mensaje(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch
):
    def fallar(*_: object) -> None:
        raise KeyError("Cemento Quillón")

    monkeypatch.setattr(banco_b, "vista_de_bytes", fallar)
    resultado = mesa.comprobar(entrega)
    assert resultado.codigo == 3
    assert re.search(r"\(KeyError, en test_recibir_bancos_preparar\.py:\d+\)", resultado.salida)
    assert "Traceback" not in resultado.salida


@pytest.mark.parametrize("orden", ["comprobar", "preparar"])
def test_cortar_la_orden_no_muestra_lo_que_leia(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch, orden: str
):
    """Con Ctrl+C, Python enseña también el error que se atendía, y ese cita la clave."""

    def cortar(*_: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(recibir_bancos, "plan_de_la_tanda", cortar)
    try:
        resultado = getattr(mesa, orden)(entrega)
    except KeyboardInterrupt:
        pytest.fail("el corte llega a la consola con su traza")
    assert resultado.codigo == 3
    assert resultado.salida == (
        "Se interrumpió la orden. Repítala: da igual en qué punto se cortó.\n"
    )
    assert _carpetas(mesa) == ["bases", "entrega"]


@pytest.fixture
def temporal(mesa: Mesa, monkeypatch: pytest.MonkeyPatch) -> Path:
    """La carpeta temporal del equipo, vacía."""
    carpeta = mesa.raiz / "temporal"
    carpeta.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(carpeta))
    return carpeta


def test_los_bancos_que_dejo_una_orden_cortada_se_borran(
    mesa: Mesa, entrega: Entrega, temporal: Path, monkeypatch: pytest.MonkeyPatch
):
    """Al cerrar la ventana a mitad, los bancos quedan a la vista en una carpeta temporal. Una
    reciente no se toca: puede ser de otra orden que todavía corre."""
    (temporal / "de otro programa").mkdir()
    with monkeypatch.context() as parche:
        parche.setattr(tempfile.TemporaryDirectory, "_rmtree", lambda *_, **__: None)
        parche.setattr(recibir_bancos, "plan_de_la_tanda", lambda _: 1 / 0)
        assert (mesa.comprobar(entrega).codigo, mesa.preparar(entrega).codigo) == (3, 3)
    las_dos = [de for donde in (temporal, mesa.raiz) for de in donde.glob("*/bancos/cotizaciones")]
    assert len(las_dos) == 2
    for minutos, siguen in ((50, 2), (70, 0)):
        for cotizaciones in las_dos:
            hace = time.time() - 60 * minutos
            os.utime(cotizaciones.parents[1], (hace, hace))
        assert mesa.preparar(entrega, otra_vez=True).codigo == 0
        assert sum(cotizaciones.exists() for cotizaciones in las_dos) == siguen
    assert _carpetas(mesa) == ["bancos", "bases", "entrega", "temporal"]
    assert [p.name for p in temporal.iterdir()] == ["de otro programa"]


def test_un_resto_viejo_que_no_se_puede_borrar_no_para_la_orden(
    mesa: Mesa, entrega: Entrega, temporal: Path
):
    """Otra orden lo borró primero o un programa lo tiene abierto; aquí, no es una carpeta."""
    resto = temporal / f"{recibir_bancos._TALLER}x"
    resto.write_bytes(b"")
    hace = time.time() - 60 * 70
    os.utime(resto, (hace, hace))
    assert mesa.comprobar(entrega).codigo == 0
    assert resto.exists()


@pytest.mark.parametrize("pieza", ["_escribir_huellas", "plan_de_la_tanda"])
def test_una_falla_a_mitad_no_deja_nada(
    mesa: Mesa, entrega: Entrega, temporal: Path, monkeypatch: pytest.MonkeyPatch, pieza: str
):
    """Al escribir, o en el ensayo de lo que hará el peldaño 3."""

    def fallar(*_: object) -> None:
        raise OSError("Cemento Quillón")

    monkeypatch.setattr(recibir_bancos, pieza, fallar)
    assert mesa.preparar(entrega).codigo == 3
    assert mesa.comprobar(entrega).codigo == 3
    assert _carpetas(mesa) == ["bases", "entrega", "temporal"]
    assert list(temporal.iterdir()) == []


def test_lo_que_avisan_las_bibliotecas_no_sale(
    mesa: Mesa, entrega: Entrega, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """pdfminer y openpyxl citan en sus avisos lo que leen."""
    de_verdad = banco_a.entrada.documento_de_archivo

    def hablador(datos: bytes) -> object:
        logging.getLogger("pdfminer.pdfinterp").error("Cemento Quillón")
        warnings.warn("Cemento Quillón", stacklevel=1)
        return de_verdad(datos)

    monkeypatch.setattr(banco_a.entrada, "documento_de_archivo", hablador)
    assert mesa.comprobar(entrega).codigo == 0
    assert caplog.records == []
    logging.getLogger("otro").error("después se vuelve a oír")
    assert [r.getMessage() for r in caplog.records] == ["después se vuelve a oír"]
