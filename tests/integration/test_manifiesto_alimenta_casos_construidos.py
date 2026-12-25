"""El manifiesto de A y `CasoConstruido.cargar` usan UNA sola huella por archivo (T11, corrección).

El revisor de T11 halló que el manifiesto calculaba la huella con los finales LF normalizados
(`huella_lf`) y `CasoConstruido` con los bytes tal cual (`huella_de`): juntos rechazaban todo PNG
(su firma lleva `0D 0A`) y todo `.txt` con CRLF. La regla única: bytes tal cual para PDF, PNG y JPEG
y LF normalizado solo para `.txt`.

Oráculo: un banco construido a mano en `tmp_path`, con un PNG real (la firma de ocho bytes
`89 50 4E 47 0D 0A 1A 0A` más un `IHDR` y un `IEND` válidos), un PDF con relleno `\\r\\n` y
un `.txt` con CRLF; la prueba pasa `manifiesto_de_a(banco)["casos"]` a `CasoConstruido.cargar`.
"""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from pathlib import Path

import pytest

from asistente.cotizaciones.casos_construidos import BancoSellado, CasoConstruido, CasoInvalido
from scripts.medicion_ia.manifiesto import ARCHIVOS_DE_A, manifiesto_de_a


def _trozo(tipo: bytes, datos: bytes) -> bytes:
    cuerpo = tipo + datos
    return struct.pack(">I", len(datos)) + cuerpo + struct.pack(">I", zlib.crc32(cuerpo))


def _png() -> bytes:
    """Un PNG real de 1x1: su firma lleva `0D 0A`, el CRLF que `huella_lf` convertía en LF."""
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00")
    trozos = _trozo(b"IHDR", ihdr) + _trozo(b"IDAT", idat) + _trozo(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + trozos


@pytest.fixture
def banco(tmp_path: Path) -> Path:
    carpeta = tmp_path / "banco"
    carpeta.mkdir()
    (carpeta / "COT-1.png").write_bytes(_png())
    (carpeta / "COT-2.pdf").write_bytes(b"%PDF-1.4\r\nrelleno\r\n%%EOF\r\n")
    (carpeta / "COT-3.txt").write_bytes(b"linea uno\r\nlinea dos\r\n")
    (carpeta / "verdad.json").write_bytes(b'{"lineas": []}\n')
    indice = {
        "semilla": 1,
        "cotizaciones": [
            {"id": "COT-1", "formato": "imagen", "archivo": "COT-1.png", "verdad": "verdad.json"},
            {"id": "COT-2", "formato": "pdf", "archivo": "COT-2.pdf", "verdad": "verdad.json"},
            {"id": "COT-3", "formato": "texto", "archivo": "COT-3.txt", "verdad": "verdad.json"},
        ],
    }
    (carpeta / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    return carpeta


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    """Un repositorio de mentira con cada archivo que sella el manifiesto de A: la lista sale del
    propio manifiesto (`ARCHIVOS_DE_A`), para que no vuelva a quedarse atrás (F2 del peldaño 3
    sumó el adaptador)."""
    carpeta = tmp_path / "repo"
    for relativa in ARCHIVOS_DE_A:
        destino = carpeta / relativa
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x\n")
    return carpeta


def _sellado(banco: Path, manifiesto: dict[str, object]) -> BancoSellado:
    """El banco abierto con el manifiesto de `manifiesto_de_a` y su propio `sha256` como sello:
    la huella del manifiesto y la que comprueba `BancoSellado` son una sola regla."""
    return BancoSellado.abrir(banco, manifiesto, str(manifiesto["sha256"]))


@pytest.mark.parametrize("archivo", ["COT-1.png", "COT-2.pdf", "COT-3.txt"])
def test_cada_caso_del_manifiesto_se_carga(banco: Path, raiz: Path, archivo: str):
    manifiesto = manifiesto_de_a(
        banco, None, modelo="m", razonamiento="low", temperatura=0, raiz=raiz
    )
    caso = CasoConstruido.cargar(banco / archivo, banco=_sellado(banco, manifiesto))
    assert caso.sha256 == manifiesto["casos"][archivo]


def test_un_png_se_sigue_rechazando_si_cambia_un_solo_byte(banco: Path, raiz: Path):
    manifiesto = manifiesto_de_a(
        banco, None, modelo="m", razonamiento="low", temperatura=0, raiz=raiz
    )
    (banco / "COT-1.png").write_bytes(_png() + b"\x00")
    with pytest.raises(CasoInvalido, match="huella"):
        CasoConstruido.cargar(banco / "COT-1.png", banco=_sellado(banco, manifiesto))


def test_la_huella_es_la_de_los_bytes_salvo_en_el_txt_que_va_con_lf(banco: Path, raiz: Path):
    manifiesto = manifiesto_de_a(
        banco, None, modelo="m", razonamiento="low", temperatura=0, raiz=raiz
    )

    def sha(datos: bytes) -> str:
        return hashlib.sha256(datos).hexdigest()

    assert manifiesto["casos"] == {
        "COT-1.png": sha(_png()),  # PNG y PDF: los bytes tal cual
        "COT-2.pdf": sha(b"%PDF-1.4\r\nrelleno\r\n%%EOF\r\n"),
        "COT-3.txt": sha(b"linea uno\nlinea dos\n"),  # el .txt: con LF, igual en Windows y Linux
    }
