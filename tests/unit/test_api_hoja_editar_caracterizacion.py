"""Caracterización de `api.rutas.hoja._editar`: la traducción de cada error de la edición a su
respuesta HTTP (estado y texto), el éxito (cerrojo tomado, resumen y vista del mismo `rev`) y el
503 de la base. Casos construidos; los valores esperados están escritos a mano."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from api.rutas import hoja as ruta
from aplicacion import hoja_edicion
from aplicacion.errores import HojaInvalida
from aplicacion.hoja_borradores import BorradorInexistente, RevDesactualizado

_YA = "Este borrador ya se guardó como la versión V-9; abra esa versión para seguir."

CASOS: list[tuple[Exception, int, str]] = [
    (BorradorInexistente(), 404, ruta.MENSAJE_FALTA),
    (RevDesactualizado(), 409, ruta.MENSAJE_REV),
    (hoja_edicion.BorradorYaGuardado("V-9"), 409, _YA),
    (hoja_edicion.SinPlan(), 409, ruta.MENSAJE_SIN_PLAN),
    (hoja_edicion.YaTienePlan(), 409, ruta.MENSAJE_YA_TIENE_PLAN),
    (hoja_edicion.SinVersionAbierta(), 409, ruta.MENSAJE_SIN_VERSION),
    (
        hoja_edicion.SinVersionGuardada(),
        409,
        "Las líneas del APU se agregan y se quitan en una versión guardada: "
        "guarde primero la versión.",
    ),
    (hoja_edicion.PartidaSinApu(), 404, ruta.MENSAJE_PARTIDA),
    (
        hoja_edicion.PartidaFueraDelCatalogo("X-1"),
        404,
        "La partida «X-1» no está en el catálogo: compóngala primero en Componer.",
    ),
    (hoja_edicion.SinListaDeLaObra("sin lista"), 409, "sin lista"),
    (HojaInvalida("texto inválido"), 422, "texto inválido"),
]


class _Cerrojo:
    def __init__(self) -> None:
        self.entradas = 0
        self.salidas = 0

    def __enter__(self) -> None:
        self.entradas += 1

    def __exit__(self, *_args: Any) -> None:
        self.salidas += 1


@pytest.mark.parametrize(("error", "estado", "detalle"), CASOS)
def test_cada_error_de_la_edicion_se_traduce_a_su_respuesta(
    error: Exception, estado: int, detalle: str
) -> None:
    vivo = SimpleNamespace(cerrojo=_Cerrojo())

    def editar() -> None:
        raise error

    with pytest.raises(HTTPException) as caida:
        ruta._editar(None, vivo, editar, lambda _v: None)
    assert (caida.value.status_code, caida.value.detail) == (estado, detalle)
    assert (vivo.cerrojo.entradas, vivo.cerrojo.salidas) == (1, 1)


def test_el_exito_devuelve_el_resumen_y_la_vista_del_mismo_borrador(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    editado = SimpleNamespace(proyecto="P1", cerrojo=_Cerrojo())
    vivo = SimpleNamespace(cerrojo=_Cerrojo())
    monkeypatch.setattr(ruta.hoja, "codigo_vigente", lambda _s, proyecto: f"vig-{proyecto}")
    monkeypatch.setattr(ruta, "_mas_nueva", lambda ed, vigente: f"{ed.proyecto}/{vigente}")
    monkeypatch.setattr(ruta.hoja_vista, "resumen", lambda ed, mas: ("resumen", ed.proyecto, mas))
    resultado = ruta._editar(object(), vivo, lambda: editado, lambda ed: ("vista", ed.proyecto))
    assert resultado == (("resumen", "P1", "P1/vig-P1"), ("vista", "P1"))
    assert (vivo.cerrojo.entradas, vivo.cerrojo.salidas) == (1, 1)


def test_un_error_de_la_base_da_503_con_el_texto_fijo() -> None:
    vivo = SimpleNamespace(cerrojo=_Cerrojo())

    def editar() -> None:
        raise SQLAlchemyError("select secreto")

    with pytest.raises(HTTPException) as caida:
        ruta._editar(None, vivo, editar, lambda _v: None)
    assert (caida.value.status_code, caida.value.detail) == (503, ruta.MENSAJE_BASE)
    assert (vivo.cerrojo.entradas, vivo.cerrojo.salidas) == (1, 1)


def test_un_error_de_la_base_al_resumir_tambien_da_503(monkeypatch: pytest.MonkeyPatch) -> None:
    vivo = SimpleNamespace(cerrojo=_Cerrojo())

    def cae(*_a: Any) -> None:
        raise SQLAlchemyError("x")

    monkeypatch.setattr(ruta.hoja, "codigo_vigente", cae)
    with pytest.raises(HTTPException) as caida:
        ruta._editar(None, vivo, lambda: SimpleNamespace(proyecto="P"), lambda _v: None)
    assert caida.value.status_code == 503
