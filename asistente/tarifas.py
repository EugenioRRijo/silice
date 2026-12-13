"""Tarifas de cada modelo, en un archivo de configuracion con fecha (S4 §8.4), no en el codigo.

Forma de `precios_ia.json` desde T7 de la capacidad A (diseno de la corrida, §2): cada modelo trae
su `fecha_verificacion` y su `fuente`, y sus cuatro campos en `usd_por_millon_de_fichas`, sin valor
por omision. Una tarifa de nube sin `cache_lectura` no se carga (la cache quedaria gratis sin
aviso), y su entrada, su salida y su lectura de cache no van en cero. Solo `local` puede ir en cero.
La escritura de cache de la nube si puede ser cero, escrito a proposito: hay proveedores que no la
cobran.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from asistente.proveedores.base import Tarifa

RUTA_PRECIOS = Path(__file__).with_name("precios_ia.json")
#: El unico modelo que puede costar cero: corre en este equipo (se registra tiempo y equipo).
LOCAL = "local"
CAMPOS = ("entrada", "salida", "cache_lectura", "cache_escritura")
#: Lo que la nube nunca cobra a cero: si no, una tarifa incompleta pareceria gratis.
_NUNCA_CERO_EN_LA_NUBE = ("entrada", "salida", "cache_lectura")


class TarifaInvalida(ValueError):  # noqa: N818
    """`precios_ia.json` trae un modelo que no se puede cargar; el mensaje dice cual y por que."""


@dataclass(frozen=True, slots=True)
class PrecioDeModelo:
    tarifa: Tarifa
    fecha: date
    fuente: str


def _cifra(modelo: str, campo: str, valor: object) -> Decimal:
    try:
        cifra = Decimal(str(valor))
    except InvalidOperation:
        raise TarifaInvalida(f"{modelo}: {campo} no es una cifra ({valor!r})") from None
    if not cifra.is_finite() or cifra < 0:
        raise TarifaInvalida(f"{modelo}: {campo} tiene que ser una cifra de cero o mas")
    if cifra == 0 and modelo != LOCAL and campo in _NUNCA_CERO_EN_LA_NUBE:
        raise TarifaInvalida(f"{modelo}: {campo} en cero; solo «{LOCAL}» puede ir en cero")
    return cifra


def _tarifa(modelo: str, precios: object) -> Tarifa:
    if not isinstance(precios, dict) or set(precios) != set(CAMPOS):
        presentes = sorted(precios) if isinstance(precios, dict) else precios
        raise TarifaInvalida(f"{modelo}: tiene que traer {', '.join(CAMPOS)}; trae {presentes}")
    return Tarifa(**{campo: _cifra(modelo, campo, precios[campo]) for campo in CAMPOS})


def _precio(modelo: str, datos: dict[str, object]) -> PrecioDeModelo:
    fecha = datos.get("fecha_verificacion")
    try:
        verificada = date.fromisoformat(fecha) if isinstance(fecha, str) else None
    except ValueError:
        verificada = None
    if verificada is None:
        raise TarifaInvalida(f"{modelo}: sin fecha_verificacion AAAA-MM-DD ({fecha!r})")
    fuente = datos.get("fuente")
    if not isinstance(fuente, str) or not fuente.strip():
        raise TarifaInvalida(f"{modelo}: sin fuente")
    return PrecioDeModelo(
        _tarifa(modelo, datos.get("usd_por_millon_de_fichas")), verificada, fuente
    )


def cargar_precios(ruta: Path = RUTA_PRECIOS) -> dict[str, PrecioDeModelo]:
    """Cada modelo con su tarifa, su fecha y su fuente; `TarifaInvalida` si alguno no se carga."""
    archivo = json.loads(ruta.read_text(encoding="utf-8"))
    modelos = archivo.get("modelos") if isinstance(archivo, dict) else None
    if not isinstance(modelos, dict):
        raise TarifaInvalida(f"{ruta.name}: falta «modelos» con la tarifa de cada modelo")
    return {modelo: _precio(modelo, datos) for modelo, datos in modelos.items()}


def cargar_tarifas(ruta: Path = RUTA_PRECIOS) -> dict[str, Tarifa]:
    return {modelo: precio.tarifa for modelo, precio in cargar_precios(ruta).items()}


def fecha_de_los_precios(modelo: str, ruta: Path = RUTA_PRECIOS) -> str:
    """La fecha en que se verificaron los precios de `modelo` (AAAA-MM-DD)."""
    return cargar_precios(ruta)[modelo].fecha.isoformat()


def tarifa_de(modelo: str, *, local: bool = False) -> Tarifa:
    """La tarifa del modelo; el modo local cuesta cero. Un modelo sin tarifa es un error."""
    return cargar_tarifas()[LOCAL if local else modelo]
