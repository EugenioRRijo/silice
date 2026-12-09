"""Huecos de la ronda 3 en `aplicacion/frentes.py`: RF-211 (un renglón pendiente se cuenta aparte
y no suma) y RF-212 (R4 no lee `_frente`; 422 de un renglón que existe pero no es propio).

La vivienda ficticia de `tests/fixtures/obra_vivienda.py`. Oráculos a mano (el P.U. sale de la
memoria de cálculo de abajo, con FCAS 6,00, bono 1,00, administración 0,15 y utilidad 0,10):

    OBRA-01: material 2,00 + equipo 3,00 ÷ 4,5 = 0,6667 + mano de obra (2 × 40 × 7 + 2 × 1) ÷ 4,5
             = 124,8889 → costo directo 127,5556 × 1,15 × 1,10 = 161,3578; 18 × 161,3578 = 2.904,44
    OBRA-02: 95,00 + 60,00 ÷ 6 = 10,00 + (2 × 45 × 7 + 2) ÷ 6 = 105,3333 → 210,3333 × 1,265 =
             266,0717; 12 × 266,0717 = 3.192,86
    Total de las dos: 2.904,44 + 3.192,86 = 6.097,30.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import caso_web, dependencias
from api.main import app
from aplicacion import frentes, hoja
from aplicacion.errores import HojaInvalida
from operacion import config
from tests.fixtures.hoja_en_base import NOMBRE_OF001, plantilla_of001
from tests.fixtures.obra_vivienda import COMPOSICIONES, FECHA, item
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

D = Decimal
CENTAVO = D("0.005")
#: Lo que lee la persona cuando el renglón no es de su presupuesto: escrito aquí y no tomado de la
#: constante del producto (`frentes.MENSAJE_RENGLON`): si allá cambia, la prueba debe caer.
MENSAJE_RENGLON = "Ese renglón no está en el presupuesto o sale del espacio: vuelva a cargarlo."


def _sin_apu(cantidad: str = "5", n: int = 3):
    """Un renglón de una partida que el catálogo no tiene (OBRA-99): queda pendiente."""
    return replace(item("OBRA-03", cantidad, n), codigo_partida="OBRA-99")


def _resultado(*items):
    borrador = hoja.Borrador(
        fecha=FECHA, moneda="Bs", items_base=tuple(items), composiciones=COMPOSICIONES
    )
    return hoja.elaborar_borrador(borrador)


# --- RF-211: el renglón pendiente se cuenta aparte y no suma -------------------------------------


def test_el_renglon_pendiente_se_cuenta_en_su_frente_pero_no_suma() -> None:
    resultado = _resultado(
        frentes.con_frente(item("OBRA-01", "18", 1), "Frente A"),
        frentes.con_frente(_sin_apu(), "Frente A"),
        frentes.con_frente(item("OBRA-02", "12", 2), "Frente B"),
    )
    por = frentes.por_frentes(resultado)
    assert [(f.frente, f.renglones, f.pendientes) for f in por.frentes] == [
        ("Frente A", 2, 1),  # el valorado y el pendiente
        ("Frente B", 1, 0),
    ]
    assert abs(por.frentes[0].total - D("2904.44")) <= CENTAVO  # solo el valorado
    assert abs(por.frentes[1].total - D("3192.86")) <= CENTAVO
    assert abs(por.total - D("6097.30")) <= CENTAVO  # el pendiente no cambia el total general
    assert por.con_frentes is True


def test_un_pendiente_solo_en_el_grupo_sin_frente_da_total_cero_y_se_cuenta() -> None:
    por = frentes.por_frentes(_resultado(_sin_apu()))
    assert [(f.frente, f.renglones, f.pendientes, f.total) for f in por.frentes] == [
        (None, 1, 1, D("0"))
    ]
    assert (por.total, por.con_frentes) == (D("0"), False)


def test_quitar_el_pendiente_no_cambia_ningun_subtotal() -> None:
    con = frentes.por_frentes(
        _resultado(item("OBRA-01", "18", 1), _sin_apu(), item("OBRA-02", "12", 2))
    )
    sin = frentes.por_frentes(_resultado(item("OBRA-01", "18", 1), item("OBRA-02", "12", 2)))
    assert (con.total, [f.total for f in con.frentes]) == (
        sin.total,
        [f.total for f in sin.frentes],
    )
    assert [f.pendientes for f in con.frentes] == [1] and [f.pendientes for f in sin.frentes] == [0]


# --- RF-212: R4 no lee la directiva `_frente` ----------------------------------------------------


def _r4(resultado) -> list[tuple[tuple[str, ...], str]]:
    return [
        (h.origen_ids, h.severidad.name)
        for h in resultado.elaboracion.informe.hallazgos
        if h.regla == "R4"
    ]


def test_r4_no_lee_el_frente_aunque_diga_una_medida_que_el_apu_no_trae() -> None:
    # Un frente que parece una especificación: «9 pulg» no está en el texto de ningún APU.
    con_directiva = item("OBRA-01", "18", 1)
    con_directiva = frentes.con_frente(con_directiva, "Frente de 9 pulg y 3/4 pulg")
    assert _r4(_resultado(con_directiva)) == []
    # Contraste: la misma frase como una especificación (sin «_») sí la lee R4.
    como_especificacion = replace(item("OBRA-01", "18", 1), especificaciones={"diametro": "9 pulg"})
    assert _r4(_resultado(como_especificacion)) == [(("FILA-1",), "INFO")]


def test_el_frente_no_cambia_nada_de_lo_que_audita_la_hoja() -> None:
    sin = _resultado(item("OBRA-01", "18", 1), item("OBRA-02", "12", 2))
    con = _resultado(
        frentes.con_frente(item("OBRA-01", "18", 1), "Frente A"),
        frentes.con_frente(item("OBRA-02", "12", 2), "Frente B"),
    )
    assert [(h.regla, h.severidad) for h in con.elaboracion.informe.hallazgos] == [
        (h.regla, h.severidad) for h in sin.elaboracion.informe.hallazgos
    ]
    assert con.elaboracion.presupuesto.total == sin.elaboracion.presupuesto.total


# --- RF-212: 422 de un renglón que existe pero no es propio --------------------------------------


@pytest.fixture
def of001_abierta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple]:
    """OF-001 (versión 001, sus 30 partidas salen del espacio) abierta por Ana."""
    copiar_instalacion(plantilla_con_cuentas(tmp_path / "instalacion"))
    ruta = config.ruta_caso_por_defecto()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(plantilla_of001(tmp_path / "of001.db"), ruta)
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    dependencias.cerrar_motores()
    caso_web.olvidar_todo()
    cliente, ficha = con_cuenta(app, "ana")
    abierto = cliente.post(
        "/v1/hoja/borradores",
        json={"proyecto": NOMBRE_OF001, "version": "001"},
        headers=protegida(ficha),
    )
    assert abierto.status_code == 201, abierto.text
    yield cliente, ficha, abierto.json()["id"]
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def _poner_frente(cliente: TestClient, ficha: str, id_: str, rev: int, clave: str):
    return cliente.put(
        f"/v1/hoja/borradores/{id_}/frentes",
        json={"rev": rev, "filas": [{"clave": clave, "frente": "Estación norte"}]},
        headers=protegida(ficha),
    )


def test_un_renglon_que_existe_pero_sale_del_espacio_es_422_y_no_cambia_nada(of001_abierta) -> None:
    cliente, ficha, id_ = of001_abierta
    vista = cliente.get(f"/v1/hoja/borradores/{id_}/vistas/presupuesto").json()
    clave = vista["filas"][0]["clave"]  # un renglón que ESTÁ en el presupuesto
    rev = cliente.get(f"/v1/hoja/borradores/{id_}").json()["resumen"]["rev"]
    r = _poner_frente(cliente, ficha, id_, rev, clave)
    assert (r.status_code, r.json()["detalle"]) == (422, MENSAJE_RENGLON)
    despues = cliente.get(f"/v1/hoja/borradores/{id_}/vistas/frentes").json()
    assert [(f["frente"], f["renglones"]) for f in despues["frentes"]] == [(None, 30)]
    assert despues["con_frentes"] is False


def test_poner_frentes_solo_acepta_las_claves_de_los_renglones_propios() -> None:
    """La misma regla en la función: lo que no es un renglón de `items_base` no se cambia."""
    borrador = hoja.Borrador(
        fecha=FECHA, moneda="Bs", items_base=(item("OBRA-01", "18", 1),), composiciones={}
    )
    ok = frentes.poner_frentes(borrador, {"OBRA-01|FILA-1": "Frente A"})
    assert frentes.frente_de(ok.items_base[0]) == "Frente A"
    with pytest.raises(HojaInvalida) as error:
        frentes.poner_frentes(borrador, {"OBRA-02|FILA-2": "Frente A"})
    assert str(error.value) == MENSAJE_RENGLON
