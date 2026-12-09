"""Trinquete de mypy estricto (plan D-1, tarea 17): la lista `[tool.mypy] files` solo crece.

Quitar un módulo de la lista dejaría la CI en verde sin vigilarlo; esta prueba lo impide. Lo mismo
con las excepciones: cada par (módulo, clave) de cada `[[tool.mypy.overrides]]` está en una lista
cerrada que solo se achica, sea la clave `ignore_errors`, `follow_imports`, `disable_error_code`,
`strict` u otra.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

#: Lo que ya está bajo mypy estricto. Se añade aquí al incorporar un módulo; nunca se quita. Una
#: entrada cuenta como vigilada si `files` la nombra o nombra la carpeta que la contiene
#: (`api/errores.py` quedó dentro de `api` en el lote 12 de validación).
MYPY_ESTRICTO_MINIMO = {"aplicacion/cifras.py", "aplicacion", "api/errores.py", "api", "seguridad"}

#: Los pares (módulo, clave) de los `[[tool.mypy.overrides]]`, cada uno con su porqué y su fin en
#: `pyproject.toml`. Se quitan de aquí al retirarlos; nunca se añade uno sin decisión anotada.
EXCEPCIONES_PERMITIDAS = frozenset(
    {
        ("api.rutas.libros", "ignore_errors"),  # sellado (SELLOS); hasta el re-congelado
        # aplicacion/hoja/ sellada (SELLOS) con errores; hasta el re-congelado (lote 13B)
        ("aplicacion.hoja.trabajo", "ignore_errors"),
        ("aplicacion.hoja.espacio", "ignore_errors"),
        ("aplicacion.hoja.versiones", "ignore_errors"),
        ("aplicacion.hoja.elaborar", "ignore_errors"),
        ("aplicacion.hoja.plan", "ignore_errors"),
        # aplicacion/composicion/ congelada por el experimento; hasta descongelar (lote 13B)
        ("aplicacion.composicion.ayudas", "ignore_errors"),
        ("aplicacion.composicion.tablas", "ignore_errors"),
        ("aplicacion.composicion.guardado", "ignore_errors"),
        # TEMPORALES: los del lote 13A (otra rama); se quitan al fusionarlo
        ("aplicacion.casos", "ignore_errors"),
        ("aplicacion.presupuesto_pdf", "ignore_errors"),
        ("aplicacion.revision", "ignore_errors"),
        ("aplicacion.hallazgos_pdf", "ignore_errors"),
        ("aplicacion.reajuste", "ignore_errors"),
        ("aplicacion.precios_empresa", "ignore_errors"),
        ("aplicacion.indices_usd", "ignore_errors"),
        ("aplicacion.control", "ignore_errors"),
        ("aplicacion.control_calculo", "ignore_errors"),
        ("aplicacion.control_comun", "ignore_errors"),
        ("aplicacion.control_linea_base", "ignore_errors"),
        ("aplicacion.control_parametros", "ignore_errors"),
        ("openpyxl", "ignore_missing_imports"),  # sin tipos; hasta que entre types-openpyxl
        ("openpyxl.*", "ignore_missing_imports"),
        # sin tipos; hasta que entren types-defusedxml y pandas-stubs (lote 13B)
        ("defusedxml", "ignore_missing_imports"),
        ("defusedxml.*", "ignore_missing_imports"),
        ("pandas", "ignore_missing_imports"),
        ("pandas.*", "ignore_missing_imports"),
    }
)


def _mypy(raiz: Path = RAIZ) -> dict[str, object]:
    pyproject = tomllib.loads((raiz / "pyproject.toml").read_text(encoding="utf-8"))
    return dict(pyproject["tool"]["mypy"])


def _cubierto(ruta: str, files: list[str]) -> bool:
    return any(ruta == f or ruta.startswith(f.rstrip("/") + "/") for f in files)


def _pares_de_overrides(raiz: Path = RAIZ) -> set[tuple[str, str]]:
    """Cada (módulo, clave) de cada `[[tool.mypy.overrides]]`, salvo la clave `module` misma."""
    overrides = _mypy(raiz).get("overrides", [])
    assert isinstance(overrides, list)
    pares: set[tuple[str, str]] = set()
    for override in overrides:
        modulo = override["module"]
        modulos = [modulo] if isinstance(modulo, str) else modulo
        pares.update((m, clave) for m in modulos for clave in override if clave != "module")
    return pares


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
    nuevas = _pares_de_overrides() - EXCEPCIONES_PERMITIDAS
    assert not nuevas, f"overrides de mypy sin decisión anotada: {sorted(nuevas)}"


def test_la_lista_de_excepciones_no_guarda_las_ya_retiradas() -> None:
    """Retirar un override sin quitarlo de aquí dejaría sitio para volver a ponerlo sin decisión."""
    sobrantes = EXCEPCIONES_PERMITIDAS - _pares_de_overrides()
    assert not sobrantes, f"quite de EXCEPCIONES_PERMITIDAS: {sorted(sobrantes)}"


def test_no_hay_ignore_errors_global() -> None:
    assert "ignore_errors" not in _mypy()
    assert "ignore_missing_imports" not in _mypy()


def test_un_override_nuevo_de_cualquier_clave_hace_fallar_la_guardia(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.mypy]\nstrict = true\n\n"
        '[[tool.mypy.overrides]]\nmodule = ["api.rutas.libros"]\nignore_errors = true\n\n'
        '[[tool.mypy.overrides]]\nmodule = "api.x"\nfollow_imports = "skip"\n'
        'disable_error_code = ["arg-type"]\n\n'
        '[[tool.mypy.overrides]]\nmodule = ["api.y", "api.z.*"]\nstrict = false\n',
        encoding="utf-8",
    )
    assert _pares_de_overrides(tmp_path) - EXCEPCIONES_PERMITIDAS == {
        ("api.x", "follow_imports"),
        ("api.x", "disable_error_code"),
        ("api.y", "strict"),
        ("api.z.*", "strict"),
    }
