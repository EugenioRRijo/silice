"""R12 (H18): `GET /partidas` y `GET /insumos` aceptan `limite` y `desde`, ambos opcionales.

Oráculo: la página es el corte de la lista completa en el orden de hoy (por código); sin parámetros
la respuesta es la de siempre.
"""

from __future__ import annotations

import pytest

from core.catalog import Catalogo


@pytest.mark.parametrize("ruta", ["/partidas", "/insumos"])
def test_sin_parametros_devuelve_todo_como_hoy(cliente, ruta):
    completa = cliente.get(ruta).json()
    assert len(completa) >= 5
    assert [f["codigo"] for f in completa] == sorted(f["codigo"] for f in completa)


def test_sin_parametros_es_exactamente_el_catalogo_del_nucleo(cliente, sesion):
    """Las rutas piden las filas a `Catalogo` y solo las cortan con `catalogo_paginado.pagina`:
    esta prueba avisa si una ruta vuelve a escribir su propia consulta (supervisión de ECC,
    2026-12-03)."""
    catalogo = Catalogo(sesion)
    partidas = [p.codigo for p in catalogo.partidas()]
    assert [f["codigo"] for f in cliente.get("/partidas").json()] == partidas
    insumos = [i.codigo for i in catalogo.insumos()]
    assert [f["codigo"] for f in cliente.get("/insumos").json()] == insumos
    dominio = cliente.get("/partidas").json()[0]["dominio"]
    del_dominio = [p.codigo for p in catalogo.partidas(dominio)]
    filtradas = cliente.get("/partidas", params={"dominio": dominio}).json()
    assert [f["codigo"] for f in filtradas] == del_dominio


@pytest.mark.parametrize("ruta", ["/partidas", "/insumos"])
def test_limite_y_desde_cortan_la_lista_en_el_mismo_orden(cliente, ruta):
    completa = cliente.get(ruta).json()
    pagina = cliente.get(ruta, params={"limite": 2, "desde": 2})
    assert pagina.status_code == 200
    assert pagina.json() == completa[2:4]


@pytest.mark.parametrize("ruta", ["/partidas", "/insumos"])
def test_solo_desde_o_solo_limite(cliente, ruta):
    completa = cliente.get(ruta).json()
    assert cliente.get(ruta, params={"desde": 1}).json() == completa[1:]
    assert cliente.get(ruta, params={"limite": 3}).json() == completa[:3]


def test_la_pagina_respeta_el_filtro_de_dominio(cliente):
    dominio = cliente.get("/partidas").json()[0]["dominio"]
    filtradas = cliente.get("/partidas", params={"dominio": dominio}).json()
    pagina = cliente.get("/partidas", params={"dominio": dominio, "limite": 1, "desde": 1})
    assert pagina.json() == filtradas[1:2]


@pytest.mark.parametrize("params", [{"limite": 0}, {"limite": -1}, {"desde": -1}])
def test_parametros_fuera_de_rango_son_422(cliente, params):
    assert cliente.get("/partidas", params=params).status_code == 422
