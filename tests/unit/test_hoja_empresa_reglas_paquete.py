"""Partir `adapters/hoja_empresa/reglas.py` sin cambiar lo que ofrece (último paso de la partición
de los módulos protegidos, antes del re-congelado; como AUD-E5 con `aplicacion/hoja.py`).

El archivo único (1.145 líneas, sellado por `tests/unit/test_sellos_de_reglas.py`) pasa a un
paquete `adapters/hoja_empresa/reglas/` con un módulo por regla, ninguno de más de 1.000 líneas
(el `TOPE_DE_LINEAS` de `tests/unit/test_arquitectura.py`), cuyo `__init__.py` reexporta con
`__all__` los mismos nombres públicos, para que `fusion/`, `aplicacion/` y las pruebas no cambien ni
una importación. Tres pruebas fijan lo de antes de partir (los nombres, su `__all__`) y pasan antes
y después; la otra pide la forma nueva.
"""

from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PAQUETE = RAIZ / "adapters" / "hoja_empresa" / "reglas"
TOPE_DE_LINEAS = 1000

#: Lo que `adapters/hoja_empresa/reglas.py` definía y declaraba en `__all__` antes de partirse
#: (medido sobre 7f52902c): el catálogo L1-L9 y la entrada pública.
PUBLICOS_DE_REGLAS = frozenset({"REGLAS_LIBRO", "reglas_del_libro"})


def _archivos() -> list[Path]:
    """Los módulos de las reglas: los del paquete o, antes de partirlas, el archivo único."""
    if PAQUETE.is_dir():
        return sorted(PAQUETE.glob("*.py"))
    return [RAIZ / "adapters" / "hoja_empresa" / "reglas.py"]


def _definidos(archivo: Path) -> set[str]:
    """Los nombres públicos que `archivo` define en su primer nivel (ni un import ni `__all__`)."""
    nombres: set[str] = set()
    for nodo in ast.parse(archivo.read_text(encoding="utf-8")).body:
        if isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            nombres.add(nodo.name)
        elif isinstance(nodo, ast.Assign):
            for destino in nodo.targets:
                elementos = destino.elts if isinstance(destino, ast.Tuple) else [destino]
                nombres.update(e.id for e in elementos if isinstance(e, ast.Name))
        elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            nombres.add(nodo.target.id)
    return {nombre for nombre in nombres if not nombre.startswith("_")}


def test_las_reglas_ofrecen_los_mismos_nombres():
    from adapters.hoja_empresa import reglas

    assert sorted(n for n in PUBLICOS_DE_REGLAS if not hasattr(reglas, n)) == []


def test_ningun_nombre_publico_nace_ni_se_pierde():
    """Entre los módulos de las reglas los nombres públicos solo cambian de casa."""
    assert set().union(*(_definidos(a) for a in _archivos())) == PUBLICOS_DE_REGLAS


def test_las_reglas_son_un_paquete_de_modulos_que_caben_en_el_tope():
    assert PAQUETE.is_dir(), "adapters/hoja_empresa/reglas.py sigue siendo un solo archivo"
    grandes = {
        archivo.name: lineas
        for archivo in _archivos()
        if (lineas := len(archivo.read_text(encoding="utf-8").splitlines())) > TOPE_DE_LINEAS
    }
    assert grandes == {}, f"módulos de las reglas de más de {TOPE_DE_LINEAS} líneas: {grandes}"


def test_el_paquete_declara_sus_publicos():
    from adapters.hoja_empresa import reglas

    assert sorted(getattr(reglas, "__all__", ())) == sorted(PUBLICOS_DE_REGLAS)
