"""Lo del flujo del instalador que no depende de `instalador.yml` (spec S5 §11.2; T17).

`.github/workflows/instalador.yml` no está en `main` (PR #79 sin fusionar: toca workflows y lo
fusiona Eugenio). Las pruebas del plan que leen ese flujo no aplican todavía; tampoco la de
`--hasta S5-4` en `ci.yml`, que la bitácora liga a T18. Queda lo que el plan exige de `ci.yml`
para que los dos flujos compartan herramientas: `uv` 0.11.9 y acciones a versión exacta.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
TEXTO_CI = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
CI = yaml.safe_load(TEXTO_CI)


def test_las_acciones_de_ci_estan_fijadas_por_sha_con_su_version() -> None:
    """Auditoría del tutor (2026-12-03, R8): cada acción va por el SHA de 40 caracteres de su
    commit, que no se mueve, con la versión exacta en un comentario; nunca etiqueta ni rama."""
    usos = re.findall(r"uses:[ \t]*(\S+)([^\r\n]*)", TEXTO_CI)
    assert usos
    assert [uso for uso, _ in usos if not re.search(r"@[0-9a-f]{40}$", uso)] == []
    assert [uso for uso, nota in usos if not re.search(r"#\s*v\d+\.\d+\.\d+\s*$", nota)] == []


def test_la_cobertura_global_no_baja_del_90_por_ciento_en_linux() -> None:
    """Auditoría del tutor (2026-12-03, H19 y R13): con aplicacion/, produccion/ y fusion/ medidos,
    el total era 95 %; Eugenio fijó 90 % como piso global (por debajo, la CI falla)."""
    pasos = [paso for trabajo in CI["jobs"].values() for paso in trabajo["steps"]]
    globales = [
        paso
        for paso in pasos
        if "coverage report" in str(paso.get("run", ""))
        and "--include" not in str(paso.get("run", ""))
    ]
    assert len(globales) == 1
    assert "--fail-under=90" in globales[0]["run"]
    assert globales[0].get("if") == "runner.os == 'Linux'"


def test_uv_de_ci_es_0_11_9_en_cada_trabajo() -> None:
    versiones = [
        paso["with"]["version"]
        for trabajo in CI["jobs"].values()
        for paso in trabajo["steps"]
        if str(paso.get("uses", "")).startswith("astral-sh/setup-uv")
    ]
    assert versiones and set(versiones) == {"0.11.9"}  # la que construye el instalador (T2, T14)
