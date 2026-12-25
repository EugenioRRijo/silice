"""Lo que no cuadra en la entrega, dicho sin ningún valor (las reglas del ciego del paquete)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

__all__ = ["Revision", "lugar"]

_Hallazgos = dict[tuple[str, str], list[int | str]]


class Revision:
    """Lo que no cuadra en la entrega, sin decir ningún valor. Un **problema** impide preparar los
    bancos; un **aviso** no: lo lee Eugenio y decide. Cada uno dice dónde (el archivo o la hoja) y
    qué pasa; `cuales` son las filas de la clave o los casos donde pasa lo mismo, y salen juntos."""

    def __init__(self) -> None:
        self._problemas: _Hallazgos = {}
        self._avisos: _Hallazgos = {}

    def problema(self, donde: str, texto: str, *cuales: int | str) -> None:
        self._problemas.setdefault((donde, texto), []).extend(cuales)

    def problema_de(self, texto: str, codigos: Iterable[str]) -> None:
        """El mismo problema en cada cotización o libro de `codigos`, si hay alguno."""
        if codigos := sorted(codigos):
            self.problema("", texto, *codigos)

    def aviso(self, donde: str, texto: str, *cuales: int | str) -> None:
        self._avisos.setdefault((donde, texto), []).extend(cuales)

    @property
    def problemas(self) -> list[str]:
        return _escritos(self._problemas)

    @property
    def avisos(self) -> list[str]:
        return _escritos(self._avisos)


def _escritos(hallazgos: _Hallazgos) -> list[str]:
    return [f"{lugar(donde, cuales)}: {texto}" for (donde, texto), cuales in hallazgos.items()]


def lugar(donde: str, cuales: Sequence[int | str]) -> str:
    """«banco_A.zip», «Clave A, fila 3», «Clave A, filas 3, 5 y 7» o «A-003 y A-007»."""
    if not cuales:
        return donde
    lista = [str(c) for c in sorted(set(cuales), key=lambda c: (str(type(c)), c))]
    juntos = lista[0] if len(lista) == 1 else f"{', '.join(lista[:-1])} y {lista[-1]}"
    if isinstance(cuales[0], int):
        juntos = f"{'fila' if len(lista) == 1 else 'filas'} {juntos}"
    return f"{donde}, {juntos}" if donde else juntos
