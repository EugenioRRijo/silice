"""Medición de las capacidades de IA de la tesis contra su alternativa por reglas (Etapa 0).

Lo que comparten el banco, la línea base y la medición, cada cosa en un solo lugar:

- `leer_cifra`: la ÚNICA lectura de cifras de la medición; solo llama a
  `aplicacion.cifras.cifra_escrita` (coma decimal, punto de miles).
- `MESES`: los nombres de los meses con que el banco escribe una fecha y la línea base la lee.
- `Extraccion` y `Extractor`: el contrato de todo extractor de cotizaciones, el de reglas de hoy y
  el de IA que vendrá.
- `destino_seguro` y `DestinoInvalido`: los informes y el banco completo se escriben fuera de todo
  repositorio y sin sobrescribir (NORMAS §1).
"""

from __future__ import annotations

from collections.abc import Set
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Protocol, runtime_checkable

from aplicacion.cifras import CifraInvalida, cifra_escrita
from scripts.medir_auditoria_libro import _destino_seguro

__all__ = [
    "MESES",
    "DestinoInvalido",
    "Extraccion",
    "Extractor",
    "destino_seguro",
    "leer_cifra",
]

MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre")  # fmt: skip


def leer_cifra(escrita: object) -> Decimal | None:
    """La cifra de `escrita` leída con `cifra_escrita`, o `None` si no es texto o no sigue la regla
    («1,250.00», «22.50», «mil»): una cifra ilegible se descarta, nunca se adivina."""
    if not isinstance(escrita, str):
        return None
    try:
        return cifra_escrita(escrita)
    except CifraInvalida:
        return None


@dataclass(frozen=True)
class Extraccion:
    """Lo que un extractor propone para una cotización. `leida` en falso y `motivo` dicen que no la
    pudo leer (no que no tenga líneas)."""

    lineas: list[dict] = field(default_factory=list)
    leida: bool = True
    motivo: str | None = None


@runtime_checkable
class Extractor(Protocol):
    """Un extractor de cotizaciones: `formatos` son los que lee (de los demás devuelve una
    `Extraccion` no leída, con su motivo) y `extraer` propone las líneas de una cotización."""

    nombre: str
    formatos: Set[str]

    def extraer(self, ruta: Path, formato: str) -> Extraccion: ...


class DestinoInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """El destino de un informe o de un banco cae en un repositorio o ya existe."""


def destino_seguro(destino: Path, raiz_repo: Path) -> Path:
    """`destino` resuelto si cae fuera de todo repositorio y no existe; si no, `DestinoInvalido`.

    Es la regla de las demás mediciones (`_destino_seguro` de `scripts/medir_auditoria_libro.py`):
    fuera de `raiz_repo`, de su checkout principal si es un worktree y de cualquier carpeta con
    `.git`, y sin sobrescribir. La usan los informes de `medir_cotizaciones.py` y el banco completo
    de `banco_cotizaciones.py`; este es su único punto de entrada desde `medicion_ia`, y traduce
    sus dos negativas a `DestinoInvalido` para que quien llama no confunda un error de destino con
    un defecto del programa."""
    try:
        return _destino_seguro(destino, raiz_repo)
    except (ValueError, FileExistsError) as error:
        raise DestinoInvalido(str(error)) from None
