"""La clave de cada petición y el contrato de la grabación (diseño de la corrida, §4; T11 de A).

- **La clave** de una petición es el SHA-256 del cuerpo exacto que se envía (canonizado con
  `a_json`, la única copia del canonizador, `asistente/proveedores/base.py`) más el índice de la
  repetición `r`, de 1 a k: `sha256(a_json(cuerpo) + "|" + r)`. La tarifa no entra, porque no
  cambia la respuesta. Si cambian las instrucciones, cambian todas las claves: es lo correcto.
- **La grabación** es una línea de `grabaciones.jsonl` con la respuesta de UNA petición, tal como
  llegó, o su falla técnica. Su JSON Schema vive en
  `tests/fixtures/medicion_ia/grabacion.schema.json` y toda grabación, real o de mentira, lo
  cumple; `Grabacion.de_linea` lo comprueba al entrar (se valida donde entra el dato).
- **Las grabaciones se escriben solo hacia adelante**: `anexar_grabacion` agrega una línea y no
  repite una idéntica, así recoger dos veces el mismo trabajo no duplica nada.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

from asistente.proveedores.base import Tarifa, Uso, a_json

__all__ = [
    "CLAVES_DE_GOOGLE",
    "GRATIS",
    "PAGADA",
    "Grabacion",
    "GrabacionInvalida",
    "Peticion",
    "anexar_grabacion",
    "clave_de_peticion",
    "leer_grabaciones",
    "respuestas_por_clave",
]

#: Los dos identificadores de clave de Google en el almacén de claves (§7): uno por proyecto.
GRATIS: Final = "tesis-gemini-gratis"
PAGADA: Final = "tesis-gemini-lotes"
CLAVES_DE_GOOGLE: Final = (GRATIS, PAGADA)
_CLAVE: Final = re.compile(r"^[0-9a-f]{64}$")
_FALLA_MAXIMA: Final = 200
_CAMPOS_DE_USO: Final = ("entrada", "salida", "cache_lectura", "cache_escritura")
_OBLIGATORIOS: Final = {"clave", "r", "uso", "tarifa", "clave_de_google"}
_PERMITIDOS: Final = _OBLIGATORIOS | {"respuesta_cruda", "falla_tecnica"}


class GrabacionInvalida(ValueError):  # noqa: N818 (nombre de dominio)
    """Una línea de grabación no cumple el contrato."""


def clave_de_peticion(cuerpo: Mapping[str, object], r: int) -> str:
    """La clave de la petición con ese `cuerpo` en su repetición `r` (de 1 a k)."""
    if isinstance(r, bool) or not isinstance(r, int) or r < 1:
        raise ValueError(f"la repetición va de 1 a k, no {r!r}")
    return hashlib.sha256(f"{a_json(cuerpo)}|{r}".encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Peticion:
    """Una petición lista para enviar: su clave, su cuerpo y lo que la cota necesita.

    `fichas` es `fichas_de_entrada_cota` de lo que se envía (la única cuenta) y `tope_salida` el
    máximo de salida que acepta la capacidad. La cota la calcula el conductor con la tarifa del
    cliente que envía (§5): ninguna fase elige la tarifa por su cuenta."""

    clave: str
    r: int
    cuerpo: Mapping[str, object] = field(compare=False)
    fichas: int
    tope_salida: int

    @classmethod
    def de(cls, cuerpo: Mapping[str, object], r: int, *, fichas: int, tope_salida: int) -> Peticion:
        return cls(clave_de_peticion(cuerpo, r), r, cuerpo, fichas, tope_salida)


@dataclass(frozen=True, slots=True)
class Grabacion:
    """La respuesta de una petición, o su falla técnica (exactamente una de las dos)."""

    clave: str
    r: int
    uso: Uso
    tarifa: str
    clave_de_google: str
    respuesta_cruda: Mapping[str, Any] | None = None
    falla_tecnica: str | None = None

    def __post_init__(self) -> None:
        if (self.respuesta_cruda is None) == (self.falla_tecnica is None):
            raise GrabacionInvalida("una grabación trae respuesta_cruda o falla_tecnica, no ambas")

    def costo(self, tarifa: Tarifa) -> Decimal:
        return tarifa.costo(self.uso)

    def a_linea(self) -> dict[str, Any]:
        linea: dict[str, Any] = {
            "clave": self.clave,
            "r": self.r,
            "uso": {campo: getattr(self.uso, campo) for campo in _CAMPOS_DE_USO},
            "tarifa": self.tarifa,
            "clave_de_google": self.clave_de_google,
        }
        if self.respuesta_cruda is not None:
            linea["respuesta_cruda"] = dict(self.respuesta_cruda)
        else:
            linea["falla_tecnica"] = self.falla_tecnica
        return linea

    @classmethod
    def de_linea(cls, linea: object) -> Grabacion:
        """El análisis estricto de una línea: lo que el JSON Schema acepta, y nada más."""
        if not isinstance(linea, dict):
            raise GrabacionInvalida("la grabación no es un objeto")
        if sobran := set(linea) - _PERMITIDOS:
            raise GrabacionInvalida(f"campos que el contrato no tiene: {sorted(sobran)}")
        if faltan := _OBLIGATORIOS - set(linea):
            raise GrabacionInvalida(f"faltan campos: {sorted(faltan)}")
        clave, r, tarifa = linea["clave"], linea["r"], linea["tarifa"]
        if not isinstance(clave, str) or not _CLAVE.match(clave):
            raise GrabacionInvalida("la clave no es un SHA-256 en minúsculas")
        if isinstance(r, bool) or not isinstance(r, int) or r < 1:
            raise GrabacionInvalida("r es un entero desde 1")
        if not isinstance(tarifa, str) or not tarifa:
            raise GrabacionInvalida("la tarifa es un identificador")
        if linea["clave_de_google"] not in CLAVES_DE_GOOGLE:
            raise GrabacionInvalida(f"clave de Google desconocida: {linea['clave_de_google']!r}")
        cruda, falla = linea.get("respuesta_cruda"), linea.get("falla_tecnica")
        if "respuesta_cruda" in linea and not isinstance(cruda, dict):
            raise GrabacionInvalida("respuesta_cruda es un objeto")
        if "falla_tecnica" in linea and (
            not isinstance(falla, str) or not 1 <= len(falla) <= _FALLA_MAXIMA
        ):
            raise GrabacionInvalida(f"falla_tecnica es un texto de 1 a {_FALLA_MAXIMA} caracteres")
        return cls(clave, r, _uso(linea["uso"]), tarifa, linea["clave_de_google"], cruda, falla)


def _uso(datos: object) -> Uso:
    if not isinstance(datos, dict) or set(datos) != set(_CAMPOS_DE_USO):
        raise GrabacionInvalida(f"el uso trae exactamente {list(_CAMPOS_DE_USO)}")
    for campo, valor in datos.items():
        if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
            raise GrabacionInvalida(f"uso.{campo} es un entero desde 0")
    return Uso(**datos)


def _serializada(grabacion: Grabacion) -> str:
    return a_json(grabacion.a_linea())


def leer_grabaciones(ruta: Path) -> list[Grabacion]:
    """Las grabaciones de `ruta`, en el orden en que se escribieron; sin archivo, ninguna."""
    if not ruta.is_file():
        return []
    grabaciones = []
    for numero, texto in enumerate(ruta.read_text(encoding="utf-8").splitlines(), start=1):
        if not texto.strip():
            continue
        try:
            grabaciones.append(Grabacion.de_linea(json.loads(texto)))
        except (json.JSONDecodeError, GrabacionInvalida) as error:
            raise GrabacionInvalida(f"{ruta.name}, línea {numero}: {error}") from None
    return grabaciones


def anexar_grabacion(ruta: Path, grabacion: Grabacion, *, omitir_repetida: bool = True) -> bool:
    """Agrega la grabación al final; con `omitir_repetida`, `False` si esa misma línea ya estaba.

    El conductor la deja en `False` al recoger un trabajo por primera vez: dos trabajos distintos
    pueden dar la misma falla técnica para la misma clave, y las dos cuentan (tope de 2 rondas)."""
    linea = _serializada(grabacion)
    if omitir_repetida and any(_serializada(g) == linea for g in leer_grabaciones(ruta)):
        return False
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a", encoding="utf-8", newline="\n") as archivo:
        archivo.write(linea + "\n")
    return True


def respuestas_por_clave(grabaciones: Iterable[Grabacion]) -> dict[str, Grabacion]:
    """Las que tienen respuesta, por clave. Una falla técnica no responde: sigue pendiente."""
    return {g.clave: g for g in grabaciones if g.respuesta_cruda is not None}
