"""Lo que la carpeta de la corrida oficial (peldaño 3) dice de cada petición, leído en un solo sitio
para `correr`, `estado` y `medir` (`peldano_3.py`), y la ventana de la corrida.

Una petición está respondida, cerrada o pendiente. Se cierra sin respuesta por dos caminos (decisión
de Eugenio del 2026-12-24): el producto la habría cortado a los 90 s (`cortadas`), o Google no la
contestó y ya no le queda otro día para repetirse (`sin_servicio`). Las fallas y las latencias salen
del archivo de envíos, con la hora en que ocurrieron; las respuestas, de las grabaciones.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Final

from scripts.medicion_ia.capa_gratuita import (
    cortadas,
    enviadas_desde,
    fallas_rapidas,
    latencias_de_google,
)
from scripts.medicion_ia.corrida import DIA
from scripts.medicion_ia.diario import Diario
from scripts.medicion_ia.grabaciones import Grabacion, leer_grabaciones, respuestas_por_clave

__all__ = ["FIN_DE_LA_CORRIDA", "Llevado", "leer_lo_llevado", "ya_no_se_repite"]

#: El último día de la corrida oficial (cronograma del 2026-12-12: del 9 al 23 de enero).
FIN_DE_LA_CORRIDA: Final = date(2027, 1, 23)


def _cierre() -> float:
    """El instante en que termina la ventana: la medianoche del último día."""
    siguiente = FIN_DE_LA_CORRIDA + timedelta(days=1)
    return datetime.combine(siguiente, datetime.min.time()).timestamp()


def ya_no_se_repite(fallas: Sequence[float], ahora: float) -> bool:
    """Si una clave con esas `fallas` rápidas (sus horas) se quedó sin otro día para repetirse: la
    repetición, 24 horas después de la última, caería fuera de la ventana, o la ventana ya terminó
    (decisión de Eugenio del 2026-12-24). La que nunca falló no la cierra el servicio de Google:
    le falta enviarse."""
    return bool(fallas) and max(max(fallas) + DIA, ahora) >= _cierre()


@dataclass(frozen=True)
class Llevado:
    """Lo que la carpeta dice de cada clave. Sin nada: no se envió ninguna."""

    respuestas: Mapping[str, Grabacion] = field(default_factory=dict)
    #: Lo que tardó Google en cada una (respuesta, falla o 429).
    latencias: Mapping[str, float] = field(default_factory=dict)
    #: Las horas de cada falla rápida, por clave: también las de las que después contestaron.
    fallas: Mapping[str, Sequence[float]] = field(default_factory=dict)
    #: Las que el producto habría cortado por tiempo (90 s o más), con respuesta o sin ella (P1).
    cortadas: frozenset[str] = frozenset()
    #: Las que Google no contestó, solo con fallas rápidas, y ya no se repiten.
    sin_servicio: frozenset[str] = frozenset()
    #: Un envío que un corte o un rechazo dejó sin recoger: puede tener respuestas que todavía no
    #: están en `respuestas`.
    a_medias: bool = False
    #: Cuántas peticiones salieron después del último día.
    despues_del_cierre: int = 0

    @property
    def cerradas(self) -> frozenset[str]:
        """Las que no se vuelven a enviar aunque no tengan respuesta."""
        return self.cortadas | self.sin_servicio


def leer_lo_llevado(carpeta: Path, ahora: float) -> Llevado:
    respuestas = respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))
    latencias = latencias_de_google(carpeta)
    por_tiempo = cortadas(latencias)
    fallas = fallas_rapidas(carpeta)
    return Llevado(
        respuestas=respuestas,
        latencias=latencias,
        fallas=fallas,
        cortadas=por_tiempo,
        sin_servicio=frozenset(
            clave
            for clave, horas in fallas.items()
            if clave not in respuestas and clave not in por_tiempo and ya_no_se_repite(horas, ahora)
        ),
        a_medias=bool(Diario(carpeta / "diario.jsonl").vivos()),
        despues_del_cierre=enviadas_desde(carpeta, _cierre()),
    )
