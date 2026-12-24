"""El control de obra con el catálogo del caso (UC-19 y UC-20): lo que `api/rutas/control.py`
armaba con `Catalogo` por su cuenta (lote 8 de validación, 2026-12-09). La ruta solo traduce HTTP:
lee el reloj de la API y el corte pedido, y pasa ambos aquí.

Vive fuera de los seis módulos de la fachada `aplicacion.control`, cuya lista pública está
congelada (`tests/unit/test_arquitectura.py`), como `aplicacion/control_corte.py`. Llama a la
fachada por el módulo (`control.calcular_el_control`), no por el nombre importado: así las pruebas
que reemplazan una función de la fachada la siguen reemplazando aquí.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from aplicacion import control
from aplicacion.control_corte import ultimo_corte
from core.catalog import Catalogo

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.budget.control import ResultadoControl
    from core.budget.valor_ganado import PreciosDelCorte

__all__ = [
    "METODOS",
    "ControlAlCorte",
    "calcular_al_corte",
    "control_por_omision",
    "registrar_y_controlar_del_caso",
]

#: Cómo se nombran por fuera los métodos de precios del corte (S1; los declarados, MP-7).
METODOS = {
    "ninguno": control.METODO_NINGUNO,
    "comprobacion": control.METODO_COMPROBACION,
    "escalatoria": control.METODO_ESCALATORIA,
    "declarados": control.METODO_DECLARADOS,
}


@dataclass(frozen=True, slots=True)
class ControlAlCorte:
    """El control calculado y el catálogo con que se calculó: elegir una opción de recuperación
    (UC-20 5 y 6) vuelve a usar los dos."""

    catalogo: Catalogo
    resultado: ResultadoControl


def _precios(
    sesion: Session,
    proyecto: str,
    catalogo: Catalogo,
    elegido: Mapping[str, str],
    corte: date | None,
    dia: date,
) -> PreciosDelCorte | None:
    metodo = elegido["metodo"]
    if metodo not in METODOS:
        raise control.ControlInvalido(
            f"método de precios {metodo!r} desconocido; use " + ", ".join(METODOS)
        )
    precio = control.PrecioElegido(
        METODOS[metodo], elegido["version"], elegido["km"], elegido["r"], elegido["fuente"]
    )
    # La perspectiva es la de la línea base al corte (antes, «costo» fijo: con una línea base en
    # la perspectiva precio, el desvío comparaba costo directo con precio unitario).
    perspectiva = control.perspectiva_de_la_linea_base(sesion, proyecto, corte, hoy=dia)
    return control.precios_del_corte(sesion, proyecto, catalogo, precio, perspectiva, corte=corte)


def calcular_al_corte(
    sesion: Session,
    proyecto: str,
    corte: date | None,
    *,
    precios: Mapping[str, str],
    hoy: date,
) -> ControlAlCorte:
    """El control al `corte` con los precios elegidos (`precios`: `metodo`, `version`, `km`, `r`
    y `fuente`, como llegan). Sin corte elegido, el de la última valuación, nunca después de
    `hoy`: el mismo para los precios y para el cálculo (prueba en vivo del 2026-11-18). Un método
    desconocido es `ControlInvalido`."""
    catalogo = Catalogo(sesion)
    al_corte = corte or ultimo_corte(sesion, proyecto, hoy)
    del_corte = _precios(sesion, proyecto, catalogo, precios, al_corte, hoy)
    resultado = control.calcular_el_control(
        sesion, proyecto, catalogo, corte=al_corte, precios=del_corte, hoy=hoy
    )
    return ControlAlCorte(catalogo, resultado)


def control_por_omision(sesion: Session, proyecto: str, *, hoy: date) -> ResultadoControl:
    """El control al corte por defecto (la última valuación, nunca después de `hoy`), sin precios
    del corte: el de la lista de valuaciones."""
    return control.calcular_el_control(sesion, proyecto, Catalogo(sesion), hoy=hoy)


def registrar_y_controlar_del_caso(
    sesion: Session,
    proyecto: str,
    *,
    numero: str,
    desde: str,
    hasta: str,
    fecha: str,
    inspector: str,
    filas: Sequence[Mapping[str, object]],
    fuente: str,
    responsable: str,
    hoy: date,
) -> ResultadoControl:
    """`aplicacion.control.registrar_y_controlar` con el catálogo del caso (UC-19 4 y 5)."""
    return control.registrar_y_controlar(
        sesion,
        proyecto,
        Catalogo(sesion),
        numero=numero,
        desde=desde,
        hasta=hasta,
        fecha=fecha,
        inspector=inspector,
        filas=filas,
        fuente=fuente,
        responsable=responsable,
        hoy=hoy,
    )
