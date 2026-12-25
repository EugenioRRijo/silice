"""Los mensajes de la lectura de cotizaciones que ve la persona no hablan de «IA», «proveedor» ni
«modelo» (D1 de la revisión de diseño de B, 2026-12-14, aplicado también a A): dicen «la lectura
automática», como la pantalla de «Leer la cotización» y la de «Revisión de sentido»."""

from __future__ import annotations

import re

import pytest

from asistente.cotizaciones import envio, servicio

_JERGA = re.compile(r"\bIA\b|proveedor|modelo", re.IGNORECASE)

_MENSAJES = [
    *envio._MENSAJES.values(),
    *servicio._NEGATIVAS.values(),
    *(mensaje for _, mensaje in servicio._FINES.values()),
]


@pytest.mark.parametrize("mensaje", _MENSAJES)
def test_ningun_mensaje_para_la_persona_trae_jerga(mensaje: str) -> None:
    assert _JERGA.search(mensaje) is None, mensaje
