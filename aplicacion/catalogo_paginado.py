"""R12 (H18): partidas e insumos del catálogo por páginas, sin tocar `core/catalog/`.

El orden es el de `Catalogo.partidas` y `Catalogo.insumos` (por código). Sin `limite` ni `desde`
devuelven toda la lista, como hoy.
"""

from __future__ import annotations

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from core import models
from core.contracts.dominio import Dominio


def _pagina[T](
    consulta: Select[tuple[T]], limite: int | None, desde: int | None
) -> Select[tuple[T]]:
    if limite is not None:
        consulta = consulta.limit(limite)
    if desde:
        consulta = consulta.offset(desde)
    return consulta


def partidas_paginadas(
    sesion: Session, dominio: Dominio | None, limite: int | None, desde: int | None
) -> list[models.Partida]:
    consulta = select(models.Partida).order_by(models.Partida.codigo)
    if dominio is not None:
        consulta = consulta.where(models.Partida.dominio == str(dominio))
    return list(sesion.scalars(_pagina(consulta, limite, desde)))


def insumos_paginados(
    sesion: Session, limite: int | None, desde: int | None
) -> list[models.Insumo]:
    consulta = select(models.Insumo).order_by(models.Insumo.codigo)
    return list(sesion.scalars(_pagina(consulta, limite, desde)))
