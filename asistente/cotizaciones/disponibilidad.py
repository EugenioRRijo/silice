"""Quién lee las cotizaciones y, si nadie, por qué (capacidad A, §3.9, §3.10 y §3.12; RNF-31 y
RNF-32; T9).

`elegir_lectora` toma las ofertas de la fábrica para la capacidad «cotizaciones» (que ya aplica D2:
con «No», nada que envíe fuera del equipo) y devuelve la `Lectora` (el proveedor y su tarifa) o
`SinLectora` con su categoría y su motivo. Prueba primero el proveedor que eligió el administrador y
después el otro: no cambia de proveedor en silencio (RS4-5), porque la disponibilidad dice cuál lee
y a dónde va el documento.

**Las categorías** son las de la §3.12 y RNF-31 (`apagado`, `sin_conexion`, `tope_mensual`), más:
- `no_autorizado`: ningún proveedor que D2 autorice está configurado (hoy, con D2 = «No» y sin un
  modelo local). La especificación no la nombraba; es la que ve la persona hoy con el asistente
  encendido. `sin_clave` no se produce con D2 = «No», porque la nube se niega antes de mirar la
  clave; se agrega cuando D2 cambie (diferido, con su acta);
- las de un proveedor que falla en plena lectura: `sin_conexion`, `clave_invalida` u `otro`
  (`ErrorDeProveedor`) y `tope_de_tiempo` (§3.11).

`sin_lectura` decide qué resultado del servicio es un 503: el tope mensual y un proveedor que no
contestó (error o tope de tiempo). Una lectura que el proveedor contestó, aunque la rehúse o salga
fuera del esquema, no lo es: queda como lectura `fallida` o `incompleta` y se teclea (§3.3).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Final, Literal

from asistente.cotizaciones.envio import puede_recibir_adjuntos
from asistente.cotizaciones.servicio import (
    TOPES,
    LecturaNegada,
    MotivoDeNegativa,
    ResultadoLectura,
    TopesDeLectura,
    negativa,
    tope_mensual_alcanzado,
)
from asistente.fabrica import NO_AUTORIZADO, SIN_MODELO_LOCAL, Oferta
from asistente.orquestador import MotivoFin
from asistente.proveedores.base import ProveedorIA, Tarifa

__all__ = [
    "CategoriaSinLectura",
    "FormatoLeido",
    "Lectora",
    "SinLectora",
    "con_el_tope_mensual",
    "destino",
    "elegir_lectora",
    "formatos",
    "sin_lectura",
]


class CategoriaSinLectura(StrEnum):
    """Por qué no hay lectura con IA: la `categoria` del 503 (ver el módulo)."""

    APAGADO = "apagado"
    NO_AUTORIZADO = "no_autorizado"
    SIN_CONEXION = "sin_conexion"
    TOPE_MENSUAL = "tope_mensual"
    CLAVE_INVALIDA = "clave_invalida"
    OTRO = "otro"
    TOPE_DE_TIEMPO = "tope_de_tiempo"


@dataclass(frozen=True, slots=True)
class Lectora:
    """El proveedor que lee las cotizaciones de la instalación y la tarifa con la que se cobra."""

    proveedor: ProveedorIA
    tarifa: Tarifa


@dataclass(frozen=True, slots=True)
class SinLectora:
    categoria: CategoriaSinLectura
    motivo: str


#: Los motivos de la fábrica que dicen que ningún proveedor autorizado está configurado (no que
#: uno configurado no responda).
_POR_DECISION: Final = frozenset({NO_AUTORIZADO, SIN_MODELO_LOCAL})
FormatoLeido = Literal["texto", "pdf", "png", "jpeg"]
#: Los formatos que se leen siempre: el texto pegado y la capa de texto de un PDF, en el equipo.
_FORMATOS_DE_TEXTO: Final[tuple[FormatoLeido, ...]] = ("texto", "pdf")
_FORMATOS_DE_ADJUNTO: Final[tuple[FormatoLeido, ...]] = ("png", "jpeg")


def elegir_lectora(
    ofertas: Mapping[str, Oferta],
    *,
    preferido: str,
    activo: bool,
    tarifa_de: Callable[[ProveedorIA], Tarifa],
) -> Lectora | SinLectora:
    """La lectora de las `ofertas` de la fábrica, el `preferido` primero, o por qué no hay."""
    if not activo:
        return SinLectora(CategoriaSinLectura.APAGADO, next(iter(ofertas.values()))[1])
    orden = sorted(ofertas, key=lambda nombre: nombre != preferido)
    for nombre in orden:
        proveedor, _ = ofertas[nombre]
        if proveedor is not None:
            return Lectora(proveedor, tarifa_de(proveedor))
    motivos = [ofertas[nombre][1] for nombre in orden]
    ajenos = [motivo for motivo in motivos if motivo not in _POR_DECISION]
    if ajenos:
        return SinLectora(CategoriaSinLectura.SIN_CONEXION, ajenos[0])
    return SinLectora(CategoriaSinLectura.NO_AUTORIZADO, " ".join(dict.fromkeys(motivos)))


def con_el_tope_mensual(
    eleccion: Lectora | SinLectora, gastado: Decimal, topes: TopesDeLectura = TOPES
) -> Lectora | SinLectora:
    """`eleccion`, salvo que haya lectora y lo gastado en el mes llegue al tope (RNF-32)."""
    if isinstance(eleccion, SinLectora) or not tope_mensual_alcanzado(gastado, topes):
        return eleccion
    tope = negativa(MotivoDeNegativa.TOPE_MENSUAL)
    return SinLectora(CategoriaSinLectura.TOPE_MENSUAL, tope.mensaje)


def sin_lectura(resultado: ResultadoLectura | LecturaNegada) -> SinLectora | None:
    """El 503 de un resultado del servicio, o `None` si no lo es (ver el módulo)."""
    if isinstance(resultado, LecturaNegada):
        if resultado.motivo is MotivoDeNegativa.TOPE_MENSUAL:
            return SinLectora(CategoriaSinLectura.TOPE_MENSUAL, resultado.mensaje)
        return None
    if resultado.motivo is MotivoFin.TOPE_DE_TIEMPO:
        return SinLectora(CategoriaSinLectura.TOPE_DE_TIEMPO, resultado.mensaje)
    if resultado.motivo is MotivoFin.ERROR_DE_PROVEEDOR:
        return SinLectora(CategoriaSinLectura(resultado.categoria), resultado.mensaje)
    return None


def destino(proveedor: ProveedorIA) -> str:
    """A dónde va el documento (§3.2, como la vista previa de RF-94)."""
    return proveedor.nombre if proveedor.envia_fuera_del_equipo else "este equipo"


def formatos(proveedor: ProveedorIA) -> tuple[FormatoLeido, ...]:
    """Lo que `proveedor` puede leer con la D2 vigente: el texto y el PDF con capa de texto
    siempre; la imagen (y el PDF sin capa) solo si recibe adjuntos."""
    if puede_recibir_adjuntos(proveedor):
        return _FORMATOS_DE_TEXTO + _FORMATOS_DE_ADJUNTO
    return _FORMATOS_DE_TEXTO
