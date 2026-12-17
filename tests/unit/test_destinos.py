"""`scripts/destinos.py`: si una carpeta cae fuera de todo repositorio (revisión de seguridad del
peldaño 1, P6). La regla de `_destino_seguro` de `medir_auditoria_libro.py` con la semántica
explícita: dice solo «fuera o dentro», no si la carpeta existe."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import medir_auditoria_libro
from scripts.destinos import DentroDelRepositorio, destino_fuera_del_repo

RAIZ = Path(__file__).resolve().parents[2]


def test_una_carpeta_fuera_se_acepta_exista_o_no(tmp_path: Path) -> None:
    assert destino_fuera_del_repo(tmp_path, RAIZ) == tmp_path.resolve()
    assert (
        destino_fuera_del_repo(tmp_path / "no" / "existe", RAIZ)
        == (tmp_path / "no" / "existe").resolve()
    )


def test_una_carpeta_dentro_del_repositorio_se_niega() -> None:
    with pytest.raises(DentroDelRepositorio, match="fuera"):
        destino_fuera_del_repo(RAIZ / "corrida", RAIZ)


def test_una_carpeta_dentro_de_otro_repositorio_se_niega(tmp_path: Path) -> None:
    (tmp_path / "otro" / ".git").mkdir(parents=True)
    with pytest.raises(DentroDelRepositorio):
        destino_fuera_del_repo(tmp_path / "otro" / "sub", RAIZ)


def test_una_carpeta_del_checkout_principal_de_un_worktree_se_niega(tmp_path: Path) -> None:
    principal = tmp_path / "principal"
    (principal / ".git" / "worktrees" / "arbol").mkdir(parents=True)
    arbol = tmp_path / "arbol"
    arbol.mkdir()
    (arbol / ".git").write_text(f"gitdir: {principal / '.git' / 'worktrees' / 'arbol'}\n")
    with pytest.raises(DentroDelRepositorio):
        destino_fuera_del_repo(principal / "docs", arbol)


def test_dentro_del_repositorio_es_un_value_error_para_quien_ya_lo_atrapa() -> None:
    assert issubclass(DentroDelRepositorio, ValueError)


def test_es_la_misma_regla_que_la_de_medir_auditoria_libro(tmp_path: Path) -> None:
    """`scripts/medir_auditoria_libro.py` está SELLADO (`SELLOS` de test_sellos_de_reglas.py) y
    no puede importar esta función hasta el próximo re-congelado: mientras tanto las dos reglas
    tienen que decir lo mismo para un destino que no existe."""
    (tmp_path / "otro" / ".git").mkdir(parents=True)
    casos = [RAIZ / "x" / "p.xlsx", tmp_path / "otro" / "p.xlsx", tmp_path / "fuera" / "p.xlsx"]
    for destino in casos:
        try:
            destino_fuera_del_repo(destino, RAIZ)
            nuevo = "fuera"
        except DentroDelRepositorio:
            nuevo = "dentro"
        try:
            medir_auditoria_libro._destino_seguro(destino, RAIZ)
            sellado = "fuera"
        except ValueError:
            sellado = "dentro"
        assert nuevo == sellado, destino
