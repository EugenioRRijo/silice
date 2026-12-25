"""Un corte a mitad de escritura no detiene la corrida para siempre (T11, corrección del revisor).

`diario.jsonl` y `grabaciones.jsonl` solo crecen. Si el equipo se apaga al escribir una línea,
queda una última línea cortada, sin `\\n` y sin ser JSON. Antes, leer el archivo lanzaba
`DiarioInvalido` o `GrabacionInvalida` y la corrida no podía reanudarse. La regla: solo la ÚLTIMA
línea, y solo si no termina en `\\n` y no es JSON, se ignora al leer y se trunca antes de anotar
más. Una línea mala en medio, o una última que termina en `\\n`, sigue siendo un error (un diario
dudoso no se sigue). Al anotar se hace `flush` y `fsync`.

Oráculo: los bytes del archivo escritos a mano en cada caso.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from asistente.proveedores.base import Uso
from scripts.medicion_ia.diario import Diario, DiarioInvalido
from scripts.medicion_ia.grabaciones import (
    GRATIS,
    Grabacion,
    GrabacionInvalida,
    anexar_grabacion,
    leer_grabaciones,
)

POR_CREAR = {
    "evento": "por_crear",
    "display_name": "abc-1",
    "claves": ["k1"],
    "cota": "0.5",
    "tarifa": "t",
    "clave_de_google": GRATIS,
}
PRIMERA = Grabacion("1" * 64, 1, Uso(1, 1), "t", GRATIS, respuesta_cruda={"a": 1})
SEGUNDA = Grabacion("2" * 64, 1, Uso(), "t", GRATIS, falla_tecnica="503")


def _linea(evento: dict) -> bytes:
    return json.dumps(evento, ensure_ascii=False, sort_keys=True).encode("utf-8")


# --- el diario ---------------------------------------------------------------------------------


def test_diario_la_ultima_linea_cortada_se_ignora_al_leer(tmp_path: Path):
    ruta = tmp_path / "diario.jsonl"
    ruta.write_bytes(_linea(POR_CREAR) + b"\n" + b'{"evento": "crea')  # corte a mitad de escritura
    diario = Diario(ruta)
    assert [e["evento"] for e in diario.eventos()] == ["por_crear"]
    assert list(diario.trabajos()) == ["abc-1"]


def test_diario_anotar_trunca_la_linea_cortada_antes_de_seguir(tmp_path: Path):
    ruta = tmp_path / "diario.jsonl"
    ruta.write_bytes(_linea(POR_CREAR) + b"\n" + b'{"evento": "crea')
    Diario(ruta).anotar("creado", display_name="abc-1", nombre="batches/1")
    lineas = ruta.read_bytes().split(b"\n")
    assert len(lineas) == 3 and lineas[2] == b""  # dos líneas completas y el \n final
    assert [json.loads(x)["evento"] for x in lineas[:2]] == ["por_crear", "creado"]
    assert Diario(ruta).trabajos()["abc-1"].nombre == "batches/1"


def test_diario_una_ultima_linea_completa_sin_salto_se_conserva_y_se_separa(tmp_path: Path):
    ruta = tmp_path / "diario.jsonl"
    ruta.write_bytes(_linea(POR_CREAR))  # el corte fue justo antes del \n: la línea es JSON
    diario = Diario(ruta)
    assert len(diario.eventos()) == 1
    diario.anotar("creado", display_name="abc-1", nombre="batches/1")
    assert [e["evento"] for e in Diario(ruta).eventos()] == ["por_crear", "creado"]


def test_diario_una_linea_mala_en_medio_sigue_siendo_un_error(tmp_path: Path):
    ruta = tmp_path / "diario.jsonl"
    ruta.write_bytes(b'{"evento": "crea\n' + _linea(POR_CREAR) + b"\n")
    with pytest.raises(DiarioInvalido, match="línea 1"):
        Diario(ruta).eventos()


def test_diario_una_ultima_linea_mala_con_salto_final_sigue_siendo_un_error(tmp_path: Path):
    ruta = tmp_path / "diario.jsonl"
    ruta.write_bytes(_linea(POR_CREAR) + b"\n" + b'{"evento": "crea\n')
    with pytest.raises(DiarioInvalido, match="línea 2"):
        Diario(ruta).eventos()


def test_diario_anotar_hace_flush_y_fsync(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    sincronizados: list[int] = []
    real = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: (sincronizados.append(fd), real(fd))[1])
    datos = {k: v for k, v in POR_CREAR.items() if k != "evento"}
    Diario(tmp_path / "diario.jsonl").anotar("por_crear", **datos)
    assert len(sincronizados) == 1


# --- las grabaciones ---------------------------------------------------------------------------


def _bytes(*grabaciones: Grabacion) -> bytes:
    return b"".join(json.dumps(g.a_linea()).encode("utf-8") + b"\n" for g in grabaciones)


def test_grabaciones_la_ultima_linea_cortada_se_ignora_al_leer(tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_bytes(_bytes(PRIMERA) + b'{"clave": "2222')
    assert leer_grabaciones(ruta) == [PRIMERA]


def test_grabaciones_anexar_trunca_la_linea_cortada_antes_de_seguir(tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_bytes(_bytes(PRIMERA) + b'{"clave": "2222')
    assert anexar_grabacion(ruta, SEGUNDA) is True
    lineas = ruta.read_bytes().split(b"\n")
    assert len(lineas) == 3 and lineas[2] == b""  # dos líneas completas; la cortada ya no está
    assert [json.loads(x)["clave"] for x in lineas[:2]] == ["1" * 64, "2" * 64]
    assert leer_grabaciones(ruta) == [PRIMERA, SEGUNDA]


def test_grabaciones_una_ultima_linea_completa_sin_salto_se_conserva_y_se_separa(tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_bytes(_bytes(PRIMERA).rstrip(b"\n"))
    assert leer_grabaciones(ruta) == [PRIMERA]
    assert anexar_grabacion(ruta, SEGUNDA) is True
    assert leer_grabaciones(ruta) == [PRIMERA, SEGUNDA]


def test_grabaciones_una_linea_mala_en_medio_sigue_siendo_un_error(tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_bytes(b'{"clave": "2222\n' + _bytes(PRIMERA))
    with pytest.raises(GrabacionInvalida, match="línea 1"):
        leer_grabaciones(ruta)


def test_grabaciones_una_ultima_linea_cortada_pero_json_invalido_con_salto_es_un_error(
    tmp_path: Path,
):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_bytes(_bytes(PRIMERA) + b'{"clave": "2222\n')
    with pytest.raises(GrabacionInvalida, match="línea 2"):
        leer_grabaciones(ruta)


def test_grabaciones_anexar_hace_fsync(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    sincronizados: list[int] = []
    real = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: (sincronizados.append(fd), real(fd))[1])
    anexar_grabacion(tmp_path / "grabaciones.jsonl", PRIMERA)
    assert len(sincronizados) == 1

