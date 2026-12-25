"""La orden del peldaño 3, la corrida oficial con Gemini en la capa gratuita (diseño del peldaño 3,
archivo c; pruebas 1 y 3 a 14): `scripts/medicion_ia/peldano_3.py`.

Lo corre Eugenio cada día, del 9 al 23 de enero, con su clave de la capa gratuita. Estas pruebas no
abren la red ni usan una clave real: el `abrir` de `TransporteHTTP` es falso (contesta como Gemini
a la lectura de cotizaciones y a la revisión de sentido), el almacén de claves es un diccionario,
el reloj es de mentira (la espera lo adelanta) y el estado de git se inyecta. Los bancos son de
mentira (`tests/fixtures/tanda_de_evaluacion.py`), en `tmp_path`.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path

import pytest

from adapters.hoja_empresa.guardia import ArchivoRechazado
from aplicacion.cifras import entero_con_miles
from asistente.cotizaciones import entrada
from asistente.proveedores.base import Uso
from asistente.proveedores.gemini import FICHAS_POR_MINUTO, MODELO
from scripts.medicion_ia import capa_gratuita, llevado, peldano_1, peldano_3
from scripts.medicion_ia.banco_sentido import cargar_banco
from scripts.medicion_ia.grabaciones import GRATIS, Grabacion, anexar_grabacion, leer_grabaciones
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit, leer_tanda
from tests.fixtures.entrega_de_nicolaz import pdf
from tests.fixtures.pdf_paginas import pdf_de_paginas
from tests.fixtures.peldano_3_falso import (
    ACTAS,
    CLAVE,
    DIA,
    GIT,
    INICIO,
    LECTURA,
    Almacen,
    Google,
    Reloj,
    banco_b_generado,
    respuesta_a,
    respuesta_b,
)
from tests.fixtures.peldano_3_falso import archivos as _archivos
from tests.fixtures.peldano_3_falso import bancos as _bancos
from tests.fixtures.peldano_3_falso import fila_de as _fila
from tests.fixtures.peldano_3_falso import http as _http
from tests.fixtures.peldano_3_falso import orden as _orden
from tests.fixtures.peldano_3_falso import sellar as _sellar
from tests.fixtures.peldano_3_falso import sin_la_clave as _sin_la_clave
from tests.fixtures.tanda_de_evaluacion import escribir_huellas

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return banco_b_generado(tmp_path_factory)


# --- prueba 1: las mismas piezas que el peldaño 1 ------------------------------------------------


@pytest.mark.parametrize(
    "nombre", ["guardar_clave", "borrar_clave", "carpeta_de_la_corrida", "otra_corrida_abierta"]
)
def test_los_peldanos_1_y_3_usan_la_misma_funcion(nombre: str):
    assert getattr(peldano_3, nombre) is getattr(capa_gratuita, nombre)
    if hasattr(peldano_1, nombre) and nombre != "carpeta_de_la_corrida":
        assert getattr(peldano_3, nombre) is getattr(peldano_1, nombre)


def test_guardar_y_borrar_la_clave_usan_el_identificador_gratis(capsys):
    almacen = Almacen()
    almacen.datos.clear()
    assert peldano_3.main(["guardar-clave"], leer_clave=lambda _: CLAVE, almacen=almacen) == 0
    assert almacen.datos == {("silice-ia", GRATIS): CLAVE}
    assert peldano_3.main(["borrar-clave"], almacen=almacen) == 0
    assert almacen.datos == {}
    _sin_la_clave(capsys.readouterr().out)


# --- sellar ---------------------------------------------------------------------------------------


def test_sellar_imprime_los_dos_sellos_y_el_commit(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    tanda = json.loads((carpeta / TANDA).read_text(encoding="utf-8"))
    salida = capsys.readouterr().out
    assert tanda["manifiesto_a"]["sha256"] in salida
    assert tanda["manifiesto_b"]["sha256"] in salida
    assert GIT.commit in salida
    assert (carpeta / peldano_3.MARCA).is_file()


def test_un_segundo_sellar_sale_con_2_y_no_toca_la_tanda(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    antes = (carpeta / TANDA).read_bytes()
    a, b = tmp_path / "nicolaz" / "cotizaciones", tmp_path / "nicolaz" / "sentido"
    codigo = peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(tmp_path / "huellas-a.txt"),
         "--huellas-b", str(tmp_path / "huellas-b.txt")],
        git=lambda: EstadoDeGit("d" * 40, ()), entorno={},
    )  # fmt: skip
    assert codigo == 2
    assert "ya está sellada" in capsys.readouterr().out
    assert (carpeta / TANDA).read_bytes() == antes


# --- prueba 12: la carpeta ------------------------------------------------------------------------


def _sellar_en(
    carpeta: Path, tmp_path: Path, generado: Path, entorno: Mapping[str, str], **extra: object
) -> int:
    a, b = _bancos(tmp_path, generado, 1)
    return peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(escribir_huellas(a, tmp_path / "huellas-a.txt")),
         "--huellas-b", str(escribir_huellas(b, tmp_path / "huellas-b.txt"))],
        git=lambda: GIT, entorno=entorno, **extra,
    )  # fmt: skip


def test_la_carpeta_dentro_del_repositorio_se_niega(tmp_path: Path, generado: Path, capsys):
    """T9: con un repositorio de mentira en `tmp_path`, no el real."""
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    carpeta = repo / "corrida-del-peldano-3-de-prueba"
    assert _sellar_en(carpeta, tmp_path, generado, {}, raiz_repo=repo) == 2
    assert not carpeta.exists()
    assert "fuera" in capsys.readouterr().out


def test_la_carpeta_dentro_de_onedrive_se_niega(tmp_path: Path, generado: Path, capsys):
    nube = tmp_path / "OneDrive"
    assert _sellar_en(nube / "corrida", tmp_path, generado, {"OneDrive": str(nube)}) == 2
    assert not (nube / "corrida").exists()
    assert "OneDrive" in capsys.readouterr().out


@pytest.mark.parametrize("ajeno", ["otra-cosa.txt", "peldano-1.marca"])
def test_una_carpeta_ajena_o_del_peldano_1_se_niega(
    tmp_path: Path, generado: Path, ajeno: str, capsys
):
    carpeta = tmp_path / "corrida"
    carpeta.mkdir()
    (carpeta / ajeno).write_text("de otra cosa\n", encoding="utf-8")
    assert _sellar_en(carpeta, tmp_path, generado, {}) == 2
    assert not (carpeta / TANDA).exists()
    assert "no son de esta prueba" in capsys.readouterr().out


def test_correr_sin_tanda_sellada_no_envia_y_dice_que_se_selle(tmp_path: Path, capsys):
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", tmp_path / "vacia", reloj, google) == 2
    assert google.pedidos == []
    assert "sellar" in capsys.readouterr().out


# --- prueba 3: algo cambió desde el sello ---------------------------------------------------------


def test_correr_con_un_libro_cambiado_sale_con_2_sin_llamar_a_google(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    libro = tmp_path / "nicolaz" / "sentido" / "LIB-01.xlsx"
    libro.write_bytes(libro.read_bytes() + b"\0")
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "LIB-01.xlsx" in capsys.readouterr().out


def test_correr_con_otro_commit_sale_con_2_sin_llamar_a_google(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj)
    codigo = _orden("correr", carpeta, reloj, google, git=lambda: EstadoDeGit("e" * 40, ()))
    assert codigo == 2
    assert google.pedidos == []
    assert "commit" in capsys.readouterr().out


# --- prueba 4: una clave ajena --------------------------------------------------------------------


def test_con_una_grabacion_ajena_correr_se_niega(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    ajena = Grabacion("f" * 64, 1, Uso(), MODELO, GRATIS, respuesta_cruda={"ok": True})
    anexar_grabacion(carpeta / "grabaciones.jsonl", ajena)
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "ffffffffffff" in capsys.readouterr().out


# --- pruebas 5, 6 y 7: el cupo diario, A antes que B, el turno 2 después del 1 --------------------


def test_dia_1_salen_20_y_queda_en_pausa_dia_2_termina_a_y_empieza_b(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado, cotizaciones=9)  # 27 peticiones de A
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 1
    assert len(google.pedidos) == 20 and google.de("B") == []
    salida = capsys.readouterr().out
    assert "EN PAUSA" in salida
    assert datetime.fromtimestamp(INICIO + DIA).strftime("%d/%m/%Y") in salida  # la hora

    reloj.ahora = INICIO + DIA + 3600  # día 2
    assert _orden("correr", carpeta, reloj, google) == 0
    del_dia_2 = google.pedidos[20:]
    assert [c for c, _ in del_dia_2] == ["A"] * 7 + ["B"] * 3  # B empieza el mismo día
    assert "completa" in capsys.readouterr().out
    assert (carpeta / peldano_3.PROGRESO).is_file()


def test_correr_dos_veces_el_mismo_dia_no_envia_nada_nuevo(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado, cotizaciones=9)
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora += 3600
    assert _orden("correr", carpeta, reloj, google) == 1
    assert len(google.pedidos) == 20


def test_completa_no_vuelve_a_enviar(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 0
    enviados = len(google.pedidos)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == enviados


def test_b_nunca_antes_que_a_y_el_turno_2_despues_del_turno_1(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)  # 3 de A y 3 libros-repetición de B
    reloj = Reloj()
    google = Google(reloj, fila=_fila(generado), turno_2=True)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3 + [("B", 2)] * 3


# --- prueba 8: 429, 503 y como máximo una falla por día -------------------------------------------


def test_un_429_deja_la_corrida_en_pausa(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    cuota = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}}
    google = Google(reloj, {2: _http(429, cuota)})
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1), ("A", 1)]  # tras el 429 no sale ninguna más
    salida = capsys.readouterr().out
    assert "EN PAUSA" in salida and "Google pidió esperar" in salida


def test_un_503_se_repite_al_dia_siguiente_y_no_el_mismo_dia(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {2: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    # La que falló no se repite hoy, y B sigue sin esperarla (decisión del 2026-12-24)
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    reloj.ahora += 3600
    assert _orden("correr", carpeta, reloj, google) == 1
    assert len(google.pedidos) == 6  # como máximo una vez por día
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[6:] == [("A", 1)]


# --- la falla rápida se repite una vez por día hasta el 23 (decisión de Eugenio, 2026-12-24) ------
# «Las fallas rápidas de Google se repiten una vez por día hasta el final de la ventana, sin detener
# la corrida, y lo que no responda cuenta como fallida» (aprobado el 2026-12-24). Antes, la segunda
# falla en otro día detenía la corrida oficial sin cómo reanudarla.


def _dia(n: int) -> float:
    """La hora de la orden del día `n` de la ventana (0 es el 9 de enero; 14, el 23): cada día
    diez minutos más tarde, para que hayan pasado 24 horas de la falla de la víspera."""
    return INICIO + n * (DIA + 600)


def _medida(carpeta: Path) -> tuple[dict, dict, str]:
    (salida,) = (carpeta / "salida").iterdir()
    a, b = (
        json.loads((salida / f"medicion_{x}_ia.json").read_text(encoding="utf-8"))
        for x in ("cotizaciones", "sentido")
    )
    return a, b, (salida / "informe.md").read_text(encoding="utf-8")


def test_la_cotizacion_que_google_nunca_contesta_sale_cada_dia_y_al_final_cuenta_como_fallida(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)  # 3 peticiones de A y 3 de B
    reloj = Reloj()
    # Falla la 1.ª de A y, desde el segundo día, cada repetición (7.ª llamada en adelante)
    google = Google(reloj, {n: _http(503) for n in [1, *range(7, 40)]}, tardanzas={20: 3.5})
    for n in range(14):  # del 9 al 22 de enero
        reloj.ahora = _dia(n)
        capsys.readouterr()
        assert _orden("correr", carpeta, reloj, google) == 1
        salida = capsys.readouterr().out
        assert "EN PAUSA" in salida and "se detuvo" not in salida
        assert "1 petición tuvo una falla de Google y se repite sola desde el" in salida
        assert "dentro de 2 minutos" not in salida  # hoy ya no hay nada más que enviar
        assert _orden("medir", carpeta, reloj) == 2  # todavía puede contestar
    reloj.ahora = _dia(14)  # el 23, el último día
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3 + [("A", 1)] * 14
    reloj.ahora += 2 * DIA
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == 20  # cerrada: no sale más
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    assert (
        "- Peticiones que Google no había contestado al cerrar la ventana (cuentan como fallidas "
        "por falla del servicio): 1 de la lectura de cotizaciones y 0 de la revisión de sentido."
    ) in progreso

    assert _orden("medir", carpeta, reloj) == 0
    a, b, informe = _medida(carpeta)
    aparte = a["fallas_del_servicio"]
    assert (aparte["total"], sorted(aparte["por_corrida"])) == (1, [0, 0, 1])
    assert a["tope_de_tiempo"]["total"] == 0  # no se confunde con el tope de 90 s
    assert b["fallas_del_servicio"] == {"por_corrida": [0, 0, 0], "total": 0}
    casos = [c for x in a["corridas"] for c in x["cotizaciones"]]
    assert sorted((c["estado"], c["motivo"], c["pendiente"]) for c in casos) == [
        ("completa", "fin_del_modelo", False),
        ("completa", "fin_del_modelo", False),
        ("fallida", "error_de_proveedor", False),
    ]
    assert sorted(c["segundos"] for c in a["corridas"]) == [2.5, 2.5, 3.5]  # la última falla
    # La fallida cuenta en la cifra: todas sus líneas quedan omitidas en esa corrida
    (mala,) = [x for x in a["corridas"] if x["fallas_del_servicio"]]
    assert mala["fallas_del_servicio"] == ["COT-001"]
    assert mala["no_leidas"][0]["estado"] == "fallida"
    omitidas = mala["lineas_omitidas"]
    assert omitidas["cuenta"] == omitidas["total"] > 0
    assert "Google no las contestó por falla de su servicio (cuentan como fallidas): 1" in informe
    repetidas = informe.split("## Las fallas rápidas de Google\n\n")[1].split("\n\n")[0]
    assert re.fullmatch(
        r"- COT-001, corrida [123]: 15 fallas rápidas de Google \(la última, el 23/01/2027 a las "
        r"14:20\); no había contestado al cerrar la ventana y cuenta como fallida por falla del "
        r"servicio\.",
        repetidas,
    )


def test_la_que_contesta_tras_varios_dias_de_fallas_cuenta_por_su_respuesta(
    tmp_path: Path, generado: Path
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {n: _http(503) for n in (1, 7, 8)})
    for n in range(3):
        reloj.ahora = _dia(n)
        assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = _dia(3)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert _orden("medir", carpeta, reloj) == 0
    a, _, informe = _medida(carpeta)
    assert a["fallas_del_servicio"]["total"] == 0
    assert {c["estado"] for x in a["corridas"] for c in x["cotizaciones"]} == {"completa"}
    assert "3 fallas rápidas de Google (la última, el 11/01/2027 a las 12:20); " in informe
    assert "se repitió otro día cada vez." in informe


def test_en_b_un_turno_1_que_falla_no_frena_los_turnos_2_de_los_demas(
    tmp_path: Path, generado: Path
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {4: _http(503)}, fila=_fila(generado), turno_2=True)
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3 + [("B", 2)] * 2
    reloj.ahora = _dia(1)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[8:] == [("B", 1), ("B", 2)]


@pytest.mark.parametrize(("falla", "turno"), [(4, 1), (7, 2)])
def test_en_b_el_turno_que_google_nunca_contesta_termina_su_revision_y_se_informa_aparte(
    tmp_path: Path, generado: Path, falla: int, turno: int
):
    """El 23 falla un turno 1 (o un turno 2): no queda otro día, la corrida se cierra y la
    revisión termina como termina en el producto ante un error de Google."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(14))
    google = Google(reloj, {falla: _http(503)}, fila=_fila(generado), turno_2=True)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[falla - 1] == ("B", turno)
    assert "0 de la lectura de cotizaciones y 1 de la revisión de sentido." in (
        carpeta / "progreso.md"
    ).read_text(encoding="utf-8")
    assert _orden("medir", carpeta, reloj) == 0
    _, b, informe = _medida(carpeta)
    aparte = b["fallas_del_servicio"]
    assert (aparte["total"], sorted(aparte["por_corrida"])) == (1, [0, 0, 1])
    assert b["tope_de_tiempo"]["total"] == 0
    assert "Google no contestó un turno por falla de su servicio: 1" in informe


