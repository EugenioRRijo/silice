"""Errores de aplicación compartidos por varias pantallas y por la API (RM-1).

`HojaInvalida` nació en `ui/hoja.py`; vive aquí para que `aplicacion/` y `api/` la usen sin
importar `ui/`. `ui.hoja` la reimporta con el mismo nombre: es la misma clase, así que todos los
`except HojaInvalida` y `pytest.raises(HojaInvalida)` siguen valiendo.

`CatalogoIncompleto` (al catalogo le falta una composicion, un precio o una lista vigente) nace en
`core.catalog`; `api/` lo toma de aqui para no entrar al nucleo (lote 8 de validacion,
2026-12-09). Es la misma clase, no una copia: el manejador global de `api/errores.py` y los
`except` de las rutas la atrapan igual.
"""

from __future__ import annotations

from core.catalog import CatalogoIncompleto

__all__ = ["CatalogoIncompleto", "HojaInvalida"]


class HojaInvalida(ValueError):  # noqa: N818
    """Una fila (o el conjunto) del borrador no forma un espacio valido; dice cual y por que."""
