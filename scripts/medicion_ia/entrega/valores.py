"""Lo que dice una celda de una clave: cada función lo lee, o lanza `ValueError` si no vale."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal

from aplicacion.cifras import texto_de_cifra
from asistente.cotizaciones.monedas import es_marca, monedas_en
from core.verification.texto import normalizar_texto
from scripts.medicion_ia import Formato, leer_cifra

__all__ = [
    "cifra",
    "codigo",
    "como_se_ve",
    "entero",
    "fecha",
    "formato",
    "moneda",
    "si_no",
    "tasa",
    "texto",
]


def texto(valor: object) -> str:
    """Un texto, o el número de la celda con las 15 cifras que guarda Excel y coma decimal."""
    if isinstance(valor, str):
        return valor
    if isinstance(valor, int | float) and not isinstance(valor, bool):
        return texto_de_cifra(Decimal(f"{valor:.15g}"))
    raise ValueError


def cifra(valor: object) -> str:
    """Una cifra mayor que cero, escrita con coma decimal."""
    escrita = texto(valor)
    leida = leer_cifra(escrita)
    if leida is None or leida <= 0:
        raise ValueError
    return escrita


def entero(valor: object) -> int:
    leida = leer_cifra(cifra(valor))
    if leida is None or leida != leida.to_integral_value():
        raise ValueError
    return int(leida)


def moneda(valor: object) -> str:
    escrita = texto(valor)
    if not es_marca(escrita):
        raise ValueError
    (una,) = monedas_en(escrita)
    return una


def tasa(valor: object) -> str:
    return "BCV" if normalizar_texto(texto(valor)) == "bcv" else cifra(valor)


def fecha(valor: object) -> str:
    escrita = como_se_ve(valor)
    if escrita is None or date.fromisoformat(escrita).isoformat() != escrita:
        raise ValueError
    return escrita


def si_no(valor: object) -> bool:
    if isinstance(valor, bool):
        return valor
    respuesta = normalizar_texto(texto(valor))
    if respuesta not in ("si", "no"):
        raise ValueError
    return respuesta == "si"


def formato(valor: object) -> Formato:
    return Formato(normalizar_texto(texto(valor)))


def codigo(patron: re.Pattern[str]) -> Callable[[object], str]:
    def leer(valor: object) -> str:
        escrito = texto(valor).upper()
        if not patron.fullmatch(escrito):
            raise ValueError
        return escrito

    return leer


def como_se_ve(valor: object) -> str | None:
    """Lo que muestra la celda: una fecha, como AAAA-MM-DD, y un número, con coma decimal."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    return valor.isoformat() if isinstance(valor, date) else texto(valor)
