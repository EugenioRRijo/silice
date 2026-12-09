"""La Hoja frente al catalogo y la moneda del caso, para UC-15 («Editar la hoja del proyecto»,
`docs/ERS.md`): lo que las rutas de la Hoja (`api/rutas/hoja.py`, `hoja_lecturas.py` y
`hoja_cadena.py`) pedian al nucleo por su cuenta (lote 8 de validacion, 2026-12-09). Las rutas
solo traducen HTTP; aqui se abre `Catalogo` sobre la sesion del caso.

`moneda_del_proyecto` (la moneda declarada de la obra o, sin ella, la de su version vigente o la
del sistema) es la de `core.budget.moneda`, reexportada con su mismo nombre para que las rutas no
entren al nucleo.

Vive fuera de `aplicacion/hoja/`, que esta sellado (`tests/unit/test_sellos_de_reglas.py`): solo
lo llama, sin cambiarlo.

Estos casos de uso, y los de guardar y crear versiones de la Hoja, lanzan `CatalogoIncompleto`
cuando al catalogo le falta una composicion, un precio o un rendimiento vigente. Las rutas de la
Hoja lo toman de `aplicacion.errores_del_nucleo` y lo traducen con su propio texto («No se guardó
nada: …», «No se pudo comparar: …»), no con el 409 generico de `api/errores.py`.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from aplicacion import hoja, hoja_lineas_apu
from core.budget.moneda import moneda_del_proyecto
from core.catalog import Catalogo

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

__all__ = [
    "abrir_version_del_caso",
    "antes_y_despues_del_caso",
    "moneda_del_proyecto",
]


def abrir_version_del_caso(
    sesion: Session,
    proyecto: str,
    version: str,
    *,
    fecha_evaluacion: date,
    responsable: str,
) -> hoja.VersionAbierta:
    """`aplicacion.hoja.abrir_version` con el catalogo del caso abierto en `sesion` (R2)."""
    return hoja.abrir_version(
        sesion,
        Catalogo(sesion),
        proyecto,
        version,
        fecha_evaluacion=fecha_evaluacion,
        responsable=responsable,
    )


def antes_y_despues_del_caso(
    sesion: Session, proyecto: str, version_nueva: str
) -> list[hoja_lineas_apu.PartidaAntesYDespues]:
    """`aplicacion.hoja_lineas_apu.antes_y_despues` con el catalogo del caso abierto en `sesion`
    (tarea 26: la version contra su linea base)."""
    return hoja_lineas_apu.antes_y_despues(sesion, proyecto, Catalogo(sesion), version_nueva)
