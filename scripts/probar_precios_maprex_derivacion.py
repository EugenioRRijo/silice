"""La derivacion de la lista civil y el contraste de equipos de la prueba MaPreX: las constantes de
vigencia y de motivos, la lectura de `referencia_civil.csv`, `derivar_lista_civil`, `escribir_lista`
y `contrastar_equipos` (partidas de `probar_precios_maprex.py` el 2026-12-09, sin cambiar
conducta). No siembra ninguna base: lee los CSV publicados y devuelve datos.
`probar_precios_maprex.py` los reexporta."""

from __future__ import annotations

import csv
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


from core.catalog.precios import (  # noqa: E402
    COLUMNAS_ARCHIVO,
)
from core.contracts.unidades import normalizar_unidad, unidades_equivalentes  # noqa: E402
from core.verification.texto import normalizar_texto  # noqa: E402
from scripts.derivar_listas_telecom import (  # noqa: E402
    FECHA_LISTA_MAPREX,
    TASA,
    a_usd,
)
from scripts.lista_maprex_usd import CARPETA, RUTA_SALIDA  # noqa: E402
from tests.fixtures import apu_linea_base as linea_base  # noqa: E402

RUTA_LISTA_CRUDA = RUTA_SALIDA
RUTA_REFERENCIA_CIVIL = CARPETA / "referencia_civil.csv"
RUTA_PLANTILLA_CIVIL = RAIZ / "data" / "civil" / "plantilla_precios.csv"

#: Vigencia unica de la lista civil derivada: la de `materiales.pdf` y `equipos.pdf` (09/07/2026).
#: La mano de obra de MaPreX es del 01/07/2026; la lista lleva una sola fecha (salvedad declarada).
VIGENCIA = FECHA_LISTA_MAPREX
NOMBRE_LISTA_CIVIL = "Referencia MaPreX 2026-07 (civil, derivada)"
CODIGO_CIVIL = "MAPREX-2026-07"
SUFIJO_VERSION = "-MAPREX-2026-07"
NOMBRE_LISTA_TELECOM = "Precios MaPreX 2026-07 (telecom)"

#: La unidad en que MaPreX cotiza jornales y tarifas de equipo; el catalogo no la declara.
UNIDAD_DIA = "dia"
TIPOS_REVALORADOS = ("material", "mano_obra")
TIPO_EQUIPO = "equipo"
ORDEN_TIPOS = ("material", "equipo", "mano_obra")

_EQUIVALENTE = re.compile(r"equivalente de '([^']+)'")
_TRUNCADA = "truncada"
#: El rol MaPreX del Ayudante del tabulador de la construccion (README de `data/precios/...`).
REF_AYUDANTE_N2 = "1-1.2"

MOTIVO_EQUIPO = (
    "equipo: fuera de la revaloracion (C6-9); su Precio/Alq. MaPreX no es tarifa diaria "
    "(falta el factor Cop/Depr.), se contrasta aparte"
)
MOTIVO_SIN_EQUIVALENTE = "la nota no nombra ningun insumo de la plantilla civil"
MOTIVO_TIPO = "el tipo MaPreX ({mapreX}) no es el de la plantilla ({plantilla})"
MOTIVO_UNIDAD = "unidad MaPreX {mapreX!r} no equivale a la del catalogo {catalogo!r}"

CIEN = Decimal(100)
DECIMALES_PRECIO = 4

# ---------------------------------------------------------------------------------------------
# Lista civil derivada de referencia_civil.csv
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FilaDerivada:
    """Una fila de la lista civil derivada: el insumo del catalogo con su precio MaPreX."""

    tipo: str
    insumo: str
    unidad: str
    precio: Decimal
    ref_maprex: str
    descripcion_maprex: str
    unidad_maprex: str


@dataclass(frozen=True)
class Exclusion:
    """Una fila de `referencia_civil.csv` que no entra a la lista derivada, y por que."""

    tipo: str
    descripcion_maprex: str
    ref_maprex: str
    equivalente: str
    motivo: str


@dataclass(frozen=True)
class DerivacionCivil:
    filas: tuple[FilaDerivada, ...]
    excluidas: tuple[Exclusion, ...]


