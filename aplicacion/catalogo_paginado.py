"""R12 (H18): una página de partidas o insumos del catálogo, sin tocar `core/catalog/`.

El orden y el filtro de dominio los decide `Catalogo` (una sola vez, en el núcleo); aquí solo se
corta la lista que ya devolvió. Sin `limite` ni `desde` la página es la lista entera, como antes.

Costo aceptado: se leen todas las filas del catálogo y se corta en memoria. El catálogo tiene
cientos o pocos miles de filas en un SQLite local; lo que pidió el tutor (H18) es no mandar todo
por la red cuando se pide una página, no ahorrar la lectura.

Desde el 2026-12-09 aquí se lee también la página del caso (`pagina_de_partidas`,
`pagina_de_insumos`): las rutas del catálogo solo traducen HTTP y no abren `Catalogo` por su cuenta.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import TYPE_CHECKING

from core.catalog import Catalogo, CatalogoIncompleto

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core import models
    from core.contracts.dominio import Dominio


def pagina[T](filas: Sequence[T], limite: int | None, desde: int | None) -> list[T]:
    """Las `limite` filas que siguen a las primeras `desde`; sin dato, no se salta ni se corta."""
    inicio = desde or 0
    fin = None if limite is None else inicio + limite
    return list(filas[inicio:fin])


def pagina_de_partidas(
    sesion: Session, dominio: Dominio | None, limite: int | None, desde: int | None
) -> list[models.Partida]:
    """Una página de las partidas del catálogo del caso, por código y del `dominio` si se da
    (`GET /partidas`)."""
    return pagina(Catalogo(sesion).partidas(dominio), limite, desde)


def pagina_de_insumos(
    sesion: Session, limite: int | None, desde: int | None
) -> list[tuple[models.Insumo, Decimal | None]]:
    """Una página de los insumos del catálogo del caso, por código, cada uno con su precio en la
    lista vigente; `None` si no está en ella o si no hay lista vigente (`GET /insumos`)."""
    catalogo = Catalogo(sesion)
    try:
        lista = catalogo.lista_vigente()
    except CatalogoIncompleto:
        precios: dict[int, Decimal] = {}
    else:
        precios = {precio.insumo_id: precio.precio for precio in lista.precios}
    return [
        (insumo, precios.get(insumo.id)) for insumo in pagina(catalogo.insumos(), limite, desde)
    ]
