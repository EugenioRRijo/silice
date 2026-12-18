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
        self.cuerpo = {"modelo": "gemini-4-hydrogen", "cuerpo": {"contents": [n]}}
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
    assert "recibida" not in falla  # solo la respuesta: una falla no mide a Google
