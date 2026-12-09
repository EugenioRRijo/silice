"""Rendimientos auditables y obras ejecutadas (UC-06, Sesion I6.2): los casos de uso de
`api/rutas/rendimientos.py`, que solo traduce HTTP (2026-12-09; antes vivian en la ruta).

RF-25 (registro con trazabilidad a la ejecucion), RF-26 (historico con dispersion y propuesta) y
RF-27 (advertencia cuando el valor se aparta del comportamiento observado, **sin impedir** el
registro). La advertencia normativa es la del rango observado
(`core.catalog.advertencia_rendimiento`); si el extra `ml` esta instalado y el historico alcanza,
se enriquece con el veredicto del detector de anomalias de la Sesion I6.1
(`ml.anomaly.evaluar_rendimiento`), con import perezoso: sin el extra, la advertencia de rango sola.

`DispersionRendimiento` y `PropuestaRendimiento` se nombran desde aqui porque son lo que estos
casos de uso devuelven: la ruta los presenta sin entrar a `core.catalog`.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from core.catalog import (
    Catalogo,
    DispersionRendimiento,
    PropuestaRendimiento,
    advertencia_rendimiento,
    dispersion_rendimientos,
    justificar_rendimiento,
    proponer_rendimiento,
    registrar_ejecucion,
    registrar_rendimiento,
)
from core.contracts.apu import Rendimiento, TipoRendimiento

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core import models

__all__ = [
    "DispersionRendimiento",
    "HistoricoDeRendimientos",
    "PropuestaRendimiento",
    "RendimientoRegistrado",
    "historico_de_rendimientos",
    "registrar_obra_ejecutada",
    "registrar_rendimiento_advertido",
]


@dataclass(frozen=True, slots=True)
class HistoricoDeRendimientos:
    """El historico de una partida con su dispersion y su propuesta (RF-26)."""

    historico: list[Rendimiento]
    dispersion: DispersionRendimiento | None
    propuesta: PropuestaRendimiento | None


@dataclass(frozen=True, slots=True)
class RendimientoRegistrado:
    """Lo que dejo registrado `registrar_rendimiento_advertido`: el rendimiento, la advertencia
    (RF-27) y la justificacion guardada (UC-06 4a), si las hubo."""

    rendimiento: Rendimiento
    advertencia: str | None
    justificacion: str | None


def registrar_obra_ejecutada(
    sesion: Session,
    *,
    referencia: str,
    fecha_inicio: date,
    fecha_fin: date | None,
    descripcion: str,
) -> models.Ejecucion:
    """Registra una obra ejecutada (referencia unica) y confirma la transaccion."""
    ejecucion = registrar_ejecucion(
        sesion,
        referencia=referencia,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        descripcion=descripcion,
    )
    sesion.commit()
    return ejecucion


def historico_de_rendimientos(sesion: Session, codigo: str) -> HistoricoDeRendimientos:
    """El historico de la partida con su dispersion y su propuesta (RF-26). `KeyError` (404) si
    la partida no existe."""
    historico = Catalogo(sesion).rendimientos(codigo)
    return HistoricoDeRendimientos(
        historico=historico,
        dispersion=dispersion_rendimientos(sesion, codigo),
        propuesta=proponer_rendimiento(sesion, codigo),
    )


def registrar_rendimiento_advertido(
    sesion: Session,
    codigo: str,
    *,
    valor: Decimal,
    tipo: TipoRendimiento,
    fecha: date,
    condiciones: str,
    referencia_ejecucion: str | None,
    justificacion: str | None,
) -> RendimientoRegistrado:
    """RF-25 + RF-27: registra el rendimiento, advierte si se aparta de lo observado y confirma.

    La advertencia se evalua contra el comportamiento observado ANTES de este registro (el valor
    nuevo no participa de su propio rango) y nunca impide. UC-06, flujo 4a (INV-093): si hubo
    advertencia y llega `justificacion`, se registra con `justificar_rendimiento`, que la liga al
    rendimiento que se acaba de registrar en esta transaccion. Sin advertencia la justificacion se
    ignora. Si el nucleo la rechaza (en blanco), se deshace tambien el rendimiento y sube su
    `ValueError`: la peticion es una sola operacion. `KeyError` si la partida no existe.
    """
    historico_previo = Catalogo(sesion).rendimientos(codigo)
    dispersion_previa = dispersion_rendimientos(sesion, codigo)

    registrado = registrar_rendimiento(
        sesion,
        codigo,
        valor=valor,
        tipo=tipo,
        fecha=fecha,
        condiciones=condiciones,
        referencia_ejecucion=referencia_ejecucion,
    )
    advertencia = _advertencia(dispersion_previa, historico_previo, valor)
    justificada = None
    if advertencia is not None and justificacion is not None:
        try:
            justificada = justificar_rendimiento(
                sesion, codigo, justificacion, advertencia, fecha
            ).texto
        except ValueError:  # ValueError del núcleo: requiere expediente
            sesion.rollback()
            raise
    sesion.commit()
    return RendimientoRegistrado(registrado, advertencia, justificada)


def _advertencia(
    dispersion_previa: DispersionRendimiento | None,
    historico_previo: list[Rendimiento],
    valor: Decimal,
) -> str | None:
    """La advertencia de rango (normativa, RF-27) mas el veredicto del bosque si esta disponible."""
    partes = []
    por_rango = advertencia_rendimiento(dispersion_previa, valor)
    if por_rango is not None:
        partes.append(por_rango)

    veredicto = _veredicto_bosque([r.valor for r in historico_previo], valor)
    if veredicto is not None and veredicto.atipico:
        partes.append(
            "el detector de anomalias (Isolation Forest, Sesion I6.1) tambien lo marca "
            f"atipico (puntaje {veredicto.puntaje:.3f})"
        )
    return "; ".join(partes) or None


def _veredicto_bosque(valores_previos: list[Decimal], valor: Decimal):
    """El veredicto de `ml.anomaly`, o `None` sin el extra `ml` o sin historico suficiente.

    El extra se reconoce por `scikit-learn` (`importlib.util.find_spec`), no por `ml.anomaly`, que
    se importa solo con `numpy`: el bosque importa `sklearn` al evaluar (ronda 1 de la pista A,
    H3; el mismo criterio que `aplicacion.actualizacion.detector_de_atipicos`).
    """
    if importlib.util.find_spec("sklearn") is None:
        return None
    try:
        from ml.anomaly import evaluar_rendimiento
    except ImportError:
        return None
    return evaluar_rendimiento(valores_previos, valor)