CIERRE = datetime(2027, 1, 24, 0, 0).timestamp()


@pytest.mark.parametrize(
    ("fallas", "ahora", "cerrada"),
    [
        ([CIERRE - DIA - 1], CIERRE - DIA, False),  # cabe repetirla el 23 a las 23:59:59
        ([CIERRE - DIA], CIERRE - DIA, True),  # la repetición caería el 24 a las 00:00
        ([CIERRE - DIA - 1], CIERRE - 1, False),
        ([CIERRE - DIA - 1], CIERRE, True),  # la ventana terminó sin repetirla
        ([INICIO, CIERRE - DIA], CIERRE - DIA, True),  # manda la última falla
        ([INICIO], INICIO + 2 * DIA, False),
        ([], CIERRE + DIA, False),  # sin ninguna falla no la cierra el servicio: falta enviarla
    ],
)
def test_frontera_de_la_ventana_para_dejar_de_repetir(
    fallas: list[float], ahora: float, cerrada: bool
):
    assert llevado.ya_no_se_repite(fallas, ahora) is cerrada


def test_lo_que_nunca_se_envio_no_cuenta_como_falla_del_servicio_y_medir_se_niega(
    tmp_path: Path, generado: Path, capsys
):
    """Con 27 peticiones de A y solo un día de cupo, las 7 de A y las 3 de B que no salieron no
    son una falla de Google: la corrida está incompleta aunque la ventana haya terminado."""
    carpeta = _sellar(tmp_path, generado, cotizaciones=9)
    reloj = Reloj(_dia(14))
    assert _orden("correr", carpeta, reloj, Google(reloj, {1: _http(503)})) == 1
    reloj.ahora = CIERRE + DIA
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    assert "faltan 10 peticiones" in capsys.readouterr().out


