"""La edición del APU en la copia de la versión (DA-SF-7) y las tablas calculadas de la pantalla."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select

from aplicacion.composicion import ComposicionInvalida, filas_desde_composicion, texto_de_celda
from aplicacion.errores import HojaInvalida
from aplicacion.estilo import porcentaje
from aplicacion.hoja.items import claves_de_items
from aplicacion.hoja.modelo import (
    TEXTO_OK,
    EstadoFila,
    ResultadoHoja,
    _numero,
    cifra_de_celda,
    texto_numero,
)
from aplicacion.hoja.versiones import _modelo
from aplicacion.plural import plural
from core import models
from core.contracts import ComposicionAPU, ParametrosCosto
from core.contracts.apu import ResultadoAPU
from core.verification.informe import DECIMALES_PRESENTACION
from core.verification.texto import formatear_decimal, normalizar_texto

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


# --- edicion del APU en la copia de la version (DA-SF-7) -----------------------------------------


def filas_de_apu(
    composicion: ComposicionAPU,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Las tres tablas de texto de un APU (materiales, equipos, mano de obra) para el editor.

    Solo la `cantidad` de cada linea y el rendimiento se editan en la hoja: el resto de las
    columnas son del insumo (su precio sale de la lista de la version, pestana Precios)."""
    return filas_desde_composicion(composicion)


def filtrar_partidas(
    codigos: Sequence[str], descripciones: Mapping[str, str], texto: str
) -> list[str]:
    """Los codigos cuyo codigo o descripcion contienen `texto`, sin acentos ni mayusculas
    (PLAN_SILICE_UI, tarea 6). Sin texto, todos; el orden de `codigos` se conserva."""
    buscado = normalizar_texto(texto).strip()
    if not buscado:
        return list(codigos)
    return [
        c
        for c in codigos
        if buscado in normalizar_texto(c) or buscado in normalizar_texto(descripciones.get(c, ""))
    ]


def filas_de_cierre(
    r: ResultadoAPU, parametros: ParametrosCosto, moneda: str
) -> list[dict[str, str]]:
    """El cierre de una partida, del costo directo al precio unitario, con la misma cascada de
    `core.costing.motor.calcular_apu` (montos por unidad de partida)."""

    def monto(valor: Decimal) -> str:
        return f"{formatear_decimal(valor, DECIMALES_PRESENTACION)} {moneda}"

    return [
        {"Concepto": "Materiales", "Monto": monto(r.materiales), "Nota": "completos"},
        {"Concepto": "Equipos", "Monto": monto(r.equipos), "Nota": "entre el rendimiento"},
        {
            "Concepto": "Mano de obra",
            "Monto": monto(r.mano_obra),
            "Nota": (
                f"FCAS {texto_numero(parametros.fcas)} y bono "
                f"{texto_numero(parametros.bono_alimentacion)}, entre el rendimiento"
            ),
        },
        {"Concepto": "= Costo directo", "Monto": monto(r.costo_directo), "Nota": ""},
        {
            "Concepto": "+ Administración",
            "Monto": monto(r.con_administracion - r.costo_directo),
            "Nota": f"{porcentaje(parametros.administracion)} del costo directo",
        },
        {"Concepto": "= Con administración", "Monto": monto(r.con_administracion), "Nota": ""},
        {
            "Concepto": "+ Utilidad",
            "Monto": monto(r.precio_unitario - r.con_administracion),
            "Nota": f"{porcentaje(parametros.utilidad)} en cascada",
        },
        {"Concepto": "= Precio unitario", "Monto": monto(r.precio_unitario), "Nota": ""},
    ]


def _cantidades_de_tabla(
    filas: Sequence[Mapping[str, object]], grupo: str, esperadas: int
) -> list[Decimal]:
    if len(filas) != esperadas:
        raise HojaInvalida(
            f"{grupo}: la tabla tiene {plural(len(filas), 'línea', 'líneas')} y el APU "
            f"{esperadas}; en la hoja solo se edita la cantidad de cada línea (para agregar o "
            "quitar una, use Componer)"
        )
    cantidades = []
    for numero, fila in enumerate(filas, start=1):
        donde = f"{grupo}, fila {numero}"
        try:
            valor = cifra_de_celda(texto_de_celda(fila, "cantidad"), f"{donde}: cantidad")
        except ComposicionInvalida as error:
            raise HojaInvalida(str(error)) from error
        if valor < 0:
            raise HojaInvalida(f"{donde}: la cantidad no puede ser negativa")
        cantidades.append(valor)
    return cantidades


def composicion_con_cantidades(
    base: ComposicionAPU,
    materiales: Sequence[Mapping[str, object]],
    equipos: Sequence[Mapping[str, object]],
    mano_obra: Sequence[Mapping[str, object]],
    rendimiento: str,
) -> ComposicionAPU:
    """El APU `base` con las cantidades de linea de las tres tablas y el rendimiento escritos.

    Solo cambian la cantidad de cada linea y el rendimiento; descripcion, unidad, precio y
    depreciacion son los de `base`. `HojaInvalida` dice la tabla, la fila y el campo.
    """
    cant_m = _cantidades_de_tabla(materiales, "materiales", len(base.materiales))
    cant_e = _cantidades_de_tabla(equipos, "equipos", len(base.equipos))
    cant_o = _cantidades_de_tabla(mano_obra, "mano de obra", len(base.mano_obra))
    try:
        valor = cifra_de_celda(rendimiento, "rendimiento")
        return replace(
            base,
            rendimiento=valor,
            materiales=tuple(
                replace(linea, cantidad=c) for linea, c in zip(base.materiales, cant_m, strict=True)
            ),
            equipos=tuple(
                replace(linea, cantidad=c) for linea, c in zip(base.equipos, cant_e, strict=True)
            ),
            mano_obra=tuple(
                replace(linea, cantidad=c) for linea, c in zip(base.mano_obra, cant_o, strict=True)
            ),
        )
    except (ComposicionInvalida, ValueError) as error:
        raise HojaInvalida(str(error)) from error


