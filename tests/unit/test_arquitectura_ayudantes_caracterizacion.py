"""Caracterización de los dos ayudantes de `test_arquitectura.py` que se parten (lote 5, ronda 3).

`_componentes_fuertes` y `_importados` sostienen guardias de arquitectura: tienen que decir
exactamente lo mismo antes y después de partirlos. Cada caso trae un grafo o una fuente pequeña y
el resultado escrito a mano.
"""

from __future__ import annotations

import ast
import collections.abc
import importlib.util
import os
import os.path
from pathlib import Path

import pytest

# Una prueba no importa de otra prueba (INV-052): el módulo se carga por su ruta, aparte.
_ESPECIFICACION = importlib.util.spec_from_file_location(
    "arquitectura_bajo_caracterizacion", Path(__file__).with_name("test_arquitectura.py")
)
assert _ESPECIFICACION is not None and _ESPECIFICACION.loader is not None
_ARQUITECTURA = importlib.util.module_from_spec(_ESPECIFICACION)
_ESPECIFICACION.loader.exec_module(_ARQUITECTURA)
_componentes_fuertes = _ARQUITECTURA._componentes_fuertes
_importados = _ARQUITECTURA._importados

F = frozenset


@pytest.mark.parametrize(
    ("grafo", "esperado"),
    [
        ({}, []),
        ({"a": set()}, []),
        ({"a": {"a"}}, []),  # un lazo sobre sí mismo no es un componente de dos nodos
        ({"a": {"b"}, "b": {"c"}, "c": set()}, []),
        ({"a": {"b"}, "b": {"a"}}, [F({"a", "b"})]),
        ({"a": {"b"}, "b": {"c"}, "c": {"a"}}, [F("abc")]),
        # un nodo que solo aparece como vecino también se recorre
        ({"a": {"b"}, "b": {"a", "z"}}, [F({"a", "b"})]),
        # dos ciclos unidos por un puente en una sola dirección: siguen separados
        (
            {"a": {"b"}, "b": {"a", "c"}, "c": {"d"}, "d": {"c"}, "e": {"a"}},
            [F({"a", "b"}), F({"c", "d"})],
        ),
        # ciclos anidados en un solo componente (a-b-c-a y b-c-d-b)
        (
            {"a": {"b"}, "b": {"c"}, "c": {"a", "d"}, "d": {"b"}},
            [F({"a", "b", "c", "d"})],
        ),
        # arista de cruce hacia un componente ya cerrado: no los mezcla
        (
            {"a": {"b", "x"}, "b": {"a"}, "x": {"y"}, "y": {"x"}, "m": {"x", "a"}},
            [F({"a", "b"}), F({"x", "y"})],
        ),
        # orden de salida: por el menor nombre, no por el orden de hallazgo
        (
            {"z": {"y"}, "y": {"z"}, "b": {"a"}, "a": {"b"}},
            [F({"a", "b"}), F({"y", "z"})],
        ),
        # un nodo suelto entre dos ciclos no entra en ninguno
        (
            {"a": {"b"}, "b": {"a", "m"}, "m": {"p"}, "p": {"q"}, "q": {"p"}},
            [F({"a", "b"}), F({"p", "q"})],
        ),
    ],
)
def test_componentes_fuertes_de_grafos_pequenos(grafo, esperado):
    assert _componentes_fuertes(grafo) == esperado


def test_componentes_fuertes_aguanta_una_cadena_larga_sin_recursion():
    n = 3000
    grafo = {f"n{i:05d}": {f"n{i + 1:05d}"} for i in range(n)}
    grafo[f"n{n:05d}"] = {"n00000"}
    assert _componentes_fuertes(grafo) == [F(f"n{i:05d}" for i in range(n + 1))]


def _hallados(fuente: str) -> dict[str, object]:
    return _importados(ast.parse(fuente))


def test_importados_import_simple_registra_cada_prefijo():
    h = _hallados("import os.path")
    assert set(h) == {"os", "os.path"}
    assert h["os"] is os
    assert h["os.path"] is os.path


def test_importados_import_con_alias_registra_solo_el_alias():
    h = _hallados("import os.path as ruta")
    assert set(h) == {"ruta"}
    assert h["ruta"] is os.path


def test_importados_import_de_un_modulo_inexistente_se_ignora():
    assert _hallados("import modulo_que_no_existe_xyz\nimport os") == {"os": os}


def test_importados_from_import_toma_el_atributo_con_su_alias():
    h = _hallados("from os import getcwd, sep as separador")
    assert h == {"getcwd": os.getcwd, "separador": os.sep}


def test_importados_from_import_cae_al_submodulo_si_no_es_atributo():
    h = _hallados("from collections import abc")
    assert h == {"abc": collections.abc}
    h = _hallados("from email import mime as paquete_mime")
    assert set(h) == {"paquete_mime"}
    assert h["paquete_mime"].__name__ == "email.mime"


def test_importados_ignora_lo_que_no_se_resuelve():
    fuente = (
        "from os import nombre_que_no_existe_xyz\n"
        "from modulo_que_no_existe_xyz import algo\n"
        "from . import hermano\n"
        "from .paquete import otro\n"
    )
    assert _hallados(fuente) == {}


def test_importados_recorre_los_imports_locales_de_las_funciones():
    fuente = "def f():\n    import os.path as p\n    from os import sep\n"
    assert _hallados(fuente) == {"p": os.path, "sep": os.sep}


def test_importados_import_de_varios_nombres_en_una_linea():
    h = _hallados("import os, os.path as q")
    assert h == {"os": os, "q": os.path}


def test_importados_sin_imports_devuelve_vacio():
    assert _hallados("x = 1\n") == {}
