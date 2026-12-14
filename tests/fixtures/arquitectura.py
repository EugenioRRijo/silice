"""Ayudantes compartidos de las reglas de arquitectura de cada spec de Sílice (maestro §3.1, RV-2).

Cada spec escribe sus reglas en su propio archivo (`tests/unit/test_arquitectura_s5.py`, …) y lee
las importaciones con estas funciones. `tests/unit/test_arquitectura.py` conserva las suyas (archivo
caliente: no se reescribe).
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_TIPADO = {"TYPE_CHECKING", "typing.TYPE_CHECKING"}


def archivos(paquete: str) -> list[Path]:
    carpeta = RAIZ / paquete
    return sorted(carpeta.rglob("*.py")) if carpeta.is_dir() else []


def ruta(archivo: Path) -> str:
    return archivo.relative_to(RAIZ).as_posix()


def _paquete_de(archivo: Path) -> str | None:
    """El paquete (con puntos) de un archivo del árbol del repositorio; `None` si está fuera."""
    try:
        carpeta = archivo.resolve().parent.relative_to(RAIZ)
    except ValueError:
        return None
    return ".".join(carpeta.parts) or None


def _modulo_relativo(paquete: str, nivel: int, modulo: str | None) -> str | None:
    """El nombre completo de `from <nivel puntos><modulo>`, o `None` si sube más que el paquete."""
    partes = paquete.split(".")
    if nivel - 1 >= len(partes):
        return None
    base = partes[: len(partes) - (nivel - 1)]
    return ".".join([*base, *([modulo] if modulo else [])])


def importaciones(archivo: Path, *, paquete: str | None = None) -> set[str]:
    """Módulos que `archivo` importa en tiempo de ejecución (fuera de `if TYPE_CHECKING:`), también
    los perezosos; `from a import b` cuenta `a` y `a.b` (b puede ser un submódulo).

    Las importaciones relativas (`from .a import b`, `from . import b`) se resuelven a su nombre
    completo con el `paquete` del archivo: el que se da, o el que sale de su ruta si está en el
    árbol del repositorio. Sin paquete conocido, una relativa no se puede resolver y se omite."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    paquete = paquete or _paquete_de(archivo)
    solo_tipado = {
        id(nodo)
        for bloque in ast.walk(arbol)
        if isinstance(bloque, ast.If) and ast.unparse(bloque.test) in _TIPADO
        for sentencia in bloque.body
        for nodo in ast.walk(sentencia)
    }
    nombres: set[str] = set()
    for nodo in ast.walk(arbol):
        if id(nodo) in solo_tipado:
            continue
        if isinstance(nodo, ast.Import):
            nombres.update(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            modulo = nodo.module
            if nodo.level > 0:
                modulo = _modulo_relativo(paquete, nodo.level, nodo.module) if paquete else None
            if modulo:
                nombres.add(modulo)
                nombres.update(f"{modulo}.{alias.name}" for alias in nodo.names)
    return nombres


def llamadas(archivo: Path, nombre: str) -> list[int]:
    """Líneas donde `archivo` llama a `nombre(...)` o a `<algo>.nombre(...)`."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    lineas = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            funcion = nodo.func
            if (isinstance(funcion, ast.Name) and funcion.id == nombre) or (
                isinstance(funcion, ast.Attribute) and funcion.attr == nombre
            ):
                lineas.append(nodo.lineno)
    return sorted(lineas)


def llamadas_con_argumento(archivo: Path, nombre: str, argumento: str) -> list[int]:
    """Líneas donde `archivo` llama a `nombre(...)` o `<algo>.nombre(...)` pasando `argumento=...`.

    Un `**otros` en la llamada también cuenta: puede llevar el argumento sin nombrarlo."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    lineas = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        funcion = nodo.func
        llama = (isinstance(funcion, ast.Name) and funcion.id == nombre) or (
            isinstance(funcion, ast.Attribute) and funcion.attr == nombre
        )
        if llama and any(k.arg in (argumento, None) for k in nodo.keywords):
            lineas.append(nodo.lineno)
    return sorted(lineas)
