"""Elaborar el borrador (RF-52): derivar, valorar, ajustar el plan y auditar.

`elaborar_borrador` audita con `REGLAS + reglas_espacio(espacio, cantidades_escritas)` y calcula el
punto de equilibrio y el Estado por fila (`estado_de_filas`, `estado_de_items`): es el recálculo de
RF-52 y lo que mide `scripts/medir_rnf11.py`. El experimento del asistente audita con
`elaborar_borrador` (`asistente/experimento/ejecucion.py`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from adapters.espacio import Espacio, Especialidad, cargar_espacio
from adapters.espacio.planos.geometria_plano import reglas_plano
from adapters.espacio.reglas import reglas_espacio
from aplicacion.hoja.estado import estado_de_filas, estado_de_items
from aplicacion.hoja.items import TODAS, _cantidades_escritas, _con_cantidades, items_del_borrador
from aplicacion.hoja.modelo import Borrador, ResultadoHoja
from aplicacion.hoja.plan import ajustar_plan
from core.budget import elaborar, plan_secuencial, punto_equilibrio
from core.budget.presupuesto import MONEDA_POR_DEFECTO
from core.catalog import Catalogo
from core.contracts import ComposicionAPU, ItemComputo, ParametrosCosto
from core.verification import REGLAS

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.budget import GeneradorPlan, PeriodoPlan
    from core.contracts.verificacion import ReglaVerificacion


# --- derivacion y elaboracion -------------------------------------------------------------------


def borrador_de_version(sesion: Session, version_id: int) -> Espacio:
    """El espacio guardado de una version; vacio si no tiene o si la base es anterior a la hoja.

    Lee y no escribe (FR-5): una clinica o TI-001 sin tablas `esp_*` abren con la hoja vacia.
    """
    return cargar_espacio(sesion, version_id)


def composiciones_del_catalogo(
    catalogo: Catalogo, items: Sequence[ItemComputo], fecha: date
) -> dict[str, ComposicionAPU]:
    """Las composiciones que el catalogo tiene para los codigos de `items`, a `fecha`.

    Un codigo sin partida no esta en el resultado: `elaborar` lo deja pendiente y el informe lo
    declara (UC-01 3a), igual que `ui.elaboracion.elaborar_desde_catalogo`.
    """
    existentes = {partida.codigo for partida in catalogo.partidas()}
    codigos = [c for c in dict.fromkeys(i.codigo_partida for i in items) if c in existentes]
    return catalogo.composiciones(codigos, fecha=fecha)


def elaborar_hoja(
    espacio: Espacio,
    composiciones: Mapping[str, ComposicionAPU],
    *,
    codigo: str,
    fecha: date,
    especialidad: str | Iterable[str] = Especialidad.AGUA.value,
    items_base: Sequence[ItemComputo] = (),
    parametros: ParametrosCosto | None = None,
    moneda: str = MONEDA_POR_DEFECTO,
    plan: Sequence[PeriodoPlan] | GeneradorPlan | None = plan_secuencial,
    cantidades: Mapping[str, Decimal] | None = None,
    reglas_extra: Sequence[ReglaVerificacion] = (),
) -> ResultadoHoja:
    """Deriva, elabora y audita el borrador: `REGLAS + reglas_espacio(espacio)`, siempre.

    `items_base` son los items de la version que no vienen del espacio (la clinica, TI-001, o las
    cantidades escritas a mano): se elaboran junto a los derivados. Con espacio vacio y sin
    `items_base` el presupuesto sale vacio y el Estado, `{}` (FR-1).

    `cantidades` son las cantidades escritas a mano por clave de item (DA-SF-5): el item deja de
    ser de regla y R8 lo marca. Un `plan` ya escrito se ajusta a las partidas valoradas
    (`ajustar_plan`); sin plan (`None`) no hay curva. El punto de equilibrio sale siempre.
    """
    parametros = parametros if parametros is not None else ParametrosCosto()
    derivados = items_del_borrador(espacio, especialidad)
    sin_escribir = [*items_base, *derivados]
    todos = _con_cantidades(sin_escribir, cantidades or {})
    escritas = _cantidades_escritas(sin_escribir, cantidades or {})
    if plan is not None and not callable(plan):
        valoradas = [i.codigo_partida for i in todos if i.codigo_partida in composiciones]
        plan = ajustar_plan(plan, valoradas)
    usado: list[tuple[PeriodoPlan, ...]] = []
    plan_final: Sequence[PeriodoPlan] | GeneradorPlan | None = plan
    if callable(plan):
        generador = plan

        def plan_capturado(presupuesto):
            reparto = tuple(generador(presupuesto))
            usado.append(reparto)
            return reparto

        plan_final = plan_capturado
    elaboracion = elaborar(
        todos,
        composiciones,
        parametros,
        codigo=codigo,
        fecha=fecha,
        moneda=moneda,
        plan=plan_final,
        reglas=(*REGLAS, *reglas_espacio(espacio, escritas), *reglas_plano(espacio), *reglas_extra),
    )
    if usado:
        efectivo: tuple[PeriodoPlan, ...] | None = usado[0]
    else:
        efectivo = None if plan_final is None else tuple(plan_final)
    return ResultadoHoja(
        items=derivados,
        elaboracion=elaboracion,
        estado=estado_de_filas(espacio, elaboracion.informe),
        equilibrio=punto_equilibrio(elaboracion.presupuesto, parametros),
        plan=efectivo,
        todos=todos,
        estado_items=estado_de_items(todos, elaboracion.informe),
    )


def elaborar_borrador(
    borrador: Borrador, codigo: str = "HOJA", especialidad: str | Iterable[str] = TODAS
) -> ResultadoHoja:
    """Elabora el borrador completo (RF-52): lo que cambia al aplicar una edicion, sin persistir.

    Es la unica via de la pantalla, de `guardar_version` y de `scripts/medir_rnf11.py`: deriva,
    valora con la copia de composiciones del borrador, ajusta el plan, audita con R1 a R10 y
    calcula el punto de equilibrio. `codigo` es el de la version que saldra si se guarda.
    """
    return elaborar_hoja(
        borrador.espacio,
        borrador.composiciones,
        codigo=codigo,
        fecha=borrador.fecha,
        especialidad=especialidad,
        items_base=borrador.items_base,
        parametros=borrador.parametros,
        moneda=borrador.moneda,
        plan=borrador.plan,
        cantidades=borrador.cantidades,
        reglas_extra=borrador.reglas_extra,
    )


def con_plan_secuencial(borrador: Borrador) -> Borrador:
    """El borrador con un plan secuencial: una partida por periodo, al 100 %, en el orden del
    presupuesto (`core.budget.plan_secuencial`). Para una version que no tiene plan."""
    presupuesto = elaborar_borrador(replace(borrador, plan=None)).elaboracion.presupuesto
    return replace(borrador, plan=tuple(plan_secuencial(presupuesto)))
