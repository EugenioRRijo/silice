"""La revisión de sentido (B) en el peldaño 1 (F11 del diseño del peldaño 3): un libro del banco de
DESARROLLO, `LIB-01`, y como mucho 2 peticiones (el turno 1 y, si el revisor lo pide, el de
corrección), después de A.

El `.xlsx` no se versiona (`scripts/meta_datos.py`, D4) y no sale idéntico byte a byte, así que el
peldaño lo genera en su carpeta (fuera del repositorio) y exige que su vista, leída del `.xlsx`
con el lector del producto, sea la versionada en `tests/fixtures/sentido/LIB-01.json`: es lo que
se envía. Sin red, con el Google falso del peldaño 3 y un reloj de mentira.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from scripts.medicion_ia import peldano_1
from scripts.medicion_ia.banco_sentido import cargar_banco
from tests.fixtures.peldano_3_falso import CLAVE, Almacen, Google, Reloj, http

RAIZ = Path(__file__).resolve().parents[2]
VISTAS = RAIZ / "tests" / "fixtures" / "sentido"


def _correr(carpeta: Path, google: Google, reloj: Reloj) -> int:
    return peldano_1.main(
        ["correr", "--carpeta", str(carpeta)],
        almacen=Almacen(),
        abrir=google,
        reloj=reloj,
        esperar=lambda s: setattr(reloj, "ahora", reloj.ahora + max(s, 0.0)),
    )


def _fila_de_lib_01() -> int:
    return cargar_banco(VISTAS).libros["LIB-01"][0].fila


def _archivos(carpeta: Path) -> str:
    return "".join(
        a.read_bytes().decode("utf-8", errors="replace")
        for a in carpeta.rglob("*")
        if a.is_file() and a.suffix != ".xlsx"
    )


def test_la_orden_envia_a_y_despues_b_con_el_libro_de_desarrollo(tmp_path: Path, capsys):
    reloj = Reloj()
    google = Google(reloj)
    assert _correr(tmp_path / "corrida", google, reloj) == 0
    assert google.de("A") == [("A", 1)] * len(peldano_1.RUTAS)
    assert google.de("B") == [("B", 1)]
    assert [c for c, _ in google.pedidos] == ["A", "A", "A", "B"]  # A primero
    informe = (tmp_path / "corrida" / peldano_1.INFORME).read_text(encoding="utf-8")
    assert "## Revisión de sentido (B)" in informe
    assert "LIB-01" in informe
    assert "terminar_revision" in informe
    assert "LIB-01, turno 1" in capsys.readouterr().out


def test_con_el_turno_de_correccion_b_usa_como_mucho_dos_peticiones(tmp_path: Path):
    reloj = Reloj()
    google = Google(reloj, fila=_fila_de_lib_01(), turno_2=True)
    assert _correr(tmp_path / "corrida", google, reloj) == 0
    assert google.de("B") == [("B", 1), ("B", 2)]
    assert len(google.pedidos) == peldano_1.MAXIMO_DE_ENVIOS + peldano_1.MAXIMO_DE_B == 5
    informe = (tmp_path / "corrida" / peldano_1.INFORME).read_text(encoding="utf-8")
    assert "LIB-01, turno 2" in informe


def test_si_a_no_termina_b_no_sale(tmp_path: Path, capsys):
    reloj = Reloj()
    google = Google(reloj, {n: http(503) for n in range(1, 10)})
    assert _correr(tmp_path / "corrida", google, reloj) != 0
    assert google.de("B") == []
    assert len(google.pedidos) == peldano_1.MAXIMO_DE_ENVIOS
    informe = (tmp_path / "corrida" / peldano_1.INFORME).read_text(encoding="utf-8")
    assert "B espera a que A termine" in informe


def test_un_libro_con_otra_vista_que_la_versionada_no_se_envia(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    otras = tmp_path / "vistas"
    shutil.copytree(VISTAS, otras)
    vista = json.loads((otras / "LIB-01.json").read_text(encoding="utf-8"))
    vista["partidas"][0]["descripcion"] += " (cambiada)"
    (otras / "LIB-01.json").write_text(json.dumps(vista), encoding="utf-8")
    monkeypatch.setattr(peldano_1, "VISTAS_DE_B", otras)
    reloj = Reloj()
    google = Google(reloj)
    assert _correr(tmp_path / "corrida", google, reloj) == 2
    assert google.pedidos == []  # tampoco A: se comprueba antes de enviar nada
    assert "no es el del banco de desarrollo" in capsys.readouterr().out


def test_el_banco_de_b_se_genera_en_la_carpeta_de_la_corrida(tmp_path: Path):
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, Google(reloj), reloj) == 0
    assert (carpeta / peldano_1.BANCO_B / "LIB-01.xlsx").is_file()


def _por_minuto() -> dict:
    return {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
            {"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "41s"}]}}  # fmt: skip


def test_los_reintentos_de_a_no_gastan_los_turnos_de_b(tmp_path: Path):
    """La primera vez A se gasta su cupo con un reintento y B no sale; la segunda, A termina y B
    conserva sus dos turnos."""
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    primera = Google(reloj, {1: http(503)})
    assert _correr(carpeta, primera, reloj) != 0
    assert len(primera.de("A")) == peldano_1.MAXIMO_DE_ENVIOS
    assert primera.de("B") == []
    reloj.ahora += 3600
    segunda = Google(reloj, fila=_fila_de_lib_01(), turno_2=True)
    assert _correr(carpeta, segunda, reloj) == 0
    assert segunda.de("B") == [("B", 1), ("B", 2)]


def test_reanudar_no_reenvia_ni_a_ni_b(tmp_path: Path):
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    primera = Google(reloj, {4: http(429, _por_minuto())})  # A responde; B, turno 1: 429
    assert _correr(carpeta, primera, reloj) != 0
    assert primera.de("B") == [("B", 1)]
    reloj.ahora += 3600
    segunda = Google(reloj)
    assert _correr(carpeta, segunda, reloj) == 0
    assert segunda.pedidos == [("B", 1)]  # A ya está grabada
    tercera = Google(reloj)
    assert _correr(carpeta, tercera, reloj) == 0
    assert tercera.pedidos == []


def test_la_clave_no_sale_en_los_archivos_ni_en_la_pantalla_con_b(tmp_path: Path, capsys):
    reloj = Reloj()
    google = Google(reloj, fila=_fila_de_lib_01(), turno_2=True)
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, google, reloj) == 0
    texto = _archivos(carpeta) + capsys.readouterr().out
    assert CLAVE not in texto
    assert "QZXW" not in texto


def _cambiar_por_lib_02(banco: Path) -> None:
    """Pone en el lugar de LIB-01 el `.xlsx` de LIB-02, del mismo banco: otro libro ficticio."""
    (banco / "LIB-01.xlsx").write_bytes((banco / "LIB-02.xlsx").read_bytes())


def test_m1_un_xlsx_cambiado_justo_antes_de_cargarlo_no_sale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    """La vista se compara sobre los bytes que salen, no sobre otra lectura del disco (M1 de la
    revisión de seguridad de F11): el archivo se cambia entre la comprobación y la carga."""
    original = peldano_1.manifiesto_de_b

    def cambia_y_sella(banco: Path, *argumentos, **nombrados):
        _cambiar_por_lib_02(Path(banco))
        return original(banco, *argumentos, **nombrados)

    monkeypatch.setattr(peldano_1, "manifiesto_de_b", cambia_y_sella)
    reloj = Reloj()
    google = Google(reloj)
    assert _correr(tmp_path / "corrida", google, reloj) == 2
    assert google.pedidos == []
    assert "no es el del banco de desarrollo" in capsys.readouterr().out


def test_t1_al_reanudar_con_el_xlsx_cambiado_no_sale_nada(tmp_path: Path, capsys):
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    primera = Google(reloj, {4: http(429, _por_minuto())})
    assert _correr(carpeta, primera, reloj) != 0
    _cambiar_por_lib_02(carpeta / peldano_1.BANCO_B)
    reloj.ahora += 3600
    segunda = Google(reloj)
    assert _correr(carpeta, segunda, reloj) == 2
    assert segunda.pedidos == []
    assert "no es el del banco de desarrollo" in capsys.readouterr().out


def test_m2_un_400_en_b_queda_en_el_informe_como_error_de_b(tmp_path: Path, capsys):
    """Si Google rechaza un parámetro de B, el informe lo dice (M2): no «B todavía no se envió»."""
    reloj = Reloj()
    mensaje = "Invalid JSON payload: unknown name parametersJsonSchema"
    cuerpo = {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": mensaje}}
    google = Google(reloj, {4: http(400, cuerpo)})
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, google, reloj) == 1
    assert google.de("B") == [("B", 1)]
    informe = (carpeta / peldano_1.INFORME).read_text(encoding="utf-8")
    assert "B espera a que A termine" not in informe
    assert "### LIB-01, turno 1" in informe
    assert "parametersJsonSchema" in informe
    assert "LIB-01, turno 1" in capsys.readouterr().out


def test_t4_la_clave_que_google_repite_en_un_error_de_b_no_sale(tmp_path: Path, capsys):
    reloj = Reloj()
    cuerpo = {"error": {"code": 400, "message": f"API key {CLAVE} no vale para esta herramienta"}}
    google = Google(reloj, {4: http(400, cuerpo)})
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, google, reloj) == 1
    texto = _archivos(carpeta) + capsys.readouterr().out
    assert CLAVE not in texto
    assert "QZXW" not in texto


@pytest.mark.parametrize(
    "respuesta",
    [
        {},
        {"candidates": None},
        {"candidates": [None]},
        {"candidates": [{"content": {"parts": [{"functionCall": "no es un objeto"}]}}]},
        {"candidates": [{"content": {"parts": [{"functionCall": {"name": 7}}]}}]},
        {"candidates": [{"content": {"parts": "no es una lista"}}]},
    ],
)
def test_b3_las_llamadas_de_una_respuesta_mal_formada_no_rompen_el_informe(respuesta):
    assert peldano_1._llamadas(respuesta) == "ninguna"
