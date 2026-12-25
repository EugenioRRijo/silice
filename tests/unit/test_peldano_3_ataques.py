"""Ataques locales a la orden del peldaño 3, de la revisión de seguridad del lote 1 (S1 a S5).

Cada prueba reproduce un ataque o un accidente y comprueba que ahora se niega o se recupera. Sin
red: además del `abrir` falso, un guardia corta toda conexión que no sea al propio equipo.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts.medicion_ia import peldano_3
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit, tanda_actual
from tests.fixtures.peldano_3_falso import (
    CLAVE,
    DIA,
    GIT,
    INICIO,
    Google,
    Reloj,
    archivos,
    banco_b_generado,
    http,
    orden,
    sellar,
    sin_la_clave,
)
from tests.fixtures.tanda_de_evaluacion import (
    banco_a_de_evaluacion,
    banco_b_de_evaluacion,
    escribir_huellas,
)

MARCADOR = "DATO-REAL-DE-LA-EMPRESA-XYZ"


@pytest.fixture(scope="module")
def generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return banco_b_generado(tmp_path_factory)


@pytest.fixture(autouse=True)
def _sin_red(monkeypatch: pytest.MonkeyPatch) -> None:
    real = socket.socket.connect

    def conectar(self: socket.socket, direccion: Any) -> None:
        host = direccion[0] if isinstance(direccion, tuple) else direccion
        if host not in ("127.0.0.1", "::1", "localhost"):
            raise OSError(f"red bloqueada: {direccion!r}")
        return real(self, direccion)

    monkeypatch.setattr(socket.socket, "connect", conectar)


def _sellar_con(carpeta: Path, a: Path, b: Path, tmp_path: Path) -> int:
    return peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(escribir_huellas(a, tmp_path / "ha.txt")),
         "--huellas-b", str(escribir_huellas(b, tmp_path / "hb.txt"))],
        git=lambda: GIT, entorno={},
    )  # fmt: skip


def test_s1_una_tanda_reescrita_de_forma_coherente_no_envia_el_otro_banco(tmp_path, generado):
    carpeta = sellar(tmp_path, generado)
    otro = tmp_path / "otro" / "cotizaciones"
    banco_a_de_evaluacion(otro, cotizaciones=1)
    caso = next(otro.glob("COT-*.txt"))
    caso.write_text(caso.read_text(encoding="utf-8") + f"\n{MARCADOR}\n", encoding="utf-8")
    vieja = json.loads((carpeta / TANDA).read_text(encoding="utf-8"))
    nueva = tanda_actual(otro, Path(vieja["banco_b"]), GIT.commit, raiz=peldano_3.RAIZ)
    (carpeta / TANDA).unlink()
    (carpeta / TANDA).write_text(nueva.a_json(), encoding="utf-8")
    reloj = Reloj()
    google = Google(reloj)
    assert orden("correr", carpeta, reloj, google) == 2  # con los sellos del acta
    assert google.pedidos == []
    assert MARCADOR not in "".join(google.cuerpos)


def test_s1_no_se_vuelve_a_sellar_una_carpeta_que_ya_envio(tmp_path, generado, capsys):
    carpeta = sellar(tmp_path, generado)
    reloj = Reloj()
    assert orden("correr", carpeta, reloj, Google(reloj)) == 0
    (carpeta / TANDA).unlink()
    a2 = banco_a_de_evaluacion(tmp_path / "n2" / "cotizaciones", cotizaciones=2)
    assert _sellar_con(carpeta, a2, tmp_path / "nicolaz" / "sentido", tmp_path) == 2
    assert not (carpeta / TANDA).exists()
    assert "ya envió" in capsys.readouterr().out


def test_s2_los_cambios_sin_commit_detienen_correr(tmp_path, generado):
    carpeta = sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj)
    sucio = EstadoDeGit(GIT.commit, (" M asistente/cotizaciones/casos_construidos.py",))
    assert orden("correr", carpeta, reloj, google, git=lambda: sucio) == 2
    assert google.pedidos == []


def test_un_archivo_anadido_despues_del_sello_no_se_envia(tmp_path, generado):
    carpeta = sellar(tmp_path, generado)
    (tmp_path / "nicolaz" / "cotizaciones" / "COT-999.txt").write_text("extra", encoding="utf-8")
    reloj = Reloj()
    google = Google(reloj)
    assert orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []


def test_el_bloqueo_de_excel_se_nombra_y_no_se_envia(tmp_path, generado, capsys):
    carpeta = sellar(tmp_path, generado)
    (tmp_path / "nicolaz" / "sentido" / "~$LIB-01.xlsx").write_bytes(b"\x00" * 165)
    reloj = Reloj()
    google = Google(reloj)
    assert orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "sobra «~$LIB-01.xlsx»" in capsys.readouterr().out


def test_s5_un_indice_con_una_ruta_fuera_del_banco_no_se_sella(tmp_path, generado, capsys):
    a = banco_a_de_evaluacion(tmp_path / "nicolaz" / "cotizaciones", cotizaciones=1)
    b = banco_b_de_evaluacion(generado, tmp_path / "nicolaz" / "sentido")
    shutil.copy(next(a.glob("COT-*.txt")), tmp_path / "fuera.txt")
    indice = json.loads((a / "indice.json").read_text(encoding="utf-8"))
    indice["cotizaciones"][0]["archivo"] = "../../fuera.txt"
    (a / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    carpeta = tmp_path / "corrida"
    assert _sellar_con(carpeta, a, b, tmp_path) == 2
    assert not (carpeta / TANDA).exists()
    assert "No se selló nada" in capsys.readouterr().out


def _enlazar_carpeta(enlace: Path, destino: Path) -> None:
    """Un enlace de carpeta de verdad: junction en Windows (no pide privilegios, a diferencia del
    enlace simbólico a un archivo) y simbólico en el resto. El mismo de
    `test_aplicacion_hoja_plano_topes.py`."""
    if os.name == "nt":
        hecho = subprocess.run(  # noqa: S603
            ["cmd", "/c", "mklink", "/J", str(enlace), str(destino)],  # noqa: S607
            capture_output=True,
            check=False,
        )
        assert hecho.returncode == 0, hecho.stdout
    else:
        enlace.symlink_to(destino, target_is_directory=True)


def test_s5_un_enlace_hacia_fuera_del_banco_no_se_sella(tmp_path, generado, capsys):
    """Una carpeta del banco que es un enlace a otra fuera de él: el caso se resuelve fuera y no se
    sella. Antes era un enlace simbólico a un archivo, que Windows no deja crear sin privilegios, y
    la prueba se omitía (la CI falla con cualquier omitida)."""
    a = banco_a_de_evaluacion(tmp_path / "nicolaz" / "cotizaciones", cotizaciones=1)
    b = banco_b_de_evaluacion(generado, tmp_path / "nicolaz" / "sentido")
    real = next(a.glob("COT-*.txt"))
    fuera = tmp_path / "fuera"
    fuera.mkdir()
    shutil.move(real, fuera / real.name)
    _enlazar_carpeta(a / "enlace", fuera)
    indice = json.loads((a / "indice.json").read_text(encoding="utf-8"))
    indice["cotizaciones"][0]["archivo"] = f"enlace/{real.name}"
    (a / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    carpeta = tmp_path / "corrida"
    assert _sellar_con(carpeta, a, b, tmp_path) == 2
    assert not (carpeta / TANDA).exists()
    salida = capsys.readouterr().out
    assert "No se selló nada" in salida
    assert f"«enlace/{real.name}» queda fuera del banco" in salida


@pytest.mark.parametrize("donde", ["carpeta-en-el-banco", "banco-en-la-carpeta"])
def test_s5_la_carpeta_y_los_bancos_no_se_contienen(tmp_path, generado, donde, capsys):
    if donde == "carpeta-en-el-banco":
        a = banco_a_de_evaluacion(tmp_path / "nicolaz" / "cotizaciones", cotizaciones=1)
        carpeta = a / "corrida"
    else:
        carpeta = tmp_path / "corrida"
        a = banco_a_de_evaluacion(carpeta / "cotizaciones", cotizaciones=1)
    b = banco_b_de_evaluacion(generado, tmp_path / "nicolaz" / "sentido")
    assert _sellar_con(carpeta, a, b, tmp_path) == 2
    assert not (carpeta / TANDA).exists()
    assert "banco" in capsys.readouterr().out


def test_un_503_permanente_nunca_pasa_de_20_por_dia(tmp_path, generado):
    carpeta = sellar(tmp_path, generado, cotizaciones=9)  # 27 de A
    reloj = Reloj()
    google = Google(reloj, {n: http(503) for n in range(1, 500)})
    por_dia = []
    for dia in range(3):
        reloj.ahora = INICIO + dia * DIA + 60
        antes = len(google.pedidos)
        for _ in range(6):
            orden("correr", carpeta, reloj, google)
            reloj.ahora += 1800
        por_dia.append(len(google.pedidos) - antes)
    assert por_dia[0] == 20  # el primer día, el cupo
    assert all(n <= 20 for n in por_dia)


def test_s4_dos_carpetas_con_la_misma_clave_comparten_el_cupo(tmp_path, generado):
    registro = tmp_path / "registro-de-la-clave.txt"
    una = sellar(tmp_path / "uno", generado, cotizaciones=9)
    otra = sellar(tmp_path / "dos", generado, cotizaciones=9)
    reloj = Reloj()
    google = Google(reloj)
    assert orden("correr", una, reloj, google, registro=registro) == 1
    assert orden("correr", otra, reloj, google, registro=registro) == 1
    assert len(google.pedidos) == 20  # 20 en 24 horas con la misma clave, no 40


def test_la_clave_no_sale_aunque_google_la_ponga_en_cada_campo_del_error(
    tmp_path, generado, capsys
):
    carpeta = sellar(tmp_path, generado)
    reloj = Reloj()
    cuerpo = {"error": {"code": 400, "status": CLAVE, "message": f"x{CLAVE}y",
                        "details": [{"retryDelay": CLAVE, "violations": [{"quotaId": CLAVE}],
                                     "reason": CLAVE}]}}  # fmt: skip
    orden("correr", carpeta, reloj, Google(reloj, {1: http(400, cuerpo)}))
    salida = capsys.readouterr()
    sin_la_clave(salida.out + salida.err)
    sin_la_clave(archivos(carpeta))


class Corte(BaseException):
    """Un Ctrl+C o un apagón a mitad de un envío."""


def test_s3_un_corte_durante_b_se_reanuda_al_dia_siguiente(tmp_path, generado, capsys):
    carpeta = sellar(tmp_path, generado)  # 3 de A y 3 de B
    reloj = Reloj()
    google = Google(reloj, {5: Corte()})  # la 5.ª petición es la 2.ª de B
    with pytest.raises(Corte):
        orden("correr", carpeta, reloj, google)
    assert not (carpeta / "corrida.lock").exists()  # el conductor suelta el cerrojo al salir
    reloj.ahora = INICIO + DIA + 600
    assert orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[5:] == [("B", 1)] * 2  # la cortada (pudo llegar) y la que faltaba
    assert "desconocida" not in capsys.readouterr().out
