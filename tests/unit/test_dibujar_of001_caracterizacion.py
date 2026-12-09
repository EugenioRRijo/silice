"""Caracterización de `scripts/dibujar_of001_dxf.py::dibujar` (lote 5, ronda 3).

El DXF sale con fechas y GUID fijos (`write_fixed_meta_data_for_testing`), pero el orden de dos
objetos de la sección OBJECTS cambia con la semilla de hash de Python. Por eso se fijan dos
huellas SHA-256 del texto (con los saltos de línea normalizados): la de la sección ENTITIES,
EN ORDEN (cada entidad, cada atributo y su handle), y la de todas las líneas del archivo
ORDENADAS. Complementa a `test_planos_dxf_of001.py`, que compara entidad por entidad con el
archivo del repositorio.
"""

from __future__ import annotations

import hashlib

import pytest

pytest.importorskip("ezdxf")

from scripts import dibujar_of001_dxf  # noqa: E402

HUELLA_DE_LAS_ENTIDADES = "79aa55aa1b64e5f9a477f83136fe9e816aec286db699b3bed516cd7cb6ddc108"
HUELLA_DE_LAS_LINEAS = "5750e174c7b4009ad7b385101c402ddd1fdf730c41df3b9573adb425cf6cbd86"
TOTAL_DE_LINEAS = 9071


def _texto(ruta) -> str:
    return ruta.read_bytes().decode("utf-8").replace("\r\n", "\n")


def test_dibujar_escribe_el_mismo_dxf(tmp_path):
    salida = dibujar_of001_dxf.dibujar(tmp_path / "sub" / "of001.dxf")
    assert salida == tmp_path / "sub" / "of001.dxf"
    texto = _texto(salida)
    entidades = texto[texto.index("\nENTITIES\n") :]
    entidades = entidades[: entidades.index("\nENDSEC\n")]
    lineas = texto.split("\n")
    assert len(lineas) == TOTAL_DE_LINEAS
    assert hashlib.sha256(entidades.encode()).hexdigest() == HUELLA_DE_LAS_ENTIDADES
    assert hashlib.sha256("\n".join(sorted(lineas)).encode()).hexdigest() == HUELLA_DE_LAS_LINEAS
