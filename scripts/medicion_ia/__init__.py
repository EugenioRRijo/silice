"""Medición de las capacidades de IA de la tesis contra su alternativa por reglas (Etapa 0).

Lo que comparten los bancos, las líneas base y las mediciones, cada cosa en un solo lugar:

- `leer_cifra`: la ÚNICA lectura de cifras de la medición; solo llama a
  `aplicacion.cifras.cifra_escrita` (coma decimal, punto de miles).
- `MESES`: los nombres de los meses con que el banco escribe una fecha y la línea base la lee.
- Capacidad A (cotizaciones): `Formato` (los formatos en que llega una cotización), `Extraccion`
  y `Extractor`, el contrato de todo extractor, el de reglas de hoy y el de IA que vendrá.
- Capacidad B (sentido de los APU): `ErrorSembrado` (una entrada de la clave) y `TIPO_AGREGADO`
  (el tipo de un error que quien siembra agregó al catálogo mínimo). El contrato
  (`TipoSentido` y `TIPOS_SENTIDO`, `Componente`, `PartidaVista`, `Aviso` y `Revisor`) vive en
  `asistente.sentido.contrato` (la API no puede importar `scripts`) y se reexporta aquí.
- `destino_seguro` y `DestinoInvalido`: los informes y los bancos completos se escriben fuera de
  todo repositorio y sin sobrescribir (NORMAS §1).
- `BancoInvalido`, `leer_json` y `dentro_del_banco`: la lectura de un banco del disco, con la
  misma negativa en los dos bancos.
- `huella_lf`: el SHA-256 de un archivo de texto con fin de línea LF, el mismo en Windows y Linux,
  para el manifiesto de cada medición.
"""

from __future__ import annotations

import json
from collections.abc import Set
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Final, Literal, Protocol, runtime_checkable

from aplicacion.cifras import CifraInvalida, cifra_escrita
from asistente.cotizaciones.huella import huella_de_texto
from asistente.sentido.contrato import (
    TIPOS_SENTIDO,
    Aviso,
    Componente,
    PartidaVista,
    Revisor,
    TipoSentido,
    tipo_sentido,
)
from scripts.medir_auditoria_libro import _destino_seguro