def _leer_csv(ruta: Path) -> list[dict[str, str]]:
    with open(ruta, newline="", encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def _precio_usd(fila: dict[str, str]) -> Decimal:
    """`precio_usd` del CSV, verificado contra `precio_bs` con la tasa declarada."""
    precio = Decimal(fila["precio_usd"])
    if a_usd(Decimal(fila["precio_bs"])) != precio:
        raise ValueError(
            f"{RUTA_REFERENCIA_CIVIL.name}: la tasa {TASA} no reproduce el precio_usd de "
            f"{fila['ref_maprex']} ({precio})"
        )
    return precio


def _unidad_casa(unidad_catalogo: str, unidad_maprex: str) -> bool:
    """Misma unidad tras normalizar; sin unidad en el catalogo (jornal), MaPreX debe dar `dia`."""
    if unidad_catalogo:
        return unidades_equivalentes(unidad_catalogo, unidad_maprex)
    return normalizar_unidad(unidad_maprex) == UNIDAD_DIA


def derivar_lista_civil(
    referencia: Path = RUTA_REFERENCIA_CIVIL, plantilla: Path = RUTA_PLANTILLA_CIVIL
) -> DerivacionCivil:
    """La lista equivalente de la linea base: materiales y mano de obra que casan, en el orden de
    `referencia`; las demas filas se excluyen con su motivo."""
    catalogo = {normalizar_texto(fila["insumo"]): fila for fila in _leer_csv(plantilla)}
    filas: list[FilaDerivada] = []
    excluidas: list[Exclusion] = []
    for fila in _leer_csv(referencia):
        nota = _EQUIVALENTE.search(fila["notas"])
        equivalente = nota.group(1) if nota else ""
        destino = catalogo.get(normalizar_texto(equivalente)) if equivalente else None

        def excluir(motivo: str, fila: dict[str, str] = fila, equivalente: str = equivalente):
            excluidas.append(
                Exclusion(fila["tipo"], fila["insumo"], fila["ref_maprex"], equivalente, motivo)
            )

        if fila["tipo"] == TIPO_EQUIPO:
            excluir(MOTIVO_EQUIPO)
        elif destino is None:
            excluir(MOTIVO_SIN_EQUIVALENTE)
        elif destino["tipo"] != fila["tipo"]:
            excluir(MOTIVO_TIPO.format(mapreX=fila["tipo"], plantilla=destino["tipo"]))
        elif not _unidad_casa(destino["unidad"], fila["unidad"]):
            excluir(MOTIVO_UNIDAD.format(mapreX=fila["unidad"], catalogo=destino["unidad"]))
        else:
            filas.append(
                FilaDerivada(
                    tipo=destino["tipo"],
                    insumo=destino["insumo"],
                    unidad=destino["unidad"],
                    precio=_precio_usd(fila),
                    ref_maprex=fila["ref_maprex"],
                    descripcion_maprex=fila["insumo"],
                    unidad_maprex=fila["unidad"],
                )
            )
    return DerivacionCivil(tuple(filas), tuple(excluidas))


def escribir_lista(filas: Sequence[FilaDerivada], ruta: Path) -> Path:
    """Escribe las filas en el formato canonico de UC-02 (`COLUMNAS_ARCHIVO`); el precio, como
    texto del `Decimal`."""
    with open(ruta, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(COLUMNAS_ARCHIVO)
        for fila in filas:
            escritor.writerow((fila.tipo, fila.insumo, fila.unidad, f"{fila.precio:f}"))
    return ruta


# ---------------------------------------------------------------------------------------------
# Contraste de equipos (no se cargan)
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ContrasteEquipo:
    """Un equipo de la linea base (descripcion, precio y depreciacion del APU) frente a MaPreX."""

    equipo: str
    partidas: tuple[str, ...]
    precio_apu: Decimal
    depreciacion_apu: Decimal
    ref_maprex: str
    precio_alq_maprex: Decimal
    factor_maprex: Decimal

    @property
    def tarifa_apu(self) -> Decimal:
        return self.precio_apu * self.depreciacion_apu

    @property
    def tarifa_maprex(self) -> Decimal:
        return self.precio_alq_maprex * self.factor_maprex


def bono_ayudante_maprex(referencia: Path = RUTA_REFERENCIA_CIVIL) -> Decimal:
    """El bono de alimentacion diario del Ayudante N2 de MaPreX, en USD, desde su `bono_bs`."""
    (fila,) = [f for f in _leer_csv(referencia) if f["ref_maprex"] == REF_AYUDANTE_N2]
    return a_usd(Decimal(fila["bono_bs"]))


def contrastar_equipos(referencia: Path = RUTA_REFERENCIA_CIVIL) -> tuple[ContrasteEquipo, ...]:
    """Cada (equipo, precio, depreciacion) distinto de los cinco APU frente a su fila MaPreX."""
    maprex: dict[str, dict[str, str]] = {}
    for fila in _leer_csv(referencia):
        nota = _EQUIVALENTE.search(fila["notas"])
        if fila["tipo"] == TIPO_EQUIPO and nota:
            maprex[normalizar_texto(nota.group(1))] = fila
    usos: dict[tuple[str, Decimal, Decimal], list[str]] = {}
    for apu in linea_base.APUS_LINEA_BASE:
        for equipo in apu.equipos:
            clave = (equipo.descripcion, equipo.precio, equipo.depreciacion)
            usos.setdefault(clave, []).append(apu.codigo_partida)
    contrastes = []
    for (descripcion, precio, depreciacion), partidas in usos.items():
        fila = maprex.get(normalizar_texto(descripcion))
        if fila is None:
            continue
        contrastes.append(
            ContrasteEquipo(
                equipo=descripcion,
                partidas=tuple(partidas),
                precio_apu=precio,
                depreciacion_apu=depreciacion,
                ref_maprex=fila["ref_maprex"],
                precio_alq_maprex=_precio_usd(fila),
                factor_maprex=Decimal(fila["factor_depreciacion"]),
            )
        )
    return tuple(contrastes)
