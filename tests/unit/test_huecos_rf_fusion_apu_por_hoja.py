"""Huecos de la ronda 3 en `fusion/apu_por_hoja.py`: RF-177 (una hoja de APU sin renglón en el
presupuesto, AH7 en la celda de su número) y RF-205 (la cantidad de un renglón que trae una sola de
las hojas del presupuesto).

Libros FICTICIOS de `tests/fixtures/libro_apu_por_hoja.py`. Los cinco APU (1 a 5) traen la «Partida
N°» en la celda B3 de su hoja; el presupuesto de siempre trae los renglones 1 a 6 (el 6 no tiene
hoja). Los mensajes esperados están escritos a mano con la coma decimal.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from adapters.hoja_empresa.perfil_apu_por_hoja import VARIABLE_PERFILES
from fusion.apu_por_hoja import auditar_apu_por_hoja
from tests.fixtures.libro_apu_por_hoja import (
    RENGLONES,
    libro_apu,
    libro_presupuesto,
    libro_presupuesto_por_hojas,
)

D = Decimal
PAQUETE = Path(__file__).resolve().parents[2] / "adapters/hoja_empresa/perfiles/apu_por_hoja.json"


@pytest.fixture(autouse=True)
def _sin_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VARIABLE_PERFILES, raising=False)


def _resumen(resultado, hoja_presupuesto: str | None = None) -> list[tuple[str, str, str]]:
    return [
        (h.codigo, h.severidad, h.celda)
        for h in resultado.hallazgos
        if hoja_presupuesto is None or h.celda.startswith(f"{hoja_presupuesto}!")
    ]


# --- RF-177: la hoja de APU sin renglón en el presupuesto ----------------------------------------


def test_una_hoja_de_apu_sin_renglon_se_avisa_en_la_celda_de_su_numero() -> None:
    """Al presupuesto de siempre se le quita el renglón 2: su hoja «APU 2» queda sin renglón."""
    sin_el_2 = tuple(r for r in RENGLONES if r[0] != 2)
    resultado = auditar_apu_por_hoja(
        libro_apu(),
        "frente_ficticio.xlsx",
        presupuesto=libro_presupuesto(sin_el_2),
        presupuesto_nombre="presupuesto_ficticio.xlsx",
    )
    del_presupuesto = [h for h in resultado.hallazgos if h.codigo in {"AH5", "AH6", "AH7"}]
    # Conjunto exacto de los tres códigos del enlace, a mano: la cantidad del renglón 3 (450 frente
    # a 500, fila 5 del libro), el P.U. del renglón 5 (0,25 frente a 0,20, fila 7), el renglón 6 sin
    # hoja (fila 8) y, ahora, la hoja APU 2 sin renglón (su número, B3, al final).
    assert [(h.codigo, h.severidad, h.celda) for h in del_presupuesto] == [
        ("AH6", "ADVERTENCIA", "PRESUPUESTO!E5"),
        ("AH5", "ERROR", "PRESUPUESTO!F7"),
        ("AH7", "ADVERTENCIA", "PRESUPUESTO!A8"),
        ("AH7", "ADVERTENCIA", "APU 2!B3"),
    ]
    sin_renglon = del_presupuesto[-1]
    assert sin_renglon.descripcion == (
        "APU 2 (VF-002): ninguna línea del presupuesto tiene el renglón 2."
    )


def test_con_todos_los_renglones_ninguna_hoja_de_apu_queda_sin_renglon() -> None:
    resultado = auditar_apu_por_hoja(
        libro_apu(),
        "frente_ficticio.xlsx",
        presupuesto=libro_presupuesto(),
        presupuesto_nombre="presupuesto_ficticio.xlsx",
    )
    celdas_ah7 = [h.celda for h in resultado.hallazgos if h.codigo == "AH7"]
    assert celdas_ah7 == ["PRESUPUESTO!A9"]  # solo el renglón 6, que no tiene hoja


# --- RF-205: la cantidad de un renglón que solo trae una de las hojas ----------------------------


def _frentes_con_el_renglon_3_solo_en_b(carpeta: Path, cantidad_del_3: str) -> bytes:
    """FRENTE A trae los renglones 1, 2, 4, 5 y 6 al 60 %; FRENTE B los seis al 40 %, salvo el 3,
    que trae con `cantidad_del_3` completa: solo B lo trae. Escribe el perfil de dos hojas."""
    a = tuple(
        (n, c, d, u, str((D(q) * D("0.6")).normalize()), p)
        for n, c, d, u, q, p in RENGLONES
        if n != 3
    )
    b = tuple(
        (n, c, d, u, cantidad_del_3 if n == 3 else str((D(q) * D("0.4")).normalize()), p)
        for n, c, d, u, q, p in RENGLONES
    )
    crudo = json.loads(PAQUETE.read_text(encoding="utf-8"))
    crudo["nombre"] = "por_frentes"
    crudo["presupuesto"] = {
        "hojas": ["FRENTE A", "FRENTE B"],
        "encabezado": crudo["presupuesto"]["encabezado"],
    }
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "por_frentes.json").write_text(json.dumps(crudo), encoding="utf-8")
    return libro_presupuesto_por_hojas({"FRENTE A": a, "FRENTE B": b})


def _auditar(carpeta: Path, cantidad_del_3: str):
    return auditar_apu_por_hoja(
        libro_apu(),
        "obra_a.xlsx",
        presupuesto=_frentes_con_el_renglon_3_solo_en_b(carpeta, cantidad_del_3),
        presupuesto_nombre="presupuesto_frentes.xlsx",
        perfil="por_frentes",
        carpeta_perfiles=carpeta,
    )


def test_la_cantidad_de_un_renglon_que_solo_trae_una_hoja_dice_cual(tmp_path: Path) -> None:
    # La suma de 1, 2, 4, 5 y 6 casa con su APU (60 % + 40 %); el renglón 3 trae 450 frente a 500 y
    # lo trae solo FRENTE B (su fila 6: el encabezado está en la 3 y el renglón 3 es el tercero).
    ah6 = [h for h in _auditar(tmp_path, "450").hallazgos if h.codigo == "AH6"]
    assert [(h.severidad, h.celda) for h in ah6] == [("ADVERTENCIA", "FRENTE B!E6")]
    assert ah6[0].descripcion == (
        "Renglón 3 (VF-003): la hoja FRENTE B del presupuesto dice una cantidad de 450 y su APU "
        "(APU 3!D5) dice 500."
    )


def test_si_el_renglon_que_solo_trae_una_hoja_casa_con_su_apu_no_hay_aviso(tmp_path: Path) -> None:
    # Frontera: 500 es la cantidad del APU 3; 499 ya no casa.
    assert [h for h in _auditar(tmp_path, "500").hallazgos if h.codigo == "AH6"] == []
    ah6 = [h for h in _auditar(tmp_path, "499").hallazgos if h.codigo == "AH6"]
    assert [h.celda for h in ah6] == ["FRENTE B!E6"]
