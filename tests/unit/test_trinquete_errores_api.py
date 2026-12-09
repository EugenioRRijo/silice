"""Trinquete de la frontera de errores (plan de la deuda D-1, tareas 8 a 10; hallazgo A4).

La traducción de un `ValueError` a HTTP vive en un solo lugar: el manejador global de
`api/errores.py`, que responde 422 con el mensaje y deja traza. Cada `except ... ValueError` de
`api/rutas/` es una copia de esa decisión. Esta prueba cuenta esas copias y no deja que el número
suba; cada grupo que se migra baja `TOPE_EXCEPT_VALUEERROR` a su conteo exacto.

Los que quedan a propósito: el de `api/rutas/libros.py` (sellado hasta la medición) y los que
traducen un `ValueError` del núcleo a otro estado (`# ValueError del núcleo: requiere expediente`).
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RUTAS = RAIZ / "api" / "rutas"

#: 51 el 2026-12-03 sobre `feature/deuda-d1` (Ola 1 unida); cada grupo migrado lo baja. 22 el
#: 2026-12-09 (lote 8 de validacion): los de `rendimientos.py` y `presupuestos.py`, que deshacen y
#: relanzan, salieron con su caso de uso a `aplicacion/`.
TOPE_EXCEPT_VALUEERROR = 22


def _nombres(tipo: ast.expr) -> list[str]:
    elementos = tipo.elts if isinstance(tipo, ast.Tuple) else [tipo]
    return [e.id if isinstance(e, ast.Name) else getattr(e, "attr", "") for e in elementos]


def contar_except_valueerror(carpeta: Path) -> dict[str, int]:
    """Por archivo de `carpeta`, cuántos `except` nombran `ValueError` en su tipo."""
    cuenta: dict[str, int] = {}
    for archivo in sorted(carpeta.glob("*.py")):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        n = sum(
            1
            for nodo in ast.walk(arbol)
            if isinstance(nodo, ast.ExceptHandler)
            and nodo.type is not None
            and "ValueError" in _nombres(nodo.type)
        )
        if n:
            cuenta[archivo.name] = n
    return cuenta


def test_los_except_valueerror_de_las_rutas_no_suben_del_tope():
    cuenta = contar_except_valueerror(RUTAS)
    total = sum(cuenta.values())
    assert total <= TOPE_EXCEPT_VALUEERROR, (
        f"{total} except con ValueError en api/rutas/ (tope {TOPE_EXCEPT_VALUEERROR}): {cuenta}. "
        "Deja que el manejador global de api/errores.py traduzca el ValueError, o acota el except "
        "a la subclase del dominio que lo lanza."
    )


def test_el_contador_ve_tuplas_y_nombres_con_modulo(tmp_path):
    (tmp_path / "a.py").write_text(
        "try:\n    pass\nexcept (KeyError, ValueError):\n    pass\n"
        "try:\n    pass\nexcept builtins.ValueError:\n    pass\n"
        "try:\n    pass\nexcept TypeError:\n    pass\n",
        encoding="utf-8",
    )
    assert contar_except_valueerror(tmp_path) == {"a.py": 2}
