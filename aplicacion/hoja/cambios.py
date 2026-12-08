"""Qué cambió el borrador respecto de la versión abierta: `cambios_entre` (RF-53).

Sin cambios no hay nada que guardar (FR-4); cada cambio es una celda (`CambioEditado`) que
`guardar_version` registra con su fuente y su responsable.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from difflib import SequenceMatcher
from typing import TYPE_CHECKING

from adapters.espacio import Espacio
from aplicacion.hoja.espacio import COLUMNAS, _pares_a_texto, filas_desde_espacio
from aplicacion.hoja.items import claves_de_items, items_sin_escribir
from aplicacion.hoja.modelo import Borrador, _numero
from aplicacion.hoja.plan import CAMPOS_PARAMETROS, plan_efectivo
from core.budget import CambioEditado
from core.contracts import ComposicionAPU, ParametrosCosto

if TYPE_CHECKING:
    from core.budget import PeriodoPlan


# --- cambios entre dos borradores ---------------------------------------------------------------

_TABLAS_ESP = {
    "origenes": "esp_origenes",
    "ambientes": "esp_ambientes",
    "fuentes": "esp_fuentes",
    "puntos": "esp_puntos",
    "tramos": "esp_tramos",
}


_LLAVES = {
    "origenes": ("id",),
    "ambientes": ("id",),
    "fuentes": ("id",),
    "puntos": ("id",),
    "tramos": ("recorrido_id", "orden"),
}


def _clave_de_fila(tabla: str, fila: Mapping[str, str]) -> str:
    return _TABLAS_ESP[tabla] + ":" + "#".join(fila[c] for c in _LLAVES[tabla])


def _resumen_de_fila(fila: Mapping[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in fila.items() if v)


def _cambios_de_metraje(base: Espacio, actual: Espacio) -> list[CambioEditado]:
    antes, despues = filas_desde_espacio(base), filas_desde_espacio(actual)
    cambios: list[CambioEditado] = []
    for tabla in COLUMNAS:
        previas = {_clave_de_fila(tabla, f): f for f in antes[tabla]}
        nuevas = {_clave_de_fila(tabla, f): f for f in despues[tabla]}
        for clave in [*previas, *(k for k in nuevas if k not in previas)]:
            if clave not in nuevas:
                resumen = _resumen_de_fila(previas[clave])
                cambios.append(CambioEditado("metraje", clave, "fila", resumen, ""))
            elif clave not in previas:
                resumen = _resumen_de_fila(nuevas[clave])
                cambios.append(CambioEditado("metraje", clave, "fila", "", resumen))
            else:
                cambios += [
                    CambioEditado(
                        "metraje", clave, columna, previas[clave][columna], nuevas[clave][columna]
                    )
                    for columna in COLUMNAS[tabla]
                    if previas[clave][columna] != nuevas[clave][columna]
                ]
    return cambios


#: Una linea de un APU para comparar: `(descripcion, cantidad, precio)`.
_Linea = tuple[str, Decimal, Decimal]


def _lineas(composicion: ComposicionAPU) -> list[tuple[str, list[_Linea]]]:
    """Las lineas de un APU por rubro, `(tipo, [(descripcion, cantidad, precio), ...])`:
    materiales, equipos y mano de obra, en ese orden."""
    return [
        ("material", [(m.descripcion, m.cantidad, m.precio) for m in composicion.materiales]),
        ("equipo", [(e.descripcion, e.cantidad, e.precio) for e in composicion.equipos]),
        ("mano_obra", [(o.descripcion, o.cantidad, o.sueldo) for o in composicion.mano_obra]),
    ]


def _cambios_de_linea(codigo: str, antes: _Linea, despues: _Linea) -> list[CambioEditado]:
    """Lo que cambio de una linea que sigue en el APU: insumo, cantidad y precio, con la clave
    `{partida}|{descripcion de antes}`."""
    (d0, c0, p0), (d1, c1, p1) = antes, despues
    clave = f"{codigo}|{d0}"
    cambios = []
    if d0 != d1:
        cambios.append(CambioEditado("apu", clave, "insumo", d0, d1))
    if c0 != c1:
        cambios.append(CambioEditado("apu", clave, "cantidad", _numero(c0), _numero(c1)))
    if p0 != p1:
        cambios.append(CambioEditado("apu", clave, "precio", _numero(p0), _numero(p1)))
    return cambios


def _cambios_de_rubro(
    codigo: str, tipo: str, antes: Sequence[_Linea], despues: Sequence[_Linea]
) -> list[CambioEditado]:
    """Los cambios de un rubro del APU (Tarea 26). Las lineas se alinean primero enteras
    (descripcion, cantidad y precio: dos homonimas se desempatan asi) y, en lo que no coincide, por
    su descripcion (`SequenceMatcher`): una que sale es una `baja` y una que entra un `alta`, con la
    clave `{partida}|{tipo}|{n}` (n, su posicion desde 1 en el rubro de antes o de despues); las
    que siguen, o cambian de insumo en su lugar (`cambiar_insumo`), dicen su insumo, cantidad y
    precio como siempre. Antes se emparejaban por posicion (`zip(strict=False)`) y la de mas se
    perdia."""
    cambios: list[CambioEditado] = []
    enteras = SequenceMatcher(None, list(antes), list(despues), autojunk=False)
    for operacion, a1, a2, b1, b2 in enteras.get_opcodes():
        if operacion != "equal":
            cambios.extend(_cambios_de_tramo(codigo, tipo, antes, despues, (a1, a2), (b1, b2)))
    return cambios


def _cambios_de_tramo(
    codigo: str,
    tipo: str,
    antes: Sequence[_Linea],
    despues: Sequence[_Linea],
    de_antes: tuple[int, int],
    de_despues: tuple[int, int],
) -> list[CambioEditado]:
    """Los cambios de un tramo que no coincide entero, alineado por la descripcion de sus lineas
    (las posiciones de la clave son las del rubro completo)."""
    (a1, a2), (b1, b2) = de_antes, de_despues
    cambios: list[CambioEditado] = []
    alineacion = SequenceMatcher(
        None, [d for d, _, _ in antes[a1:a2]], [d for d, _, _ in despues[b1:b2]], autojunk=False
    )
    for _, x1, x2, y1, y2 in alineacion.get_opcodes():
        i1, i2, j1, j2 = a1 + x1, a1 + x2, b1 + y1, b1 + y2
        pares = min(i2 - i1, j2 - j1)
        for k in range(pares):
            cambios.extend(_cambios_de_linea(codigo, antes[i1 + k], despues[j1 + k]))
        cambios.extend(
            CambioEditado("apu", f"{codigo}|{tipo}|{i + 1}", "baja", antes[i][0], "")
            for i in range(i1 + pares, i2)
        )
        cambios.extend(
            CambioEditado("apu", f"{codigo}|{tipo}|{j + 1}", "alta", "", despues[j][0])
            for j in range(j1 + pares, j2)
        )
    return cambios


def _cambios_de_apu(
    base: Mapping[str, ComposicionAPU], actual: Mapping[str, ComposicionAPU]
) -> list[CambioEditado]:
    cambios: list[CambioEditado] = []
    for codigo, despues in actual.items():
        if codigo not in base:  # partida nueva traida del catalogo: no es una celda editada
            continue
        antes = base[codigo]
        if antes.rendimiento != despues.rendimiento:
            cambios.append(
                CambioEditado(
                    "apu",
                    codigo,
                    "rendimiento",
                    _numero(antes.rendimiento),
                    _numero(despues.rendimiento),
                )
            )
        for (tipo, de_antes), (_, de_despues) in zip(_lineas(antes), _lineas(despues), strict=True):
            cambios.extend(_cambios_de_rubro(codigo, tipo, de_antes, de_despues))
    return cambios


def _cambios_de_parametros(base: ParametrosCosto, actual: ParametrosCosto) -> list[CambioEditado]:
    return [
        CambioEditado(
            "parametro", campo, "valor", str(getattr(base, campo)), str(getattr(actual, campo))
        )
        for campo in CAMPOS_PARAMETROS
        if getattr(base, campo) != getattr(actual, campo)
    ]


def _celdas_del_plan(plan: Sequence[PeriodoPlan] | None) -> dict[tuple[str, str], Decimal]:
    celdas: dict[tuple[str, str], Decimal] = {}
    for etiqueta, reparto in plan or ():
        for codigo, fraccion in reparto:
            celdas[(codigo, etiqueta)] = celdas.get((codigo, etiqueta), Decimal(0)) + fraccion
    return celdas


def _cambios_de_plan(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    plan_base = plan_efectivo(base)
    antes, despues = _celdas_del_plan(plan_base), _celdas_del_plan(plan_efectivo(actual))
    vacio = "" if plan_base is None else "0"
    orden = [*antes, *(k for k in despues if k not in antes)]
    return [
        CambioEditado(
            "plan",
            codigo,
            etiqueta,
            _numero(antes[(codigo, etiqueta)]) if (codigo, etiqueta) in antes else vacio,
            _numero(despues[(codigo, etiqueta)]) if (codigo, etiqueta) in despues else "0",
        )
        for codigo, etiqueta in orden
        if antes.get((codigo, etiqueta)) != despues.get((codigo, etiqueta))
    ]


def _cambios_de_cantidades(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    """Las cantidades que cambiaron y, despues, los renglones de la version (no del espacio) que
    se quitaron (`baja`, con su cantidad antes) o se agregaron (`alta`, con su cantidad despues).

    Cambia la cantidad de una clave escrita a mano o de un renglon de la version que esta antes y
    despues con otra cantidad efectiva (al quitar el primero de dos repetidos, «X|o#2» pasa a ser
    «X|o»). Un renglon que entra o sale no lleva ademas cambio de cantidad."""

    def efectivas(b: Borrador) -> tuple[dict[str, Decimal], list[str]]:
        sin = items_sin_escribir(b)
        claves = claves_de_items(sin)
        cantidades = {
            clave: b.cantidades.get(clave, item.cantidad)
            for clave, item in zip(claves, sin, strict=True)
        }
        return cantidades, claves[: len(b.items_base)]

    (antes, propias_antes), (despues, propias_despues) = efectivas(base), efectivas(actual)
    claves = list(dict.fromkeys([*base.cantidades, *actual.cantidades, *propias_antes]))
    return [
        *(
            CambioEditado(
                "cantidad", clave, "cantidad", _numero(antes[clave]), _numero(despues[clave])
            )
            for clave in claves
            if clave in antes and clave in despues and antes[clave] != despues[clave]
        ),
        *(
            CambioEditado("cantidad", clave, "baja", _numero(antes[clave]), "")
            for clave in propias_antes
            if clave not in despues
        ),
        *(
            CambioEditado("cantidad", clave, "alta", "", _numero(despues[clave]))
            for clave in propias_despues
            if clave not in antes
        ),
    ]


def _especificaciones_propias(b: Borrador) -> dict[str, Mapping[str, str]]:
    """Las especificaciones de cada renglon de la version (no del espacio), por su clave."""
    sin = items_sin_escribir(b)
    claves = claves_de_items(sin)[: len(b.items_base)]
    return {clave: item.especificaciones for clave, item in zip(claves, sin, strict=False)}


def _cambios_de_especificaciones(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    """Los renglones de la version que estan antes y despues con otras especificaciones (p. ej. la
    directiva `_frente`, ola 2 del 2026-11-13): un cambio por renglon, objeto `cantidad` (el
    renglon), campo `especificaciones` y los pares `clave=valor` ordenados."""
    antes, despues = _especificaciones_propias(base), _especificaciones_propias(actual)
    return [
        CambioEditado(
            "cantidad",
            clave,
            "especificaciones",
            _pares_a_texto(sorted(antes[clave].items())),
            _pares_a_texto(sorted(despues[clave].items())),
        )
        for clave in antes
        if clave in despues and dict(antes[clave]) != dict(despues[clave])
    ]


def cambios_entre(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    """Las celdas que cambiaron del borrador abierto (`base`) al vigente (`actual`), una por celda,
    en el orden metraje, APU, cantidad, especificaciones del renglon, parametro y plan (§9.3).

    Cada `CambioEditado` lleva objeto, clave de fila, campo y los dos valores como texto. Lo
    arma la hoja, que conoce las claves `esp_*`: `core` no las interpreta. Sin cambios, lista
    vacia (y guardar no hace nada: FR-4).
    """
    return [
        *_cambios_de_metraje(base.espacio, actual.espacio),
        *_cambios_de_apu(base.composiciones, actual.composiciones),
        *_cambios_de_cantidades(base, actual),
        *_cambios_de_especificaciones(base, actual),
        *_cambios_de_parametros(base.parametros, actual.parametros),
        *_cambios_de_plan(base, actual),
    ]
