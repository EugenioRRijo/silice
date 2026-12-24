"""Trinquete de la frontera de cifras de la API (plan de la deuda D-1, tarea 5; hallazgo A1).

Una cifra que llega del cliente se lee con la regla única de `aplicacion/cifras.py`
(`decimal_de_maquina` o `cifra_escrita`), nunca con `Decimal(texto)`, que acepta «1e3», «1_000»,
«+5», NaN, Infinity y cifras que no son 0-9. Esta prueba recorre `api/**/*.py` con `ast` y exige que
cada `Decimal(<no literal>)` esté en `PERMITIDOS`: las llamadas que leen un valor del propio
servidor (un total ya calculado, un monto ya presentado), no una entrada. Se midieron el
2026-12-06, después de unir las olas 1 y 2 de D-1.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

#: `ruta/posix.py:función` de cada `Decimal(<no literal>)` que lee un valor del servidor.
PERMITIDOS: frozenset[str] = frozenset(
    {
        # el total exacto de la vista, que calculó `aplicacion.hoja_vista`
        "api/esquemas_hoja_vistas.py:vista_presupuesto_a_respuesta",
        # un texto que la propia presentación acaba de escribir
        "api/presentacion.py:_sin_signo_en_cero",
        "api/presentacion.py:cifra_presentada",
        # el total de la entrega ya presentado con `monto`
        "api/rutas/entregas.py:resumen",
        # el Δ del libro ya presentado con `monto`
        "api/rutas/libros.py:indicadores_de",
        # un número de gráfico (float de `aplicacion.tablero`)
        "api/rutas/tablero.py:_numero",
    }
)


def _es_literal(nodo: ast.expr) -> bool:
    try:
        ast.literal_eval(nodo)
    except ValueError:
        return False
    return True


def _es_decimal(llamada: ast.Call) -> bool:
    funcion = llamada.func
    nombre = funcion.id if isinstance(funcion, ast.Name) else getattr(funcion, "attr", "")
    return nombre == "Decimal"


def decimales_no_literales(raiz: Path, carpeta: str = "api") -> set[str]:
    """`ruta:función` de cada `Decimal(x)` de `raiz/carpeta` cuyo argumento no es un literal
    (`<modulo>` si está fuera de toda función)."""
    hallados: set[str] = set()
    for archivo in sorted((raiz / carpeta).rglob("*.py")):
        ruta = archivo.relative_to(raiz).as_posix()

        def recorrer(nodo: ast.AST, funcion: str, ruta: str = ruta) -> None:
            if isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef):
                funcion = nodo.name
            if (
                isinstance(nodo, ast.Call)
                and _es_decimal(nodo)
                and nodo.args
                and not _es_literal(nodo.args[0])
            ):
                hallados.add(f"{ruta}:{funcion}")
            for hijo in ast.iter_child_nodes(nodo):
                recorrer(hijo, funcion)

        recorrer(ast.parse(archivo.read_text(encoding="utf-8")), "<modulo>")
    return hallados


def test_ninguna_entrada_de_la_api_se_lee_con_decimal_suelto():
    nuevos = sorted(decimales_no_literales(RAIZ) - PERMITIDOS)
    assert nuevos == [], (
        f"Decimal(<no literal>) en {nuevos}: una cifra que llega del cliente se lee con "
        "aplicacion.cifras (decimal_de_maquina o cifra_escrita); si lee un valor del servidor, "
        "agréguela a PERMITIDOS con su motivo."
    )


def test_permitidos_sin_sobrantes():
    """Una llamada permitida que ya no está se borra de la lista: el trinquete solo baja."""
    sobrantes = sorted(PERMITIDOS - decimales_no_literales(RAIZ))
    assert sobrantes == [], f"borrar de PERMITIDOS: {sobrantes}"


def test_el_trinquete_ve_la_falta(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / "a.py").write_text(
        "from decimal import Decimal\nimport decimal\n\n\n"
        "def lee(texto):\n    return Decimal(texto)\n\n\n"
        "def con_modulo(texto):\n    return decimal.Decimal(texto.strip())\n\n\n"
        "def literales():\n    return Decimal('0.05'), Decimal(0), Decimal(-1)\n\n\n"
        "TOPE = Decimal(str(5))\n",
        encoding="utf-8",
    )
    assert decimales_no_literales(tmp_path) == {
        "api/a.py:lee",
        "api/a.py:con_modulo",
        "api/a.py:<modulo>",
    }
