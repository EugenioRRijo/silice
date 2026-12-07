"""Trinquete de mypy estricto (plan D-1, tarea 17): la lista `[tool.mypy] files` solo crece.

Quitar un módulo de la lista dejaría la CI en verde sin vigilarlo; esta prueba lo impide.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

#: Lo que ya está bajo mypy estricto. Se añade aquí al incorporar un módulo; nunca se quita.
MYPY_ESTRICTO_MINIMO = {"aplicacion/cifras.py", "api/errores.py", "seguridad", "entrada/ficticia.py"}


def _mypy() -> dict[str, object]:
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    return dict(pyproject["tool"]["mypy"])


def test_mypy_sigue_en_modo_estricto() -> None:
    assert _mypy()["strict"] is True


def test_la_lista_de_mypy_solo_crece() -> None:
    files = _mypy()["files"]
    assert isinstance(files, list)
    faltan = MYPY_ESTRICTO_MINIMO - set(files)
    assert not faltan, f"salieron de [tool.mypy] files: {sorted(faltan)}"