def test_un_429_rapido_no_cuenta_como_falla_del_servicio(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(14))
    cuota = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}}
    assert _orden("correr", carpeta, reloj, Google(reloj, {1: _http(429, cuota)})) == 1
    reloj.ahora = CIERRE
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    assert "faltan 6 peticiones" in capsys.readouterr().out


# --- prueba 9: una petición más grande que el cupo por minuto -------------------------------------


def test_una_cota_mayor_que_el_tope_por_minuto_la_nombra_estado_y_correr_no_envia(
    tmp_path: Path, generado: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    carpeta = _sellar(tmp_path, generado)
    monkeypatch.setattr(peldano_3, "FICHAS_POR_MINUTO", 100)
    reloj = Reloj()
    assert _orden("estado", carpeta, reloj) == 2
    assert "pasa" in capsys.readouterr().out
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    diario = carpeta / "diario.jsonl"
    assert not diario.exists() or "por_crear" not in diario.read_text(encoding="utf-8")
    assert "COT-001" in capsys.readouterr().out


# --- prueba 10: el estado ------------------------------------------------------------------------


def test_estado_da_conteos_y_dias_sin_el_contenido_de_los_casos(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado, cotizaciones=2)
    capsys.readouterr()
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("estado", carpeta, reloj, google) == 0
    assert google.pedidos == []
    salida = capsys.readouterr().out
    faltan = (date(2027, 1, 23) - datetime.fromtimestamp(INICIO).date()).days
    assert f"Faltan {faltan} días" in salida
    assert "6 peticiones" in salida  # 2 cotizaciones × 3
    texto = (tmp_path / "nicolaz" / "cotizaciones" / "COT-001.txt").read_text(encoding="utf-8")
    for renglon in (r for r in texto.splitlines() if len(r.strip()) > 12):
        assert renglon not in salida
    assert "250.000" in salida


# --- prueba 11: medir ----------------------------------------------------------------------------


def test_medir_se_niega_con_la_tanda_incompleta(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    assert _orden("medir", carpeta, Reloj()) == 2
    assert "no está completa" in capsys.readouterr().out
    assert not (carpeta / "salida").exists()


def test_medir_escribe_los_json_fuera_del_repositorio_y_lista_lo_repetido(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {2: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    assert {p.name for p in salida.iterdir()} == {
        "medicion_cotizaciones_ia.json",
        "medicion_cotizaciones_reglas.json",
        "medicion_sentido_ia.json",
        "medicion_sentido_palabras_clave.json",
        "informe.md",
    }
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    pantalla = capsys.readouterr().out
    assert "desarrollo" not in (informe + pantalla).lower()
    repetidas = informe.split("## Las fallas rápidas de Google\n\n")[1].split("\n\n")[0]
    assert re.fullmatch(
        r"- COT-001, corrida [123]: 1 falla rápida de Google \(la última, el 09/01/2027 a las "
        r"12:00\); se repitió otro día\.",
        repetidas,
    )
    assert "2,5 s" in informe  # la latencia de Google (F10), con coma decimal
    carga = json.loads((salida / "medicion_cotizaciones_ia.json").read_text(encoding="utf-8"))
    assert carga["k"] == 3
    assert carga["manifiesto"]["marca_del_banco"] == "evaluacion"


# --- prueba 13: la clave no sale ------------------------------------------------------------------


def test_la_clave_no_sale_en_pantalla_ni_en_los_archivos(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    repetida = {"error": {"code": 503, "message": f"clave {CLAVE} sobrecargada"}}
    google = Google(reloj, {2: _http(503, repetida)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert _orden("medir", carpeta, reloj) == 0
    salida = capsys.readouterr()
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))


def test_la_clave_no_sale_en_la_traza_de_una_falla_inesperada(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: RuntimeError(f"algo raro con {CLAVE}")})
    assert _orden("correr", carpeta, reloj, google) == 3
    salida = capsys.readouterr()
    assert "Falla inesperada" in salida.out
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))


# --- prueba 14: un caso cambiado después de sellar ------------------------------------------------


def test_un_caso_cambiado_despues_de_sellar_no_se_envia(
    tmp_path: Path, generado: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    carpeta = _sellar(tmp_path, generado)
    caso = tmp_path / "nicolaz" / "cotizaciones" / "COT-001.txt"
    caso.write_bytes(caso.read_bytes() + b"\n")
    monkeypatch.setattr(peldano_3, "diferencias", lambda _t, _a: [])  # aunque se saltara el sello
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "COT-001.txt" in capsys.readouterr().out


# --- S1: las órdenes exigen los sellos del acta ---------------------------------------------------


@pytest.mark.parametrize("orden", ["estado", "correr", "medir"])
@pytest.mark.parametrize(
    "sellos",
    [("0" * 16, None), (None, "0" * 16), ("abc", None)],
    ids=["otro-sello-a", "otro-sello-b", "sello-mal-escrito"],
)
def test_sin_los_sellos_del_acta_ninguna_orden_sigue(
    tmp_path: Path, generado: Path, orden: str, sellos, capsys
):
    carpeta = _sellar(tmp_path, generado)
    del_acta = ACTAS[carpeta]
    usados = tuple(s if s is not None else bueno for s, bueno in zip(sellos, del_acta, strict=True))
    reloj = Reloj()
    google = Google(reloj)
    assert _orden(orden, carpeta, reloj, google, sellos=usados) == 2
    assert google.pedidos == []
    assert "sello" in capsys.readouterr().out
    assert not (carpeta / "salida").exists()


def test_el_sello_completo_y_en_mayusculas_tambien_vale(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    tanda = leer_tanda(carpeta)
    sellos = (str(tanda.manifiesto_a["sha256"]).upper(), str(tanda.manifiesto_b["sha256"]))
    assert _orden("estado", carpeta, Reloj(), sellos=sellos) == 0


# --- S2: cambios sin commit ----------------------------------------------------------------------


@pytest.mark.parametrize("orden", ["estado", "correr", "medir"])
def test_con_cambios_sin_commit_ninguna_orden_sigue(
    tmp_path: Path, generado: Path, orden: str, capsys
):
    carpeta = _sellar(tmp_path, generado)
    sucio = EstadoDeGit(GIT.commit, (" M asistente/cotizaciones/envio.py",))
    reloj = Reloj()
    google = Google(reloj)
    assert _orden(orden, carpeta, reloj, google, git=lambda: sucio) == 2
    assert google.pedidos == []
    assert "cambios sin commit" in capsys.readouterr().out


# --- T2: el cupo de 20 con A y B juntas ----------------------------------------------------------


def _pausas_429(carpeta: Path, reloj: Reloj, google: Google, veces: int) -> None:
    """`veces` órdenes que Google corta con un 429 en su primera petición (cada una gasta una)."""
    for _ in range(veces):
        assert _orden("correr", carpeta, reloj, google) == 1
        reloj.ahora += 600


def test_a_completa_justo_en_la_vigesima_y_b_no_empieza_ese_dia(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado, cotizaciones=6)  # 18 de A
    reloj = Reloj()
    google = Google(reloj, {1: _http(429), 2: _http(429)})
    _pausas_429(carpeta, reloj, google, 2)
    primera = INICIO + google.tarda  # cuando salió la primera (el reloj avanza al contestar)
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1)] * 20  # 2 cortadas + 18: A completa y nada de B
    salida = capsys.readouterr().out
    vuelve = datetime.fromtimestamp(INICIO + DIA)
    assert f"desde el {vuelve:%d/%m/%Y} a las {vuelve:%H:%M}" in salida
    assert primera >= INICIO


def test_b_empieza_y_el_cupo_la_corta_a_mitad(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado, cotizaciones=6)  # 18 de A y 3 de B
    reloj = Reloj()
    google = Google(reloj, {1: _http(429)})
    _pausas_429(carpeta, reloj, google, 1)
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1)] * 19 + [("B", 1)]  # la 20.ª es la primera de B
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[20:] == [("B", 1)] * 2


