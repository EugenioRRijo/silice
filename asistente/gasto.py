"""El gasto de IA del mes, por instalación (capacidad A, §3.11; RNF-32, D3: 5 USD por instalación).

`gasto_del_mes` suma `ia_turnos.costo` de las sesiones que empezaron en el mes, de **todas** las
capacidades, en **todas** las bases: cada caso de la carpeta de casos (`listar_casos`) e
`instalacion.db` (donde B guarda su registro). Sumar solo el caso abierto dejaría gastar el tope
una vez por caso.

Es de solo lectura (URI `mode=ro`, o `immutable=1` para una base en WAL cerrada; ver `_abrir`): no
migra ni escribe ningún caso, ni le crea `-wal` o `-shm`. No filtra por `capacidad`, así que un
caso que nunca se abrió después de `caso_0030_ia_capacidad` (sin la columna) cuenta igual, y uno
sin tablas `ia_*` cuenta cero. Un costo ilegible es un error y no un cero: un cero dejaría gastar
por encima del tope sin aviso.
El gasto de la corrida de medición no está aquí: no corre dentro de una instalación (diseño de la
corrida, §7).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from operacion import config, respaldo
from operacion.base_datos import listar_casos

#: Las dos tablas que hacen falta para sumar; sin ellas, la base no tiene gasto de IA.
_TABLAS = frozenset({"ia_sesiones", "ia_turnos"})
_CONSULTA = (
    "SELECT ia_turnos.costo FROM ia_turnos "
    "JOIN ia_sesiones ON ia_sesiones.id = ia_turnos.sesion_id "
    "WHERE ia_sesiones.inicio >= ? AND ia_sesiones.inicio < ?"
)


def _limites(mes: date) -> tuple[str, str]:
    """El primer día del mes de `mes` y el del mes siguiente, como texto ISO: así compara SQLite
    las fechas que guarda SQLAlchemy («2026-12-01 09:00:00.000000»)."""
    desde = mes.replace(day=1)
    hasta = date(desde.year + desde.month // 12, desde.month % 12 + 1, 1)
    return desde.isoformat(), hasta.isoformat()


def _es_wal_cerrada(ruta: Path) -> bool:
    """La base está en modo WAL (bytes 18 y 19 de la cabecera de SQLite en 2) y no tiene `-wal`:
    nadie la tiene abierta."""
    with ruta.open("rb") as archivo:
        cabecera = archivo.read(20)
    return cabecera[18:20] == b"\x02\x02" and not ruta.with_name(ruta.name + "-wal").exists()


def _abrir(ruta: Path) -> sqlite3.Connection:
    """En solo lectura y sin dejar rastro (H4 de la revisión de T7).

    `mode=ro` sobre una base en WAL cerrada crea `-wal` y `-shm` (`instalacion.db` trabaja en WAL,
    `seguridad/base.py`). Sin `-wal` nadie la tiene abierta, y se abre con `immutable=1`, que no
    los crea. El riesgo es que un escritor la abra y haga un punto de control justo durante esta
    lectura: entonces la suma puede salir con lo de un instante antes, o fallar como base dañada,
    que es un error y no un cero. Con `-wal` (un escritor vivo) se abre con `mode=ro`, que lee lo
    confirmado y no crea nada, porque `-wal` y `-shm` ya existen."""
    if _es_wal_cerrada(ruta):
        uri = respaldo.uri_solo_lectura(ruta) + "&immutable=1"
        return sqlite3.connect(uri, uri=True, timeout=respaldo.ESPERA_BLOQUEO_S)
    return respaldo.abrir_solo_lectura(ruta)


def gasto_de_la_base(ruta: Path, mes: date) -> Decimal:
    """USD gastados en el mes de `mes` según el registro `ia_*` de una base; cero si no lo tiene.

    `ValueError` si un costo no es una cifra finita de cero o más."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return Decimal(0)
    with closing(_abrir(ruta)) as conexion:
        if not _TABLAS <= respaldo.tablas_de(conexion):
            return Decimal(0)
        costos = [fila[0] for fila in conexion.execute(_CONSULTA, _limites(mes))]
    total = Decimal(0)
    for costo in costos:
        try:
            cifra = Decimal(str(costo))
        except InvalidOperation:
            cifra = Decimal("NaN")
        if not cifra.is_finite() or cifra < 0:
            raise ValueError(f"{ruta.name}: un costo de ia_turnos no es una cifra de cero o más")
        total += cifra
    return total


def gasto_del_mes(mes: date, *, entorno: Mapping[str, str] | None = None) -> Decimal:
    """USD gastados en el mes de `mes` en toda la instalación: los casos e `instalacion.db`."""
    bases = [*listar_casos(entorno=entorno), config.ruta_instalacion(entorno)]
    return sum((gasto_de_la_base(ruta, mes) for ruta in bases), Decimal(0))
