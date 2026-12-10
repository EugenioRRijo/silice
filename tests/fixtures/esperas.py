"""Esperas de las pruebas sin dormir a ciegas (H21 de la auditoría del tutor, lote 14).

Una pausa fija (un `sleep` de medio segundo) es lenta cuando todo va bien y frágil cuando el
equipo va lento. Aquí viven las alternativas. Este es el ÚNICO archivo de `tests/` que llama a
`time.sleep`, y solo entre dos sondeos. Quedan otras esperas con techo (`Event.wait(N)`,
`Barrier.wait(timeout=N)`, `Popen.wait(timeout=N)`, el plazo de `Solapamiento`): todas están
declaradas con su motivo en `tests/unit/test_guardia_sin_sleep.py`, que falla ante una nueva.
Las ayudas son:

- `esperar_hasta` (y `esperar`, que devuelve el booleano): sondea una condición REAL (el puerto
  responde, el archivo existe, el contador llegó) y vuelve en cuanto se cumple; si no se cumple
  dentro del plazo, falla con lo que faltó.
- `Solapamiento`: ensancha una carrera sin dormir. Quien entra espera a que OTRO hilo coincida con
  él dentro de la misma sección. Si el código no está protegido, el otro llega y se suelta al
  instante (la carrera ocurre siempre, no «casi siempre»); si está protegido, el otro queda
  bloqueado afuera y el que espera agota su plazo (la prueba de lo que NO ocurre necesita un
  plazo, y aquí es la única espera que queda).
- `CerrojoVigilado`: un cerrojo o semáforo que cuenta quién entró y quién quedó esperando, para
  soltar la carrera cuando TODOS están en la puerta, sin adivinar cuánto tardan en llegar.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from types import TracebackType
from typing import Protocol

INTERVALO_S = 0.02


def esperar(
    condicion: Callable[[], object], plazo_s: float = 30.0, *, intervalo_s: float = INTERVALO_S
) -> bool:
    """Sondea `condicion` hasta que devuelva algo verdadero (`True`) o pase `plazo_s` (`False`).
    Termina en cuanto se cumple: el plazo es solo el techo, no el tiempo de la prueba. Para quien
    quiere decir con su propio `assert` qué faltó; los demás usan `esperar_hasta`."""
    limite = time.monotonic() + plazo_s
    while not condicion():
        if time.monotonic() >= limite:
            return False
        time.sleep(intervalo_s)
    return True


def esperar_hasta(
    condicion: Callable[[], object],
    plazo_s: float = 30.0,
    *,
    que: str = "la condición",
    intervalo_s: float = INTERVALO_S,
) -> None:
    """Como `esperar`, pero falla con `AssertionError` pasado `plazo_s` y dice qué faltó."""
    if not esperar(condicion, plazo_s, intervalo_s=intervalo_s):
        raise AssertionError(f"no se cumplió en {plazo_s:g} s: {que}")


class Solapamiento:
    """Sección en la que `minimo` hilos deben coincidir; el primero espera hasta `plazo_s` al otro.

    Se usa como `with solapamiento:` donde la prueba antes dormía para «ensanchar la ventana de la
    carrera». `coincidieron` queda en verdadero si, en algún momento, `minimo` hilos estuvieron
    dentro a la vez.
    """

    def __init__(self, plazo_s: float, minimo: int = 2) -> None:
        self._plazo_s = plazo_s
        self._minimo = minimo
        self._dentro = 0
        self._candado = threading.Lock()
        self._coincidieron = threading.Event()

    @property
    def coincidieron(self) -> bool:
        return self._coincidieron.is_set()

    def __enter__(self) -> Solapamiento:
        with self._candado:
            self._dentro += 1
            if self._dentro >= self._minimo:
                self._coincidieron.set()
        self._coincidieron.wait(self._plazo_s)
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        with self._candado:
            self._dentro -= 1


class _Cerrojo(Protocol):
    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool: ...
    def release(self) -> None: ...


class CerrojoVigilado:
    """Envuelve un cerrojo o semáforo real y cuenta cuántos hilos pasaron y cuántos esperan.

    La entrada prueba primero sin bloquear: si falla, ese hilo queda contado como `bloqueados`
    hasta que la puerta se le abre. `dentro + bloqueados` es entonces el número de hilos que YA
    llegaron, y cuando suma los que se lanzaron, todos están en la puerta: se puede soltar la
    carrera sin dormir. `maximo_dentro` es la mayor ocupación simultánea que se vio.
    """

    def __init__(self, real: _Cerrojo) -> None:
        self._real = real
        self._candado = threading.Lock()
        self.dentro = 0
        self.bloqueados = 0
        self.maximo_dentro = 0

    @property
    def llegados(self) -> int:
        with self._candado:
            return self.dentro + self.bloqueados

    def __enter__(self) -> CerrojoVigilado:
        if self._real.acquire(blocking=False):
            self._entrar()
            return self
        with self._candado:
            self.bloqueados += 1
        self._real.acquire()
        with self._candado:
            self.bloqueados -= 1
        self._entrar()
        return self

    def _entrar(self) -> None:
        with self._candado:
            self.dentro += 1
            self.maximo_dentro = max(self.maximo_dentro, self.dentro)

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        with self._candado:
            self.dentro -= 1
        self._real.release()
