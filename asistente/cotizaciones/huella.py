"""Las huellas de la medición: UNA sola regla para el manifiesto y para `CasoConstruido`.

- `huella_de_caso`: los bytes tal cual para un PDF, una PNG o una JPEG (su firma o su contenido
  llevan `0D 0A` y cambiarlos los corrompe); el texto (`.txt`) con los finales de línea LF, para
  que la huella sea la misma en Windows (`core.autocrlf`) y en Linux.
- `huella_de_texto`: la de un archivo de texto con LF (la que el manifiesto llama `huella_lf`).
- `huella_del_manifiesto` (T12): el sello, el SHA-256 del JSON canónico del manifiesto (`a_json`,
  el único canonizador). Lo calcula `manifiesto_de_a` y lo comprueba `BancoSellado.abrir`.

Vive en `asistente/` y no en `scripts/` para que lo importen las dos partes sin que el producto
dependa de los scripts de medición.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Final

from asistente.proveedores.base import a_json

__all__ = ["huella_de_caso", "huella_de_texto", "huella_del_manifiesto"]

_DE_TEXTO: Final = frozenset({".txt"})


def huella_de_texto(datos: bytes) -> str:
    """El SHA-256 de un texto con los finales de línea LF."""
    return hashlib.sha256(datos.replace(b"\r\n", b"\n")).hexdigest()


def huella_de_caso(datos: bytes, sufijo: str) -> str:
    """El SHA-256 de los `datos` de un archivo de extensión `sufijo` (con punto)."""
    if sufijo.lower() in _DE_TEXTO:
        return huella_de_texto(datos)
    return hashlib.sha256(datos).hexdigest()


def huella_del_manifiesto(contenido: Mapping[str, object]) -> str:
    """El sello del manifiesto: el SHA-256 de su contenido (sin el `sha256`) en JSON canónico."""
    return hashlib.sha256(a_json(dict(contenido)).encode("utf-8")).hexdigest()
