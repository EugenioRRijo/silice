"""AUD-E4 (H03): la huella estable de un hallazgo, para reconocerlo entre versiones.

Cada guardado vuelve a crear los hallazgos con un `id` nuevo, de modo que una decision atada a ese
`id` se perderia en la version siguiente. La huella se hace con lo que no cambia: la regla y los
identificadores de origen, ordenados; nunca la descripcion ni los valores, que cambian con el monto.
Se calcula al leer, con los campos que ya se guardan: no hay columna ni migracion. Un hallazgo sin
origen (p. ej. R2, que concilia la curva con el total del presupuesto) queda identificado por su
regla. Es el unico lugar donde vive la receta.
Limitaciones conocidas (la huella NO es unica por version; expediente nuevo antes de P2):
1. R11 y R12 ponen partidas en `origen_ids`, no el insumo: dos insumos usados por las mismas
   partidas comparten huella; y si ninguna partida usa el insumo (`_usan` da `()`), todos esos
   R11/R12 comparten la huella de la regla sola.
2. Un mismo insumo puede dar varios R12 en la misma version con igual regla y origen (precio
   vencido y tasa sin fecha o sin fuente, `core/verification/precios.py`, `_r12`).
3. El aviso de tolerancia no numerica de `BalanceVolumetrico._tolerancia` puede compartir regla y
   origen con el ERROR de balance de la misma partida.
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
