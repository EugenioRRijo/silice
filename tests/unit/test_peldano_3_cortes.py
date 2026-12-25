"""La corrida oficial (peldaño 3) ante un corte a mitad de un envío, el final de la ventana y un
equipo sin internet (revisión de `3af5d54a..c26fbef1`, del 2026-12-24).

- **G1:** un corte o un rechazo en B después de una petición de 90 s o más dejaba la corrida sin
  poder reanudarse («clave desconocida en el diario»).
- **G2:** `medir` contaba como falla de Google una respuesta que llegó y no se recogió.
- **G3:** la falla llevaba la hora en que se recogió y no la hora en que ocurrió.
- **M1 a M3:** lo que sale después del 23, el equipo sin internet y los mutantes que sobrevivieron.

La regla: un envío que quedó a medias se cierra con lo que llegó, y lo que falta se decide otra vez
con las reglas de siempre. Sin red: Google, el reloj y git son de mentira
(`tests/fixtures/peldano_3_falso.py`).
"""

from __future__ import annotations

import json
import re
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from asistente.proveedores.gemini import URL_BASE
from scripts.medicion_ia import capa_gratuita
from tests.fixtures.peldano_3_falso import CLAVE, DIA, INICIO, Google, Reloj, banco_b_generado
from tests.fixtures.peldano_3_falso import fila_de as _fila
from tests.fixtures.peldano_3_falso import http as _http
from tests.fixtures.peldano_3_falso import orden as _orden
from tests.fixtures.peldano_3_falso import sellar as _sellar

CUPO = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}}
CIERRE = datetime(2027, 1, 24, 0, 0).timestamp()


@pytest.fixture(scope="module")
def generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return banco_b_generado(tmp_path_factory)


class Corte(BaseException):
    """Un Ctrl+C, una ventana cerrada o un corte de luz: nada lo atrapa."""


def _dia(n: int) -> float:
    """La hora de la orden del día `n` de la ventana (0 es el 9 de enero; 14, el 23): cada día
    diez minutos más tarde, para que hayan pasado 24 horas de la falla de la víspera."""
    return INICIO + n * (DIA + 600)


def _cortar(carpeta: Path, reloj: Reloj, google: Google) -> None:
    with pytest.raises(Corte):
        _orden("correr", carpeta, reloj, google)


def _progreso(carpeta: Path) -> str:
    return (carpeta / "progreso.md").read_text(encoding="utf-8")


def _medida(carpeta: Path, reloj: Reloj) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Los dos JSON de la IA y el informe de una medición que sale bien."""
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    a, b = (
        json.loads((salida / f"medicion_{x}_ia.json").read_text(encoding="utf-8"))
        for x in ("cotizaciones", "sentido")
    )
    return a, b, (salida / "informe.md").read_text(encoding="utf-8")


def _eventos(carpeta: Path) -> list[dict[str, Any]]:
    texto = (carpeta / capa_gratuita.ENVIOS).read_text(encoding="utf-8")
    return [json.loads(x) for x in texto.splitlines()]


# --- G1: un corte o un rechazo en B siempre se puede reanudar -------------------------------------


@pytest.mark.parametrize("cuarta", [None, _http(503)])
@pytest.mark.parametrize(("quinta", "codigo"), [(Corte(), None), (_http(400), 1)])
def test_g1_en_b_tras_una_de_90_segundos_la_corrida_se_reanuda(
    tmp_path: Path, generado: Path, cuarta: Any, quinta: BaseException, codigo: int | None, capsys
):
    """La 1.ª de B tarda 95 s (con respuesta o con un 503): no se repite. La 2.ª se corta (o Google
    la rechaza). Al día siguiente salen la cortada y la que faltaba, y nada más."""
    carpeta = _sellar(tmp_path, generado)  # 3 peticiones de A y 3 de B
    reloj = Reloj()
    google = Google(reloj, {4: cuarta, 5: quinta}, tardanzas={4: 95.0})
    if codigo is None:
        _cortar(carpeta, reloj, google)
    else:
        assert _orden("correr", carpeta, reloj, google) == codigo
    reloj.ahora = _dia(1)
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 0
    assert "desconocida" not in capsys.readouterr().out
    assert google.pedidos[5:] == [("B", 1)] * 2
    _, b, _ = _medida(carpeta, reloj)
    assert (b["tope_de_tiempo"]["total"], b["fallas_del_servicio"]["total"]) == (1, 0)


def test_g1_un_corte_en_b_que_se_reanuda_despues_de_la_ventana(tmp_path: Path, generado: Path):
    """El 22 falla la 1.ª de B y se corta en la 2.ª. El 24 la que falló ya no se repite y las otras
    dos, que nunca tuvieron una falla de Google, salen."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(13))
    google = Google(reloj, {4: _http(503), 5: Corte()})
    _cortar(carpeta, reloj, google)
    reloj.ahora = CIERRE + 60
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[5:] == [("B", 1)] * 2
    _, b, _ = _medida(carpeta, reloj)
    assert (b["tope_de_tiempo"]["total"], b["fallas_del_servicio"]["total"]) == (0, 1)


