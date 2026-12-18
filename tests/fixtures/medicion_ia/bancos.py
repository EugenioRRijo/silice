"""Un banco de casos construidos, sellado a mano para las pruebas (capacidad A, T12).

`BancoSellado.abrir` exige (requisito 2 de la revisión de T11, en la fila T12 de la especificación):
- el sello, que viene de fuera del banco, igual al `sha256` del manifiesto y a la huella de su
  contenido;
- el `indice.json` del banco con la huella que dice el manifiesto (`sha256_indice`) y con la
  `semilla` de un banco generado o la marca del banco de evaluación (`"banco": "evaluacion"`).

Este ayudante arma el manifiesto mínimo con `hashlib` y `json` por su cuenta, sin las funciones de
huella del código bajo prueba: así la prueba no se valida a sí misma.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path

from asistente.cotizaciones.casos_construidos import BancoSellado


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def manifiesto_minimo(carpeta: Path, casos: Mapping[str, str]) -> dict[str, object]:
    """El manifiesto con lo que lee `BancoSellado`: las huellas de los casos, la del índice (con
    LF) y su `sha256` (el JSON canónico: claves ordenadas, sin espacios, sin escapar tildes)."""
    indice = (carpeta / "indice.json").read_bytes().replace(b"\r\n", b"\n")
    contenido: dict[str, object] = {"casos": dict(casos), "sha256_indice": sha256(indice)}
    canonico = json.dumps(contenido, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {**contenido, "sha256": sha256(canonico.encode("utf-8"))}


def escribir_indice(carpeta: Path, **marca: object) -> None:
    """El `indice.json` del banco; por omisión, el de un banco generado con semilla."""
    datos = marca or {"semilla": 20261214}
    (carpeta / "indice.json").write_text(json.dumps(datos), encoding="utf-8")


def sellado(carpeta: Path, casos: Mapping[str, str], **marca: object) -> BancoSellado:
    """El banco de `carpeta`, con su índice (si falta) y su manifiesto sellado."""
    if not (carpeta / "indice.json").is_file():
        escribir_indice(carpeta, **marca)
    manifiesto = manifiesto_minimo(carpeta, casos)
    return BancoSellado.abrir(carpeta, manifiesto, str(manifiesto["sha256"]))
