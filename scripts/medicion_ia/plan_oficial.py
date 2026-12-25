"""El plan de la corrida oficial (peldaño 3): lo que se envía y se mide, armado con los bancos
sellados de la tanda. Lo usan `correr`, `estado` y `medir` (`peldano_3.py`). Sin red.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from adapters.hoja_empresa.pdf import FaltaElLector
from asistente.cotizaciones.casos_construidos import BancoSellado, CasoConstruido
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA
from asistente.proveedores.base import Turno
from asistente.proveedores.gemini import (
    MODELO,
    peticion_gemini,
    turno_de_llamadas,
    turno_de_respuesta,
)
from asistente.tarifas import tarifa_de
from scripts import medir_cotizaciones
from scripts.medicion_ia import Formato, banco_sentido
from scripts.medicion_ia.extractor_ia import PeticionesDelBanco, peticiones_del_banco
from scripts.medicion_ia.llevado import Llevado
from scripts.medicion_ia.sentido_ia import RondaDeSentido, ronda_de_sentido
from scripts.medicion_ia.tanda import K, Tanda, TandaNegada

__all__ = ["Plan", "lector_de_a", "plan_de_la_tanda"]


def lector_de_a(respuesta: Mapping[str, object]) -> Turno:
    return turno_de_respuesta(respuesta, herramienta=HERRAMIENTA_DE_LECTURA.nombre)


@dataclass(frozen=True)
class Plan:
    """Lo que se envía y se mide, armado con los bancos sellados: las peticiones de A (k = 3) y
    los libros de B como casos construidos."""

    tanda: Tanda
    a: PeticionesDelBanco
    formatos: Mapping[str, Formato]
    libros: Mapping[str, CasoConstruido]
    sellado_a: BancoSellado
    de_a: Mapping[str, tuple[str, int]] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "de_a", {c: k for k, c in self.a.clave_de.items()})

    def ronda(self, llevado: Llevado) -> RondaDeSentido:
        """La ronda de B con lo que lleva la carpeta (sin red): lo que falta por enviar. El
        revisor mide su tope de tiempo con lo que tardó Google en cada respuesta (`latencias`), y
        el turno que no se repite (`cortadas` y `sin_servicio`) termina su revisión."""
        return ronda_de_sentido(
            self.libros, llevado.respuestas, constructor=peticion_gemini, lector=turno_de_llamadas,
            tarifa=tarifa_de(MODELO), k=K, latencias=llevado.latencias, cortadas=llevado.cortadas,
            sin_servicio=llevado.sin_servicio,
        )  # fmt: skip

    def nombre_de(self, clave: str, ronda: RondaDeSentido) -> str:
        """De qué caso es una clave, sin su contenido: «COT-001, corrida 2» o «LIB-01, corrida
        1, turno 2»."""
        if clave in self.de_a:
            caso, r = self.de_a[clave]
            return f"{caso}, corrida {r}"
        if clave in ronda.de_quien:
            libro, r, turno = ronda.de_quien[clave]
            return f"{libro}, corrida {r}, turno {turno}"
        return f"{clave[:12]}…"


def plan_de_la_tanda(tanda: Tanda) -> Plan:
    """El plan con los bancos de la tanda, abiertos con sus manifiestos sellados: un caso que no
    tiene la huella del manifiesto es `CasoInvalido` y no se envía nada. Tampoco si la instalación
    no puede leer un PDF (`TandaNegada`)."""
    banco_a, banco_b = Path(tanda.banco_a), Path(tanda.banco_b)
    sellado_a = BancoSellado.abrir(banco_a, tanda.manifiesto_a, str(tanda.manifiesto_a["sha256"]))
    sellado_b = BancoSellado.abrir(banco_b, tanda.manifiesto_b, str(tanda.manifiesto_b["sha256"]))
    _, entradas = medir_cotizaciones.cargar_banco(banco_a)
    casos = [(e.id, e.archivo, e.formato) for e in entradas]
    try:
        a = peticiones_del_banco(
            casos, constructor=peticion_gemini, tarifa=tarifa_de(MODELO), k=K, banco=sellado_a
        )
    except FaltaElLector as error:
        raise TandaNegada(f"{error} Corra «uv sync --all-extras» y repita la orden.") from None
    libros = {
        libro: CasoConstruido.cargar(banco_b / f"{libro}.xlsx", banco=sellado_b)
        for libro in banco_sentido.cargar_banco(banco_b).libros
    }
    return Plan(tanda, a, {e.id: e.formato for e in entradas}, libros, sellado_a)