def test_g1_un_corte_en_un_turno_2_tras_otro_turno_2_lento(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(
        reloj, {8: Corte()}, fila=_fila(generado), turno_2=True, tardanzas={7: 95.0}
    )  # fmt: skip
    _cortar(carpeta, reloj, google)
    reloj.ahora = _dia(1)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[8:] == [("B", 2)] * 2


def test_lo_que_llego_antes_del_corte_no_se_reenvia_y_lo_que_fallo_espera_su_dia(
    tmp_path: Path, generado: Path, capsys
):
    """Falla la 1.ª de A, contesta la 2.ª y se corta en la 3.ª. La misma orden, diez minutos
    después, cierra ese envío: solo sale la 3.ª (y B), con el aviso de que quedó en vuelo."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503), 3: Corte()})
    _cortar(carpeta, reloj, google)
    reloj.ahora += 600
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert google.pedidos[3:] == [("A", 1)] + [("B", 1)] * 3
    assert salida.count("quedó en vuelo en un corte") == 1
    assert "- Peticiones reenviadas tras quedar en vuelo" in _progreso(carpeta)
    assert "1 petición tuvo una falla de Google y se repite sola" in salida


# --- G2: una respuesta que llegó y no se recogió no es una falla de Google ------------------------


@pytest.mark.parametrize(("primera", "clase"), [(1, "a"), (4, "b")])
def test_g2_medir_no_cuenta_como_falla_una_respuesta_sin_recoger(
    tmp_path: Path, generado: Path, primera: int, clase: str, capsys
):
    """El 22 fallan dos. El 23 contesta la primera y se corta en la segunda. El 24 `medir` se niega
    y dice qué hacer; `correr` recoge la respuesta sin enviar nada y solo queda una falla."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(13))
    google = Google(reloj, {primera: _http(503), primera + 1: _http(503), 8: Corte()})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = _dia(14)
    _cortar(carpeta, reloj, google)
    reloj.ahora = _dia(15)
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    salida = capsys.readouterr().out
    assert "No se midió nada: un envío quedó a medias" in salida
    assert "Corra «correr» una vez más" in salida
    assert _orden("estado", carpeta, reloj) == 0
    assert "- Un envío quedó a medias" in capsys.readouterr().out
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == 8  # nada más salió
    assert "quedó a medias" not in _progreso(carpeta)
    a, b, _ = _medida(carpeta, reloj)
    totales = {"a": a["fallas_del_servicio"]["total"], "b": b["fallas_del_servicio"]["total"]}
    assert totales == {"a": 0, "b": 0, clase: 1}


# --- G3: la falla lleva la hora en que ocurrió ----------------------------------------------------


def test_g3_la_falla_del_22_recogida_el_23_se_repite_el_23(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(13))
    google = Google(reloj, {1: _http(503), 2: Corte()})
    _cortar(carpeta, reloj, google)
    reloj.ahora = _dia(14)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[2:] == [("A", 1)] * 3 + [("B", 1)] * 3
    a, _, _ = _medida(carpeta, reloj)
    assert a["fallas_del_servicio"]["total"] == 0


def test_g3_la_falla_rapida_llega_antes_de_los_90_segundos_y_lleva_su_hora_de_llegada(
    tmp_path: Path,
):
    eventos = [
        {"evento": "falla", "clave": "a", "enviada": 1000.0, "recibida": 1089.75},
        {"evento": "falla", "clave": "b", "enviada": 1000.0, "recibida": 1090.0},
        {"evento": "cupo", "clave": "c", "enviada": 1000.0, "recibida": 1001.0},
        {"evento": "sin_conexion", "clave": "d", "enviada": 1000.0, "recibida": 1001.0},
        {"evento": "falla", "clave": "a", "enviada": 90_000.0, "recibida": 90_002.0},
        {"evento": "respuesta", "clave": "a", "enviada": 180_000.0, "recibida": 180_003.0},
    ]
    (tmp_path / capa_gratuita.ENVIOS).write_text(
        "".join(json.dumps(x) + "\n" for x in eventos), encoding="utf-8"
    )
    assert capa_gratuita.fallas_rapidas(tmp_path) == {"a": (1089.75, 90_002.0)}


# --- M1: lo que sale después del 23 se declara ----------------------------------------------------


def test_m1_lo_que_sale_despues_del_ultimo_dia_se_envia_y_se_declara(
    tmp_path: Path, generado: Path
):
    """Lo que nunca salió sale aunque la ventana haya terminado (si no, la corrida no se podría
    medir), y queda dicho cuántas fueron. La que falla ese día ya no tiene otro."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(20))
    google = Google(reloj, {1: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == 6
    linea = "- Peticiones que salieron después del 23/01/2027, el último día de la corrida: 6."
    assert linea in _progreso(carpeta)
    a, _, informe = _medida(carpeta, reloj)
    assert a["fallas_del_servicio"]["total"] == 1
    assert linea in informe


def test_m1_dentro_de_la_ventana_no_se_declara_nada(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(CIERRE - 3600)
    assert _orden("correr", carpeta, reloj, Google(reloj)) == 0
    assert "salieron después" not in _progreso(carpeta)
    assert "salieron después" not in _medida(carpeta, reloj)[2]


def test_m1_la_frontera_es_la_medianoche_del_23(tmp_path: Path):
    lineas = [
        {"evento": "enviando", "clave": c, "enviada": h, "fichas": 1}
        for c, h in (("a", CIERRE - 1), ("b", CIERRE), ("c", CIERRE + 1))
    ]
    (tmp_path / capa_gratuita.ENVIOS).write_text(
        "".join(json.dumps(x) + "\n" for x in lineas), encoding="utf-8"
    )
    assert capa_gratuita.enviadas_desde(tmp_path, CIERRE) == 2


# --- M2: el equipo sin internet no es una falla de Google -----------------------------------------


def _sin_red(llamadas: int = 30) -> dict[int, BaseException]:
    return {n: urllib.error.URLError("sin red") for n in range(1, llamadas)}


def test_m2_sin_internet_se_detiene_el_dia_y_no_cuenta_como_falla_de_google(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, _sin_red(), tarda=0.1, hay_red=False)
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert google.pedidos == [("A", 1)]  # no gasta el cupo del día en un equipo sin internet
    assert "No hay conexión con Google" in salida and "Revise su internet" in salida
    assert "se repiten solas" not in salida
    assert "- Peticiones con alguna falla rápida de Google: 0." in salida
    assert [e["evento"] for e in _eventos(carpeta)] == [
        "trabajo", "enviando", "sin_conexion", "fin",
    ]  # fmt: skip

    reloj.ahora += 120  # vuelve el internet: la misma orden, el mismo día
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3
    assert "quedó en vuelo" not in capsys.readouterr().out
    assert "tras quedar en vuelo" not in _progreso(carpeta)
    a, _, informe = _medida(carpeta, reloj)
    assert a["fallas_del_servicio"]["total"] == a["tope_de_tiempo"]["total"] == 0
    assert "Ninguna petición tuvo una falla rápida de Google." in informe


def test_m2_sin_internet_el_ultimo_dia_no_cierra_la_corrida(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(14))
    google = Google(reloj, _sin_red(), tarda=0.1, hay_red=False)
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = _dia(15)
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 2
    assert "faltan 6 peticiones" in capsys.readouterr().out


def test_m2_con_internet_la_conexion_que_falla_si_es_de_google(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: urllib.error.URLError("reset")})
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3  # las demás siguen
    (comprobacion,) = google.comprobaciones
    assert "- Peticiones con alguna falla rápida de Google: 1." in _progreso(carpeta)
    # La comprobación no lleva la clave ni nada de la petición: solo toca la dirección de Google.
    assert comprobacion.full_url == URL_BASE
    assert comprobacion.data is None
    assert CLAVE not in f"{comprobacion.full_url} {comprobacion.header_items()}"


@pytest.mark.parametrize(
    ("falla", "tarda"), [(_http(503), 2.5), (TimeoutError("timed out"), 300.0)]
)
def test_m2_la_conexion_solo_se_comprueba_si_google_no_contesto_y_fue_rapido(
    tmp_path: Path, generado: Path, falla: BaseException, tarda: float
):
    """Un 503 lo contestó Google. El corte de 90 s o más cuenta como fallida, como en Sílice."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: falla}, tardanzas={1: tarda}, hay_red=False)
    _orden("correr", carpeta, reloj, google)
    assert google.comprobaciones == []
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3


def test_m2_una_sola_falla_el_9_y_ninguna_orden_mas_dice_cuantas_y_cuando(
    tmp_path: Path, generado: Path
):
    """Antes el informe decía «una falla rápida cada vez» también de la que salió una sola vez."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = _dia(16)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == 6
    informe = _medida(carpeta, reloj)[2]
    repetidas = informe.split("## Las fallas rápidas de Google\n\n")[1].split("\n\n")[0]
    assert re.fullmatch(
        r"- COT-001, corrida [123]: 1 falla rápida de Google \(la última, el 09/01/2027 a las "
        r"12:00\); no había contestado al cerrar la ventana y cuenta como fallida por falla del "
        r"servicio\.",
        repetidas,
    )
    assert "cada vez" not in informe + _progreso(carpeta)


# --- una revisión de B va en una sola casilla -----------------------------------------------------


def test_en_b_la_falla_del_servicio_no_cuenta_tambien_como_tope_de_tiempo(
    tmp_path: Path, generado: Path
):
    """Un turno 1 de 80 s y un turno 2 con un 503 a los 45 s suman 125 s, más que los 120 de
    RNF-34, pero la revisión terminó por el error de Google, no por el tope."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(14))
    google = Google(
        reloj, {7: _http(503)}, fila=_fila(generado), turno_2=True, tardanzas={4: 80.0, 5: 80.0,
        6: 80.0, 7: 45.0},
    )  # fmt: skip
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[6] == ("B", 2)
    _, b, _ = _medida(carpeta, reloj)
    assert (b["tope_de_tiempo"]["total"], b["fallas_del_servicio"]["total"]) == (0, 1)


# --- M3: los mutantes que sobrevivieron -----------------------------------------------------------


def test_m3_la_que_fallo_y_despues_contesto_no_es_falla_aunque_la_ventana_termine(
    tmp_path: Path, generado: Path
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503), 4: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = _dia(1)
    assert _orden("correr", carpeta, reloj, google) == 0
    reloj.ahora = CIERRE + DIA
    assert _orden("correr", carpeta, reloj, google) == 0
    assert "por falla del servicio" not in _progreso(carpeta)
    a, b, _ = _medida(carpeta, reloj)
    assert (a["fallas_del_servicio"]["total"], b["fallas_del_servicio"]["total"]) == (0, 0)
    assert {c["estado"] for x in a["corridas"] for c in x["cotizaciones"]} == {"completa"}


def test_m3_la_que_fallo_y_despues_paso_de_90_segundos_cuenta_solo_como_tope(
    tmp_path: Path, generado: Path
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(13))
    google = Google(reloj, {1: _http(503), 7: _http(503)}, tardanzas={7: 95.0})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = _dia(14)
    assert _orden("correr", carpeta, reloj, google) == 0
    reloj.ahora = CIERRE + DIA  # ya no queda otro día: la falla del 22 no la pasa a la otra cuenta
    assert _orden("correr", carpeta, reloj, google) == 0
    progreso = _progreso(carpeta)
    assert "no se repiten): 1 de la lectura de cotizaciones y 0 de la revisión" in progreso
    assert "por falla del servicio" not in progreso
    a, _, _ = _medida(carpeta, reloj)
    assert (a["tope_de_tiempo"]["total"], a["fallas_del_servicio"]["total"]) == (1, 0)


def test_m3_el_ultimo_dia_no_se_anuncia_que_la_cerrada_se_repite(
    tmp_path: Path, generado: Path, capsys
):
    """El 23 falla la 1.ª (ya no se repite) y la 2.ª recibe un 429: quedan 2 de A y las 3 de B."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(14))
    google = Google(reloj, {1: _http(503), 2: _http(429, CUPO)})
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert "se repiten solas" not in salida
    assert "Google pidió esperar un minuto" in salida
    assert "quedan 5 peticiones" in salida


def test_m3_la_respuesta_de_90_segundos_o_mas_se_resta_una_sola_vez(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {2: _http(429, CUPO)}, tardanzas={1: 95.0})
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    assert "quedan 5 peticiones" in capsys.readouterr().out


def test_m3_con_una_falla_y_un_429_se_dicen_las_dos_cosas(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503), 2: _http(429, CUPO)})
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert "Google pidió esperar un minuto" in salida
    assert "1 petición tuvo una falla de Google y se repite sola" in salida


def test_m3_con_una_falla_y_el_cupo_lleno_se_dicen_las_dos_cosas(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado, cotizaciones=8)  # 24 de A: el cupo corta en 20
    reloj = Reloj()
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, Google(reloj, {1: _http(503)})) == 1
    salida = capsys.readouterr().out
    assert "el límite diario de la capa gratuita" in salida
    assert "1 petición tuvo una falla de Google y se repite sola" in salida


def test_m3_la_hora_de_volver_es_la_de_la_ultima_falla(tmp_path: Path, generado: Path, capsys):
    """La 1.ª falla a las 12:00:02 y la 2.ª, que sale 13 s después de la 1.ª, a las 12:01:33."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: _http(503), 2: _http(503)}, tardanzas={2: 80.0})
    capsys.readouterr()
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert "2 peticiones tuvieron una falla de Google" in salida
    assert "se repiten solas desde el 10/01/2027 a las 12:01" in salida


def test_m3_dos_revisiones_sin_respuesta_suman_dos(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(14))
    assert _orden("correr", carpeta, reloj, Google(reloj, {4: _http(503), 5: _http(503)})) == 0
    _, b, _ = _medida(carpeta, reloj)
    aparte = b["fallas_del_servicio"]
    assert (aparte["total"], sorted(aparte["por_corrida"])) == (2, [0, 1, 1])


# --- lo que enseñó la corrida en miniatura del 2026-12-25 -----------------------------------------


def test_cada_error_de_google_queda_con_la_clave_de_la_corrida_que_fallo(
    tmp_path: Path, generado: Path
):
    """Las tres corridas de un caso envían el mismo cuerpo: la falla de la corrida 3 quedaba en
    `errores_de_google.jsonl` con la clave de la corrida 1."""
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {n: _http(503) for n in range(1, 7)})
    assert _orden("correr", carpeta, reloj, google) == 1
    fallidas = [e["clave"] for e in _eventos(carpeta) if e["evento"] == "falla"]
    assert len(set(fallidas)) == 6  # tres de A y tres de B
    assert [e["clave"] for e in capa_gratuita.errores_de_google(carpeta)] == fallidas


def test_lo_que_es_uno_solo_va_en_singular(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj(_dia(13))  # el 22: falta un día
    assert _orden("correr", carpeta, reloj, Google(reloj, {2: _http(503)})) == 1
    salida = capsys.readouterr().out
    assert "Falta 1 día para el 23/01/2027; queda 1 petición (y hasta 0 turnos" in salida
    assert "a 20 por día, 1 día como mucho." in salida
    assert "1 petición tuvo una falla de Google y se repite sola desde el 23/01/2027" in salida