@dataclass(frozen=True, slots=True)
class FilaInsumo:
    """Un insumo del catalogo con el precio que tiene en la lista de la version."""

    codigo: str
    descripcion: str
    unidad: str
    precio: Decimal


#: Los tres tipos de linea de un APU, como los llama el catalogo.
TIPOS_DE_LINEA = ("material", "equipo", "mano_obra")


def insumos_candidatos(
    sesion: Session, proyecto: str, codigo: str, tipo: str, texto: str, limite: int = 20
) -> list[FilaInsumo]:
    """Los insumos de `tipo` cuya descripcion contiene `texto` y que la lista de la version
    valora, con ese precio: los que se pueden elegir para una linea de un APU (spec §9.2).

    Ordenados por descripcion; a lo sumo `limite`. Sin `texto`, los primeros.
    """
    lista = _modelo(sesion, proyecto, codigo).lista_precios
    consulta = (
        select(models.Insumo, models.PrecioInsumo.precio)
        .join(models.PrecioInsumo, models.PrecioInsumo.insumo_id == models.Insumo.id)
        .where(models.PrecioInsumo.lista_id == lista.id, models.Insumo.tipo == tipo)
        .order_by(models.Insumo.descripcion, models.Insumo.id)
        .limit(limite)
    )
    if texto.strip():
        consulta = consulta.where(models.Insumo.descripcion.ilike(f"%{texto.strip()}%"))
    return [
        FilaInsumo(insumo.codigo, insumo.descripcion, insumo.unidad or "", precio)
        for insumo, precio in sesion.execute(consulta)
    ]


def cambiar_insumo(
    composicion: ComposicionAPU, tipo: str, indice: int, insumo: FilaInsumo
) -> ComposicionAPU:
    """El APU con la linea `indice` (desde 0) del grupo `tipo` apuntando a otro insumo: toma su
    descripcion, su unidad y su precio; conserva la cantidad (y la depreciacion de un equipo)."""
    if tipo not in TIPOS_DE_LINEA:
        raise HojaInvalida(f"tipo de línea {tipo!r} desconocido; se espera uno de {TIPOS_DE_LINEA}")
    grupo = {
        "material": composicion.materiales,
        "equipo": composicion.equipos,
        "mano_obra": composicion.mano_obra,
    }[tipo]
    if not 0 <= indice < len(grupo):
        raise HojaInvalida(
            f"la línea {indice + 1} no existe: el grupo {tipo} tiene "
            f"{plural(len(grupo), 'línea', 'líneas')}"
        )
    linea = grupo[indice]
    if tipo == "material":
        nueva = replace(
            linea, descripcion=insumo.descripcion, unidad=insumo.unidad, precio=insumo.precio
        )
    elif tipo == "equipo":
        nueva = replace(linea, descripcion=insumo.descripcion, precio=insumo.precio)
    else:
        nueva = replace(linea, descripcion=insumo.descripcion, sueldo=insumo.precio)
    cambiado = (*grupo[:indice], nueva, *grupo[indice + 1 :])
    campo = {"material": "materiales", "equipo": "equipos", "mano_obra": "mano_obra"}[tipo]
    try:
        return replace(composicion, **{campo: cambiado})
    except ValueError as error:
        raise HojaInvalida(str(error)) from error


# --- tablas calculadas de la pantalla -----------------------------------------------------------


def filas_del_presupuesto(resultado: ResultadoHoja) -> list[dict[str, str]]:
    """Una fila por renglon del presupuesto, como texto: `clave`, `partida`, `descripcion`,
    `unidad`, `cantidad` (exacta), `pu`, `total` (a dos decimales) y `estado`.

    Una partida sin APU (pendiente) sale sin `pu` ni `total`. Las columnas `pu`, `total` y
    `estado` son calculadas: la pantalla las pinta aparte de la `cantidad`, que es la editable.
    """
    valorados = resultado.elaboracion.presupuesto.partidas
    por_clave = dict(zip(claves_de_items([p.item for p in valorados]), valorados, strict=True))
    filas = []
    for clave, item in zip(claves_de_items(resultado.todos), resultado.todos, strict=True):
        renglon = por_clave.get(clave)
        estado = resultado.estado_items.get(clave, EstadoFila(None, TEXTO_OK))
        filas.append(
            {
                "clave": clave,
                "partida": item.codigo_partida,
                "descripcion": item.descripcion,
                "unidad": item.unidad,
                "cantidad": _numero(item.cantidad),
                "pu": ""
                if renglon is None
                else formatear_decimal(renglon.resultado.precio_unitario, DECIMALES_PRESENTACION),
                "total": ""
                if renglon is None
                else formatear_decimal(renglon.total, DECIMALES_PRESENTACION),
                "estado": estado.texto,
            }
        )
    return filas
