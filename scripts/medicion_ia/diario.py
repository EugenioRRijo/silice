"""El diario de envíos de la corrida (diseño de la corrida, §4; T11 de A).

`diario.jsonl` vive en la carpeta de la corrida, fuera del repositorio, y solo se le agregan líneas.
Cada trabajo (un lote de Google, o un envío uno por uno) deja sus eventos en este orden:

1. `por_crear`: se anota **antes** de crearlo, con sus claves, su cota, la tarifa del cliente, la
   clave de Google con que se envía y su `display_name`: el SHA-256 del contenido del lote (sus
   claves ordenadas, una por línea) **más el número de intento**, para que un reenvío no repita el
   nombre;
2. `creado`: con el nombre que da Google;
3. `recogido` (sus respuestas ya están grabadas) o `descartado` (Google lo dio por fallido,
   cancelado o vencido; sus claves sin respuesta vuelven a enviarse con el intento siguiente).

Del diario se sabe qué trabajos siguen vivos (`por_crear` o `creado`): sus claves no se reenvían y
su cota cuenta en lo gastado.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

__all__ = ["Diario", "DiarioInvalido", "Situacion", "Trabajo", "contenido_del_lote"]


class DiarioInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """El diario tiene un evento que no se entiende: no se sigue sobre un diario dudoso."""


class Situacion(StrEnum):
    POR_CREAR = "por_crear"
    CREADO = "creado"
    RECOGIDO = "recogido"
    DESCARTADO = "descartado"


@dataclass(frozen=True, slots=True)
class Trabajo:
    display_name: str
    claves: tuple[str, ...]
    cota: Decimal
    tarifa: str
    clave_de_google: str
    peldano_1: bool
    situacion: Situacion
    nombre: str | None = None

    @property
    def vivo(self) -> bool:
        return self.situacion in (Situacion.POR_CREAR, Situacion.CREADO)


def contenido_del_lote(claves: Iterable[str]) -> str:
    """El SHA-256 del contenido de un lote: sus claves ordenadas, una por línea."""
    return hashlib.sha256("\n".join(sorted(claves)).encode("utf-8")).hexdigest()


class Diario:
    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta

    def anotar(self, evento: str, **datos: object) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        linea = json.dumps({"evento": evento, **datos}, ensure_ascii=False, sort_keys=True)
        with self.ruta.open("a", encoding="utf-8", newline="\n") as archivo:
            archivo.write(linea + "\n")

    def eventos(self) -> list[dict[str, object]]:
        if not self.ruta.is_file():
            return []
        eventos = []
        for numero, texto in enumerate(self.ruta.read_text(encoding="utf-8").splitlines(), 1):
            if not texto.strip():
                continue
            try:
                evento = json.loads(texto)
            except json.JSONDecodeError:
                raise DiarioInvalido(f"{self.ruta.name}, línea {numero}: no es JSON") from None
            if not isinstance(evento, dict) or "evento" not in evento:
                raise DiarioInvalido(f"{self.ruta.name}, línea {numero}: no es un evento")
            eventos.append(evento)
        return eventos

    def trabajos(self) -> dict[str, Trabajo]:
        """Cada trabajo con su situación actual, en el orden en que se anotó."""
        trabajos: dict[str, Trabajo] = {}
        for evento in self.eventos():
            nombre = str(evento["evento"])
            display = str(evento.get("display_name", ""))
            if nombre == Situacion.POR_CREAR:
                trabajos[display] = _nuevo(evento)
            elif nombre in (Situacion.CREADO, Situacion.RECOGIDO, Situacion.DESCARTADO):
                if display not in trabajos:
                    raise DiarioInvalido(f"«{nombre}» de un trabajo que no se anotó: {display}")
                actual = trabajos[display]
                trabajos[display] = Trabajo(
                    actual.display_name, actual.claves, actual.cota, actual.tarifa,
                    actual.clave_de_google, actual.peldano_1, Situacion(nombre),
                    str(evento["nombre"]) if nombre == Situacion.CREADO else actual.nombre,
                )  # fmt: skip
            else:
                raise DiarioInvalido(f"evento desconocido: {nombre}")
        return trabajos

    def vivos(self) -> list[Trabajo]:
        return [t for t in self.trabajos().values() if t.vivo]

    def intento_de(self, huella: str) -> int:
        """El intento que sigue para un lote con ese contenido: 1 + las veces que se anotó."""
        previos = sum(1 for d in self.trabajos() if d.startswith(f"{huella}-"))
        return previos + 1


def _nuevo(evento: dict[str, object]) -> Trabajo:
    try:
        return Trabajo(
            str(evento["display_name"]),
            tuple(str(c) for c in evento["claves"]),  # type: ignore[attr-defined]
            Decimal(str(evento["cota"])),
            str(evento["tarifa"]),
            str(evento["clave_de_google"]),
            bool(evento.get("peldano_1", False)),
            Situacion.POR_CREAR,
        )
    except (KeyError, TypeError, ArithmeticError) as error:
        raise DiarioInvalido(f"«por_crear» incompleto: {error!r}") from None
