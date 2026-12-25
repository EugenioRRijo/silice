"""Bancos de evaluación de mentira para las pruebas del peldaño 3 (la corrida oficial).

Imitan lo que entrega Nicolaz, pero con casos FICTICIOS del repositorio:

- el de cotizaciones (A): cotizaciones de texto del banco de desarrollo (`tests/fixtures/
  cotizaciones`) con su verdad, y un índice con la marca `"banco": "evaluacion"` y sin semilla;
- el de sentido (B): los `.xlsx` y la clave de un banco generado con `generar_banco` (en una
  carpeta temporal, fuera del repositorio) y un índice sin semilla ni vistas, con la marca.

`escribir_huellas` escribe la lista de huellas SHA-256 crudas como la da `sha256sum` (o
`Get-FileHash` en mayúsculas): una línea `huella  archivo` por archivo del banco.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
COTIZACIONES = RAIZ / "tests" / "fixtures" / "cotizaciones"


def banco_a_de_evaluacion(destino: Path, *, cotizaciones: int) -> Path:
    """`cotizaciones` cotizaciones de texto del banco de desarrollo, como banco de evaluación."""
    destino.mkdir(parents=True)
    indice = json.loads((COTIZACIONES / "indice.json").read_text(encoding="utf-8"))
    entradas = [c for c in indice["cotizaciones"] if c["formato"] == "texto"][:cotizaciones]
    for entrada in entradas:
        shutil.copy(COTIZACIONES / entrada["archivo"], destino)
        shutil.copy(COTIZACIONES / entrada["verdad"], destino)
    datos = {"descripcion": "Banco de evaluación (de prueba)", "banco": "evaluacion",
             "cotizaciones": entradas}  # fmt: skip
    (destino / "indice.json").write_text(json.dumps(datos), encoding="utf-8")
    return destino


def banco_b_de_evaluacion(generado: Path, destino: Path) -> Path:
    """El banco generado en `generado` como lo entrega Nicolaz: los libros, la clave y un índice
    sin semilla ni vistas, con la marca del banco de evaluación."""
    destino.mkdir(parents=True)
    indice = json.loads((generado / "indice.json").read_text(encoding="utf-8"))
    for libro in indice["libros"]:
        shutil.copy(generado / f"{libro['id']}.xlsx", destino)
    shutil.copy(generado / "clave.json", destino)
    datos = {
        "descripcion": "Banco de evaluación de sentido (de prueba)",
        "banco": "evaluacion",
        "libros": [{"id": libro["id"]} for libro in indice["libros"]],
        "clave": "clave.json",
    }
    (destino / "indice.json").write_text(json.dumps(datos), encoding="utf-8")
    return destino


def escribir_huellas(banco: Path, archivo: Path, *, mayusculas: bool = False) -> Path:
    """La lista de huellas crudas de cada archivo de `banco`, como la da `sha256sum`."""
    lineas = []
    for ruta in sorted(p for p in banco.rglob("*") if p.is_file()):
        huella = hashlib.sha256(ruta.read_bytes()).hexdigest()
        lineas.append(
            f"{huella.upper() if mayusculas else huella}  {ruta.relative_to(banco).as_posix()}"
        )
    archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return archivo
