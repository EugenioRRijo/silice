"""La Hoja frente al catalogo y la moneda del caso: lo que las rutas de la Hoja
(`api/rutas/hoja.py`, `hoja_lecturas.py` y `hoja_cadena.py`) pedian al nucleo por su cuenta
(lote 8 de validacion, 2026-12-09). Las rutas solo traducen HTTP; aqui se abre `Catalogo` sobre
la sesion del caso.

Vive fuera de `aplicacion/hoja/`, que esta sellado (`tests/unit/test_sellos_de_reglas.py`): solo
lo llama, sin cambiarlo.

`CatalogoIncompleto` se nombra desde aqui porque es el error que lanzan estos casos de uso y los de
guardar y crear versiones de la Hoja cuando al catalogo le falta una composicion, un precio o un
rendimiento vigente. Las rutas de la Hoja lo traducen con su propio texto («No se guardó nada: …»,
«No se pudo comparar: …»), no con el 409 generico de `api/errores.py`; lo importan de aqui para no
entrar a `core.catalog`.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from aplicacion import hoja, hoja_lineas_apu
from core.budget.moneda import moneda_del_proyecto
from core.catalog import Catalogo, CatalogoIncompleto

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core import models

__all__ = [
    "CatalogoIncompleto",
    "abrir_version_del_caso",
    "antes_y_despues_del_caso",
    "moneda_de_la_obra",
]


def moneda_de_la_obra(sesion: Session, proyecto: models.Proyecto) -> str:
    """La moneda de la obra: la declarada o, sin ella, la de su version vigente (o la del sistema
    si no tiene ninguna; `core.budget.moneda.moneda_del_proyecto`)."""
    return moneda_del_proyecto(sesion, proyecto)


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
