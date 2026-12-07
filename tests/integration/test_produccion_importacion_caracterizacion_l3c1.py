"""Caracterizacion de `importar` con una lectura construida que cruza todas sus ramas.

Valores esperados escritos a mano. Fija el orden de los efectos (dudosos a la bandeja primero,
despachos en el orden de la lectura), los contadores y la deduplicacion antes de partir `importar`.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from produccion.conectores.bascula import LecturaBascula, PesajeDudoso, PesajeLeido
from produccion.importacion import ResultadoImportacion, importar
from produccion.inventario import (
    crear_material,
    registrar_ajuste_por_conteo,
    registrar_despacho,
    registrar_entrada,
)
from produccion.modelo import METADATA_PRODUCCION, Material, Movimiento, PesajeSospechoso

D = Decimal
HUELLA = "d" * 64


@pytest.fixture
def sesion() -> Iterator[Session]:
    motor = create_engine("sqlite://")
    METADATA_PRODUCCION.create_all(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


def _pesaje(fila: int, ticket: str, material: str, neto: str, dia: int = 17) -> PesajeLeido:
    return PesajeLeido(
        fila=fila,
        ticket=ticket,
        fecha=date(2026, 10, dia),
        placa="EJ-1",
        cliente="Cli",
        material=material,
        bruto_t=D(neto) + 10,
        tara_t=D(10),
        neto_t=D(neto),
    )


def _dudoso(fila: int, ticket: str, motivo: str) -> PesajeDudoso:
    return PesajeDudoso(
        fila=fila,
        ticket=ticket,
        fecha_texto="x",
        placa="",
        material="",
        bruto_texto="",
        tara_texto="",
        neto_texto="",
        motivo=motivo,
    )


def _planta(sesion: Session) -> dict[str, int]:
    crear_material(
        sesion, codigo="PIEDRA", nombre="Piedra", unidad_venta="t", existencia_minima=D(0)
    )
    crear_material(
        sesion,
        codigo="ARENA",
        nombre="Arena",
        unidad_venta="m3",
        densidad_t_m3=D("1.60"),
        existencia_minima=D(0),
    )
    crear_material(sesion, codigo="SECA", nombre="Seca", unidad_venta="m3", existencia_minima=D(0))
    crear_material(
        sesion, codigo="CERRADA", nombre="Cerrada", unidad_venta="t", existencia_minima=D(0)
    )
    ids = {m.codigo: m.id for m in sesion.scalars(select(Material))}
    for codigo in ("PIEDRA", "ARENA", "CERRADA"):
        registrar_entrada(sesion, ids[codigo], date(2026, 10, 1), D("1000"), usuario="u")
    registrar_ajuste_por_conteo(
        sesion, ids["CERRADA"], date(2026, 10, 10), D("1000"), usuario="u", hoy=date(2026, 10, 18)
    )
    registrar_despacho(sesion, ids["PIEDRA"], date(2026, 10, 2), D("1"), usuario="u", ticket="YA-1")
    sesion.commit()
    return ids


def test_importar_cruza_todas_las_ramas_en_orden(sesion: Session) -> None:
    ids = _planta(sesion)
    previos = len(list(sesion.scalars(select(Movimiento))))
    lectura = LecturaBascula(
        huella=HUELLA,
        dudosos=(_dudoso(2, "D-1", "fecha ilegible"), _dudoso(3, "", "falta el ticket")),
        pesajes=(
            _pesaje(4, "OK-1", "PIEDRA", "10"),  # despacho en t
            _pesaje(5, "YA-1", "PIEDRA", "10"),  # ya existe en la base
            _pesaje(6, "OK-1", "PIEDRA", "10"),  # repetido en el mismo archivo tras registrarse
            _pesaje(7, "OK-2", "ARENA", "16"),  # 16 t / 1,60 = 10 m3
            _pesaje(8, "DES-1", "GRAVA", "10"),  # material desconocido
            _pesaje(9, "SD-1", "SECA", "10"),  # m3 sin densidad
            _pesaje(10, "CERO-1", "ARENA", "0.00005"),  # redondea a cero
            _pesaje(11, "CER-1", "CERRADA", "5", dia=10),  # fecha cerrada por el conteo
            _pesaje(12, "CER-2", "CERRADA", "5", dia=11),  # despues del conteo: se registra
        ),
    )

    resultado = importar(sesion, lectura, usuario="ana")

    assert resultado == ResultadoImportacion(
        registrados=3, ya_registrados=2, a_la_bandeja=6, huella=HUELLA
    )
    nuevos = list(sesion.scalars(select(Movimiento).order_by(Movimiento.id)))[previos:]
    assert [(m.ticket, m.material_id, m.cantidad, m.usuario, m.origen) for m in nuevos] == [
        ("OK-1", ids["PIEDRA"], D("10"), "ana", "bascula"),
        ("OK-2", ids["ARENA"], D("10"), "ana", "bascula"),
        ("CER-2", ids["CERRADA"], D("5"), "ana", "bascula"),
    ]
    bandeja = list(sesion.scalars(select(PesajeSospechoso).order_by(PesajeSospechoso.id)))
    assert [(s.fila, s.ticket, s.motivo, s.estado) for s in bandeja] == [
        (2, "D-1", "fecha ilegible", "pendiente"),
        (3, "", "falta el ticket", "pendiente"),
        (8, "DES-1", "material desconocido", "pendiente"),
        (9, "SD-1", "material sin densidad", "pendiente"),
        (10, "CERO-1", "peso neto en cero", "pendiente"),
        (11, "CER-1", "fecha cerrada por un conteo físico", "pendiente"),
    ]


def test_reimportar_no_duplica_y_cuenta_cero_a_la_bandeja(sesion: Session) -> None:
    _planta(sesion)
    lectura = LecturaBascula(
        huella=HUELLA,
        dudosos=(_dudoso(2, "D-1", "fecha ilegible"),),
        pesajes=(_pesaje(3, "OK-1", "PIEDRA", "10"), _pesaje(4, "DES-1", "GRAVA", "10")),
    )
    assert importar(sesion, lectura, usuario="ana") == ResultadoImportacion(1, 0, 2, HUELLA)
    assert importar(sesion, lectura, usuario="ana") == ResultadoImportacion(0, 1, 0, HUELLA)
    # mismo ticket y motivo en otra huella y otra fila: tampoco resucita ni duplica
    otra = LecturaBascula(
        huella="e" * 64,
        dudosos=(_dudoso(9, "D-1", "fecha ilegible"),),
        pesajes=(_pesaje(10, "DES-1", "GRAVA", "10"),),
    )
    assert importar(sesion, otra, usuario="ana") == ResultadoImportacion(0, 0, 0, "e" * 64)
    assert len(list(sesion.scalars(select(PesajeSospechoso)))) == 2


def test_importar_lectura_vacia_no_escribe(sesion: Session) -> None:
    _planta(sesion)
    vacia = LecturaBascula(huella=HUELLA, pesajes=(), dudosos=())
    assert importar(sesion, vacia, usuario="ana") == ResultadoImportacion(0, 0, 0, HUELLA)
    assert list(sesion.scalars(select(PesajeSospechoso))) == []
