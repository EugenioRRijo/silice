"""La cifra de las vistas de la hoja: `Monto {texto, exacto}`.

`texto` va a dos decimales, como la página clásica, y `exacto` sin redondear ni notación
científica; la interfaz no calcula ni redondea. Lo comparten `hoja_vista` y las vistas de la versión
guardada (`hoja_vista_guardada`); `hoja_vista` lo reexporta. Sin FastAPI.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext

from aplicacion.cifras import precision_para
from core.verification.informe import DECIMALES_PRESENTACION
from core.verification.texto import formatear_decimal


@dataclass(frozen=True, slots=True)
class Monto:
    """Una cifra: `texto` a dos decimales (como la clasica) y `exacto` sin redondear."""

    texto: str
    exacto: str


def monto(valor: Decimal) -> Monto:
    """`texto` como la clasica (dos decimales) y `exacto`; con precision de sobra para que una
    cifra de muchos digitos no falle al redondear (el contexto por omision tiene 28)."""
    with localcontext() as contexto:
        contexto.prec = precision_para(valor)
        return Monto(formatear_decimal(valor, DECIMALES_PRESENTACION), format(valor, "f"))
