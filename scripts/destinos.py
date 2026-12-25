"""Si una carpeta cae fuera de todo repositorio: la regla de dónde escriben las mediciones
(NORMAS §1: nada de lo que una medición lee o escribe entra al repositorio).

`destino_fuera_del_repo` dice solo eso, fuera o dentro, y no mira si el destino existe: cada quien
decide qué hace con uno existente. El peldaño 1 (`scripts/medicion_ia/peldano_1.py`) reanuda uno
solo si es una corrida suya. Revisión de seguridad del peldaño 1 (2026-12-17, P6): antes el peldaño
leía «fuera del repo» en que `_destino_seguro` lanzara `FileExistsError`.

**Copia mientras dure el sello.** Es la misma regla que `_destino_seguro` y `_checkout_principal`
de `scripts/medir_auditoria_libro.py`, que está SELLADO (`SELLOS` de
`tests/unit/test_sellos_de_reglas.py`) y no se edita: en el próximo re-congelado ese módulo pasa a
importar esta función y la copia desaparece. Hasta entonces `tests/unit/test_destinos.py` comprueba
que las dos digan lo mismo.
"""

from __future__ import annotations

from pathlib import Path

__all__ = ["DentroDelRepositorio", "checkout_principal", "destino_fuera_del_repo"]


class DentroDelRepositorio(ValueError):  # noqa: N818 (nombre de dominio)
    """El destino cae dentro del repositorio, de su checkout principal o de otra carpeta con
    `.git`."""


def checkout_principal(raiz_repo: Path) -> Path | None:
    """La raíz del checkout principal si `raiz_repo` es un worktree (su `.git` es un archivo
    «gitdir: <principal>/.git/worktrees/<nombre>»); `None` si no lo es."""
    marca = raiz_repo / ".git"
    if not marca.is_file():
        return None
    try:
        primera = marca.read_text(encoding="utf-8").splitlines()[0]
    except (OSError, IndexError, UnicodeDecodeError):
        return None
    if not primera.startswith("gitdir:"):
        return None
    administrativo = Path(primera.removeprefix("gitdir:").strip())
    if not administrativo.is_absolute():
        administrativo = raiz_repo / administrativo
    comun = administrativo.resolve().parent.parent  # <principal>/.git
    return comun.parent if comun.name == ".git" else None


def destino_fuera_del_repo(destino: Path, raiz_repo: Path) -> Path:
    """`destino` resuelto si cae fuera de `raiz_repo`, de su checkout principal si es un worktree
    y de toda carpeta con `.git`; si no, `DentroDelRepositorio`. No mira si existe."""
    destino = Path(destino).resolve()
    raiz_repo = Path(raiz_repo).resolve()
    prohibidas = [raiz_repo]
    if (principal := checkout_principal(raiz_repo)) is not None:
        prohibidas.append(principal)
    ajeno = any((carpeta / ".git").exists() for carpeta in (destino, *destino.parents))
    if ajeno or any(destino.is_relative_to(r) for r in prohibidas):
        raise DentroDelRepositorio(
            f"«{destino}» está dentro del repositorio: los datos de la medición se guardan fuera "
            "(NORMAS §1). Elija una carpeta fuera del proyecto."
        )
    return destino