# --- T3: la frontera del tope por minuto y la cota de las vueltas de B ---------------------------


class _Peticion:
    def __init__(self, fichas: int) -> None:
        self.clave = f"{fichas:064x}"
        self.fichas = fichas


def test_el_tope_por_minuto_deja_250000_y_niega_250001():
    assert FICHAS_POR_MINUTO == 250_000
    en_el_tope, encima = _Peticion(250_000), _Peticion(250_001)
    assert peldano_3.que_pasan_el_tope([en_el_tope, encima]) == [encima]


def test_un_turno_2_por_encima_del_tope_sale_con_2_sin_anotarlo(
    tmp_path: Path, generado: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    carpeta = _sellar(tmp_path, generado)
    plan = peldano_3.plan_de_la_tanda(leer_tanda(carpeta))
    vacio = llevado.Llevado()  # nada enviado todavía
    primeras = [p.fichas for p in plan.a.peticiones] + [
        p.fichas for p in plan.ronda(vacio).peticiones
    ]
    monkeypatch.setattr(peldano_3, "FICHAS_POR_MINUTO", max(primeras))  # el turno 2 lo pasa
    reloj = Reloj()
    google = Google(reloj, fila=_fila(generado), turno_2=True)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    diario = [json.loads(x) for x in (carpeta / "diario.jsonl").read_text("utf-8").splitlines()]
    assert sum(e["evento"] == "por_crear" for e in diario) == 2  # A y los turnos 1 de B
    assert "turno 2" in capsys.readouterr().out


# --- T4 y T5: medir con k corridas distintas, y con B incompleta ----------------------------------


#: Una lectura con una línea (pasa el validador del producto): solo la trae una de las k corridas.
LECTURA_CON_UNA_LINEA = {
    **LECTURA,
    "lineas": [
        {
            "insumo": "Cemento Portland tipo I", "unidad": "saco", "precio": "10,22",
            "moneda": "USD", "tasa_declarada": None, "fecha": None, "validez_dias": None,
            "proveedor": None, "iva_incluido": None, "flete_aparte": None, "condiciones": None,
            "cita": {"fragmento": "Cemento Portland tipo I: USD 10,22 el saco",
                     "fragmento_moneda": None, "fragmento_tasa": None},
        }
    ],
}  # fmt: skip


def test_medir_cuenta_cada_corrida_y_sus_totales(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    error = cargar_banco(generado).clave[0]
    sembrados = len(cargar_banco(generado).clave)
    aviso = {"fila": error.fila, "tipo": error.tipo.value, "celdas": list(error.celdas),
             "evidencia": "error de sentido sembrado en esta partida"}  # fmt: skip
    reloj = Reloj()
    plan = {
        1: respuesta_a(LECTURA_CON_UNA_LINEA),  # solo una de las 3 corridas de A trae una línea
        5: respuesta_b(("avisar_sentido", aviso), ("terminar_revision", {})),  # y una de B
    }
    google = Google(reloj, plan)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    a = json.loads((salida / "medicion_cotizaciones_ia.json").read_text(encoding="utf-8"))
    assert a["k"] == 3
    assert sorted(c["lineas_propuestas"] for c in a["corridas"]) == [0, 0, 1]
    assert a["rechazadas_por_la_validacion"] == {"por_corrida": [0, 0, 0], "total": 0}
    b = json.loads((salida / "medicion_sentido_ia.json").read_text(encoding="utf-8"))
    assert b["k"] == 3
    assert sorted(c["deteccion"]["total"]["aciertos"] for c in b["corridas"]) == [0, 0, 1]
    assert (b["deteccion_media_pass_1"]["aciertos"], b["deteccion_media_pass_1"]["total"]) == (
        1, 3 * sembrados,
    )  # fmt: skip
    assert (b["estabilidad_pass_k"]["aciertos"], b["estabilidad_pass_k"]["total"]) == (
        0, sembrados,
    )  # fmt: skip
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    tanda = leer_tanda(carpeta)
    for sello in (tanda.manifiesto_a["sha256"], tanda.manifiesto_b["sha256"], GIT.commit):
        assert str(sello) in informe


def test_medir_con_a_completa_y_b_incompleta_dice_cuantas_faltan(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {4: _http(429)})  # A completa; B se corta en su primera
    assert _orden("correr", carpeta, reloj, google) == 1
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    assert "faltan 3 peticiones" in capsys.readouterr().out
    assert not (carpeta / "salida").exists()


# --- T8: el estado con detalle -------------------------------------------------------------------


def _sellar_con_negadas(tmp_path: Path, generado: Path) -> Path:
    """Un banco de A con lo que el producto no lee: un PDF de 6 páginas, uno dañado y un texto que
    pasa del tope de caracteres. Se sella igual (son fallos de la lectura, no del banco) y el
    desglose es por formato y motivo, con el mensaje que da Sílice a quien sube ese archivo."""
    a, b = _bancos(tmp_path, generado, 1)
    (a / "COT-090.pdf").write_bytes(pdf_de_paginas(6))
    (a / "COT-091.pdf").write_bytes(b"%PDF-1.4\nse corto la descarga")
    (a / "COT-092.txt").write_text("Cemento gris: $ 12,50 el saco\n" * 1000, encoding="utf-8")
    indice = json.loads((a / "indice.json").read_text(encoding="utf-8"))
    indice["cotizaciones"] += [
        {"id": "COT-090", "formato": "pdf", "archivo": "COT-090.pdf", "verdad": "COT-001.json"},
        {"id": "COT-091", "formato": "pdf", "archivo": "COT-091.pdf", "verdad": "COT-001.json"},
        {"id": "COT-092", "formato": "texto", "archivo": "COT-092.txt", "verdad": "COT-001.json"},
    ]
    (a / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    carpeta = tmp_path / "corrida"
    assert peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(escribir_huellas(a, tmp_path / "ha.txt")),
         "--huellas-b", str(escribir_huellas(b, tmp_path / "hb.txt"))],
        git=lambda: GIT, entorno={},
    ) == 0  # fmt: skip
    tanda = leer_tanda(carpeta)
    ACTAS[carpeta] = (
        str(tanda.manifiesto_a["sha256"])[:16],
        str(tanda.manifiesto_b["sha256"])[:16],
    )
    return carpeta


def test_estado_da_las_negadas_los_turnos_la_cota_y_los_dias(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar_con_negadas(tmp_path, generado)
    capsys.readouterr()
    assert _orden("estado", carpeta, Reloj()) == 0
    lineas = capsys.readouterr().out.splitlines()
    plan = peldano_3.plan_de_la_tanda(leer_tanda(carpeta))
    ronda = plan.ronda(llevado.Llevado())
    maxima = max([p.fichas for p in plan.a.peticiones] + [p.fichas for p in ronda.peticiones])
    venir = max(p.fichas for p in ronda.por_venir)
    esperadas = [
        "- Lectura de cotizaciones: 0 de 3 peticiones respondidas (4 cotizaciones × 3 corridas).",
        "- Negadas antes de enviar: 1 de pdf («El PDF no se pudo leer: está dañado, protegido o es "
        "demasiado largo. Pegue el texto de la cotización o tecléela.»).",
        "- Negadas antes de enviar: 1 de pdf («El PDF pasa de 5 páginas; teclee la observación.»).",
        "- Negadas antes de enviar: 1 de texto («La cotización pasa de 20.000 caracteres; teclee "
        "la observación.»).",
        "- Revisión de sentido: turnos 1: 0 de 3 respondidos; por enviar ahora: 3; turnos de "
        "corrección que pueden venir: 3.",
        f"- La petición más grande: {entero_con_miles(maxima)} fichas de cota; el tope por "
        "minuto de la capa gratuita es 250.000.",
        "- La cota más alta de un turno de corrección que todavía no existe: "
        f"{entero_con_miles(venir)} fichas (el peor caso; el turno real lleva lo que pide el "
        "revisor, y `correr` lo comprueba antes de enviarlo).",
        "- En las últimas 24 horas salieron 0 de 20 peticiones.",
        "- Peticiones con alguna falla rápida de Google: 0.",
        "- Faltan 14 días para el 23/01/2027; quedan 6 peticiones (y hasta 3 turnos de "
        "corrección): a 20 por día, 1 día como mucho.",
    ]
    assert lineas[-len(esperadas) :] == esperadas


#: Una foto de teléfono y una captura, con su firma escrita a mano (no la tabla del programa).
FOTO_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
CAPTURA_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _sellar_con(tmp_path: Path, generado: Path, archivos: Mapping[str, tuple[str, bytes]]) -> int:
    """Sella un banco de A con COT-001 y estos `archivos` (nombre: formato del índice y bytes)."""
    a, b = _bancos(tmp_path, generado, 1)
    indice = json.loads((a / "indice.json").read_text(encoding="utf-8"))
    for nombre, (formato, datos) in archivos.items():
        (a / nombre).write_bytes(datos)
        indice["cotizaciones"].append(
            {
                "id": Path(nombre).stem,
                "formato": formato,
                "archivo": nombre,
                "verdad": "COT-001.json",
            }
        )
    (a / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    carpeta = tmp_path / "corrida"
    codigo = peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(escribir_huellas(a, tmp_path / "ha.txt")),
         "--huellas-b", str(escribir_huellas(b, tmp_path / "hb.txt"))],
        git=lambda: GIT, entorno={},
    )  # fmt: skip
    if codigo == 0:
        tanda = leer_tanda(carpeta)
        ACTAS[carpeta] = (
            str(tanda.manifiesto_a["sha256"])[:16],
            str(tanda.manifiesto_b["sha256"])[:16],
        )
    return codigo


def test_las_fotos_jpg_y_las_capturas_png_se_envian_como_imagen(
    tmp_path: Path, generado: Path, capsys
):
    """La carta pide las imágenes en `.jpg` o `.png`. Hasta el 2026-12-25 una `.jpg` se sellaba y no
    se enviaba nunca: la corrida quedaba «completa» y la foto contaba como fallo de la IA."""
    fotos = {"A-051.jpg": ("imagen", FOTO_JPG), "A-052.png": ("imagen", CAPTURA_PNG)}
    assert _sellar_con(tmp_path, generado, fotos) == 0
    reloj = Reloj()
    google = Google(reloj)
    _orden("correr", tmp_path / "corrida", reloj, google)
    assert "Negadas" not in capsys.readouterr().out
    assert len(google.de("A")) == 3 * 3  # COT-001 y las dos imágenes, en las tres corridas
    assert sum("image/jpeg" in cuerpo for cuerpo in google.cuerpos) == 3
    assert sum("image/png" in cuerpo for cuerpo in google.cuerpos) == 3


def test_de_un_pdf_con_texto_sale_su_texto_y_de_uno_escaneado_el_archivo(
    tmp_path: Path, generado: Path
):
    """Como en Sílice. Hasta el 2026-12-25 los dos salían como archivo."""
    pdfs = {
        "A-041.pdf": ("pdf", pdf("Cabilla inventada: Bs 7.777,00")),
        "A-042.pdf": ("pdf", pdf()),
    }
    assert _sellar_con(tmp_path, generado, pdfs) == 0
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", tmp_path / "corrida", reloj, google) == 0
    con_su_texto = [c for c in google.cuerpos if "Cabilla inventada: Bs 7.777,00" in c]
    como_archivo = [c for c in google.cuerpos if "application/pdf" in c]
    assert (len(con_su_texto), len(como_archivo)) == (3, 3)
    assert not set(con_su_texto) & set(como_archivo)
    assert _orden("medir", tmp_path / "corrida", reloj) == 0


@pytest.mark.parametrize("orden", ["estado", "correr", "medir"])
def test_sin_el_lector_de_pdf_ninguna_orden_sigue(
    tmp_path: Path, generado: Path, capsys, monkeypatch, orden: str
):
    """Le pasa a quien instala solo lo de la IA. Cada PDF saldría negado, como si fuera un fallo de
    la lectura."""
    pdfs = {"A-041.pdf": ("pdf", pdf("Cabilla inventada: Bs 7.777,00"))}
    with monkeypatch.context() as parche:
        parche.setitem(sys.modules, "pdfplumber", None)
        assert _sellar_con(tmp_path / "sin", generado, pdfs) == 2
    assert _sellar_con(tmp_path, generado, pdfs) == 0
    capsys.readouterr()
    monkeypatch.setitem(sys.modules, "pdfplumber", None)
    google = Google(Reloj())
    assert _orden(orden, tmp_path / "corrida", Reloj(), google) == 2
    assert "falta el componente pdf. Corra «uv sync --all-extras»" in capsys.readouterr().out
    assert google.cuerpos == []


@pytest.mark.parametrize(
    ("nombre", "formato", "datos", "real"),
    [
        ("A-051.jpg", "pdf", FOTO_JPG, "imagen"),
        ("A-041.pdf", "imagen", pdf_de_paginas(1), "pdf"),
        ("A-002.txt", "imagen", b"Cemento gris: $ 12,50 el saco\n", "texto"),
    ],
)
def test_no_se_sella_un_banco_cuyo_indice_dice_otro_formato(  # noqa: PLR0913 (el caso)
    tmp_path: Path, generado: Path, capsys, nombre: str, formato: str, datos: bytes, real: str
):
    """Es un banco mal armado, no un fallo de la IA: sellado así, esa cotización nunca saldría."""
    assert _sellar_con(tmp_path, generado, {nombre: (formato, datos)}) == 2
    assert capsys.readouterr().out == (
        f"No se selló nada: «{nombre}»: el índice dice «{formato}» y el archivo es de formato "
        f"«{real}»\n"
    )
    assert not (tmp_path / "corrida" / TANDA).exists()


def test_despues_del_23_de_enero_el_estado_dice_que_la_fecha_ya_paso(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    capsys.readouterr()
    assert _orden("estado", carpeta, Reloj(datetime(2027, 1, 25, 9, 0).timestamp())) == 0
    salida = capsys.readouterr().out
    assert "El 23/01/2027, último día de la corrida, ya pasó (hace 2 días)" in salida
    assert "Faltan" not in salida


# --- «espere 300 segundos» (decisión de Eugenio del 2026-12-23) ----------------------------------
# En el peldaño 1c el transporte cortó a los 90 s dos de tres lecturas, que Google cuenta igual en
# el cupo del día. En la corrida oficial el transporte espera hasta 300 s cada respuesta, y la
# medición sigue aplicando los topes del producto con lo que tardó Google: 90 s por lectura de A
# (RNF-32) y 120 s por revisión de B (RNF-34). El producto sigue cortando a los 90 s.


def test_la_corrida_oficial_espera_hasta_300_segundos_cada_respuesta(
    tmp_path: Path, generado: Path
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj)
    plazos: list[float] = []

    def con_plazo(pedido: object, *, timeout: float) -> object:
        plazos.append(timeout)
        return google(pedido, timeout=timeout)

    assert _orden("correr", carpeta, reloj, con_plazo) == 0  # type: ignore[arg-type]
    assert len(plazos) == len(google.pedidos) == 6  # 3 de A y 3 de B
    assert set(plazos) == {300}


@pytest.mark.parametrize(("tarda", "pasaron"), [(90.0, 3), (89.75, 0)])
def test_medir_cuenta_como_fallida_la_lectura_que_paso_el_tope_de_90_segundos(
    tmp_path: Path, generado: Path, tarda: float, pasaron: int
):
    carpeta = _sellar(tmp_path, generado)  # 1 cotización × 3 corridas de A
    reloj = Reloj()
    google = Google(reloj, tarda=tarda)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    a = json.loads((salida / "medicion_cotizaciones_ia.json").read_text(encoding="utf-8"))
    assert a["tope_de_tiempo"] == {"segundos": 90, "por_corrida": [pasaron // 3] * 3,
                                   "total": pasaron}  # fmt: skip
    estados = {(c["estado"], c["motivo"]) for x in a["corridas"] for c in x["cotizaciones"]}
    assert estados == {("fallida", "tope_de_tiempo") if pasaron else ("completa", "fin_del_modelo")}
    assert [c["segundos"] for c in a["corridas"]] == [tarda] * 3  # la latencia queda anotada
    # La respuesta que pasó el tope sigue grabada (para un análisis secundario).
    grabadas = [g for g in leer_grabaciones(carpeta / "grabaciones.jsonl") if g.respuesta_cruda]
    assert len(grabadas) == 6
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    assert f"Pasaron el tope de 90 s por lectura (cuentan como fallidas): {pasaron}" in informe
    # Nota de la revisión de #261: el progreso cuenta toda petición cortada, también la respuesta
    # de 90 s o más y el turno de B (aquí, las 3 de A y los 3 turnos 1 de B)
    linea = "- Peticiones que el producto habría cortado por pasar los 90 s"
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    if pasaron:
        assert (
            f"{linea} (cuentan como fallidas y no se repiten): 3 de la lectura de cotizaciones y "
            "3 de la revisión de sentido."
        ) in progreso
    else:
        assert linea not in progreso


@pytest.mark.parametrize(
    ("tarda", "turnos_2", "cortadas"),
    [(90.0, 0, 3), (89.75, 3, 3), (60.0, 3, 3), (59.75, 3, 0)],
)
def test_b_no_pide_el_turno_2_si_el_turno_1_paso_el_corte_de_90_segundos(
    tmp_path: Path, generado: Path, tarda: float, turnos_2: int, cortadas: int
):
    """Decisión del orquestador del 2026-12-24: el producto corta cada petición de B a los 90 s,
    así que un turno 1 de 90 s o más es una petición cortada (sin sus avisos ni turno de
    corrección). Con 89,75 s el turno 1 llega y el turno 2 también, pero la revisión dura 179,5 s
    y pasó los 120 s de RNF-34 (M1 de la revisión de #261): cuenta. Frontera de los 120 s: dos
    turnos de 60 s (120 s) cuentan; dos de 59,75 s (119,5 s), no."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, fila=_fila(generado), turno_2=True, tarda=tarda)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.de("B") == [("B", 1)] * 3 + [("B", 2)] * turnos_2
    # P4: sin turnos de corrección por venir (sin las latencias, la cuenta pediría 3)
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    assert "por enviar ahora: 0; turnos de corrección que pueden venir: 0." in progreso
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    b = json.loads((salida / "medicion_sentido_ia.json").read_text(encoding="utf-8"))
    tope = {"segundos": 120, "segundos_por_turno": 90, "por_corrida": [cortadas // 3] * 3}
    assert b["tope_de_tiempo"] == {**tope, "total": cortadas}
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    assert (
        "Pasaron un tope del producto (un turno de 90 s o más, o 120 s por revisión): "
        f"{cortadas} [{cortadas // 3}, {cortadas // 3}, {cortadas // 3}]"
    ) in informe


def test_p3_tres_revisiones_de_200_segundos_sin_rechazos_pasaron_el_tope(
    tmp_path: Path, generado: Path
):
    """P3: un turno de 200 s que termina sin rechazos no llega al tope de 120 s del revisor, pero
    el producto lo habría cortado a los 90 s: la cuenta lo dice."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    assert _orden("correr", carpeta, reloj, Google(reloj, tarda=200.0)) == 0
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    b = json.loads((salida / "medicion_sentido_ia.json").read_text(encoding="utf-8"))
    assert b["tope_de_tiempo"]["total"] == 3


# --- P1: la petición que el producto habría cortado (decisión del orquestador del 2026-12-24) ---
# Cuenta como `fallida` por `tope_de_tiempo` toda petición que el producto habría cortado a los
# 90 s: la respuesta que llega con 90 s o más, el corte del transporte a los 300 s y el error de
# Google que llega con 90 s o más. Esas no se repiten a las 24 h; F7 b queda para las fallas
# técnicas que llegan antes de los 90 s.


def _tope_de_a(carpeta: Path) -> tuple[dict, list[tuple[str, str]], list[float]]:
    (salida,) = (carpeta / "salida").iterdir()
    a = json.loads((salida / "medicion_cotizaciones_ia.json").read_text(encoding="utf-8"))
    estados = sorted((c["estado"], c["motivo"]) for x in a["corridas"] for c in x["cotizaciones"])
    return a["tope_de_tiempo"], estados, sorted(c["segundos"] for c in a["corridas"])


@pytest.mark.parametrize(
    ("error", "tarda"),
    [(TimeoutError("timed out"), 300.0), (_http(503), 95.0), (_http(503), 90.0)],
)
def test_p1_en_a_la_falla_de_90_segundos_o_mas_cuenta_como_fallida_y_no_se_repite(
    tmp_path: Path, generado: Path, error: BaseException, tarda: float
):
    carpeta = _sellar(tmp_path, generado)  # 1 cotización × 3 corridas de A
    reloj = Reloj()
    google = Google(reloj, {1: error}, tardanzas={1: tarda})
    assert _orden("correr", carpeta, reloj, google) == 0  # completa el mismo día
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    reloj.ahora += DIA + 1
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == 6  # al día siguiente no se repite
    assert _orden("medir", carpeta, reloj) == 0
    tope, estados, segundos = _tope_de_a(carpeta)
    assert (tope["segundos"], tope["total"], sorted(tope["por_corrida"])) == (90, 1, [0, 0, 1])
    assert estados == [("completa", "fin_del_modelo")] * 2 + [("fallida", "tope_de_tiempo")]
    assert segundos == [2.5, 2.5, tarda]  # la latencia de la falla queda anotada


def test_p1_la_cortada_no_se_anuncia_como_falla_que_se_repite(
    tmp_path: Path, generado: Path, capsys
):
    """Un corte a los 300 s y después un 429: el día queda en pausa por el cupo, y el aviso de lo
    que se repite a las 24 h no nombra la cortada, que ya no se repite."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    cuota = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}}
    google = Google(reloj, {1: TimeoutError("timed out"), 2: _http(429, cuota)},
                    tardanzas={1: 300.0})  # fmt: skip
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert "EN PAUSA" in salida
    assert "se repiten solas" not in salida
    assert "Peticiones con alguna falla rápida de Google: 0." in salida
    assert (
        "- Peticiones que el producto habría cortado por pasar los 90 s (cuentan como fallidas y "
        "no se repiten): 1 de la lectura de cotizaciones y 0 de la revisión de sentido."
    ) in salida


@pytest.mark.parametrize(
    ("error", "tarda"), [(_http(503), 95.0), (TimeoutError("timed out"), 300.0)]
)
def test_m2_la_repetida_que_despues_se_corto_sigue_contando_como_repetida(
    tmp_path: Path, generado: Path, error: BaseException, tarda: float
):
    """M2 de la revisión de #261: un 503 a los 2,5 s se repite al día siguiente y la repetición
    tarda 95 s (o se corta a los 300 s). La repetición sí ocurrió: progreso.md y el informe dicen 1
    repetida, aunque la clave acabe cortada."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503), 7: error}, tardanzas={7: tarda})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3 + [("A", 1)]
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    assert "- Peticiones con alguna falla rápida de Google: 1." in progreso
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    repetidas = informe.split("## Las fallas rápidas de Google\n\n")[1].split("\n\n")[0]
    assert re.fullmatch(
        r"- COT-001, corrida [123]: 1 falla rápida de Google \(la última, el 09/01/2027 a las "
        r"12:00\); se repitió otro día\.",
        repetidas,
    )


@pytest.mark.parametrize("tarda", [2.0, 89.75])
def test_p1_en_a_la_falla_de_menos_de_90_segundos_se_repite_al_dia_siguiente(
    tmp_path: Path, generado: Path, tarda: float
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503)}, tardanzas={1: tarda})
    assert _orden("correr", carpeta, reloj, google) == 1  # en pausa: la falla técnica se repite
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[6:] == [("A", 1)]


def test_p1_en_b_el_corte_a_los_300_segundos_cuenta_como_tope_y_no_se_repite(
    tmp_path: Path, generado: Path
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {4: TimeoutError("timed out")}, tardanzas={4: 300.0})
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    reloj.ahora += DIA + 1
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == 6
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    b = json.loads((salida / "medicion_sentido_ia.json").read_text(encoding="utf-8"))
    assert b["tope_de_tiempo"]["total"] == 1
    assert sorted(b["tope_de_tiempo"]["por_corrida"]) == [0, 0, 1]


def test_p1_en_b_la_falla_rapida_se_repite_al_dia_siguiente(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {4: _http(503)}, tardanzas={4: 2.0})
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[6:] == [("B", 1)]


def test_nota_un_429_de_90_segundos_o_mas_tambien_cuenta_como_cortada(
    tmp_path: Path, generado: Path
):
    """Nota de la revisión de #261: el 429 también anota su hora de llegada (evento `cupo`). Si
    llegó con 95 s, el producto la habría cortado: no se repite y cuenta como `tope_de_tiempo`."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    cuota = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}}
    google = Google(reloj, {1: _http(429, cuota)}, tardanzas={1: 95.0})
    assert _orden("correr", carpeta, reloj, google) == 1  # en pausa por el cupo
    eventos = [
        json.loads(x)
        for x in (carpeta / capa_gratuita.ENVIOS).read_text(encoding="utf-8").splitlines()
    ]
    (cupo,) = [e for e in eventos if e["evento"] == "cupo"]
    assert cupo["recibida"] - cupo["enviada"] == 95.0
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3  # la del 429 no se repitió
    assert _orden("medir", carpeta, reloj) == 0
    tope, estados, segundos = _tope_de_a(carpeta)
    assert (tope["total"], sorted(tope["por_corrida"])) == (1, [0, 0, 1])
    assert estados == [("completa", "fin_del_modelo")] * 2 + [("fallida", "tope_de_tiempo")]
    assert segundos == [2.5, 2.5, 95.0]


class _Corte(BaseException):
    """Lo que hace un Ctrl+C, una ventana cerrada o un corte de luz: nada lo atrapa."""


def test_b1_la_peticion_que_quedo_en_vuelo_y_se_reenvio_se_cuenta_con_su_clave(
    tmp_path: Path, generado: Path
):
    """B1 de la revisión de #261: una petición queda en vuelo (sin respuesta ni falla anotada) y
    `correr` la reenvía al reanudar. No se sabe cuánto habría tardado: progreso.md y el informe
    la cuentan, con su clave, como un límite de la medición."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _Corte()})
    with pytest.raises(_Corte):
        _orden("correr", carpeta, reloj, google)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 4 + [("B", 1)] * 3
    eventos = [
        json.loads(x)
        for x in (carpeta / capa_gratuita.ENVIOS).read_text(encoding="utf-8").splitlines()
    ]
    clave = next(e["clave"] for e in eventos if e["evento"] == "enviando")
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    assert re.search(
        r"- Peticiones reenviadas tras quedar en vuelo \(sin respuesta ni falla registrada\): 1 "
        rf"\(COT-001, corrida [123], {clave[:12]}…\)\.",
        progreso,
    )
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    seccion = informe.split("## Lo reenviado tras quedar en vuelo\n\n")[1].split("\n\n")[0]
    assert re.fullmatch(
        rf"- COT-001, corrida [123] \(clave {clave}\): no se sabe cuánto habría tardado; su "
        r"respuesta cuenta como las demás\.",
        seccion,
    )


def test_b1_sin_peticiones_en_vuelo_el_informe_lo_dice(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    assert _orden("correr", carpeta, reloj, Google(reloj)) == 0
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    assert "reenviadas tras quedar en vuelo" not in progreso
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    assert "## Lo reenviado tras quedar en vuelo\n\nNinguna petición quedó en vuelo." in informe


@pytest.mark.parametrize(("codigo", "tarda"), [(403, 2.5), (403, 95.0), (400, 2.5), (400, 95.0)])
def test_n1_un_rechazo_400_o_403_detiene_y_al_reanudar_no_es_tope_ni_quedo_en_vuelo(
    tmp_path: Path, generado: Path, codigo: int, tarda: float, capsys
):
    """N1 de la revisión de 07de7957..2fb8825f: un 400 o un 403 es un problema de configuración
    (la clave o el contrato), no una medida del modelo. Detiene la corrida y anota su cierre
    (`rechazo`); al reanudar la petición se reenvía, no cuenta como tope aunque llegue con 95 s y
    no figura como «reenviada tras quedar en vuelo»."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(codigo)}, tardanzas={1: tarda})
    assert _orden("correr", carpeta, reloj, google) == 1  # se detuvo
    eventos = [
        json.loads(x)
        for x in (carpeta / capa_gratuita.ENVIOS).read_text(encoding="utf-8").splitlines()
    ]
    (rechazo,) = [e for e in eventos if e["evento"] == "rechazo"]
    assert (rechazo["codigo"], rechazo["recibida"] - rechazo["enviada"]) == (codigo, tarda)
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 0
    assert "quedó en vuelo" not in capsys.readouterr().out  # el aviso de crear tampoco
    assert google.pedidos == [("A", 1)] * 4 + [("B", 1)] * 3  # la rechazada se reenvió
    progreso = (carpeta / "progreso.md").read_text(encoding="utf-8")
    assert "reenviadas tras quedar en vuelo" not in progreso
    assert "habría cortado" not in progreso
    assert _orden("medir", carpeta, reloj) == 0
    tope, estados, _ = _tope_de_a(carpeta)
    assert tope["total"] == 0
    assert estados == [("completa", "fin_del_modelo")] * 3
    (salida,) = (carpeta / "salida").iterdir()
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    assert "## Lo reenviado tras quedar en vuelo\n\nNinguna petición quedó en vuelo." in informe


# --- P2: sin la latencia de una respuesta no se mide (cerrado ante la falla) ---------------------


def _completa(tmp_path: Path, generado: Path) -> tuple[Path, Reloj]:
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    assert _orden("correr", carpeta, reloj, Google(reloj)) == 0
    return carpeta, reloj


def test_p2_sin_el_archivo_de_envios_no_se_mide(tmp_path: Path, generado: Path, capsys):
    carpeta, reloj = _completa(tmp_path, generado)
    (carpeta / capa_gratuita.ENVIOS).rename(carpeta / "uno_por_uno.jsonl.aparte")
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    pantalla = capsys.readouterr().out
    assert "No se midió nada" in pantalla and "6 respuestas" in pantalla
    assert not (carpeta / "salida").exists()


def test_p2_sin_las_latencias_de_b_tampoco_se_mide(tmp_path: Path, generado: Path, capsys):
    carpeta, reloj = _completa(tmp_path, generado)
    envios = carpeta / capa_gratuita.ENVIOS
    lineas = envios.read_text(encoding="utf-8").splitlines(keepends=True)
    de_b = [x for x in lineas if json.loads(x)["evento"] == "respuesta" and "functionCall" in x]
    assert len(de_b) == 3  # las tres respuestas de B
    envios.write_text("".join(x for x in lineas if x not in de_b), encoding="utf-8")
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    pantalla = capsys.readouterr().out
    assert "No se midió nada" in pantalla and "3 respuestas" in pantalla
    assert not (carpeta / "salida").exists()


def _no_se_lee(*_: object, **__: object) -> tuple[str | None, int]:
    raise ArchivoRechazado("el PDF no se puede leer")


def _se_lee_distinto(*_: object, **__: object) -> tuple[str | None, int]:
    return "Cabilla inventada: Bs 1,00", 1


@pytest.mark.parametrize("lector", [_no_se_lee, _se_lee_distinto])
def test_si_hoy_un_pdf_no_se_lee_como_al_correr_no_se_mide(
    tmp_path: Path, generado: Path, capsys, monkeypatch, lector
):
    """Google contestó por ese PDF las tres veces. Medido con el plan de hoy, que ya no pide eso,
    sus tres respuestas quedarían fuera y contarían como fallos de la IA."""
    pdfs = {"A-041.pdf": ("pdf", pdf("Cabilla inventada: Bs 7.777,00"))}
    assert _sellar_con(tmp_path, generado, pdfs) == 0
    carpeta, reloj = tmp_path / "corrida", Reloj()
    assert _orden("correr", carpeta, reloj, Google(reloj)) == 0
    capsys.readouterr()
    monkeypatch.setattr(entrada, "capa_de_texto", lector)
    assert _orden("medir", carpeta, reloj) == 2
    pantalla = capsys.readouterr().out
    assert pantalla.startswith("No se midió nada: la carpeta tiene 3 respuestas que ")
    assert "Avise a Claude" in pantalla
    assert not (carpeta / "salida").exists()


def test_p2_la_huella_del_archivo_de_envios_va_al_informe_y_a_los_json(
    tmp_path: Path, generado: Path
):
    carpeta, reloj = _completa(tmp_path, generado)
    huella = hashlib.sha256(
        (carpeta / capa_gratuita.ENVIOS).read_bytes().replace(b"\r\n", b"\n")
    ).hexdigest()
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    assert f"SHA-256 de uno_por_uno.jsonl: {huella}" in informe
    for nombre in ("medicion_cotizaciones_ia.json", "medicion_sentido_ia.json"):
        carga = json.loads((salida / nombre).read_text(encoding="utf-8"))
        assert carga["manifiesto"]["sha256_envios"] == huella, nombre
