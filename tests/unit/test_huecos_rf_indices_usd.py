"""Huecos de la ronda 3 en el índice en USD (RF-214): el responsable guardado, el valor con la
tasa de COMPRA y la identidad del cálculo del estudio (RNF-14).

Sobre la obra ficticia en USD de `tests/fixtures/reajuste_usd.py`, con el montaje de
`tests/unit/test_api_indices_usd.py` (copiado aquí: una prueba no importa de otra). Cuentas a mano,
además de las de esa fixture (índice FIC-INPC: enero de 2026 = 200, febrero de 2027 = 276; tasa de
venta 40 y 46):

- Tasa de COMPRA del BCV ficticia: 50 Bs/USD todos los días de enero de 2026 (la del 29/12/2025
  cubre del 1 al 4) y 60 los de febrero de 2027 (la del 29/01/2027 cubre del 1 al 4).
  En USD: 200 ÷ 50 = 4 y 276 ÷ 60 = 4,6; Km = 4,6 ÷ 4 = 1,15 y la escalatoria es
  1.000 × 100 × 0,15 × (1 − 0,10) = 13.500,00 USD (con la tasa de venta eran 18.000,00).
- Responsable: la cuenta `admin` de `tests/fixtures/sesion_web.py` se llama «Admin de Prueba»; lo
  que se guarda es «Admin de Prueba <admin>» (RF-82), nunca un texto del cuerpo.
- RNF-14: después de guardar la serie en USD se importa una REVISIÓN del índice en Bs (febrero 300
  en vez de 276); el estudio que cita la serie en USD ya guardada da exactamente lo mismo.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import select

from api import caso_web, dependencias
from api.main import app
from api.rutas import reajuste as ruta_reajuste
from core import models
from core.catalog import abrir_sesion, crear_motor
from core.catalog.indices import definicion_tasa
from operacion import config
from operacion.base_datos import preparar_base
from tests.fixtures import reajuste_usd as rz
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

CIERRE = datetime(2027, 3, 5, 10, 0)


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("huecos_indices_usd"))


@pytest.fixture(autouse=True)
def _entorno(_plantilla: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """La instalación con cuentas y la obra ficticia en USD (versión 001) como caso."""
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    monkeypatch.setattr(ruta_reajuste, "ahora", lambda: CIERRE)
    copiar_instalacion(_plantilla)
    ruta = config.ruta_caso_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            rz.sembrar(sesion)
            sesion.commit()
    finally:
        motor.dispose()
    caso_web.olvidar_todo()
    yield ruta
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def _importar_csv(navegador, ficha: str, contenido: bytes, definicion: dict) -> None:
    respuesta = navegador.post(
        "/v1/indices/confirmar",
        data={
            "tipo": "csv",
            "fuente": rz.FUENTE,
            "fecha_descarga": "2027-03-01",
            "definiciones": json.dumps([definicion]),
        },
        files={"archivo": ("ficticio.csv", contenido, "text/csv")},
        headers=protegida(ficha),
    )
    assert respuesta.status_code == 200, respuesta.text


def _admin_con_datos():
    """El administrador con el índice en Bs y las tasas de venta ya importados."""
    navegador, ficha = con_cuenta(app, "admin")
    _importar_csv(navegador, ficha, rz.CSV_INDICES, rz.DEFINICION_INDICE)
    _importar_csv(navegador, ficha, rz.CSV_TASAS, rz.DEFINICION_TASA)
    return navegador, ficha


def _ver(navegador, ficha, serie="FIC-INPC", lado="venta"):
    return navegador.post(
        "/v1/indices/en-usd/ver", json={"serie": serie, "lado": lado}, headers=protegida(ficha)
    )


def _confirmar(navegador, ficha, huella, serie="FIC-INPC", lado="venta"):
    return navegador.post(
        "/v1/indices/en-usd/confirmar",
        json={"serie": serie, "lado": lado, "huella": huella},
        headers=protegida(ficha),
    )


def _reajuste(serie: str) -> dict:
    """El estudio de la obra en USD con un único componente que cita `serie` (la respuesta)."""
    navegador, ficha = con_cuenta(app, "ana")
    respuesta = navegador.post(
        "/v1/reajuste/calcular",
        json={
            "proyecto": rz.NOMBRE,
            "version": "001",
            "clausula": dict(rz.CAMPOS),
            "componentes": rz.componentes(serie),
            "periodos": [dict(p) for p in rz.PERIODOS],
            "ejecutado": [dict(e) for e in rz.EJECUTADO],
        },
        headers=protegida(ficha),
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


_TASAS_DE_COMPRA = [
    ("2025-12-29", "50"),
    ("2026-01-05", "50"),
    ("2026-01-12", "50"),
    ("2026-01-19", "50"),
    ("2026-01-26", "50"),
    ("2027-01-29", "60"),
    ("2027-02-05", "60"),
    ("2027-02-12", "60"),
    ("2027-02-19", "60"),
    ("2027-02-26", "60"),
]
CSV_COMPRA = (
    "serie,fecha,valor,provisional,fuente\n"
    + "".join(f"BCV-USD-COMPRA,{f},{v},no,{rz.FUENTE}\n" for f, v in _TASAS_DE_COMPRA)
).encode()
DEFINICION_COMPRA = {
    "serie": "BCV-USD-COMPRA",
    "nombre": definicion_tasa("compra").nombre,
    "organismo": definicion_tasa("compra").organismo,
    "unidad": definicion_tasa("compra").unidad,
    "periodicidad": "diaria",
}
CSV_INDICES_REVISADO = rz.CSV_INDICES.replace(b"2027-02-01,276", b"2027-02-01,300")


def _importaciones(serie: str) -> list[models.ImportacionIndice]:
    motor = crear_motor(f"sqlite:///{config.ruta_caso_por_defecto().as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            return list(
                sesion.scalars(
                    select(models.ImportacionIndice)
                    .join(models.SerieIndice)
                    .where(models.SerieIndice.codigo == serie)
                )
            )
    finally:
        motor.dispose()


def test_el_responsable_guardado_es_la_persona_de_la_sesion() -> None:
    navegador, ficha = _admin_con_datos()
    huella = _ver(navegador, ficha).json()["huella"]
    assert _confirmar(navegador, ficha, huella).status_code == 200
    (importacion,) = _importaciones("FIC-INPC-USD")
    assert importacion.responsable == "Admin de Prueba <admin>"


def test_un_responsable_en_el_cuerpo_no_cambia_a_quien_firma_la_serie() -> None:
    navegador, ficha = _admin_con_datos()
    huella = _ver(navegador, ficha).json()["huella"]
    r = navegador.post(
        "/v1/indices/en-usd/confirmar",
        json={
            "serie": "FIC-INPC",
            "lado": "venta",
            "huella": huella,
            "responsable": "Otra Persona",
        },
        headers=protegida(ficha),
    )
    # El servidor ignora el campo que no conoce y firma con la persona de la sesión.
    assert r.status_code == 200, r.text
    assert [g.responsable for g in _importaciones("FIC-INPC-USD")] == ["Admin de Prueba <admin>"]
    assert "Otra Persona" not in r.text


def test_con_la_tasa_de_compra_el_valor_en_usd_y_el_estudio_son_los_de_esa_tasa() -> None:
    navegador, ficha = _admin_con_datos()
    _importar_csv(navegador, ficha, CSV_COMPRA, DEFINICION_COMPRA)
    vista = _ver(navegador, ficha, lado="compra")
    assert vista.status_code == 200, vista.text
    cuerpo = vista.json()
    assert (cuerpo["serie_nueva"], cuerpo["meses"], cuerpo["omitidos"]) == (
        "FIC-INPC-USD-COMPRA",
        2,
        [],
    )
    # Enero de 2026: 200 ÷ 50 = 4; febrero de 2027: 276 ÷ 60 = 4,6 (con la de venta: 5 y 6).
    assert [(m["indice_bs"], m["tasa_promedio"], m["valor"]) for m in cuerpo["muestra"]] == [
        ("200", "50,0000", "4,000000"),
        ("276", "60,0000", "4,600000"),
    ]
    confirmado = _confirmar(navegador, ficha, cuerpo["huella"], lado="compra")
    assert confirmado.status_code == 200, confirmado.text
    assert _reajuste("FIC-INPC-USD-COMPRA")["filas"][0]["Escalatoria"] == "13500.00"


def test_el_estudio_con_la_serie_en_usd_guardada_no_cambia_si_despues_se_revisa_el_indice() -> None:
    navegador, ficha = _admin_con_datos()
    huella = _ver(navegador, ficha).json()["huella"]
    assert _confirmar(navegador, ficha, huella).status_code == 200
    antes = _reajuste("FIC-INPC-USD")
    assert antes["filas"][0]["Escalatoria"] == "18000.00"
    # Llega una revisión del índice en Bs (febrero 300): otra importación de la serie de origen.
    _importar_csv(navegador, ficha, CSV_INDICES_REVISADO, rz.DEFINICION_INDICE)
    revisada = _ver(navegador, ficha).json()
    assert [m["valor"] for m in revisada["muestra"]] == [
        "5,000000",
        "6,521739",
    ]  # 300 ÷ 46 = 6,52173913…
    assert revisada["ya_guardada"] is False  # los datos de origen ya no son los de lo guardado
    # El estudio que cita la serie en USD ya guardada da EXACTAMENTE lo mismo: diferencia 0.
    assert _reajuste("FIC-INPC-USD") == antes
