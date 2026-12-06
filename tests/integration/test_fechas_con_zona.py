"""AUD-E2, parte 2 (H07): las fechas del núcleo se leen con zona y la cadena de sellos no cambia.

Oráculos a mano: Caracas es UTC−4 fijo (`CARACAS`, escrito aquí y no importado de `core.reloj`).
Las fechas del núcleo se guardan en hora de Caracas con el texto de siempre
(`2026-11-01 10:00:00.000000`) y se leen con su zona: una guardada sin zona (antes de AUD-E2) sale
como esa hora de Caracas; una escrita en otra zona se guarda en hora de Caracas sin cambiar el
instante (las 14:00 UTC son las 10:00 en Caracas).

Prueba (c) del expediente: un caso sellado con el formato anterior —las bases de la 1.0.0, generadas
con el código de esa etiqueta— verifica su cadena después del cambio (verde antes y después). Un
cambio fechado en otra zona deja la cadena íntegra al recargarla (hoy no: la base pierde la zona y
la huella, calculada con ella, ya no cuadra). FICTICIO.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select

from aplicacion.entrega import anexos_de_cadena
from core import models
from core.budget import cadena
from core.catalog import abrir_sesion, crear_motor
from core.models.cadena import EslabonVersion
from operacion.base_datos import Destino, aplicar_revisiones, preparar_base
from tests.fixtures.bases_prueba import copiar_base, nombres
from tests.fixtures.canonico_minimo import guardar_otra, registro, sembrar_minimo

CARACAS = timezone(timedelta(hours=-4))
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


def test_una_fecha_guardada_sin_zona_se_lee_como_hora_de_caracas(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    _caso_con_un_cambio(ruta, datetime(2026, 11, 1, 10, 0))

    leida = _con_sesion(ruta, lambda s: s.scalar(select(models.RegistroCambio.fecha_hora)))

    assert leida.utcoffset() == timedelta(hours=-4)
    assert leida == datetime(2026, 11, 1, 10, 0, tzinfo=CARACAS)


def test_el_eslabon_nuevo_lleva_la_hora_de_caracas_con_su_zona(tmp_path: Path) -> None:
    ruta = tmp_path / "caso.db"
    antes = datetime.now(UTC)
    _caso_con_un_cambio(ruta, datetime(2026, 11, 1, 10, 0))
    despues = datetime.now(UTC)

    fechas = _con_sesion(
        ruta,
        lambda s: list(s.scalars(select(EslabonVersion.fecha_hora))),
    )

    assert [f.utcoffset() for f in fechas] == [timedelta(hours=-4)] * 2
    assert all(antes - timedelta(seconds=1) <= f <= despues for f in fechas)
