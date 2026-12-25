"""El manifiesto de la medición de A: la lista única del diseño de la corrida (§4; protocolo §3.6;
RF-232; T11).

Lleva el SHA-256 del banco, de la clave (la verdad), de la línea base, de las instrucciones, del
validador (`asistente/cotizaciones/validacion.py` y `aplicacion/cifras.py`), de las grabaciones y de
`asistente/precios_ia.json`, más el modelo exacto, el nivel de razonamiento y la temperatura.

Los oráculos: un «repositorio» de mentira en `tmp_path` con contenidos conocidos. El SHA-256 de
«abc» es el vector de FIPS 180-2 (`ba7816bf…15ad`) y el de la lista de archivos es el de las líneas
«nombre:huella» ordenadas, calculado en la prueba con `hashlib` (no con el código bajo prueba).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA
from scripts.medicion_ia.manifiesto import manifiesto_de_a

FIPS_ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
BANCO_REAL = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"
RAIZ_REAL = Path(__file__).resolve().parents[2]


def _sha(texto: str | bytes) -> str:
    return hashlib.sha256(texto.encode("utf-8") if isinstance(texto, str) else texto).hexdigest()


ARCHIVOS_DEL_REPO = {
    "scripts/medicion_ia/linea_base_cotizaciones.py": "abc",
    "asistente/cotizaciones/instrucciones.txt": "instrucciones al modelo\n",
    "asistente/cotizaciones/validacion.py": "validador\n",
    "aplicacion/cifras.py": "cifras\n",
    "asistente/precios_ia.json": '{"modelos": {}}\n',
    # F2 del peldaño 3: lo que arma el cuerpo que sale, como en B (G9)
    "asistente/proveedores/gemini.py": "adaptador\n",
    "asistente/cotizaciones/guarda_de_casos.py": "guarda\n",
    "asistente/cotizaciones/servicio.py": "servicio de lectura\n",
    # R1 (revisión de #252 y #253): desde 963cdbae arma el esquema que sale (los topes, a la
    # `description`)
    "asistente/esquema_gemini.py": "esquema de gemini\n",
    # Desde el ensayo del 2026-12-25 la medición trata un PDF como el producto: si trae su texto,
    # sale ese texto. Quién elige (la entrada) y quién lo saca (el lector de PDF) van en el sello.
    "asistente/cotizaciones/entrada.py": "entrada del producto\n",
    "adapters/hoja_empresa/pdf.py": "lector de pdf\n",
}
ADAPTADOR_DE_A = (
    "asistente/proveedores/gemini.py",
    "asistente/cotizaciones/guarda_de_casos.py",
    "asistente/cotizaciones/servicio.py",
    "asistente/esquema_gemini.py",
    "asistente/cotizaciones/entrada.py",
    "adapters/hoja_empresa/pdf.py",
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    raiz = tmp_path / "repo"
    for relativa, contenido in ARCHIVOS_DEL_REPO.items():
        destino = raiz / relativa
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido.encode("utf-8"))
    return raiz


@pytest.fixture
def banco(tmp_path: Path) -> Path:
    carpeta = tmp_path / "banco"
    carpeta.mkdir()
    (carpeta / "COT-A.txt").write_bytes(b"cotizacion A\n")
    (carpeta / "COT-B.txt").write_bytes(b"cotizacion B\n")
    (carpeta / "COT-A.json").write_bytes(b'{"lineas": ["a"]}\n')
    (carpeta / "COT-B.json").write_bytes(b'{"lineas": ["b"]}\n')
    indice = {
        "semilla": 1,
        "cotizaciones": [
            {"id": "COT-A", "formato": "texto", "archivo": "COT-A.txt", "verdad": "COT-A.json"},
            {"id": "COT-B", "formato": "texto", "archivo": "COT-B.txt", "verdad": "COT-B.json"},
            # Un PDF que el banco de desarrollo no versiona: no está en el disco.
            {"id": "COT-C", "formato": "pdf", "archivo": "COT-C.pdf", "verdad": "COT-A.json"},
        ],
    }
    (carpeta / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    return carpeta


def _manifiesto(banco: Path, repo: Path, grabaciones: Path | None = None, **extra):
    datos = {
        "modelo": "gemini-helium",
        "razonamiento": "low",
        "temperatura": 0,
        "raiz": repo,
        **extra,
    }
    return manifiesto_de_a(banco, grabaciones, **datos)


def test_trae_cada_elemento_de_la_lista_unica_con_su_huella(
    banco: Path, repo: Path, tmp_path: Path
):
    grabaciones = tmp_path / "corrida" / "grabaciones.jsonl"
    grabaciones.parent.mkdir()
    grabaciones.write_bytes(b"linea 1\r\nlinea 2\r\n")  # con CRLF: la huella es la del texto con LF

    m = _manifiesto(banco, repo, grabaciones.parent / "grabaciones.jsonl")

    assert (m["modelo"], m["razonamiento"], m["temperatura"]) == ("gemini-helium", "low", 0)
    assert m["sha256_linea_base"] == FIPS_ABC
    assert m["sha256_instrucciones"] == _sha("instrucciones al modelo\n")
    assert m["sha256_validador"] == {
        "asistente/cotizaciones/validacion.py": _sha("validador\n"),
        "aplicacion/cifras.py": _sha("cifras\n"),
    }
    assert m["sha256_precios"] == _sha('{"modelos": {}}\n')
    assert m["sha256_grabaciones"] == _sha("linea 1\nlinea 2\n")
    assert m["sha256_indice"] == _sha((banco / "indice.json").read_bytes())


def test_el_banco_y_la_clave_son_la_huella_de_la_lista_de_sus_archivos(banco: Path, repo: Path):
    m = _manifiesto(banco, repo)
    texto_a, texto_b = "cotizacion A\n", "cotizacion B\n"
    verdad_a, verdad_b = '{"lineas": ["a"]}\n', '{"lineas": ["b"]}\n'
    cotizaciones = f"COT-A.txt:{_sha(texto_a)}\nCOT-B.txt:{_sha(texto_b)}"
    verdad = f"COT-A.json:{_sha(verdad_a)}\nCOT-B.json:{_sha(verdad_b)}"
    assert m["sha256_banco"] == _sha(cotizaciones)
    assert m["sha256_clave"] == _sha(verdad)
    # La huella de cada cotización, para `CasoConstruido.cargar`.
    assert m["casos"] == {
        "COT-A.txt": _sha("cotizacion A\n"),
        "COT-B.txt": _sha("cotizacion B\n"),
    }
    assert m["archivos_que_faltan"] == ["COT-C.pdf"]


def test_sin_grabaciones_todavia_la_huella_es_nula_y_lo_dice(banco: Path, repo: Path):
    m = _manifiesto(banco, repo)
    assert m["sha256_grabaciones"] is None


def test_el_sha256_global_es_el_del_resto_en_forma_canonica(banco: Path, repo: Path):
    m = _manifiesto(banco, repo)
    contenido = {k: v for k, v in m.items() if k != "sha256"}
    canonico = json.dumps(contenido, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert m["sha256"] == _sha(canonico)


def test_dos_veces_da_lo_mismo(banco: Path, repo: Path):
    assert _manifiesto(banco, repo) == _manifiesto(banco, repo)


@pytest.mark.parametrize(
    ("que", "clave_que_cambia"),
    [
        ("scripts/medicion_ia/linea_base_cotizaciones.py", "sha256_linea_base"),
        ("asistente/cotizaciones/instrucciones.txt", "sha256_instrucciones"),
        ("asistente/cotizaciones/validacion.py", "sha256_validador"),
        ("aplicacion/cifras.py", "sha256_validador"),
        ("asistente/precios_ia.json", "sha256_precios"),
        ("asistente/proveedores/gemini.py", "sha256_adaptador"),
        ("asistente/cotizaciones/guarda_de_casos.py", "sha256_adaptador"),
        ("asistente/cotizaciones/servicio.py", "sha256_adaptador"),
        ("asistente/esquema_gemini.py", "sha256_adaptador"),
        ("asistente/cotizaciones/entrada.py", "sha256_adaptador"),
        ("adapters/hoja_empresa/pdf.py", "sha256_adaptador"),
    ],
)
def test_cambiar_un_archivo_del_repositorio_cambia_su_huella_y_el_global(
    banco: Path, repo: Path, que: str, clave_que_cambia: str
):
    antes = _manifiesto(banco, repo)
    (repo / que).write_bytes(b"otra cosa\n")
    despues = _manifiesto(banco, repo)
    cambiaron = {k for k in antes if antes[k] != despues[k]}
    assert cambiaron == {clave_que_cambia, "sha256"}


@pytest.mark.parametrize(
    ("archivo", "claves"),
    [
        ("COT-A.txt", {"sha256_banco", "casos"}),
        ("COT-A.json", {"sha256_clave"}),
        ("indice.json", {"sha256_indice"}),
    ],
)
def test_cambiar_un_archivo_del_banco_cambia_lo_suyo_y_el_global(
    banco: Path, repo: Path, archivo: str, claves: set[str]
):
    antes = _manifiesto(banco, repo)
    if archivo == "indice.json":
        datos = json.loads((banco / archivo).read_text(encoding="utf-8"))
        datos["semilla"] = 2
        (banco / archivo).write_text(json.dumps(datos), encoding="utf-8")
    else:
        (banco / archivo).write_bytes(b"cambiado\n")
    despues = _manifiesto(banco, repo)
    cambiaron = {k for k in antes if antes[k] != despues[k]}
    assert cambiaron == claves | {"sha256"}


def test_cambiar_el_modelo_el_razonamiento_o_la_temperatura_cambia_el_global(
    banco: Path, repo: Path
):
    base = _manifiesto(banco, repo)
    for cambio in ({"modelo": "otro"}, {"razonamiento": "high"}, {"temperatura": 1}):
        otro = _manifiesto(banco, repo, **cambio)
        assert otro["sha256"] != base["sha256"], cambio


def test_cambiar_las_grabaciones_cambia_su_huella(banco: Path, repo: Path, tmp_path: Path):
    ruta = tmp_path / "grabaciones.jsonl"
    ruta.write_bytes(b"uno\n")
    antes = _manifiesto(banco, repo, ruta)
    ruta.write_bytes(b"uno\ndos\n")
    despues = _manifiesto(banco, repo, ruta)
    assert antes["sha256_grabaciones"] != despues["sha256_grabaciones"]
    assert antes["sha256"] != despues["sha256"]


def test_con_el_repositorio_real_las_huellas_son_las_de_sus_archivos():
    m = manifiesto_de_a(
        BANCO_REAL, None, modelo="m", razonamiento="low", temperatura=0, raiz=RAIZ_REAL
    )
    instrucciones = (RAIZ_REAL / "asistente" / "cotizaciones" / "instrucciones.txt").read_bytes()
    assert m["sha256_instrucciones"] == _sha(instrucciones.replace(b"\r\n", b"\n"))
    assert set(m["sha256_validador"]) == {
        "asistente/cotizaciones/validacion.py",
        "aplicacion/cifras.py",
    }
    assert len(m["casos"]) == 36  # las 36 cotizaciones en texto; los PDF y las PNG no se versionan
    assert set(m["sha256_adaptador"]) == set(ADAPTADOR_DE_A)


def test_f2_lleva_el_adaptador_y_el_esquema_de_la_herramienta_de_lectura(banco: Path, repo: Path):
    """F2 del peldaño 3: como el de B (G6 y G9), el de A sella lo que arma el cuerpo que sale
    (el adaptador, la guarda de D2 y el servicio de lectura) y el esquema que recibe el modelo."""
    m = _manifiesto(banco, repo)
    assert m["sha256_adaptador"] == {ruta: _sha(ARCHIVOS_DEL_REPO[ruta]) for ruta in ADAPTADOR_DE_A}
    herramientas = json.dumps(
        [
            {
                "descripcion": HERRAMIENTA_DE_LECTURA.descripcion,
                "esquema": dict(HERRAMIENTA_DE_LECTURA.esquema),
                "nombre": HERRAMIENTA_DE_LECTURA.nombre,
            }
        ],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    assert m["sha256_herramientas"] == _sha(herramientas)
