"""AUD-E2, parte 2 (H07): el reloj de Sílice, consciente de zona, en un solo lugar.

Sílice fecha en hora de Caracas: UTC−4 fijo, sin horario de verano (`ZONA_CARACAS`).

- `ahora()` es el único reloj: la hora de Caracas con su zona, sea cual sea la zona del equipo.
- `ahora_sin_zona()` es esa misma hora sin la zona: la que se guarda y la que circula hoy por el
  programa, que todavía lee las fechas sin zona (leerlas con zona espera una decisión: cambia lo que
  comparan dos pruebas de aceptación y el texto de la API).
- `en_caracas()` es el único lugar donde se interpreta una fecha sin zona: como hora de Caracas,
  que es la hora con la que se escribieron. Una con otra zona pasa a Caracas sin cambiar el
  instante.
- `sin_zona()` es la forma de guardar y de sellar: la hora de Caracas sin la zona, el texto de
  siempre. Así las bases, las consultas por fecha y las cadenas ya selladas no cambian.

Lo importan las capas que pueden importar `core`. `seguridad/` no puede (recibe la hora de quien la
llama) y `produccion/` solo importa `core.contracts` (tests/unit/test_arquitectura*.py).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

__all__ = ["ZONA_CARACAS", "ahora", "ahora_sin_zona", "en_caracas", "sin_zona"]

#: Venezuela: UTC−4 desde el 2016-05-01, sin horario de verano.
ZONA_CARACAS = timezone(timedelta(hours=-4), "VET")


def ahora() -> datetime:
    """La hora actual en Caracas, con su zona."""
    return datetime.now(ZONA_CARACAS)


def ahora_sin_zona() -> datetime:
    """La hora actual en Caracas, sin la zona: como se guarda."""
    return sin_zona(ahora())


def en_caracas(fecha: datetime) -> datetime:
    """`fecha` con la zona de Caracas: sin zona, se lee como hora de Caracas; con otra zona, se
    pasa a Caracas sin cambiar el instante."""
    if fecha.tzinfo is None:
        return fecha.replace(tzinfo=ZONA_CARACAS)
    return fecha.astimezone(ZONA_CARACAS)


def sin_zona(fecha: datetime) -> datetime:
    """La hora de Caracas de `fecha`, sin la zona: como se guarda y como entra a una huella."""
    return en_caracas(fecha).replace(tzinfo=None)
