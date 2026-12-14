"""Archivos de líneas JSON que solo crecen, y su corte a mitad de escritura (T11 de A).

Vive en `asistente/` desde T12 (antes `scripts/medicion_ia/jsonl.py`): lo usan el diario y las
grabaciones de la corrida y el archivo de `ClienteUnoPorUno` (`asistente/proveedores/gemini.py`), y
`asistente/` no puede importar `scripts/` (`tests/unit/test_arquitectura_asistente.py`).

`diario.jsonl` y `grabaciones.jsonl` se escriben línea por línea. Si el equipo se apaga a mitad de
una, queda al final una línea cortada. Esa y solo esa se tolera: la ÚLTIMA línea, si no termina en
`\\n` y no es JSON, se ignora al leer y se trunca antes de anotar más. Una línea mala en medio, o la
última si termina en `\\n`, es un archivo dudoso y quien lee lo dice.

Una última línea que es JSON pero no termina en `\\n` (el corte fue justo antes del salto) se
conserva: al anotar se le agrega el salto antes de la línea nueva.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

__all__ = ["anexar_linea", "lineas_del_archivo"]


def _es_json(texto: bytes) -> bool:
    try:
        json.loads(texto)
    except ValueError:  # JSONDecodeError y UnicodeDecodeError son ValueError
        return False
    return True


def _cola_cortada(datos: bytes) -> int:
    """Dónde empieza la última línea si quedó cortada (sin `\\n` y sin ser JSON); si no, `-1`."""
    if not datos or datos.endswith(b"\n"):
        return -1
    inicio = datos.rfind(b"\n") + 1
    cola = datos[inicio:]
    return -1 if not cola.strip() or _es_json(cola) else inicio


def lineas_del_archivo(ruta: Path) -> list[tuple[int, str]]:
    """Las líneas con texto de `ruta` con su número (desde 1), sin la última si quedó cortada."""
    if not ruta.is_file():
        return []
    datos = ruta.read_bytes()
    corte = _cola_cortada(datos)
    if corte >= 0:
        datos = datos[:corte]
    texto = datos.decode("utf-8")
    return [(n, t) for n, t in enumerate(texto.splitlines(), 1) if t.strip()]


def anexar_linea(ruta: Path, linea: str) -> None:
    """Agrega `linea` al final de `ruta`, con `flush` y `fsync`; antes repara el corte de una
    escritura anterior (recorta la línea cortada o agrega el `\\n` que le faltó a la completa)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a+b") as archivo:
        archivo.seek(0)
        datos = archivo.read()
        corte = _cola_cortada(datos)
        if corte >= 0:
            archivo.truncate(corte)
        elif datos and not datos.endswith(b"\n"):
            archivo.write(b"\n")
        archivo.seek(0, os.SEEK_END)
        archivo.write(linea.encode("utf-8") + b"\n")
        archivo.flush()
        os.fsync(archivo.fileno())
