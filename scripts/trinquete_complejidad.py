"""Trinquete de complejidad ciclomática: lo que ya existe no empeora (tarea 16 del plan D-1, C1).

Mide con `ruff check --select C901` (umbral `UMBRAL`) y compara contra la línea base
`scripts/trinquete_complejidad.json`. Es violación una función nueva por encima del umbral,
una función que sube, o más funciones homónimas en un archivo que en la base. Bajar o quitar una
función compleja pasa; `--actualizar` reescribe entonces la base, y solo si no hay violaciones (la
base baja, nunca sube). ruff solo lee: mide también `core/` sin escribir en él.

Las claves son `ruta/posix/relativa.py::función`, iguales en Windows y en Linux. El valor es la
lista de complejidades de mayor a menor (varios métodos pueden compartir nombre en un archivo).

Códigos de salida: 0 si no hay violaciones; 1 si las hay.
Uso: `uv run python scripts/trinquete_complejidad.py [--actualizar]`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

UMBRAL = 10
RAIZ = Path(__file__).resolve().parents[1]
BASE = RAIZ / "scripts" / "trinquete_complejidad.json"

_MENSAJE = re.compile(r"^`(?P<nombre>[^`]+)` is too complex \((?P<complejidad>\d+) > \d+\)$")


def _ruta_posix(archivo: str) -> str:
    ruta = Path(archivo)
    if ruta.is_absolute():
        ruta = ruta.relative_to(RAIZ)
    return ruta.as_posix()


def leer_salida(json_de_ruff: str) -> dict[str, list[int]]:
    """Las funciones complejas del JSON de ruff, por `ruta::función`, de mayor a menor."""
    medidas: dict[str, list[int]] = {}
    for aviso in json.loads(json_de_ruff):
        coincidencia = _MENSAJE.match(aviso["message"])
        if aviso["code"] != "C901" or coincidencia is None:
            continue
        clave = f"{_ruta_posix(aviso['filename'])}::{coincidencia['nombre']}"
        medidas.setdefault(clave, []).append(int(coincidencia["complejidad"]))
    return {clave: sorted(valores, reverse=True) for clave, valores in sorted(medidas.items())}


def comparar(base: Mapping[str, list[int]], actual: Mapping[str, list[int]]) -> list[str]:
    """Un texto por violación del trinquete; vacía si nada empeoró."""
    violaciones: list[str] = []
    for clave, valores in actual.items():
        previos = sorted(base[clave], reverse=True) if clave in base else None
        if previos is None:
            violaciones.append(f"{clave}: función nueva con complejidad {valores}")
        elif len(valores) > len(previos):
            violaciones.append(f"{clave}: {len(valores)} funciones complejas (base {len(previos)})")
        elif any(hoy > antes for hoy, antes in zip(valores, previos, strict=False)):
            violaciones.append(f"{clave}: complejidad {valores} (base {previos})")
    return violaciones


def medir() -> dict[str, list[int]]:
    """Corre ruff sobre el repositorio (solo lectura) y lee su salida."""
    salida = subprocess.run(
        [
            sys.executable, "-m", "ruff", "check", "--select", "C901",
            "--config", f"lint.mccabe.max-complexity={UMBRAL}",
            "--output-format", "json", "--exit-zero", ".",
        ],
        cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return leer_salida(salida.stdout)


def _escribir_base(medidas: Mapping[str, list[int]]) -> None:
    """Una función por línea, en orden: el diff de la base dice qué bajó o qué se quitó."""
    lineas = [f"  {json.dumps(clave)}: {json.dumps(valores)}" for clave, valores in medidas.items()]
    BASE.write_text("{\n" + ",\n".join(lineas) + "\n}\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument(
        "--actualizar", action="store_true",
        help="reescribe la línea base con la medición de hoy (solo si nada empeoró)",
    )
    actualizar = analizador.parse_args(argv).actualizar

    actual = medir()
    violaciones = comparar(json.loads(BASE.read_text(encoding="utf-8")), actual)
    for violacion in violaciones:
        print(f"trinquete de complejidad: {violacion}")
    if violaciones:
        print(f"trinquete de complejidad: FALLA, {len(violaciones)} violaciones (umbral {UMBRAL})")
        return 1
    if actualizar:
        _escribir_base(actual)
    print(f"trinquete de complejidad: OK, {len(actual)} funciones por encima de {UMBRAL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
