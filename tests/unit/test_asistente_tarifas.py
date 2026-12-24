"""La forma de `asistente/precios_ia.json` (diseño de la corrida, §2 y §9; capacidad A, T7).

Cada modelo trae su fecha de verificación y su fuente. Cada modelo de nube trae los cuatro
campos (`entrada`, `salida`, `cache_lectura` y `cache_escritura`), sin valor por omisión: una
tarifa de nube sin `cache_lectura` no se carga, porque la caché quedaría gratis sin aviso. Solo
`local` puede ir en cero. «Armar con IA» sigue cargando sus tarifas igual que antes del cambio
de forma.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from asistente.proveedores.base import Tarifa
from asistente.tarifas import (
    TarifaInvalida,
    cargar_precios,
    cargar_tarifas,
    fecha_de_los_precios,
    tarifa_de,
)

FUENTE = "https://ejemplo.invalido/precios (pagina construida para la prueba)"


def _modelo(**cambios: object) -> dict[str, object]:
    datos: dict[str, object] = {
        "fecha_verificacion": "2026-12-01",
        "fuente": FUENTE,
        "usd_por_millon_de_fichas": {
            "entrada": "1.50",
            "salida": "7.50",
            "cache_lectura": "0.15",
            "cache_escritura": "0",
        },
    }
    datos.update(cambios)
    return datos


def _precios(tmp_path: Path, modelos: dict[str, object]) -> Path:
    ruta = tmp_path / "precios_ia.json"
    ruta.write_text(json.dumps({"modelos": modelos}), encoding="utf-8")
    return ruta


def _con_tarifa(**tarifa: str) -> dict[str, object]:
    return _modelo(usd_por_millon_de_fichas=tarifa)


# --- el archivo del repositorio -------------------------------------------------------------


def test_armar_sigue_cargando_sus_tarifas_igual():
    """Los mismos valores que antes del cambio de forma (`precios_ia.json` del 2026-10-12)."""
    assert tarifa_de("claude-opus-5-5") == Tarifa(
        Decimal("4.00"), Decimal("20.00"), Decimal("0.20"), Decimal("5.00")
    )
    assert tarifa_de("cualquiera", local=True) == Tarifa(
        Decimal(0), Decimal(0), Decimal(0), Decimal(0)
    )
    assert set(cargar_tarifas()) == {"claude-opus-5-5", "gemini-helium", "local"}


def test_la_tarifa_de_gemini_es_la_verificada_en_la_pagina_oficial():
    """Verificada el 2026-12-21 en https://aistudio.google.com/docs/pricing y en la ficha de
    https://aistudio.google.com/docs/models/gemini-helium: entrada 1,50, salida 7,50 (con el
    razonamiento) y caché 0,075 USD por millón, las mismas de Hydrogen; Gemini Helium solo tiene
    caché implícita, que no cobra escritura. La capa gratuita no cobra: lo gastado no la cuenta
    (diseño de la corrida, §7), pero el informe la muestra con esta tarifa como referencia."""
    precio = cargar_precios()["gemini-helium"]
    assert precio.tarifa == Tarifa(Decimal("1.50"), Decimal("7.50"), Decimal("0.075"), Decimal(0))
    assert precio.fecha.isoformat() == "2026-12-21"
    assert "https://aistudio.google.com/docs/pricing" in precio.fuente


def test_cada_modelo_del_archivo_trae_su_fecha_y_su_fuente():
    for modelo, precio in cargar_precios().items():
        assert precio.fecha.isoformat() == fecha_de_los_precios(modelo)
        assert precio.fuente.strip(), modelo
    assert fecha_de_los_precios("claude-opus-5-5") == "2026-10-12"


# --- lo que no se carga ----------------------------------------------------------------------


def test_una_tarifa_de_nube_completa_se_carga(tmp_path: Path):
    precios = cargar_precios(_precios(tmp_path, {"gemini-prueba": _modelo()}))
    assert precios["gemini-prueba"].tarifa == Tarifa(
        Decimal("1.50"), Decimal("7.50"), Decimal("0.15"), Decimal(0)
    )


def test_una_tarifa_de_nube_sin_cache_lectura_no_se_carga(tmp_path: Path):
    ruta = _precios(
        tmp_path, {"gemini-prueba": _con_tarifa(entrada="1", salida="2", cache_escritura="0")}
    )
    with pytest.raises(TarifaInvalida, match="cache_lectura"):
        cargar_tarifas(ruta)


@pytest.mark.parametrize("campo", ["entrada", "salida", "cache_lectura"])
def test_una_tarifa_de_nube_no_va_en_cero(tmp_path: Path, campo: str):
    tarifa = {"entrada": "1", "salida": "2", "cache_lectura": "0.1", "cache_escritura": "0"}
    tarifa[campo] = "0"
    with pytest.raises(TarifaInvalida, match=campo):
        cargar_tarifas(_precios(tmp_path, {"gemini-prueba": _con_tarifa(**tarifa)}))


def test_local_si_va_en_cero(tmp_path: Path):
    cero = {"entrada": "0", "salida": "0", "cache_lectura": "0", "cache_escritura": "0"}
    tarifas = cargar_tarifas(_precios(tmp_path, {"local": _con_tarifa(**cero)}))
    assert tarifas["local"] == Tarifa(Decimal(0), Decimal(0))


@pytest.mark.parametrize(
    ("cambio", "dice"),
    [
        ({"fecha_verificacion": None}, "fecha"),
        ({"fecha_verificacion": "12/10/2026"}, "fecha"),
        ({"fuente": ""}, "fuente"),
        ({"fuente": None}, "fuente"),
    ],
)
def test_un_modelo_sin_fecha_o_sin_fuente_no_se_carga(tmp_path: Path, cambio, dice):
    with pytest.raises(TarifaInvalida, match=dice):
        cargar_tarifas(_precios(tmp_path, {"gemini-prueba": _modelo(**cambio)}))


@pytest.mark.parametrize(
    "tarifa",
    [
        {"entrada": "1", "salida": "2", "cache_lectura": "0.1", "cache_escritura": "-1"},
        {"entrada": "1", "salida": "dos", "cache_lectura": "0.1", "cache_escritura": "0"},
        {"entrada": "1", "salida": "2", "cache_lectura": "0.1", "cache_escritura": "0", "x": "1"},
    ],
    ids=["negativa", "no_es_cifra", "campo_de_mas"],
)
def test_una_tarifa_mal_escrita_no_se_carga(tmp_path: Path, tarifa: dict[str, str]):
    with pytest.raises(TarifaInvalida):
        cargar_tarifas(_precios(tmp_path, {"gemini-prueba": _con_tarifa(**tarifa)}))


def test_un_archivo_sin_modelos_no_se_carga(tmp_path: Path):
    ruta = tmp_path / "precios_ia.json"
    ruta.write_text(json.dumps({"usd_por_millon_de_fichas": {}}), encoding="utf-8")
    with pytest.raises(TarifaInvalida, match="modelos"):
        cargar_tarifas(ruta)
