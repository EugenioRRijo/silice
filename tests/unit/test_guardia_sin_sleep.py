"""Guardia de H21 (lote 14): las pruebas no esperan al reloj de pared.

Una pausa fija es lenta cuando todo va bien y frágil cuando el equipo va lento. Lo que antes
dormía ahora sondea la condición real (`tests/fixtures/esperas.py::esperar_hasta`), inyecta el
reloj o se suelta cuando todos los hilos llegaron (`CerrojoVigilado`, `Solapamiento`).

La lista de excepciones es CERRADA y solo puede achicarse (trinquete):
- una espera nueva fuera de la lista falla la prueba;
- una excepción que ya no hace falta también la falla (se borra de la lista, no se deja holgura).

Cuenta, por archivo, tres formas de esperar:
- llamadas a cualquier `sleep` (de `time`, de `asyncio` o suelta), con los alias de
  `from time import sleep as otro` y de `otro = time.sleep`;
- `.wait(...)` con un número literal (`evento.wait(1)`) o sobre un `Event()` recién creado, que
  nadie puede activar y por tanto es una pausa disfrazada;
- el código de Python que una prueba le pasa a un proceso hijo en un literal de texto (se
  analiza como código y se cuentan las mismas dos formas).
Un docstring que solo nombra la función, sin llamarla, no cuenta.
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
    # --- código de un proceso hijo REAL que no termina solo (texto, no una espera de la prueba) ---
    # `demostracion.construir` lo mata al vencer el plazo; RF-181: cerrar la ventana o Ctrl+C
    # termina al «Uvicorn». Necesitan un proceso vivo; no se quitan sin perder lo que prueban.
    "tests/unit/test_aplicacion_casos.py": 3,  # el hijo + dos `Event.wait(10)` con techo
    "tests/unit/test_huecos_rf_ventana_y_lanzador.py": 2,  # el hijo + `hijo.wait(timeout=10)`
    # --- `Popen.wait(timeout=N)`: el proceso hijo termina de verdad; N es el techo ---
    "tests/integration/test_arranque_real.py": 2,
    # --- `Event.wait(N)` / `Barrier.wait(timeout=N)` entre hilos que se señalan de verdad: el N es
    # el techo para no colgar la suite y la prueba sigue en cuanto llega la señal ---
    "tests/unit/test_cuentas.py": 2,  # hasher detenido hasta `liberar.set()` y una barrera
    "tests/unit/test_cuentas_carrera_reclamo.py": 1,
    "tests/unit/test_api_primer_arranque.py": 1,
    "tests/unit/test_api_hoja_plano.py": 3,
    "tests/unit/test_aplicacion_hoja_plano_topes.py": 2,
    "tests/integration/test_vb1_remedio_legado.py": 2,
    "tests/integration/test_concurrencia.py": 4,
    "tests/unit/test_ui_revision.py": 1,  # función lenta detenida hasta el `finally`
    "tests/unit/test_ventana_pywebview_real.py": 1,  # `loaded` lo activa el código real
    # --- encuentros de dos hilos con techo de 1 s: la primera espera a que la segunda llegue y
    # vuelve al instante si llega (código sin proteger); con la protección la segunda queda
    # bloqueada afuera y la primera paga el plazo. Es el mismo patrón que `Solapamiento` ---
    "tests/fixtures/carrera.py": 2,
    "tests/unit/test_instalacion_escritura_inmediata.py": 1,
}


def _es_numero(nodo: ast.expr) -> bool:
    return (
        isinstance(nodo, ast.Constant)
        and isinstance(nodo.value, int | float)
        and not isinstance(nodo.value, bool)
    )


def _es_evento_nuevo(nodo: ast.expr) -> bool:
    """`Event()` o `threading.Event()` creado en la misma expresión: nadie más lo tiene."""
    if not isinstance(nodo, ast.Call):
        return False
    f = nodo.func
    return (isinstance(f, ast.Name) and f.id == "Event") or (
        isinstance(f, ast.Attribute) and f.attr == "Event"
    )


def _es_sleep(nodo: ast.expr, nombres: set[str]) -> bool:
    return (isinstance(nodo, ast.Attribute) and nodo.attr == "sleep") or (
        isinstance(nodo, ast.Name) and nodo.id in nombres
    )


def _nombres_de_sleep(arbol: ast.AST) -> set[str]:
    """`sleep` y sus alias: `from time import sleep as dormir`, `dormir = time.sleep`."""
    nombres = {"sleep"}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module in ("time", "asyncio"):
            nombres.update(a.asname or a.name for a in nodo.names if a.name == "sleep")
    for nodo in ast.walk(arbol):  # alias por asignación (una vuelta: basta para `a = time.sleep`)
        if isinstance(nodo, ast.Assign) and _es_sleep(nodo.value, nombres):
            nombres.update(t.id for t in nodo.targets if isinstance(t, ast.Name))
    return nombres


def _espera_con_numero(nodo: ast.Call) -> bool:
    args = [*nodo.args, *(k.value for k in nodo.keywords if k.arg == "timeout")]
    return bool(args) and _es_numero(args[0])


def contar_esperas(codigo: str) -> int:
    """Esperas de reloj de un archivo de Python (y del Python que lleve dentro en literales)."""
    arbol = ast.parse(codigo)
    nombres = _nombres_de_sleep(arbol)
    cuenta = 0
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            f = nodo.func
            if _es_sleep(f, nombres):
                cuenta += 1
            elif isinstance(f, ast.Attribute) and f.attr == "wait":
                if _espera_con_numero(nodo) or _es_evento_nuevo(f.value):
                    cuenta += 1
        elif isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
            texto = nodo.value
            if "sleep" in texto or "wait" in texto:
                try:
                    cuenta += contar_esperas(texto)  # el código de un hijo es Python
                except (SyntaxError, ValueError):
                    pass  # prosa, no código
    return cuenta


@cache
def _esperas_de_las_pruebas() -> dict[str, int]:
    halladas: dict[str, int] = {}
    for ruta in sorted(RAIZ_PRUEBAS.rglob("*.py")):
        texto = ruta.read_text(encoding="utf-8")
        n = contar_esperas(texto) if ("sleep" in texto or "wait" in texto) else 0
        if n:
            halladas[ruta.relative_to(RAIZ).as_posix()] = n
    return halladas


def test_no_hay_espera_nueva_fuera_de_las_excepciones() -> None:
    nuevas = {
        ruta: n for ruta, n in _esperas_de_las_pruebas().items() if n > EXCEPCIONES.get(ruta, 0)
    }
    assert not nuevas, (
        f"espera de reloj nueva en las pruebas: {nuevas}. Sondee la condición con "
        "tests/fixtures/esperas.py::esperar_hasta, inyecte el reloj o use "
        "CerrojoVigilado/Solapamiento; no declare una excepción nueva."
    )


def test_cada_excepcion_declarada_sigue_siendo_necesaria() -> None:
    """Trinquete: si una espera se quitó, su excepción se borra (la lista solo se achica)."""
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
# Los ejemplos se arman con f-strings para que este archivo no contenga, de corrido, ninguna
# espera que el detector cuente.

_S, _W = "sle" + "ep", "wa" + "it"


def test_el_detector_ve_las_formas_de_dormir() -> None:
    for llamada in (f"time.{_S}(1)", f"{_S}(0.5)", f"asyncio.{_S}(2)", f"t.{_S}(1)"):
        assert contar_esperas(f"import time\n{llamada}\n") == 1, llamada


def test_el_detector_resuelve_los_alias_de_importacion_y_de_asignacion() -> None:
    assert contar_esperas(f"from time import {_S} as dormir\ndormir(1)\n") == 1
    assert contar_esperas(f"from asyncio import {_S} as d\nd(1)\n") == 1
    assert contar_esperas(f"import time\ndormir = time.{_S}\ndormir(1)\n") == 1
    # un nombre cualquiera que no es sleep ni alias de sleep no cuenta
    assert contar_esperas("def dormir(x):\n    return x\ndormir(1)\n") == 0


def test_el_detector_ve_las_esperas_de_evento_con_numero_o_sobre_un_evento_nuevo() -> None:
    assert contar_esperas(f"import threading\nthreading.Event().{_W}(0.4)\n") == 1
    assert contar_esperas(f"from threading import Event\nEvent().{_W}(timeout=1)\n") == 1
    assert contar_esperas(f"evento.{_W}(1)\n") == 1
    assert contar_esperas(f"evento.{_W}(timeout=2.5)\n") == 1
    # sin tiempo, con un plazo que viene de otra parte o con una barrera: no es una pausa fija
    assert contar_esperas(f"evento.{_W}()\nbarrera.{_W}()\nevento.{_W}(plazo)\n") == 0


def test_el_detector_ve_el_codigo_de_un_hijo_en_un_literal() -> None:
    hijo = f"import time; time.{_S}(30)"
    assert contar_esperas(f"ORDEN = ['-c', {hijo!r}]") == 1
    con_alias = f"from time import {_S} as dormir; dormir(30)"
    assert contar_esperas(f"ORDEN = ['-c', {con_alias!r}]") == 1
    desde = f"from time import {_S}; {_S}(30)"
    assert contar_esperas(f"ORDEN = ['-c', {desde!r}]") == 1


def test_el_detector_no_cuenta_lo_que_solo_nombra_o_parchea_la_funcion() -> None:
    codigo = (
        f'def f():\n    """Ningún `time.{_S}` real, ni un `{_W}` suelto."""\n'
        f'    monkeypatch.setattr(time, "{_S}", prohibido)\n'
        "    return time.monotonic() + esperar_hasta(cond)\n"
    )
    assert contar_esperas(codigo) == 0
