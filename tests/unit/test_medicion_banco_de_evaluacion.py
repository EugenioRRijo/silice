"""Las mediciones aceptan el banco de evaluación tal como lo arma Nicolaz (diseño del peldaño 3,
hallazgos F3 a F6; prueba 15 y 17).

- **F3**: el índice de evaluación de B trae la marca `"banco": "evaluacion"` y no trae `semilla`.
- **F4**: tampoco trae las vistas `LIB-nn.json` (Nicolaz no puede producirlas): la vista se deriva
  del `.xlsx` con el mismo lector del producto (`leer_libro` + `vista_de_libro`), y la de un banco
  generado es idéntica a su `LIB-nn.json`.
- **F5**: `--extractor ia` y `--revisor ia` siguen saliendo con 2, pero nombran `peldano_3 medir`.
- **F6**: el aviso «banco de desarrollo» depende de la marca del índice.

Los bancos son ficticios: el de desarrollo de las fixtures y uno generado en `tmp_path`.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from scripts import medir_cotizaciones, medir_sentido
from scripts.medicion_ia import BancoInvalido
from scripts.medicion_ia.banco_sentido import cargar_banco, generar_banco

RAIZ = Path(__file__).resolve().parents[2]
COTIZACIONES = RAIZ / "tests" / "fixtures" / "cotizaciones"
SENTIDO = RAIZ / "tests" / "fixtures" / "sentido"


@pytest.fixture(scope="module")
def generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    carpeta = tmp_path_factory.mktemp("banco_b_generado") / "banco"
    generar_banco(carpeta, libros=2, por_tipo=1)
    return carpeta


def _como_evaluacion(origen: Path, destino: Path, *, marca: bool = True) -> Path:
    """El banco de B como lo entrega Nicolaz: los `.xlsx`, la clave y un índice sin semilla ni
    vistas, con la marca del banco de evaluación."""
    destino.mkdir(parents=True)
    indice = json.loads((origen / "indice.json").read_text(encoding="utf-8"))
    for libro in indice["libros"]:
        shutil.copy(origen / f"{libro['id']}.xlsx", destino)
    shutil.copy(origen / "clave.json", destino)
    nuevo = {
        "descripcion": "Banco de evaluación de errores de sentido",
        "libros": [{"id": libro["id"]} for libro in indice["libros"]],
        "clave": "clave.json",
    }
    if marca:
        nuevo["banco"] = "evaluacion"
    (destino / "indice.json").write_text(json.dumps(nuevo), encoding="utf-8")
    return destino


def test_f3_f4_un_indice_de_evaluacion_sin_semilla_ni_vistas_se_carga(generado: Path, tmp_path):
    cargado = cargar_banco(_como_evaluacion(generado, tmp_path / "evaluacion"))
    assert cargado.semilla is None
    assert set(cargado.libros) == {"LIB-01", "LIB-02"}


def test_f4_la_vista_derivada_del_libro_es_la_generada(generado: Path, tmp_path):
    referencia = cargar_banco(generado)  # con sus vistas LIB-nn.json
    derivado = cargar_banco(_como_evaluacion(generado, tmp_path / "evaluacion"))
    assert derivado.libros == referencia.libros
    assert derivado.clave == referencia.clave


def test_f3_sin_semilla_y_sin_la_marca_de_evaluacion_se_niega(generado: Path, tmp_path):
    with pytest.raises(BancoInvalido, match="semilla"):
        cargar_banco(_como_evaluacion(generado, tmp_path / "sin_marca", marca=False))


def test_f4_sin_vista_y_sin_el_libro_se_niega_y_nombra_el_libro(generado: Path, tmp_path):
    carpeta = _como_evaluacion(generado, tmp_path / "evaluacion")
    (carpeta / "LIB-02.xlsx").unlink()
    with pytest.raises(BancoInvalido, match="LIB-02"):
        cargar_banco(carpeta)


# --- F5: la IA se mide con la orden del peldaño 3 ------------------------------------------------


def test_f5_extractor_ia_nombra_peldano_3_medir(tmp_path: Path, capsys):
    codigo = medir_cotizaciones.main(
        ["--banco", str(COTIZACIONES), "--salida", str(tmp_path / "s"), "--extractor", "ia"]
    )
    assert codigo == 2
    assert "peldano_3 medir" in capsys.readouterr().out


def test_f5_revisor_ia_nombra_peldano_3_medir(tmp_path: Path, capsys):
    codigo = medir_sentido.main(
        ["--banco", str(SENTIDO), "--salida", str(tmp_path / "s"), "--revisor", "ia"]
    )
    assert codigo == 2
    assert "peldano_3 medir" in capsys.readouterr().out


# --- F6: el aviso del banco de desarrollo depende de la marca ------------------------------------


def _cotizaciones_de_evaluacion(destino: Path) -> Path:
    destino.mkdir(parents=True)
    indice = json.loads((COTIZACIONES / "indice.json").read_text(encoding="utf-8"))
    entradas = [c for c in indice["cotizaciones"] if c["formato"] == "texto"][:3]
    for entrada in entradas:
        shutil.copy(COTIZACIONES / entrada["archivo"], destino)
        shutil.copy(COTIZACIONES / entrada["verdad"], destino)
    datos = {"banco": "evaluacion", "cotizaciones": entradas}
    (destino / "indice.json").write_text(json.dumps(datos), encoding="utf-8")
    return destino


def test_f6_la_linea_base_de_a_sobre_el_banco_de_evaluacion_no_dice_desarrollo(tmp_path: Path):
    banco = _cotizaciones_de_evaluacion(tmp_path / "evaluacion")
    _, resumen = medir_cotizaciones.ejecutar(banco, tmp_path / "salida")
    assert "desarrollo" not in resumen.lower()
    assert "evaluación" in resumen


def test_f6_la_linea_base_de_a_sobre_el_banco_de_desarrollo_lo_sigue_diciendo(tmp_path: Path):
    _, resumen = medir_cotizaciones.ejecutar(COTIZACIONES, tmp_path / "salida")
    assert "Banco de desarrollo" in resumen


def test_f6_la_linea_base_de_b_sobre_el_banco_de_evaluacion_no_dice_desarrollo(
    generado: Path, tmp_path: Path
):
    banco = _como_evaluacion(generado, tmp_path / "evaluacion")
    _, resumen = medir_sentido.ejecutar(banco, tmp_path / "salida")
    assert "desarrollo" not in resumen.lower()
    assert "evaluación" in resumen


def test_t10_la_linea_base_de_b_sobre_el_banco_de_desarrollo_lo_sigue_diciendo(tmp_path: Path):
    _, resumen = medir_sentido.ejecutar(SENTIDO, tmp_path / "salida")
    assert "Banco de DESARROLLO" in resumen
    assert "evaluación" not in resumen
