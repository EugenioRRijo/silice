"""El gasto de IA del mes, por instalación (capacidad A, §3.11; RNF-32, D3; tarea T7).

`gasto_del_mes` suma `ia_turnos.costo` de las sesiones del mes, de todas las capacidades, en cada
caso de la carpeta de casos y en `instalacion.db`. Es de solo lectura: no migra ni escribe ningún
caso. Los oráculos son las sumas escritas a mano de los costos sembrados.
"""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from asistente.gasto import gasto_de_la_base, gasto_del_mes
from asistente.registro import CapacidadIA, RegistroIA, crear_esquema_ia
from operacion import respaldo
from operacion.base_datos import Destino, aplicar_revisiones, leer_estado

DICIEMBRE = date(2026, 12, 13)
ANTERIOR_A_LA_CAPACIDAD = "caso_0029_indices_fk_nucleo"


@pytest.fixture(scope="module")
def plantillas(tmp_path_factory: pytest.TempPathFactory) -> dict[Destino, Path]:
    """Una base de cada destino migrada UNA vez con Alembic hasta `head` (H6 de la revisión de T7):
    las pruebas copian la plantilla, no crean el esquema con `create_all`.

    `instalacion.db` todavía no tiene tablas `ia_*`: las agrega la migración de B (`ins_00xx`,
    especificación de B). Hasta entonces se le crean con `crear_esquema_ia`, que es el mismo
    `METADATA_IA` que migrará B (especificación de A, §3.4)."""
    carpeta = tmp_path_factory.mktemp("plantillas")
    caso, instalacion = carpeta / "caso.db", carpeta / "instalacion.db"
    aplicar_revisiones(caso, Destino.CASO)
    aplicar_revisiones(instalacion, Destino.INSTALACION)
    motor = create_engine(f"sqlite:///{instalacion.as_posix()}")
    try:
        crear_esquema_ia(motor)
    finally:
        motor.dispose()
    return {Destino.CASO: caso, Destino.INSTALACION: instalacion}


def _sembrar(
    plantillas: dict[Destino, Path],
    ruta: Path,
    costos: list[tuple[datetime, str]],
    capacidad=CapacidadIA.ARMAR,
    destino: Destino = Destino.CASO,
) -> None:
    """Copia la base migrada de `destino` en `ruta` y le pone una sesión por costo, con un turno
    de ese costo."""
    shutil.copyfile(plantillas[destino], ruta)
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    try:
        for inicio, costo in costos:
            with motor.begin() as conexion:
                registro = RegistroIA(conexion, ahora=lambda inicio=inicio: inicio)
                sesion = registro.iniciar(
                    capacidad=capacidad,
                    proyecto="",
                    version_partida="",
                    proveedor="guionado",
                    modelo="guion-1",
                    pedido="{}",
                    topes={},
                )
                registro.turno(
                    sesion,
                    1,
                    modelo="guion-1",
                    fin="fin",
                    uso={"entrada": 1, "salida": 1, "cache_lectura": 0, "cache_escritura": 0},
                    costo=Decimal(costo),
                    texto="",
                )
    finally:
        motor.dispose()


@pytest.fixture
def datos(tmp_path: Path) -> dict[str, str]:
    (tmp_path / "casos").mkdir()
    return {"SILICE_DATOS": str(tmp_path), "SILICE_INSTALACION": str(tmp_path / "instalacion.db")}


def _casos(datos: dict[str, str]) -> Path:
    return Path(datos["SILICE_DATOS"]) / "casos"


def test_suma_el_gasto_de_dos_casos_y_de_la_instalacion(datos: dict[str, str], plantillas):
    _sembrar(
        plantillas,
        _casos(datos) / "a.db",
        [(datetime(2026, 12, 1, 0, 0), "0.10"), (datetime(2026, 12, 31, 23, 59), "1.25")],
    )
    _sembrar(
        plantillas,
        _casos(datos) / "b.db",
        [(datetime(2026, 12, 5, 9, 0), "0.004")],
        CapacidadIA.COTIZACIONES,
    )
    _sembrar(
        plantillas,
        Path(datos["SILICE_INSTALACION"]),
        [(datetime(2026, 12, 7), "2")],
        CapacidadIA.SENTIDO,
        Destino.INSTALACION,
    )
    # 0,10 + 1,25 + 0,004 + 2 = 3,354, de todas las capacidades
    assert gasto_del_mes(DICIEMBRE, entorno=datos) == Decimal("3.354")


def test_solo_cuenta_el_mes_de_la_fecha(datos: dict[str, str], plantillas):
    _sembrar(
        plantillas,
        _casos(datos) / "a.db",
        [
            (datetime(2026, 11, 30, 23, 59, 59), "1"),
            (datetime(2026, 12, 15), "0.5"),
            (datetime(2027, 1, 1, 0, 0), "3"),
        ],
    )
    assert gasto_del_mes(DICIEMBRE, entorno=datos) == Decimal("0.5")
    assert gasto_del_mes(date(2026, 11, 1), entorno=datos) == Decimal(1)
    assert gasto_del_mes(date(2027, 1, 31), entorno=datos) == Decimal(3)


def test_sin_casos_ni_instalacion_el_gasto_es_cero(datos: dict[str, str]):
    assert gasto_del_mes(DICIEMBRE, entorno=datos) == 0


