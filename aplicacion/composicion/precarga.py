"""Lo que se ofrece para llenar las tablas, de solo lectura: la precarga de una partida existente
(UC-11, paso 1), las partidas similares con su composición (ayuda 1) y las filas sugeridas de la
referencia MaPreX.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

from aplicacion.composicion.ayudas import _importar_normalizacion, sugerir_partidas_similares
from aplicacion.composicion.edicion import _decimal_como_texto, filas_desde_composicion
from aplicacion.composicion.referencia import (
    FilaReferencia,
    buscar_referencia,
    etiqueta_referencia,
    fila_equipos_desde_referencia,
    fila_mano_obra_desde_referencia,
    fila_materiales_desde_referencia,
)
from core.catalog import Catalogo, CatalogoIncompleto, proponer_rendimiento
from core.contracts.apu import ComposicionAPU
from core.contracts.dominio import Dominio

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


#: Los tres tipos de fila de la referencia MaPreX y cómo cada uno completa su tabla.
_COMPLETAR_FILA: dict[str, Callable[[FilaReferencia], dict[str, str]]] = {
    "material": fila_materiales_desde_referencia,
    "equipo": fila_equipos_desde_referencia,
    "mano_obra": fila_mano_obra_desde_referencia,
}


TIPOS_DE_REFERENCIA = tuple(_COMPLETAR_FILA)


TablasDeTexto = tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]


@dataclass(frozen=True, slots=True)
class Precarga:
    """UC-11, paso 1: las tres tablas de una partida existente (vacías si no existe o no hay
    lista vigente) y el rendimiento que propone su histórico (UC-06)."""

    existe: bool
    tablas: TablasDeTexto
    rendimiento_propuesto: str | None
    hay_historial: bool


def precarga_de_partida(sesion: Session, codigo: str) -> Precarga:
    """Lo que la página precarga al teclear un código (`_precargar_tablas` y `_rendimiento`)."""
    codigo = codigo.strip()
    vacias: TablasDeTexto = ([], [], [])
    if not codigo:
        return Precarga(False, vacias, None, False)
    try:
        propuesta = proponer_rendimiento(sesion, codigo)
    except KeyError:
        return Precarga(False, vacias, None, False)
    rendimiento = None if propuesta is None else _decimal_como_texto(propuesta.rendimiento.valor)
    try:
        tablas = filas_desde_composicion(Catalogo(sesion).composicion(codigo))
    except (KeyError, CatalogoIncompleto):
        return Precarga(False, vacias, rendimiento, propuesta is not None)
    return Precarga(True, tablas, rendimiento, propuesta is not None)


@dataclass(frozen=True, slots=True)
class SimilarConComposicion:
    """Ayuda 1: una partida parecida del mismo dominio y su composición vigente (o el aviso de
    `CatalogoIncompleto`, con el texto de la página)."""

    codigo: str
    descripcion: str
    puntaje: float
    composicion: ComposicionAPU | None = None
    aviso: str | None = None


def similares_con_composicion(
    sesion: Session,
    dominio: Dominio,
    descripcion: str,
    *,
    cargar_normalizacion: Callable[[], ModuleType] | None = None,
) -> list[SimilarConComposicion]:
    """`_sugerencias_similares` de la página sin pintar: solo lectura, nada se llena solo.

    Una falla declarada del modelo deja la lista vacía (criterio único de
    `ml.normalization.proponedor`, INV-081); un defecto se propaga.
    """
    catalogo = Catalogo(sesion)
    partidas = {partida.codigo: partida.descripcion for partida in catalogo.partidas(dominio)}
    cargar = cargar_normalizacion or _importar_normalizacion
    similares: list[SimilarConComposicion] = []
    for propuesta in sugerir_partidas_similares(partidas, descripcion, cargar).similares:
        try:
            composicion = catalogo.composicion(propuesta.codigo)
        except CatalogoIncompleto as error:
            similares.append(
                SimilarConComposicion(
                    propuesta.codigo,
                    propuesta.descripcion,
                    propuesta.puntaje,
                    aviso=f"Desglose incompleto en la lista vigente: {error}",
                )
            )
            continue
        similares.append(
            SimilarConComposicion(
                propuesta.codigo, propuesta.descripcion, propuesta.puntaje, composicion
            )
        )
    return similares


@dataclass(frozen=True, slots=True)
class SugerenciaReferencia:
    """Una fila de la referencia MaPreX como la ofrece el buscador: rótulo, procedencia y la fila
    de la tabla ya completada (`fila_*_desde_referencia`)."""

    etiqueta: str
    ref_maprex: str
    fila: dict[str, str]


def sugerencias_de_referencia(
    texto: str, tipo: str, raiz: Path | None = None
) -> list[SugerenciaReferencia]:
    """`_buscador_de_referencia` sin pintar. Sin texto, nada; un `tipo` que no es `material`,
    `equipo` ni `mano_obra` es un `ValueError`."""
    completar = _COMPLETAR_FILA.get(tipo)
    if completar is None:
        raise ValueError(
            f"tipo de referencia desconocido: {tipo!r} (use {', '.join(TIPOS_DE_REFERENCIA)})"
        )
    if not texto.strip():
        return []
    return [
        SugerenciaReferencia(etiqueta_referencia(fila), fila.ref_maprex, completar(fila))
        for fila in buscar_referencia(texto, tipo, raiz)
    ]
