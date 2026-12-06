"""AUD-E2, parte 2 (H07): las fechas del núcleo se guardan en hora de Caracas y la cadena no cambia.

Oráculos a mano: Caracas es UTC−4 fijo, escrito aquí en el texto esperado (`TEXTO_GUARDADO`).
Las fechas del núcleo se guardan en hora de Caracas con el texto de siempre
(`2026-11-01 10:00:00.000000`): una escrita en otra zona pasa a Caracas sin cambiar el instante (las
14:00 UTC son las 10:00 en Caracas), y una sin zona se toma como hora de Caracas.

Leerlas con su zona (el resto del expediente) no está en esta rama: cambia la forma de las fechas
que comparan dos pruebas de aceptación (`test_aceptacion_sf.py`) y el texto de la API, y espera la
decisión de Eugenio. Sus dos pruebas están en el commit fb2a3e5a.

Prueba (c) del expediente: un caso sellado con el formato anterior —las bases de la 1.0.0, generadas
con el código de esa etiqueta— verifica su cadena después del cambio (verde antes y después). Un
cambio fechado en otra zona deja la cadena íntegra al recargarla (hoy no: la base pierde la zona y
la huella, calculada con ella, ya no cuadra). FICTICIO.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select

from aplicacion.entrega import anexos_de_cadena
from core import models
from core.budget import cadena
from core.catalog import abrir_sesion, crear_motor
from operacion.base_datos import Destino, aplicar_revisiones, preparar_base
from tests.fixtures.bases_prueba import copiar_base, nombres
from tests.fixtures.canonico_minimo import guardar_otra, registro, sembrar_minimo

TEXTO_GUARDADO = "2026-11-01 10:00:00.000000"


def _url(ruta: Path) -> str:
    return f"sqlite:///{ruta.as_posix()}"


def _con_sesion(ruta: Path, hacer):
    motor = crear_motor(_url(ruta))
    try:
        with abrir_sesion(motor) as sesion:
            return hacer(sesion)
    finally:
        motor.dispose()


def _caso_con_un_cambio(ruta: Path, fecha: datetime) -> None:
    """Dos versiones selladas; la 002 con un cambio registrado en `fecha`."""
    aplicar_revisiones(ruta, Destino.CASO)

    def sembrar(sesion) -> None:
        proyecto, v1, lista = sembrar_minimo(sesion)
        sesion.commit()
        v2 = guardar_otra(sesion, proyecto, lista, "002", "30", version_origen=v1, motivo="edicion")
        cambio = registro(proyecto, v1, v2)
        cambio.fecha_hora = fecha
        sesion.add(cambio)
        sesion.commit()

    _con_sesion(ruta, sembrar)


def _verificar(sesion) -> list[tuple[str, cadena.ResultadoCadena]]:
    return [
        (p.nombre, cadena.verificar_cadena(sesion, p, anexos_de=anexos_de_cadena))
        for p in sesion.scalars(select(models.Proyecto).order_by(models.Proyecto.id))
    ]


# --- (c) del expediente: lo sellado antes verifica igual -----------------------------------------


@pytest.mark.parametrize("nombre", nombres("1.0.0"))
def test_un_caso_sellado_con_el_formato_anterior_verifica_su_cadena(
    tmp_path: Path, nombre: str
) -> None:
    ruta = copiar_base("1.0.0", nombre, tmp_path / nombre)
    preparar_base(ruta)

    resultados = _con_sesion(ruta, _verificar)

    assert resultados
    assert [(p, r.integra, r.fallo) for p, r in resultados] == [
        (p, True, None) for p, _ in resultados
    ]


def test_un_cambio_guardado_sin_zona_deja_la_cadena_integra(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    _caso_con_un_cambio(ruta, datetime(2026, 11, 1, 10, 0))

    [(_, resultado)] = _con_sesion(ruta, _verificar)

    assert resultado == cadena.ResultadoCadena(True, 2)


# --- las fechas con zona -------------------------------------------------------------------------


def test_un_cambio_fechado_en_otra_zona_deja_la_cadena_integra_al_recargarla(
    tmp_path: Path,
) -> None:
    ruta = tmp_path / "caso.db"
    _caso_con_un_cambio(ruta, datetime(2026, 11, 1, 14, 0, tzinfo=UTC))

    [(_, resultado)] = _con_sesion(ruta, _verificar)

    assert resultado == cadena.ResultadoCadena(True, 2)


def test_un_cambio_fechado_en_otra_zona_se_guarda_en_hora_de_caracas(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    _caso_con_un_cambio(ruta, datetime(2026, 11, 1, 14, 0, tzinfo=UTC))

    with closing(sqlite3.connect(ruta)) as conexion:
        assert conexion.execute("SELECT fecha_hora FROM registro_cambio").fetchall() == [
            (TEXTO_GUARDADO,)
        ]
