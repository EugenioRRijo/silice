"""La clave de IA cifrada y la configuracion de IA no se suben (lote 16, A9; NORMAS §1).

`asistente/instalacion.py` guarda el respaldo cifrado de la clave en `ia_clave.cifrada` y la
configuracion en `ia_config.json`, los dos en la carpeta de datos; en desarrollo esa carpeta es
`data/` dentro del repositorio.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("ruta", ["data/ia_clave.cifrada", "data/ia_config.json"])
def test_los_archivos_de_ia_de_la_carpeta_de_datos_quedan_ignorados(ruta: str):
    resultado = subprocess.run(
        ["git", "check-ignore", "--no-index", "-q", ruta],
        cwd=RAIZ,
        capture_output=True,
        check=False,
    )
    assert resultado.returncode == 0, f"«{ruta}» no está ignorado en .gitignore"