def test_un_caso_sin_tablas_ia_suma_cero(tmp_path: Path):
    ruta = tmp_path / "antiguo.db"
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("CREATE TABLE proyecto (id INTEGER PRIMARY KEY, nombre TEXT)")
        conexion.commit()
    assert gasto_de_la_base(ruta, DICIEMBRE) == 0


def test_un_caso_viejo_sin_la_columna_capacidad_suma_y_queda_sin_cambios(datos: dict[str, str]):
    """Un caso que nunca se abrió después de `caso_0030_ia_capacidad`: cuenta su gasto, y su
    archivo queda con la misma huella y la misma versión de Alembic, sin `-wal` ni `-shm`."""
    ruta = _casos(datos) / "viejo.db"
    aplicar_revisiones(ruta, Destino.CASO, ANTERIOR_A_LA_CAPACIDAD)
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute(
            "INSERT INTO ia_sesiones (id, proyecto, version_partida, proveedor, modelo_pedido, "
            "pedido, topes, inicio) VALUES (1, 'OF', '001', 'claude', 'claude-opus-5-5', '{}', "
            "'{}', '2026-12-02 10:00:00.000000')"
        )
        conexion.execute(
            "INSERT INTO ia_turnos (sesion_id, orden, modelo_respondio, fin, entrada, salida, "
            "cache_lectura, cache_escritura, costo, texto) VALUES "
            "(1, 1, 'claude-opus-5-5', 'fin', 1, 1, 0, 0, '0.1012', ''), "
            "(1, 2, 'claude-opus-5-5', 'fin', 1, 1, 0, 0, '0.0500', '')"
        )
        conexion.commit()
    huella, revision = respaldo.huella(ruta), leer_estado(ruta).revision
    assert revision == ANTERIOR_A_LA_CAPACIDAD
    assert "capacidad" not in _columnas(ruta, "ia_sesiones")

    assert gasto_del_mes(DICIEMBRE, entorno=datos) == Decimal("0.1512")  # 0,1012 + 0,0500

    assert respaldo.huella(ruta) == huella
    assert leer_estado(ruta).revision == ANTERIOR_A_LA_CAPACIDAD
    assert sorted(p.name for p in ruta.parent.iterdir()) == ["viejo.db"]


def _columnas(ruta: Path, tabla: str) -> set[str]:
    with closing(sqlite3.connect(ruta)) as conexion:
        return {fila[1] for fila in conexion.execute(f"PRAGMA table_info({tabla})")}


def test_no_escribe_en_una_base_al_dia(datos: dict[str, str], plantillas):
    ruta = _casos(datos) / "a.db"
    _sembrar(plantillas, ruta, [(datetime(2026, 12, 1), "0.25")])
    huella = respaldo.huella(ruta)
    assert gasto_de_la_base(ruta, DICIEMBRE) == Decimal("0.25")
    assert respaldo.huella(ruta) == huella


def _en_wal(ruta: Path) -> None:
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("PRAGMA journal_mode=WAL").fetchall()


def test_una_instalacion_en_wal_cerrada_se_lee_sin_crear_wal_ni_shm(tmp_path: Path, plantillas):
    """H4 de la revisión de T7: `instalacion.db` trabaja en WAL (`seguridad/base.py`). Cerrada, no
    tiene `-wal`; leerla no los crea ni cambia su huella."""
    ruta = tmp_path / "instalacion.db"
    _sembrar(plantillas, ruta, [(datetime(2026, 12, 1), "0.5")], destino=Destino.INSTALACION)
    _en_wal(ruta)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["instalacion.db"]
    huella = respaldo.huella(ruta)
    assert gasto_de_la_base(ruta, DICIEMBRE) == Decimal("0.5")
    assert respaldo.huella(ruta) == huella
    assert sorted(p.name for p in tmp_path.iterdir()) == ["instalacion.db"]


def test_una_instalacion_en_wal_abierta_por_otro_se_lee_con_lo_confirmado(
    tmp_path: Path, plantillas
):
    """Con un escritor vivo, lo confirmado está en `-wal`: se suma, y no aparece ningún archivo."""
    ruta = tmp_path / "instalacion.db"
    _sembrar(plantillas, ruta, [(datetime(2026, 12, 1), "0.5")], destino=Destino.INSTALACION)
    _en_wal(ruta)
    with closing(sqlite3.connect(ruta)) as escritor:
        escritor.execute("UPDATE ia_turnos SET costo = '0.75'")
        escritor.commit()
        antes = sorted(p.name for p in tmp_path.iterdir())
        assert antes == ["instalacion.db", "instalacion.db-shm", "instalacion.db-wal"]
        assert gasto_de_la_base(ruta, DICIEMBRE) == Decimal("0.75")
        assert sorted(p.name for p in tmp_path.iterdir()) == antes


@pytest.mark.parametrize("costo", ["mucho", "NaN", "Infinity", "-1"])
def test_un_costo_que_no_es_cifra_no_se_cuenta_como_cero(tmp_path: Path, costo: str, plantillas):
    """Un costo ilegible o negativo no rebaja el gasto en silencio: es un error, no un cero."""
    ruta = tmp_path / "a.db"
    _sembrar(plantillas, ruta, [(datetime(2026, 12, 1), "0.5")])
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("UPDATE ia_turnos SET costo = ?", (costo,))
        conexion.commit()
    with pytest.raises(ValueError, match="a.db"):
        gasto_de_la_base(ruta, DICIEMBRE)
