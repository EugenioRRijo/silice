"""Errores del núcleo que la API traduce, con una sola puerta en `aplicacion/` (lote 8 de
validación, 2026-12-09; m3 de su revisión de arquitectura).

`CatalogoIncompleto` (al catálogo le falta una composición, un precio, un rendimiento o una lista
vigente) nace en `core.catalog`; `api/` lo toma de aquí para no entrar al núcleo. Es la misma
clase, no una copia: el manejador global de `api/errores.py` y los `except` de las rutas la atrapan
igual.

No vive en `aplicacion/errores.py` (RM-1) porque ese archivo está entre los `archivos_del_auditor`
congelados del experimento (`asistente/experimento/protocolo.json`;
`tests/unit/test_experimento_congelado_vigente.py`).
"""

from __future__ import annotations

from core.catalog import CatalogoIncompleto

__all__ = ["CatalogoIncompleto"]
