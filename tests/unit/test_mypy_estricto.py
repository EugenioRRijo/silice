"""Trinquete de mypy estricto (plan D-1, tarea 17): la lista `[tool.mypy] files` solo crece.

Quitar un módulo de la lista dejaría la CI en verde sin vigilarlo; esta prueba lo impide. Lo mismo
con las excepciones (`[[tool.mypy.overrides]]` con `ignore_errors`): solo se achican.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

#: Lo que ya está bajo mypy estricto. Se añade aquí al incorporar un módulo; nunca se quita. Una
#: entrada cuenta como vigilada si `files` la nombra o nombra la carpeta que la contiene
#: (`api/errores.py` quedó dentro de `api` en el lote 12 de validación).
MYPY_ESTRICTO_MINIMO = {"aplicacion/cifras.py", "api/errores.py", "api", "seguridad"}

#: Los módulos que mypy revisa sin reportar sus errores, cada uno con su porqué en `pyproject.toml`.
#: Se quitan de aquí al sumarlos; nunca se añade uno sin decisión anotada.
EXCEPCIONES_PERMITIDAS = {
    "api.rutas.libros",
    "api.esquemas_hoja",
    "api.esquemas_hoja_base",
    "api.esquemas_hoja_edicion",
    "api.esquemas_hoja_versiones",
    "api.esquemas_hoja_vistas",
}


def _mypy() -> dict[str, object]:
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    return dict(pyproject["tool"]["mypy"])


def _cubierto(ruta: str, files: list[str]) -> bool:
    return any(ruta == f or ruta.startswith(f.rstrip("/") + "/") for f in files)


def _sin_errores_reportados() -> set[str]:
    overrides = _mypy().get("overrides", [])
    assert isinstance(overrides, list)
    modulos: set[str] = set()
    for override in overrides:
        if override.get("ignore_errors"):
            modulo = override["module"]
            modulos.update([modulo] if isinstance(modulo, str) else modulo)
    return modulos


def test_mypy_sigue_en_modo_estricto() -> None:
    assert _mypy()["strict"] is True


def test_la_lista_de_mypy_solo_crece() -> None:
    files = _mypy()["files"]
    assert isinstance(files, list)
    faltan = {ruta for ruta in MYPY_ESTRICTO_MINIMO if not _cubierto(ruta, files)}
    assert not faltan, f"salieron de [tool.mypy] files: {sorted(faltan)}"


def test_cubierto_ve_la_carpeta_y_no_el_prefijo() -> None:
    assert _cubierto("api/errores.py", ["api"])
    assert _cubierto("api", ["api"])
    assert not _cubierto("api/errores.py", ["ap"])
    assert not _cubierto("apix/errores.py", ["api"])


def test_las_excepciones_de_mypy_solo_se_achican() -> None:
    nuevas = _sin_errores_reportados() - EXCEPCIONES_PERMITIDAS
    assert not nuevas, f"excepciones de mypy sin decisión anotada: {sorted(nuevas)}"


def test_no_hay_ignore_errors_global() -> None:
    assert "ignore_errors" not in _mypy()
    assert "ignore_missing_imports" not in _mypy()