__all__ = [
    "MESES",
    "TIPOS_SENTIDO",
    "TIPO_AGREGADO",
    "Aviso",
    "BancoInvalido",
    "Componente",
    "DestinoInvalido",
    "ErrorSembrado",
    "Extraccion",
    "Extractor",
    "Formato",
    "PartidaVista",
    "Revisor",
    "TipoSentido",
    "dentro_del_banco",
    "destino_seguro",
    "huella_lf",
    "leer_json",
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


def huella_lf(ruta: Path) -> str:
    """SHA-256 del archivo con finales LF: el mismo en Windows (core.autocrlf) y en Linux."""
    return huella_de_texto(Path(ruta).read_bytes())


# --- capacidad A: cotizaciones ----------------------------------------------------------------


class Formato(StrEnum):
    """Los formatos en que llega una cotización, que son los tres por los que se informa todo
    (protocolo §3.2). Una imagen es una PNG o una JPEG: la extensión no cambia el formato."""

    TEXTO = "texto"
    PDF = "pdf"
    IMAGEN = "imagen"


@dataclass(frozen=True)
class Extraccion:
    """Lo que un extractor propone para una cotización. `leida` en falso y `motivo` dicen que no la
    pudo leer (no que no tenga líneas). Solo hay dos formas legales, y las demás no se construyen:

    - leída: las líneas que propone (pueden ser ninguna) y sin motivo;
    - no leída: sin líneas y con un motivo escrito."""

    lineas: list[dict] = field(default_factory=list)
    leida: bool = True
    motivo: str | None = None

    def __post_init__(self) -> None:
        if self.leida and self.motivo is not None:
            raise ValueError("una extracción leída no lleva motivo")
        if not self.leida and (self.lineas or not (self.motivo or "").strip()):
            raise ValueError("una extracción no leída no trae líneas y dice por qué")


@runtime_checkable
class Extractor(Protocol):
    """Un extractor de cotizaciones: `formatos` son los que lee (de los demás devuelve una
    `Extraccion` no leída, con su motivo) y `extraer` propone las líneas de una cotización."""

    nombre: str
    formatos: Set[Formato]

    def extraer(self, ruta: Path, formato: Formato) -> Extraccion: ...


# --- capacidad B: sentido de los APU ----------------------------------------------------------


#: El tipo de un error que quien siembra agregó a su catálogo (protocolo §4.3). Ningún sistema lo
#: conoce: cuenta en lo sembrado (§4.5) y ningún `Aviso` lo puede llevar.
TIPO_AGREGADO: Final = "agregado"


@dataclass(frozen=True)
class ErrorSembrado:
    """Una entrada de la clave: el error sembrado en la partida `fila` del libro `libro`. `par` es
    la fila de la partida original de una `partida_duplicada` (y solo de ella)."""

    libro: str
    fila: int
    tipo: TipoSentido | Literal["agregado"]
    cambio: str
    original: str
    celdas: tuple[str, ...]
    par: int | None = None

    def __post_init__(self) -> None:
        if self.tipo != TIPO_AGREGADO:
            object.__setattr__(self, "tipo", tipo_sentido(self.tipo))
        if (self.tipo is TipoSentido.PARTIDA_DUPLICADA) != (self.par is not None):
            raise ValueError("el par va en la partida_duplicada y solo en ella")


# --- leer un banco -------------------------------------------------------------------------------


class BancoInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """Un banco no tiene la forma que se mide (falta un archivo, un JSON es ilegible, una verdad,
    una vista o una clave están mal formadas, o el banco está vacío) o sus parámetros no caben. Se
    detecta al cargar, antes de medir y de escribir nada; el mensaje dice qué y dónde."""


def leer_json(ruta: Path) -> dict:
    """El objeto JSON de `ruta` (UTF-8); `BancoInvalido` si falta, no se lee o no es un objeto."""
    try:
        datos = json.loads(Path(ruta).read_bytes().decode("utf-8"))
    except FileNotFoundError:
        raise BancoInvalido(f"falta «{ruta.name}» en el banco") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise BancoInvalido(f"«{ruta.name}» no es un JSON legible") from None
    if not isinstance(datos, dict):
        raise BancoInvalido(f"«{ruta.name}» no es un objeto JSON")
    return datos


def dentro_del_banco(carpeta: Path, relativa: object, donde: str) -> Path:
    """La ruta de un archivo que nombra el índice; `BancoInvalido` si no es texto o si sale de la
    carpeta del banco. `donde` encabeza el mensaje (la cotización o el índice)."""
    if not isinstance(relativa, str):
        raise BancoInvalido(f"{donde}: el índice nombra un archivo que no es texto: {relativa!r}")
    ruta = (Path(carpeta) / relativa).resolve()
    if not ruta.is_relative_to(Path(carpeta).resolve()):
        raise BancoInvalido(f"{donde}: «{relativa}» queda fuera del banco")
    return ruta


# --- el destino de lo que se escribe ----------------------------------------------------------


class DestinoInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """El destino de un informe o de un banco cae en un repositorio o ya existe."""


def destino_seguro(destino: Path, raiz_repo: Path) -> Path:
    """`destino` resuelto si cae fuera de todo repositorio y no existe; si no, `DestinoInvalido`.

    Es la regla de las demás mediciones (`_destino_seguro` de `scripts/medir_auditoria_libro.py`):
    fuera de `raiz_repo`, de su checkout principal si es un worktree y de cualquier carpeta con
    `.git`, y sin sobrescribir. La usan los informes de `medir_cotizaciones.py` y
    `medir_sentido.py` y los bancos completos; este es su único punto de entrada desde
    `medicion_ia`, y traduce sus dos negativas a `DestinoInvalido` para que quien llama no confunda
    un error de destino con un defecto del programa."""
    try:
        return _destino_seguro(destino, raiz_repo)
    except (ValueError, FileExistsError) as error:
        raise DestinoInvalido(str(error)) from None
