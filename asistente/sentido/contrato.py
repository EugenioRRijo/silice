"""El contrato de la capacidad B (especificación de B, §2.3): lo que un revisor de sentido recibe de
cada partida y lo que devuelve.

- `TipoSentido` y `TIPOS_SENTIDO`: los cuatro tipos del catálogo mínimo (protocolo de evaluación,
  §4.3), y `tipo_sentido`, la única lectura de un tipo escrito.
- `Componente` y `PartidaVista`: lo que el revisor ve de una partida, sin precios.
- `Aviso` y `Revisor`: lo que un revisor señala y el contrato de todo revisor, el de palabras clave
  de la medición y el de IA.

Vivía en `scripts/medicion_ia/__init__.py`; vive aquí porque la API no puede importar `scripts`
(`tests/unit/test_arquitectura.py`, `PROHIBIDOS_EN_API`). La medición lo importa de aquí.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Final, Protocol, runtime_checkable

__all__ = [
    "CODIGO_DE",
    "TEXTO_DE",
    "TIPOS_SENTIDO",
    "Aviso",
    "Componente",
    "PartidaVista",
    "Revisor",
    "TipoSentido",
    "tipo_sentido",
]


class TipoSentido(StrEnum):
    """Los tipos de error de sentido del catálogo mínimo (protocolo de evaluación, §4.3)."""

    COMPONENTE_FALTANTE = "componente_faltante"
    RENDIMIENTO_FUERA_DE_RANGO = "rendimiento_fuera_de_rango"
    UNIDAD_INCORRECTA = "unidad_incorrecta"
    PARTIDA_DUPLICADA = "partida_duplicada"


#: Los tipos en el orden del catálogo (el de los informes).
TIPOS_SENTIDO = tuple(TipoSentido)
#: El código que ve la persona (S1 a S4, especificación §1) y el nombre del tipo en palabras.
CODIGO_DE: Final[Mapping[TipoSentido, str]] = {
    tipo: f"S{numero}" for numero, tipo in enumerate(TIPOS_SENTIDO, start=1)
}
TEXTO_DE: Final[Mapping[TipoSentido, str]] = {
    TipoSentido.COMPONENTE_FALTANTE: "Componente faltante",
    TipoSentido.RENDIMIENTO_FUERA_DE_RANGO: "Rendimiento fuera de rango",
    TipoSentido.UNIDAD_INCORRECTA: "Unidad incorrecta",
    TipoSentido.PARTIDA_DUPLICADA: "Partida duplicada",
}


def tipo_sentido(valor: str) -> TipoSentido:
    """El tipo como `TipoSentido`; `ValueError` que nombra el tipo si no está en el catálogo."""
    try:
        return TipoSentido(valor)
    except ValueError:
        validos = ", ".join(TIPOS_SENTIDO)
        raise ValueError(f"tipo «{valor}» desconocido; los tipos son {validos}") from None


@dataclass(frozen=True)
class Componente:
    """Un insumo de un APU tal como el revisor lo recibe: sin precio."""

    codigo: str
    descripcion: str
    unidad: str
    cantidad: Decimal
    celda: str  # la de la cantidad


@dataclass(frozen=True)
class PartidaVista:
    """Lo que el revisor ve de una partida (diseño de la cadena con IA, §3, fila C2). `fila` es la
    del PRESUPUESTO. Una partida sin hoja APU (`hoja` en `None`) no tiene rendimiento ni
    componentes. `celdas` va por dato: `descripcion`, `unidad` y, si hay APU, `rendimiento`.

    No es la `PartidaVista` del catálogo de partidas (`asistente.catalogo`): se importa siempre
    cualificada."""

    fila: int
    descripcion: str
    unidad: str
    hoja: str | None
    rendimiento: Decimal | None
    componentes: tuple[Componente, ...]
    celdas: Mapping[str, str]

    def __post_init__(self) -> None:
        if (self.hoja is None) != (self.rendimiento is None):
            raise ValueError("una partida tiene rendimiento si y solo si tiene hoja APU")
        if self.hoja is None and self.componentes:
            raise ValueError("una partida sin hoja APU no tiene componentes")
        esperadas = {"descripcion", "unidad"} | ({"rendimiento"} if self.hoja else set())
        if set(self.celdas) != esperadas:
            raise ValueError(f"las celdas de la partida deben ser {sorted(esperadas)}")


@dataclass(frozen=True)
class Aviso:
    """Lo que un revisor señala en una partida: el tipo, la evidencia en palabras y sus celdas."""

    fila: int
    tipo: TipoSentido
    evidencia: str
    celdas: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "tipo", tipo_sentido(self.tipo))


@runtime_checkable
class Revisor(Protocol):
    """Un revisor de sentido: recibe las partidas de UN libro (la duplicada necesita verlas todas)
    y devuelve sus avisos. El de palabras clave de la medición y el de IA cumplen lo mismo."""

    nombre: str

    def revisar(self, partidas: Sequence[PartidaVista]) -> list[Aviso]: ...
