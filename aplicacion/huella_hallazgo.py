"""AUD-E4 (H03): la huella estable de un hallazgo, para reconocerlo entre versiones.

Cada guardado vuelve a crear los hallazgos con un `id` nuevo, de modo que una decision atada a ese
`id` se perderia en la version siguiente. La huella se hace con lo que no cambia: la regla y los
identificadores de origen, ordenados; nunca la descripcion ni los valores, que cambian con el monto.
Se calcula al leer, con los campos que ya se guardan: no hay columna ni migracion. Un hallazgo sin
origen (p. ej. R2, que concilia la curva con el total del presupuesto) queda identificado por su
regla: hay a lo sumo uno por version. Es el unico lugar donde vive la receta.
Limitacion conocida: R11 y R12 ponen partidas en `origen_ids`, no el insumo, asi que dos insumos
usados por las mismas partidas comparten huella (expediente nuevo antes de P2).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Protocol


class _ConHuella(Protocol):
    regla: str
    origen_ids: str | Sequence[str]


def huella_de(hallazgo: _ConHuella) -> str:
    """SHA-256 (hex) de la regla y los `origen_ids` ordenados del hallazgo.

    Sirve tanto el hallazgo persistido (`origen_ids` es un texto JSON) como el del contrato
    (`origen_ids` es una tupla).
    """
    origenes = hallazgo.origen_ids
    if isinstance(origenes, str):
        origenes = json.loads(origenes)
    receta = json.dumps([hallazgo.regla, sorted(origenes)])
    return hashlib.sha256(receta.encode()).hexdigest()
