"""Prever el guardado (MP-1, D-MP2): la lista de hoy y las variantes que el guardado crearía, sin
dejar nada escrito.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from aplicacion.composicion.guardado import _Escrito, _guardar_desde_tablas
from aplicacion.composicion.tablas import ComposicionInvalida
from aplicacion.listas_para_armar import ListaParaArmar, lista_para_armar
from core.catalog import Catalogo
from core.contracts.dominio import Dominio

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


# --- Prever el guardado: la lista de hoy y las variantes (MP-1, Tarea 3; D-MP2) -----------------
#
# D-MP2 (diseño de montar un presupuesto §10): teclear en Componer un precio distinto para un
# insumo que ya existe crea una variante solo para ese APU (lo hace el núcleo, `_resolver_insumo`)
# y Sílice lo avisa ANTES de guardar. Para no duplicar la regla del núcleo, la previsión corre el
# mismo guardado dentro de un punto de guardado (`begin_nested`) y lo deshace siempre, también si
# falla a mitad: lo que se avisa es exactamente lo que el guardado haría.


@dataclass(frozen=True, slots=True)
class AvisoVariante:
    """Un insumo que el guardado crearía como variante: `precio_en_lista` es el del insumo
    original (el homónimo registrado primero) en la lista de hoy; `precio_tecleado`, el de la
    composición; `codigo_variante`, el código que tendría (p. ej. «MAT-001-B»). La mano de obra no
    tiene unidad: `unidad` va vacía."""

    descripcion: str
    unidad: str
    precio_en_lista: Decimal
    precio_tecleado: Decimal
    codigo_variante: str


@dataclass(frozen=True, slots=True)
class Prevision:
    """Lo que haría el guardado: la lista donde quedarían los precios (`lista_nueva` si el
    guardado la crearía; su `lista_id` es entonces el que tuvo dentro de la previsión y no
    existe en la base) y las variantes que crearía."""

    lista: ListaParaArmar
    lista_nueva: bool
    variantes: list[AvisoVariante]


def _avisos_de_variantes(sesion: Session, escrito: _Escrito) -> list[AvisoVariante]:
    """`ResumenCarga.variantes` con los dos precios, leídos de la lista de hoy ya escrita."""
    variantes = escrito.resumen.variantes
    if not variantes:
        return []
    # Los precios del guardado se agregaron por id, no por la colección: se relee.
    sesion.expire(escrito.lista, ["precios"])
    precios = {precio.insumo_id: precio.precio for precio in escrito.lista.precios}
    nuevas = {variante.id for variante in variantes}
    catalogo = Catalogo(sesion)
    avisos: list[AvisoVariante] = []
    for variante in variantes:
        original = min(
            (
                insumo
                for insumo in catalogo.insumos(variante.tipo)
                if insumo.descripcion == variante.descripcion
                and insumo.unidad == variante.unidad
                and insumo.id not in nuevas
            ),
            key=lambda insumo: insumo.id,
        )
        avisos.append(
            AvisoVariante(
                descripcion=variante.descripcion,
                unidad=variante.unidad or "",
                precio_en_lista=precios[original.id],
                precio_tecleado=precios[variante.id],
                codigo_variante=variante.codigo,
            )
        )
    return avisos


def prever_guardado(
    sesion: Session,
    codigo: str,
    descripcion: str,
    unidad: str,
    dominio: Dominio,
    rendimiento: str,
    filas_materiales: Sequence[Mapping[str, str]],
    filas_equipos: Sequence[Mapping[str, str]],
    filas_mano_obra: Sequence[Mapping[str, str]],
    *,
    fecha: date,
    condiciones: str,
    justificacion: str | None = None,
) -> Prevision:
    """Lo que haría `guardar_desde_tablas` con los mismos datos, sin dejar nada escrito.

    Corre el guardado en `sesion.begin_nested()` y lo deshace siempre (con resultado, con motivo
    o con una excepción a mitad). Los mismos errores que el guardado: `SinListaParaArmar`,
    `ComposicionInvalida` (y, con el motivo de `motivo_para_no_reemplazar`, también
    `ComposicionInvalida`: no hay nada que prever) o lo que levante el núcleo.
    """
    vigente = lista_para_armar(sesion, fecha)
    punto = sesion.begin_nested()
    try:
        resultado, escrito = _guardar_desde_tablas(
            sesion,
            codigo,
            descripcion,
            unidad,
            dominio,
            rendimiento,
            filas_materiales,
            filas_equipos,
            filas_mano_obra,
            fecha=fecha,
            condiciones=condiciones,
            justificacion=justificacion,
        )
        if escrito is None:
            raise ComposicionInvalida(resultado.motivo or "")
        lista = escrito.lista
        prevision = Prevision(
            lista=ListaParaArmar(
                lista.id, lista.nombre, lista.moneda, lista.fecha_vigencia, lista.origen
            ),
            lista_nueva=lista.id != vigente.id,
            variantes=_avisos_de_variantes(sesion, escrito),
        )
    finally:
        punto.rollback()
    return prevision
