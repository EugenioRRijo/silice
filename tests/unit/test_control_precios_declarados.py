"""Caracterización de `control.precios_del_corte` con el método «declarados» (S2 §4.3).

La lectura de los precios declarados se sustituye por un doble: lo que importa aquí es qué hace la
fachada con lo que esa lectura devuelve o lanza. Valores esperados escritos a mano."""

from __future__ import annotations

from datetime import date

import pytest

from aplicacion import control

SESION = object()
CATALOGO = object()


def _elegir() -> control.PrecioElegido:
    return control.PrecioElegido(control.METODO_DECLARADOS)


def test_los_declarados_se_devuelven_tal_cual_con_corte_y_perspectiva(monkeypatch) -> None:
    llamadas = []
    respuesta = object()

    def doble(sesion, proyecto, catalogo, corte, perspectiva):
        llamadas.append((sesion, proyecto, catalogo, corte, perspectiva))
        return respuesta

    monkeypatch.setattr(control, "precios_declarados", doble)
    corte = date(2026, 11, 6)
    r = control.precios_del_corte(SESION, "OB", CATALOGO, _elegir(), "precio", corte=corte)
    assert r is respuesta
    assert llamadas == [(SESION, "OB", CATALOGO, corte, "precio")]


def test_sin_declarados_hasta_el_corte_es_control_invalido_con_su_mensaje(monkeypatch) -> None:
    monkeypatch.setattr(control, "precios_declarados", lambda *a: None)
    with pytest.raises(control.ControlInvalido) as error:
        control.precios_del_corte(SESION, "OB", CATALOGO, _elegir(), "costo")
    assert str(error.value) == control.MENSAJE_SIN_DECLARADOS


def test_un_value_error_de_la_lectura_pasa_como_control_invalido_sin_encadenar(monkeypatch) -> None:
    def falla(*a):
        raise ValueError("lista sin precios")

    monkeypatch.setattr(control, "precios_declarados", falla)
    with pytest.raises(control.ControlInvalido) as error:
        control.precios_del_corte(SESION, "OB", CATALOGO, _elegir(), "costo")
    assert str(error.value) == "lista sin precios"
    assert error.value.__cause__ is None and error.value.__suppress_context__
