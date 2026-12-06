"""R12 (H18): una página de partidas o insumos del catálogo, sin tocar `core/catalog/`.

El orden y el filtro de dominio los decide `Catalogo` (una sola vez, en el núcleo); aquí solo se
corta la lista que ya devolvió. Sin `limite` ni `desde` la página es la lista entera, como antes.

Costo aceptado: se leen todas las filas del catálogo y se corta en memoria. El catálogo tiene
cientos o pocos miles de filas en un SQLite local; lo que pidió el tutor (H18) es no mandar todo
por la red cuando se pide una página, no ahorrar la lectura.
"""

from __future__ import annotations

from collections.abc import Sequence


def pagina[T](filas: Sequence[T], limite: int | None, desde: int | None) -> list[T]:
    """Las `limite` filas que siguen a las primeras `desde`; sin dato, no se salta ni se corta."""
    inicio = desde or 0
    fin = None if limite is None else inicio + limite
    return list(filas[inicio:fin])
