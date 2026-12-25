"""Los tipos del cliente de un trabajo de la corrida: lo que comparten el conductor
(`scripts/medicion_ia/corrida.py`) y los clientes reales (`asistente/proveedores/gemini.py`).

Nacieron en `corrida.py` (T11 de A) y se mudaron aquí en T12: el cliente real vive en
`asistente/proveedores/` (ADR 15) y `asistente/` no puede importar `scripts/`
(`tests/unit/test_arquitectura_asistente.py`). `corrida.py` los importa de aquí y los sigue
exportando. Solo biblioteca estándar.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, NamedTuple

from asistente.proveedores.base import Uso, a_json

__all__ = [
    "CIERRAN_LA_PETICION",
    "EnVuelo",
    "ErrorDeTransporte",
    "EstadoDeTrabajo",
    "ResultadoDeLinea",
    "TrabajoListado",
    "clave_de_peticion",
    "en_vuelo",
]


def clave_de_peticion(cuerpo: Mapping[str, object], r: int) -> str:
    """La clave de la petición con ese `cuerpo` en su repetición `r` (de 1 a k): el SHA-256 de
    `a_json(cuerpo) + "|" + r` (diseño de la corrida, §4). Vive aquí desde la revisión de
    seguridad de T12 (H2): la usan las grabaciones de `scripts/` y `PeticionDeCaso`."""
    if isinstance(r, bool) or not isinstance(r, int) or r < 1:
        raise ValueError(f"la repetición va de 1 a k, no {r!r}")
    return hashlib.sha256(f"{a_json(cuerpo)}|{r}".encode()).hexdigest()


class EstadoDeTrabajo(StrEnum):
    """Los estados de un trabajo y qué hace el conductor con cada uno (diseño de la corrida, §4).
    Los nombres de Google se traducen a estos en el cliente de lotes, que no se construyó (T12)."""

    PENDIENTE = "pendiente"
    EN_CURSO = "en_curso"
    CON_EXITO = "con_exito"
    FALLIDO = "fallido"
    CANCELADO = "cancelado"
    VENCIDO = "vencido"


@dataclass(frozen=True, slots=True)
class TrabajoListado:
    display_name: str
    nombre: str
    estado: EstadoDeTrabajo


@dataclass(frozen=True, slots=True)
class ResultadoDeLinea:
    """Una línea del archivo de resultados ya analizada: la clave, la respuesta o la falla técnica
    y el uso que el cliente sacó de ella."""

    clave: str
    respuesta_cruda: Mapping[str, object] | None
    falla_tecnica: str | None
    uso: Uso


class ErrorDeTransporte(Exception):  # noqa: N818 (nombre de dominio)
    """Una falla de la llamada al servicio. `codigo` es el HTTP, o `None` si no hubo conexión.

    Su mensaje nunca lleva la clave: lo arma quien la lanza, con el código y, a lo más, el nombre
    del error que da Google (`TransporteHTTP`)."""

    def __init__(self, codigo: int | None, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo

    @property
    def pasajera(self) -> bool:
        """Sin conexión, 429 o 5xx pasan con el tiempo; 400, 401 o 403 no se arreglan esperando."""
        return self.codigo is None or self.codigo == 429 or 500 <= self.codigo < 600


#: Los eventos del archivo de envíos (`ClienteUnoPorUno`) que cierran una petición que salió. La
#: `respuesta` y la `falla` son resultados; el 429 (`cupo`), el 400, 401 o 403 (`rechazo`) y el
#: equipo sin internet (`sin_conexion`) no lo son, y la petición sigue por enviar.
CIERRAN_LA_PETICION: Final = frozenset({"respuesta", "falla", "cupo", "rechazo", "sin_conexion"})


class EnVuelo(NamedTuple):
    #: Las claves cuyo último envío no se cerró: un corte a mitad de la espera.
    abiertas: frozenset[str]
    #: Las que volvieron a salir sin que el envío anterior se cerrara, en ese orden.
    reenviadas: tuple[str, ...]


def en_vuelo(eventos: Iterable[Mapping[str, Any]]) -> EnVuelo:
    """Las peticiones que salieron (`enviando`) y no se cerraron, en todo el archivo de envíos: la
    que quedó en vuelo en un trabajo se reenvía en otro."""
    abiertas: set[str] = set()
    reenviadas: dict[str, None] = {}
    for evento in eventos:
        if evento["evento"] == "enviando":
            clave = str(evento["clave"])
            if clave in abiertas:
                reenviadas[clave] = None
            abiertas.add(clave)
        elif evento["evento"] in CIERRAN_LA_PETICION:
            abiertas.discard(str(evento["clave"]))
    return EnVuelo(frozenset(abiertas), tuple(reenviadas))
