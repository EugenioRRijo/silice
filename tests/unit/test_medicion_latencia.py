"""F10 del peldaño 3: los segundos de la medición eran los de la reproducción, no lo que tardó
Google. El evento `respuesta` de `ClienteUnoPorUno` gana `recibida` (aditivo: lo demás no cambia),
y la latencia es `recibida - enviada`. Sin red: un transporte falso que adelanta un reloj falso.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from asistente.proveedores.gemini import ClienteUnoPorUno
from asistente.proveedores.trabajos import ErrorDeTransporte


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1_000_000.0

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.ahora += max(segundos, 0.0)


class Lento:
    """Contesta después de `tarda` segundos de reloj; la segunda petición da un 503."""

    def __init__(self, reloj: Reloj, tarda: float) -> None:
        self.reloj = reloj
        self.tarda = tarda
        self.llamadas = 0

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        self.llamadas += 1
        self.reloj.ahora += self.tarda
        if self.llamadas == 2:
            raise ErrorDeTransporte(503, "Gemini respondió 503.")
        return {"candidates": [], "usageMetadata": {}}


class _Peticion:
    def __init__(self, n: int) -> None:
        self.clave = f"{n:064x}"
        self.r = 1
        self.cuerpo = {"modelo": "gemini-helium", "cuerpo": {"contents": [n]}}
        self.fichas = 10
        self.tope_salida = 10


def _eventos(archivo: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in archivo.read_text(encoding="utf-8").splitlines()]


def test_f10_la_respuesta_guarda_cuando_se_recibio(tmp_path: Path, monkeypatch):
    # Con D2 = «Sí» el cliente envía la copia del cuerpo (sin rehacerla): basta para el reloj.
    from asistente.cotizaciones import envio

    monkeypatch.setattr(envio, "D2_VIGENTE", envio.D2.SI)
    reloj = Reloj()
    archivo = tmp_path / "uno_por_uno.jsonl"
    cliente = ClienteUnoPorUno(
        Lento(reloj, 7.5), archivo=archivo, reloj=reloj, esperar=reloj.esperar
    )
    cliente.crear("lote", [_Peticion(1), _Peticion(2)])
    eventos = _eventos(archivo)
    respuesta = next(e for e in eventos if e["evento"] == "respuesta")
    assert respuesta["recibida"] - respuesta["enviada"] == 7.5
    falla = next(e for e in eventos if e["evento"] == "falla")
    # P1 de la revisión de plazo-300: la falla también guarda cuándo llegó (7,5 s después)
    assert falla["recibida"] - falla["enviada"] == 7.5


# --- lo que tardó Google en cada respuesta, por clave (decisión del 2026-12-23) -------------------


def _anotar(archivo: Path, *eventos: dict[str, Any]) -> None:
    archivo.write_text("".join(json.dumps(e) + "\n" for e in eventos), encoding="utf-8")


def test_la_latencia_de_cada_clave_es_la_de_su_ultima_respuesta(tmp_path: Path):
    """`recibida - enviada` de cada `respuesta`, por clave. Como `respuestas_por_clave`, gana la
    última respuesta de una clave; una `falla` no tiene latencia (no midió a Google). Los
    instantes son exactos en binario: 190,5 - 100 = 90,5 y 1.089,75 - 1.000 = 89,75."""
    from scripts.medicion_ia.capa_gratuita import ENVIOS, latencias_de_google

    _anotar(
        tmp_path / ENVIOS,
        {"evento": "trabajo", "trabajo": "t1"},
        {"evento": "enviando", "trabajo": "t1", "clave": "a", "enviada": 100.0, "fichas": 1},
        {"evento": "respuesta", "trabajo": "t1", "clave": "a", "enviada": 100.0,
         "recibida": 190.5, "fichas": 1, "respuesta": {}},
        {"evento": "enviando", "trabajo": "t1", "clave": "b", "enviada": 200.0, "fichas": 1},
        {"evento": "falla", "trabajo": "t1", "clave": "b", "enviada": 200.0, "fichas": 1,
         "error": "Gemini respondió 503."},
        {"evento": "respuesta", "trabajo": "t1", "clave": "c", "enviada": 300.0,
         "recibida": 350.0, "fichas": 1, "respuesta": {}},
        {"evento": "respuesta", "trabajo": "t2", "clave": "c", "enviada": 1000.0,
         "recibida": 1089.75, "fichas": 1, "respuesta": {}},
        {"evento": "fin", "trabajo": "t1"},
    )  # fmt: skip
    assert latencias_de_google(tmp_path) == {"a": 90.5, "c": 89.75}


def test_p1_la_falla_con_hora_de_llegada_tiene_latencia_y_gana_el_ultimo_evento(tmp_path: Path):
    """P1: la falla que trae `recibida` mide a Google (un corte a los 300 s: d); la que no la trae
    (archivos de antes) no. Gana el último evento de la clave: la falla rápida de e que se repitió
    al día siguiente se mide por su respuesta (86.410 - 86.400 = 10)."""
    from scripts.medicion_ia.capa_gratuita import ENVIOS, latencias_de_google

    _anotar(
        tmp_path / ENVIOS,
        {"evento": "falla", "trabajo": "t1", "clave": "d", "enviada": 0.0, "recibida": 300.0,
         "fichas": 1, "error": "Sin conexión con Gemini (o no respondió a tiempo)."},
        {"evento": "falla", "trabajo": "t1", "clave": "e", "enviada": 0.0, "recibida": 2.0,
         "fichas": 1, "error": "Gemini respondió 503."},
        {"evento": "falla", "trabajo": "t1", "clave": "f", "enviada": 0.0, "fichas": 1,
         "error": "Gemini respondió 503."},
        {"evento": "respuesta", "trabajo": "t2", "clave": "e", "enviada": 86400.0,
         "recibida": 86410.0, "fichas": 1, "respuesta": {}},
    )  # fmt: skip
    assert latencias_de_google(tmp_path) == {"d": 300.0, "e": 10.0}


def test_p1_cortadas_son_las_de_90_segundos_o_mas():
    from scripts.medicion_ia.capa_gratuita import CORTE_DEL_PRODUCTO, cortadas

    assert CORTE_DEL_PRODUCTO == 90
    assert cortadas({"justo": 90.0, "antes": 89.75, "corte": 300.0, "rapida": 2.0}) == {
        "justo",
        "corte",
    }


def test_sin_archivo_de_envios_no_hay_latencias(tmp_path: Path):
    from scripts.medicion_ia.capa_gratuita import latencias_de_google

    assert latencias_de_google(tmp_path) == {}


def test_el_429_tiene_latencia_y_no_deja_la_peticion_en_vuelo(tmp_path: Path):
    """Nota y B1 de la revisión de #261: el `cupo` (un 429) cierra la petición con su hora; solo
    se cuenta como reenviada tras quedar en vuelo la que salió otra vez sin nada que la cerrara."""
    from scripts.medicion_ia.capa_gratuita import (
        ENVIOS,
        latencias_de_google,
        reenviadas_tras_quedar_en_vuelo,
    )

    _anotar(
        tmp_path / ENVIOS,
        {"evento": "enviando", "trabajo": "t1", "clave": "g", "enviada": 0.0, "fichas": 1},
        {"evento": "cupo", "trabajo": "t1", "clave": "g", "enviada": 0.0, "recibida": 95.0,
         "fichas": 1},
        {"evento": "enviando", "trabajo": "t1", "clave": "h", "enviada": 100.0, "fichas": 1},
        {"evento": "enviando", "trabajo": "t2", "clave": "g", "enviada": 86400.0, "fichas": 1},
        {"evento": "enviando", "trabajo": "t2", "clave": "h", "enviada": 86410.0, "fichas": 1},
        {"evento": "respuesta", "trabajo": "t2", "clave": "h", "enviada": 86410.0,
         "recibida": 86420.0, "fichas": 1, "respuesta": {}},
    )  # fmt: skip
    assert latencias_de_google(tmp_path) == {"g": 95.0, "h": 10.0}
    assert reenviadas_tras_quedar_en_vuelo(tmp_path) == ["h"]


def test_n1_el_rechazo_cierra_la_peticion_pero_no_mide_a_google(tmp_path: Path):
    """N1: un 400 o 403 (`rechazo`) cierra la petición, así que su reenvío no es «en vuelo»; pero
    no es una medida del modelo: no tiene latencia y no puede quedar cortada por el tope."""
    from scripts.medicion_ia.capa_gratuita import (
        ENVIOS,
        latencias_de_google,
        reenviadas_tras_quedar_en_vuelo,
    )

    _anotar(
        tmp_path / ENVIOS,
        {"evento": "enviando", "trabajo": "t1", "clave": "r", "enviada": 0.0, "fichas": 1},
        {"evento": "rechazo", "trabajo": "t1", "clave": "r", "enviada": 0.0, "recibida": 95.0,
         "fichas": 1, "codigo": 403, "error": "Google rechazó la clave."},
        {"evento": "enviando", "trabajo": "t2", "clave": "r", "enviada": 600.0, "fichas": 1},
    )  # fmt: skip
    assert latencias_de_google(tmp_path) == {}
    assert reenviadas_tras_quedar_en_vuelo(tmp_path) == []
