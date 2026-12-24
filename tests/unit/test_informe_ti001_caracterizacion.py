"""Caracterización de `scripts/informe_ti001.py::construir` (lote 5, ronda 3).

El PDF lleva fechas y trazas de las bibliotecas, así que no se compara byte a byte. Se captura la
lista de elementos que `construir` le entrega a `SimpleDocTemplate.build` y se la describe en texto
(párrafos con su estilo, tablas con celdas, anchos y órdenes de estilo, espacios y saltos). La
huella SHA-256 de esa descripción es la de antes del refactor; las gráficas se cuentan como
imágenes con su ancho (el alto depende de las tipografías de cada equipo).
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("reportlab")
pytest.importorskip("matplotlib")

from reportlab.platypus import (  # noqa: E402
    CondPageBreak,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
)

from scripts import informe_ti001  # noqa: E402

HUELLA_DEL_FLUJO = "4c6ffc0eb05c9ce3b918fcbf4c93730f1e4819fbcc8619a5bc26deb368c12942"
TOTAL_DE_ELEMENTOS = 160


def _describir(x: Any) -> str:
    if isinstance(x, Paragraph):
        e = x.style
        return f"P[{e.name}|{e.fontName}|{e.fontSize}|{e.alignment}]{x.text!r}"
    if isinstance(x, Table):
        celdas = [[_describir(c) for c in fila] for fila in x._cellvalues]
        return (
            f"T[{x._colWidths!r}|{x.repeatRows}|{x._bkgrndcmds!r}|{x._linecmds!r}"
            f"|{x._spanCmds!r}]{celdas!r}"
        )
    if isinstance(x, Image):
        return f"I[{x.drawWidth:.2f}]"
    if isinstance(x, CondPageBreak):
        return f"CPB[{x.height}]"
    if isinstance(x, PageBreak):
        return "PB"
    if isinstance(x, Spacer):
        return f"S[{x.height}]"
    if isinstance(x, str):
        return f"s{x!r}"
    raise AssertionError(f"elemento no previsto: {type(x)}")


def _capturar(monkeypatch: pytest.MonkeyPatch, salida: Path) -> list[Any]:
    capturado: list[Any] = []

    def build(self: SimpleDocTemplate, flujo: list[Any], **_k: Any) -> None:
        capturado.extend(flujo)

    monkeypatch.setattr(SimpleDocTemplate, "build", build)
    informe_ti001.construir(salida)
    return capturado


def test_construir_arma_los_mismos_elementos(monkeypatch, tmp_path):
    elementos = _capturar(monkeypatch, tmp_path / "informe.pdf")
    descripcion = "\n".join(_describir(x) for x in elementos)
    assert len(elementos) == TOTAL_DE_ELEMENTOS
    assert hashlib.sha256(descripcion.encode("utf-8")).hexdigest() == HUELLA_DEL_FLUJO


def test_construir_empieza_y_termina_donde_debe(monkeypatch, tmp_path):
    elementos = _capturar(monkeypatch, tmp_path / "informe.pdf")
    descripcion = [_describir(x) for x in elementos]
    assert descripcion[0].startswith("S[51.02")  # 18 mm de aire en la portada
    assert descripcion[1].startswith("P[t0|")
    assert "Analisis de Precios Unitarios auditado" in descripcion[1]
    titulos = [d for d in descripcion if d.startswith("P[H1|")]
    assert [t.split("'")[1] for t in titulos] == [
        "1. Resumen ejecutivo",
        "2. Auditoria del programa",
        "3. Premisas del calculo",
        "4. Computos metricos trazables",
        "5. Presupuesto",
        "6. Analisis de precios unitarios",
        "7. Plan de trabajo",
        "8. Curva de inversion",
        "9. Punto de equilibrio",
        "10. Informe de auditoria del presupuesto",
    ]
    assert descripcion[-1].startswith("P[P|")  # la última observación del auditor
    assert sum(d.startswith("I[") for d in descripcion) == 4  # las cuatro gráficas
    assert sum(d == "PB" for d in descripcion) == 10  # portada y 9 secciones nuevas


def test_el_pdf_completo_se_escribe(tmp_path):
    salida = tmp_path / "informe.pdf"
    assert informe_ti001.construir(salida) == salida
    assert salida.read_bytes().startswith(b"%PDF")
