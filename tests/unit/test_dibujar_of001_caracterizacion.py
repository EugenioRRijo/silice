"""Caracterización de `scripts/dibujar_of001_dxf.py::dibujar` (lote 5, ronda 3).

El DXF sale con fechas y GUID fijos (`write_fixed_meta_data_for_testing`), así que la huella
SHA-256 de su texto (con los saltos de línea normalizados) fija cada entidad, cada atributo y su
orden. Complementa a `test_planos_dxf_of001.py`, que compara entidad por entidad con el archivo
del repositorio.
"""

from __future__ import annotations

import hashlib

import pytest

pytest.importorskip("ezdxf")

from scripts import dibujar_of001_dxf  # noqa: E402

HUELLA = "dd6767556c443ab02bf950471ae8f92474656ac7f70cba608f2f48c902318358"
LARGO = 47105


def test_dibujar_escribe_el_mismo_dxf(tmp_path):
    salida = dibujar_of001_dxf.dibujar(tmp_path / "sub" / "of001.dxf")
    assert salida == tmp_path / "sub" / "of001.dxf"
    texto = salida.read_bytes().replace(b"\r\n", b"\n")
    assert len(texto) == LARGO
    assert hashlib.sha256(texto).hexdigest() == HUELLA


def test_dibujar_dos_veces_da_los_mismos_bytes(tmp_path):
    a = dibujar_of001_dxf.dibujar(tmp_path / "a.dxf").read_bytes()
    b = dibujar_of001_dxf.dibujar(tmp_path / "b.dxf").read_bytes()
    assert a == b
