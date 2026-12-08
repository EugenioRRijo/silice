"""Los ítems que deriva el borrador, su clave estable y las cantidades escritas a mano.

Un presupuesto sin espacio (la clínica, TI-001) abre igual que antes de la hoja (FR-5): espacio
vacío, ningún ítem derivado, solo `items_base`. La hoja deriva agua, datos y electricidad (`TODAS`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from decimal import Decimal

from adapters.espacio import ESPECIALIDADES, Espacio, Especialidad, derivar
from adapters.espacio.reglas import CantidadEscrita
from aplicacion.composicion import ComposicionInvalida, texto_de_celda
from aplicacion.errores import HojaInvalida
from aplicacion.hoja.modelo import Borrador, _numero, cifra_de_celda
from core.contracts import ItemComputo
from core.contracts.item_computo import OrigenTipo

#: Las tres especialidades que deriva la hoja (agua, datos y electricidad), en este orden.
TODAS: tuple[str, ...] = ESPECIALIDADES


def items_del_borrador(
    espacio: Espacio, especialidad: str | Iterable[str] = Especialidad.AGUA.value
) -> list[ItemComputo]:
    """Los `ItemComputo` que deriva el borrador para una especialidad o para varias, en el orden
    pedido (`TODAS` pide las tres). Vacio si no hay espacio (FR-1)."""
    if isinstance(especialidad, str):
        return derivar(espacio, especialidad)
    return [item for una in especialidad for item in derivar(espacio, una)]


# --- items, claves y cantidades escritas a mano -------------------------------------------------


def claves_de_items(items: Sequence[ItemComputo]) -> list[str]:
    """La clave estable de cada item: `partida|origen_id`, con `#2`, `#3`... si se repite.

    Es la identidad con que se escribe una cantidad a mano y con que el Estado y el registro de
    cambios nombran un renglon del presupuesto.
    """
    vistas: dict[str, int] = {}
    claves: list[str] = []
    for item in items:
        base = f"{item.codigo_partida}|{item.origen_id}"
        veces = vistas.get(base, 0) + 1
        vistas[base] = veces
        claves.append(base if veces == 1 else f"{base}#{veces}")
    return claves


def _con_cantidades(
    items: Sequence[ItemComputo], cantidades: Mapping[str, Decimal]
) -> list[ItemComputo]:
    """Los items con las cantidades escritas aplicadas. Un item escrito a mano deja de ser de
    la regla que lo derivo y declara como regla su propio valor (`"9"`): R1 compara la cantidad
    con su regla (seria un falso ERROR) o, sin regla, advierte que es manual, y la marca de la
    cantidad escrita es de R8 (DA-SF-5), no de R1. Una clave sin item se ignora."""
    if not cantidades:
        return list(items)
    return [
        replace(
            item,
            cantidad=cantidades[clave],
            origen_tipo=OrigenTipo.MANUAL,
            regla=_numero(cantidades[clave]),
            parametros={},
        )
        if clave in cantidades and cantidades[clave] != item.cantidad
        else item
        for clave, item in zip(claves_de_items(items), items, strict=True)
    ]


def _cantidades_escritas(
    items: Sequence[ItemComputo], cantidades: Mapping[str, Decimal]
) -> list[CantidadEscrita]:
    return [
        CantidadEscrita(item.codigo_partida, item.origen_id, item.cantidad, cantidades[clave])
        for clave, item in zip(claves_de_items(items), items, strict=True)
        if clave in cantidades and cantidades[clave] != item.cantidad
    ]


def items_sin_escribir(borrador: Borrador) -> list[ItemComputo]:
    """Los items del borrador con la cantidad calculada o guardada (sin lo escrito a mano): el
    valor con que `cantidades_desde_filas` compara cada fila de la tabla del Presupuesto."""
    return [*borrador.items_base, *items_del_borrador(borrador.espacio, TODAS)]


def items_elaborados(borrador: Borrador) -> list[ItemComputo]:
    """Los items que se elaboran: los de la version que no vienen del espacio, los derivados del
    espacio y las cantidades escritas a mano ya aplicadas (DA-SF-5)."""
    return _con_cantidades(items_sin_escribir(borrador), borrador.cantidades)


def claves_propias(borrador: Borrador) -> list[str]:
    """Las claves de los renglones de la version que no vienen del espacio (`items_base`), en su
    orden: los que se quitan con «Quitar» y los unicos que llevan nota de medicion."""
    return claves_de_items(items_sin_escribir(borrador))[: len(borrador.items_base)]


def notas_propias(borrador: Borrador) -> dict[str, str]:
    """Las notas de medicion del borrador que son de un renglon propio (las que se guardan)."""
    propias = set(claves_propias(borrador))
    return {clave: nota for clave, nota in borrador.notas.items() if clave in propias}


def partidas_sin_composicion(borrador: Borrador) -> set[str]:
    """Los codigos de las partidas que se elaboran y todavia no tienen composicion en el
    borrador: las que `completar_composiciones` busca en el catalogo."""
    return {
        i.codigo_partida
        for i in items_elaborados(borrador)
        if i.codigo_partida not in borrador.composiciones
    }


def cantidades_escritas(borrador: Borrador) -> list[CantidadEscrita]:
    """Las cantidades que el borrador escribe a mano y difieren de la calculada o guardada."""
    return _cantidades_escritas(items_sin_escribir(borrador), borrador.cantidades)


def cantidades_desde_filas(
    filas: Sequence[Mapping[str, object]], items: Sequence[ItemComputo]
) -> dict[str, Decimal]:
    """Las cantidades escritas a mano que describe la tabla del Presupuesto, por clave de item.

    La tabla tiene la `clave` de cada item y su `cantidad` editable; solo cuentan las filas cuyo
    valor difiere del calculado (`items`, los de `items_sin_escribir`). `HojaInvalida` con la fila
    culpable si no es un numero no negativo.
    """
    por_clave = dict(zip(claves_de_items(items), items, strict=True))
    escritas: dict[str, Decimal] = {}
    for numero, fila in enumerate(filas, start=1):
        clave = texto_de_celda(fila, "clave")
        item = por_clave.get(clave)
        if item is None:
            continue
        donde = f"presupuesto, fila {numero} ({item.codigo_partida})"
        try:
            valor = cifra_de_celda(texto_de_celda(fila, "cantidad"), "cantidad")
        except ComposicionInvalida as error:
            raise HojaInvalida(f"{donde}: {error}") from error
        if valor < 0:
            raise HojaInvalida(
                f"{donde}: la cantidad no puede ser negativa; escriba cero o una cantidad positiva"
            )
        if valor != item.cantidad:
            escritas[clave] = valor
    return escritas
