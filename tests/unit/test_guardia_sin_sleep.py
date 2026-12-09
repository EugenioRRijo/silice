"""Guardia de H21 (lote 14): las pruebas no esperan al reloj de pared.

Una pausa fija es lenta cuando todo va bien y frágil cuando el equipo va lento. Lo que antes
dormía ahora sondea la condición real (`tests/fixtures/esperas.py::esperar_hasta`), inyecta el
reloj o se suelta cuando todos los hilos llegaron (`CerrojoVigilado`, `Solapamiento`).

La lista de excepciones es CERRADA y solo puede achicarse (trinquete):
- un `sleep` nuevo fuera de la lista falla la prueba;
- una excepción que ya no hace falta también la falla (se borra de la lista, no se deja holgura).

Cuenta dos cosas por archivo: las llamadas a cualquier `sleep` (de `time`, de `asyncio` o suelta) y
los literales de texto que traen la llamada de `time` a `sleep` con su paréntesis (el código que
una prueba le pasa a un proceso hijo para que no termine solo). Un docstring que solo nombra la
función, sin paréntesis, no cuenta.
"""

from __future__ import annotations

import ast
from functools import cache
from pathlib import Path

RAIZ_PRUEBAS = Path(__file__).resolve().parents[1]
RAIZ = RAIZ_PRUEBAS.parent

#: Excepciones declaradas: archivo (desde la raíz del repositorio) -> cuántas, y por qué.
#: SOLO PUEDE ACHICARSE.
EXCEPCIONES: dict[str, int] = {
    # La única pausa de las pruebas: el intervalo del sondeo `esperar_hasta` entre dos
    # comprobaciones de la condición real. Todas las demás esperas pasan por aquí.
    "tests/fixtures/esperas.py": 1,
    # Código de un proceso hijo (texto, no una espera de la prueba): un Python que no termina solo
    # para probar que el plazo lo mata. Depende de un proceso real y no se puede quitar sin
    # perder lo que demuestra.
    "tests/unit/test_aplicacion_casos.py": 1,
    # Ídem: el «Uvicorn» que hace de hijo real y que la prueba termina con Ctrl+C o cerrando la
    # ventana (RF-181).
    "tests/unit/test_huecos_rf_ventana_y_lanzador.py": 1,
}

_LLAMADA_DE_HIJO = "time" + ".sleep("  # por partes: este archivo no se cuenta a sí mismo


def contar_esperas(codigo: str) -> int:
    """Llamadas a `sleep` más literales con el sleep de un proceso hijo, en un archivo de Python."""
    cuenta = 0
    for nodo in ast.walk(ast.parse(codigo)):
        if isinstance(nodo, ast.Call):
            f = nodo.func
            if (isinstance(f, ast.Attribute) and f.attr == "sleep") or (
                isinstance(f, ast.Name) and f.id == "sleep"
            ):
                cuenta += 1
        elif (
            isinstance(nodo, ast.Constant)
            and isinstance(nodo.value, str)
            and _LLAMADA_DE_HIJO in nodo.value
        ):
            cuenta += 1
    return cuenta


@cache
def _esperas_de_las_pruebas() -> dict[str, int]:
    halladas: dict[str, int] = {}
    for ruta in sorted(RAIZ_PRUEBAS.rglob("*.py")):
        texto = ruta.read_text(encoding="utf-8")
        n = contar_esperas(texto) if "sleep" in texto else 0  # sin la palabra no hay qué parsear
        if n:
            halladas[ruta.relative_to(RAIZ).as_posix()] = n
    return halladas


def test_no_hay_sleep_nuevo_fuera_de_las_excepciones() -> None:
    nuevas = {
        ruta: n for ruta, n in _esperas_de_las_pruebas().items() if n > EXCEPCIONES.get(ruta, 0)
    }
    assert not nuevas, (
        f"pausa fija nueva en las pruebas: {nuevas}. Sondee la condición con "
        "tests/fixtures/esperas.py::esperar_hasta, inyecte el reloj o use "
        "CerrojoVigilado/Solapamiento; no declare una excepción nueva."
    )


def test_cada_excepcion_declarada_sigue_siendo_necesaria() -> None:
    """Trinquete: si una pausa se quitó, su excepción se borra (la lista solo se achica)."""
    halladas = _esperas_de_las_pruebas()
    sobran = {
        ruta: (n, halladas.get(ruta, 0))
        for ruta, n in EXCEPCIONES.items()
        if halladas.get(ruta, 0) < n
    }
    assert not sobran, f"excepciones que ya no hacen falta (declaradas, halladas): {sobran}"


def test_la_lista_de_excepciones_apunta_a_archivos_que_existen() -> None:
    assert [r for r in EXCEPCIONES if not (RAIZ / r).is_file()] == []


# --- el detector mismo: que de verdad ve lo que dice ver ---------------------------------------


def test_el_detector_ve_las_formas_de_dormir() -> None:
    plantilla = "import time\n{}\n"
    # los ejemplos se arman por partes: ni esta prueba trae un sleep escrito de corrido
    for llamada in ("time" + ".sleep(1)", "sleep(0.5)", "asyncio" + ".sleep(2)", "t.sleep(1)"):
        assert contar_esperas(plantilla.format(llamada)) == 1, llamada


def test_el_detector_ve_el_codigo_de_un_hijo_en_un_literal() -> None:
    hijo = 'ORDEN = ["-c", "import time; ' + "time" + '.sleep(30)"]'
    assert contar_esperas(hijo) == 1


def test_el_detector_no_cuenta_lo_que_solo_nombra_o_parchea_la_funcion() -> None:
    codigo = (
        'def f():\n    """Ningún `time.sleep` real."""\n'
        '    monkeypatch.setattr(time, "sleep", prohibido)\n'
        "    return time.monotonic() + esperar_hasta(cond)\n"
    )
    assert contar_esperas(codigo) == 0
