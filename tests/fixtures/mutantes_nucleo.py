"""Piezas mínimas para las pruebas de mutantes de `core/verification` (pasada 2).

Presupuestos construidos y ficticios: cada partida lleva un precio unitario FIJADO a mano
(`resultado_fijo`), de modo que el impacto de un hallazgo se calcula con una multiplicación que se
escribe en la prueba y no con el motor de costos.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from core.contracts import (
    ComposicionAPU,
    Dominio,
    ItemComputo,
    LineaEquipo,
    OrigenTipo,
    PartidaPresupuestada,
    Presupuesto,
    PuntoCurva,
    ResultadoAPU,
)
from core.verification.precios import InstantaneaPrecios, PartidaPrecios, PrecioAuditado

CERO = Decimal(0)
FECHA = date(2026, 1, 1)


def resultado_fijo(precio_unitario: str) -> ResultadoAPU:
    """Un `ResultadoAPU` cuyo precio unitario es el dado (los demás montos no se miran)."""
    pu = Decimal(precio_unitario)
    return ResultadoAPU(
        materiales=pu,
        equipos=CERO,
        mano_obra=CERO,
        costo_directo=pu,
        con_administracion=pu,
        precio_unitario=pu,
    )


def equipo(descripcion: str, depreciacion: str) -> LineaEquipo:
    return LineaEquipo(descripcion, Decimal(1), Decimal(10), Decimal(depreciacion))


def partida(
    codigo: str,
    cantidad: str,
    *,
    unidad: str = "m",
    unidad_apu: str | None = None,
    pu: str = "10",
    origen_id: str | None = None,
    origen_tipo: OrigenTipo = OrigenTipo.TABULAR,
    regla: str | None = None,
    parametros: Mapping[str, Decimal] | None = None,
    especificaciones: Mapping[str, str] | None = None,
    descripcion: str | None = None,
    descripcion_apu: str = "Tubo",
    equipos: tuple[LineaEquipo, ...] = (),
) -> PartidaPresupuestada:
    """Una partida: el ítem de cómputo, el APU que lo costea y el precio unitario fijado."""
    item = ItemComputo(
        codigo_partida=codigo,
        descripcion=descripcion or f"partida {codigo}",
        unidad=unidad,
        cantidad=Decimal(cantidad),
        origen_id=origen_id or f"fila-{codigo}",
        origen_tipo=origen_tipo,
        dominio=Dominio.CIVIL,
        regla=regla,
        parametros=parametros or {},
        especificaciones=especificaciones or {},
    )
    apu = ComposicionAPU(
        codigo_partida=codigo,
        descripcion=descripcion_apu,
        unidad=unidad_apu or unidad,
        rendimiento=Decimal(1),
        equipos=equipos,
    )
    return PartidaPresupuestada(item, apu, resultado_fijo(pu))


def presupuesto(*partidas: PartidaPresupuestada, curva: tuple[PuntoCurva, ...] = ()) -> Presupuesto:
    return Presupuesto("PRE-1", FECHA, "USD", tuple(partidas), curva)


def punto(periodo: str, monto: str, acumulado: str) -> PuntoCurva:
    return PuntoCurva(periodo, Decimal(monto), Decimal(acumulado))


def precio_auditado(
    *,
    insumo_id: int = 1,
    descripcion: str = "CODO",
    precio: str = "100",
    moneda: str = "Bs",
    tasa: str | None = "4",
    referencia: str | None = "100",
    moneda_referencia: str = "Bs",
    tasa_referencia: str | None = "2",
    erosion: str | None = "0",
    fecha_precio: date = date(2026, 9, 20),
) -> PrecioAuditado:
    """Un precio de la lista con sus tasas; la tasa declarada lleva fecha y fuente (R12 limpia)."""

    def _d(texto: str | None) -> Decimal | None:
        return None if texto is None else Decimal(texto)

    return PrecioAuditado(
        insumo_id,
        "MAT-1",
        descripcion,
        Decimal(precio),
        moneda,
        moneda,
        Decimal(precio),
        fecha_precio,
        _d(tasa),
        date(2026, 7, 1) if tasa is not None else None,
        "BCV" if tasa is not None else "",
        None,
        _d(referencia),
        moneda_referencia,
        _d(tasa_referencia),
        "PLO035",
        _d(erosion),
        None,
    )


def instantanea_precios(
    *precios: PrecioAuditado, partidas: tuple[PartidaPrecios, ...] = ()
) -> InstantaneaPrecios:
    """Evaluada el 01/10/2026; rango [-0,20; +0,30]; plazo de vigencia de 30 días."""
    return InstantaneaPrecios(
        date(2026, 10, 1),
        "Bs",
        tuple(precios),
        Decimal("860.18"),
        Decimal("-0.20"),
        Decimal("0.30"),
        30,
        partidas,
    )
