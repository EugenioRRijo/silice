"""Los parámetros del borrador, el plan de ejecución y el punto de equilibrio de la Hoja.

`ajustar_plan` deja el plan con exactamente las partidas del borrador; `plan_como_filas` y
`plan_desde_filas` son la matriz partida por período del editor.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

from aplicacion.composicion import ComposicionInvalida, texto_de_celda
from aplicacion.errores import HojaInvalida
from aplicacion.hoja.items import items_elaborados
from aplicacion.hoja.modelo import Borrador, _numero, cifra_de_celda, texto_editable
from aplicacion.plan_rendimientos import PlanDemasiadoLargo, plan_que_cabe
from core.budget import EstadoEquilibrio, PuntoEquilibrio
from core.budget.curva import FORMATO_PERIODO
from core.contracts import ParametrosCosto
from core.contracts.presupuesto import Presupuesto
from core.verification.informe import DECIMALES_PRESENTACION
from core.verification.texto import formatear_decimal

if TYPE_CHECKING:
    from core.budget import PeriodoPlan


def filas_de_curva(presupuesto: Presupuesto) -> list[dict[str, str]]:
    """La curva de inversion como texto: `periodo` (sin los codigos de partida), `monto`,
    `acumulado` y `porcentaje` acumulado, a dos decimales."""
    filas = []
    for punto in presupuesto.curva:
        porcion = punto.acumulado / presupuesto.total * 100 if presupuesto.total else Decimal(0)
        filas.append(
            {
                "periodo": _CODIGOS_AL_FINAL.sub("", punto.periodo),
                "monto": formatear_decimal(punto.monto, DECIMALES_PRESENTACION),
                "acumulado": formatear_decimal(punto.acumulado, DECIMALES_PRESENTACION),
                "porcentaje": formatear_decimal(porcion, DECIMALES_PRESENTACION),
            }
        )
    return filas


# --- parametros ---------------------------------------------------------------------------------

#: Los campos de `ParametrosCosto` que la pestana Parametros edita (no se agregan nuevos).
CAMPOS_PARAMETROS = ("fcas", "bono_alimentacion", "administracion", "utilidad")


def parametros_desde_texto(textos: Mapping[str, str]) -> ParametrosCosto:
    """Los `ParametrosCosto` que escriben los cuadros de texto; `HojaInvalida` dice el campo."""
    try:
        return ParametrosCosto(
            **{c: cifra_de_celda(textos.get(c, ""), c) for c in CAMPOS_PARAMETROS}
        )
    except (ComposicionInvalida, ValueError) as error:
        raise HojaInvalida(f"parametros: {error}") from error


# --- plan ---------------------------------------------------------------------------------------


def ajustar_plan(plan: Sequence[PeriodoPlan], codigos: Iterable[str]) -> list[PeriodoPlan]:
    """El plan con exactamente las partidas `codigos`: conserva el reparto de las que ya estaban,
    quita las que ya no estan (y los periodos que quedan vacios) y agrega un periodo de cierre
    por cada partida nueva, ejecutada al 100 %.

    Asi editar el espacio (agregar o quitar una partida) no rompe la curva con `PlanInvalido`.
    """
    codigos = list(dict.fromkeys(codigos))
    presentes = set(codigos)
    periodos: list[PeriodoPlan] = []
    for etiqueta, reparto in plan:
        filtrado = tuple((c, f) for c, f in reparto if c in presentes)
        if filtrado or not reparto:
            periodos.append((etiqueta, filtrado))
    cubiertos = {c for _, reparto in periodos for c, _ in reparto}
    siguiente = len(plan)
    for codigo in codigos:
        if codigo not in cubiertos:
            siguiente += 1
            periodos.append((FORMATO_PERIODO.format(n=siguiente), ((codigo, Decimal(1)),)))
    return periodos


def con_plan_por_rendimientos(borrador: Borrador) -> Borrador:
    """El borrador con el plan desde los rendimientos (Tarea 21): la duracion de cada partida es
    su cantidad entre el rendimiento de su APU, una cuadrilla, encadenadas en el orden del
    presupuesto. El que se propone al guardar la primera version (decision 4 del plan, choque 10).

    Va en la primera unidad que cabe en la matriz, dias, semanas o meses
    (`aplicacion.plan_rendimientos.plan_que_cabe`, D-2 de la prueba de punta a punta del
    2026-11-13), como la ruta del producto (`aplicacion.hoja_guardado`); si ni en meses cabe,
    `HojaInvalida` con la salida."""
    try:
        plan, _, _ = plan_que_cabe(items_elaborados(borrador), borrador.composiciones)
    except PlanDemasiadoLargo as error:
        raise HojaInvalida(str(error)) from None
    return replace(borrador, plan=tuple(plan))


def plan_como_filas(
    plan: Sequence[PeriodoPlan], codigos: Sequence[str]
) -> tuple[list[str], list[dict[str, str]]]:
    """La matriz del plan para el editor: una fila por partida y una columna por periodo.

    Devuelve las etiquetas de los periodos (unicas: si dos coinciden, la segunda lleva ` (2)`) y
    las filas `{"partida": codigo, etiqueta: fraccion}` con la fraccion como texto.
    """
    etiquetas: list[str] = []
    for etiqueta, _ in plan:
        candidata, n = etiqueta, 1
        while candidata in etiquetas:
            n += 1
            candidata = f"{etiqueta} ({n})"
        etiquetas.append(candidata)
    filas = []
    for codigo in codigos:
        fila = {"partida": codigo}
        for etiqueta, (_, reparto) in zip(etiquetas, plan, strict=True):
            fila[etiqueta] = _numero(sum((f for c, f in reparto if c == codigo), Decimal(0)))
        filas.append(fila)
    return etiquetas, filas


def plan_desde_filas(
    filas: Sequence[Mapping[str, object]], etiquetas: Sequence[str]
) -> list[PeriodoPlan]:
    """El plan que describe la matriz del editor, o `HojaInvalida`: cada periodo lleva su propia
    etiqueta (L5), cada partida debe sumar exactamente 1 y ninguna fraccion puede ser negativa. Una
    celda vacia es 0."""
    repetida = next((e for i, e in enumerate(etiquetas) if e in etiquetas[:i]), None)
    if repetida is not None:
        raise HojaInvalida(
            f"plan: el período «{repetida}» está repetido: cada período lleva su propia etiqueta"
        )
    reparto: dict[str, list[tuple[str, Decimal]]] = {etiqueta: [] for etiqueta in etiquetas}
    for fila in filas:
        codigo = texto_de_celda(fila, "partida")
        if not codigo:
            continue
        suma = Decimal(0)
        for etiqueta in etiquetas:
            texto = texto_de_celda(fila, etiqueta) or "0"
            try:
                fraccion = cifra_de_celda(texto, etiqueta)
            except ComposicionInvalida as error:
                raise HojaInvalida(f"plan, partida {codigo}: {error}") from error
            if fraccion < 0:
                raise HojaInvalida(
                    f"plan, partida {codigo}: la fracción de {etiqueta} no puede ser negativa"
                )
            suma += fraccion
            if fraccion > 0:
                reparto[etiqueta].append((codigo, fraccion))
        if suma != Decimal(1):
            raise HojaInvalida(
                f"plan, partida {codigo}: las fracciones suman {texto_editable(suma)} y deben "
                "sumar exactamente 1; repártala entre los períodos hasta completar 1"
            )
    return [(etiqueta, tuple(reparto[etiqueta])) for etiqueta in etiquetas]


# --- punto de equilibrio ------------------------------------------------------------------------

_CODIGOS_AL_FINAL = re.compile(r"\s*\[[^\[\]]*\]\s*$")


def texto_equilibrio(pe: PuntoEquilibrio) -> str:
    """La salida declarada de cada caso del punto de equilibrio (spec §9.4), en una frase."""
    if pe.estado is EstadoEquilibrio.NO_APLICABLE:
        return "El presupuesto no tiene ventas: el punto de equilibrio no aplica."
    if pe.estado is EstadoEquilibrio.NO_EXISTE:
        return (
            "No existe punto de equilibrio: el margen de contribución no es positivo "
            "(los costos directos igualan o superan las ventas)."
        )
    if pe.estado is EstadoEquilibrio.NO_SE_ALCANZA:
        punto = formatear_decimal(pe.punto, DECIMALES_PRESENTACION)
        venta = formatear_decimal(pe.venta, DECIMALES_PRESENTACION)
        return f"El punto de equilibrio ({punto}) no se alcanza dentro del contrato ({venta})."
    if pe.periodo is None or pe.fraccion_periodo is None:
        return "Sin curva de inversión: el punto de equilibrio no se ubica en el plan."
    periodo = _CODIGOS_AL_FINAL.sub("", pe.periodo)
    avance = formatear_decimal(pe.fraccion_periodo * 100, 0)
    return f"Se alcanza en {periodo}, al {avance} % de ese período."


def plan_efectivo(borrador: Borrador) -> tuple[PeriodoPlan, ...] | None:
    """El plan del borrador ajustado a las partidas que se valoran (el que se guarda)."""
    if borrador.plan is None:
        return None
    valoradas = [
        i.codigo_partida
        for i in items_elaborados(borrador)
        if i.codigo_partida in borrador.composiciones
    ]
    return tuple(ajustar_plan(borrador.plan, valoradas))
