"""La huella de un caso construido: UNA sola regla para el manifiesto y para `CasoConstruido`.

Los bytes tal cual para un PDF, una PNG o una JPEG (su firma o su contenido llevan `0D 0A` y
cambiarlos los corrompe); el texto (`.txt`) con los finales de línea LF, para que la huella sea la
misma en Windows (`core.autocrlf`) y en Linux. Vive en `asistente/` y no en `scripts/` para que lo
importen las dos partes sin que el producto dependa de los scripts de medición.
"""

from __future__ import annotations

import hashlib
from typing import Final

__all__ = ["huella_de_caso"]

_DE_TEXTO: Final = frozenset({".txt"})


def huella_de_caso(datos: bytes, sufijo: str) -> str:
    """El SHA-256 de los `datos` de un archivo de extensión `sufijo` (con punto)."""
    if sufijo.lower() in _DE_TEXTO:
        datos = datos.replace(b"\r\n", b"\n")
    return hashlib.sha256(datos).hexdigest()
