"""UC‑02: revalorar un presupuesto guardado con una lista de precios nueva (Sesión I1).

`actualizar_precios` cose las piezas que ya existen sin tocar ninguna: carga el presupuesto
anterior (`cargar_presupuesto`) con sus pendientes, reconstruye sus APU con la lista nueva
(`Catalogo.composicion`), vuelve a elaborar con **las mismas cantidades y los mismos parámetros
de costo** (`elaborar`, que audita siempre) y guarda la versión nueva (`guardar_presupuesto`).
Ninguna composición se edita: lo único que cambia es la lista de precios que la valora.

Además persiste las dos tablas del histórico de UC‑02: `CambioPrecio` (qué insumo cambió y cuánto,
en `core.catalog.precios`) e `IncidenciaCambio` (qué le hizo ese cambio al precio unitario de cada
partida del presupuesto). Ese registro es el que alimentará al módulo predictivo de la Sesión I6.

Con un detector de atípicos (`detectar_atipicos`, UC‑07 paso 5; expediente C6.5), los cambios de
la lista nueva que se apartan del histórico de variaciones entran al informe de la versión nueva
como hallazgos `CODIGO_ATIPICO`. El detector llega como argumento: `core/` no importa `ml/`.

El `Comparativo` es la salida para el usuario: una fila por renglón con su precio unitario antes y
después, y la incidencia de cada partida en la variación del total. Sus celdas son `Decimal`
—el `DataFrame` es de tipo `object`, nunca `float`— porque un comparativo de precios que redondea
al pasar por pandas deja de cuadrar con el presupuesto que compara (NORMAS.md §2.3).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from pandas import DataFrame
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import models

# `_buscar` y `_parametros_de` son ayudantes de `_modelo`, compartidos por el paquete: el contrato
# `Presupuesto` no lleva los `ParametrosCosto` (insuficiencia registrada en la bitácora de
# I0.5) y duplicar aquí su lectura de la fila sería repetir la única definición que existe.
from core.budget._modelo import _buscar, _parametros_de
from core.budget.curva import PeriodoPlan
from core.budget.instantanea import composiciones_revaloradas, partidas_por_insumo

# `_cargar_pendientes` es ayudante del módulo hermano: es la única lectura de los pendientes
# guardados (INV‑080), sin la reauditoría de `cargar_elaboracion`, que aquí no hace falta.
from core.budget.persistencia import (
    _cargar_externos,
    _cargar_pendientes,
    cargar_presupuesto,
    guardar_presupuesto,
)

# `_declarar_atipicos` es ayudante del módulo hermano: la única definición de cómo el informe
# atribuye un atípico, que comparte con la recarga de `persistencia.py`.
from core.budget.presupuesto import (
    CODIGO_ATIPICO,
    DetectorAtipicos,
    GeneradorPlan,
    ResultadoElaboracion,
    _declarar_atipicos,
    _declarar_externos,
    elaborar,
    exigir_composiciones,
)
from core.catalog import Catalogo
from core.catalog.origen import cotizaciones_activas, crear_lista_de_proyecto, lista_base
from core.catalog.precios import cambios_precio, registrar_cambios, variacion_relativa
from core.contracts.presupuesto import PartidaPresupuestada, Presupuesto
from core.contracts.verificacion import Hallazgo, ReglaVerificacion, Severidad
from core.verification import REGLAS
from core.verification.texto import formatear_decimal

__all__ = ["COLUMNAS_COMPARATIVO", "Comparativo", "actualizar_precios", "descartar_version"]

#: Columnas del comparativo, en el orden en que se presentan.
COLUMNAS_COMPARATIVO = (
    "codigo_partida",
    "descripcion",
    "cantidad",
    "pu_anterior",
    "pu_nuevo",
    "variacion_pct",
    "total_anterior",
    "total_nuevo",
    "incidencia_pct",
)

CERO = Decimal(0)
CIEN = Decimal(100)


# `eq=False`: comparar dos `Comparativo` compararía sus `DataFrame`, cuyo `==` devuelve otro
# `DataFrame` en vez de un booleano. La igualdad no significa nada aquí; el dato sí.
@dataclass(frozen=True, slots=True, eq=False)
class Comparativo:
    """Informe comparativo entre la versión anterior de un presupuesto y la nueva (RF‑13).

    `tabla` trae una fila por renglón con las columnas de `COLUMNAS_COMPARATIVO`:

    - `variacion_pct`: cuánto varió el precio unitario de esa partida, en porcentaje;
    - `incidencia_pct`: cuánto aportó esa partida a la variación del presupuesto, en porcentaje
      sobre el total anterior. Las incidencias suman la variación porcentual del total, porque el
      precio unitario es una función afín de los precios de los insumos.

    `insumos_afectados` es cuántos insumos cambiaron de precio entre la lista anterior y la nueva
    (`core.catalog.precios.insumos_afectados`, ya persistidos por `registrar_cambios`), **hayan o
    no** afectado a este presupuesto en particular: un cambio en un insumo que no participa de
    ninguna partida de este presupuesto deja `variacion` en cero sin que el cambio deje de ser
    real. Quien confirma la transacción decide con este campo, no con `variacion` (hallazgo de la
    ronda de corrección 1: `variacion == 0` no distingue «nada cambió» de «cambió algo que no
    afecta a este presupuesto»).
    """

    tabla: DataFrame
    total_anterior: Decimal
    total_nuevo: Decimal
    insumos_afectados: int

    @property
    def variacion(self) -> Decimal:
        """Variación absoluta del total, en la moneda del presupuesto."""
        return self.total_nuevo - self.total_anterior

    @property
    def variacion_pct(self) -> Decimal:
        """Variación del total en porcentaje."""
        return _porcentaje(self.variacion, self.total_anterior)


def actualizar_precios(
    session: Session,
    proyecto_nombre: str,
    codigo_presupuesto: str,
    lista_nueva: models.ListaPrecios,
    codigo_nuevo: str,
    plan: Sequence[PeriodoPlan] | GeneradorPlan | None = None,
    detectar_atipicos: DetectorAtipicos | None = None,
    reglas: Sequence[ReglaVerificacion] = REGLAS,
    usuario: str | None = None,
) -> tuple[ResultadoElaboracion, Comparativo]:
    """Revalora un presupuesto con `lista_nueva` y lo guarda como versión `codigo_nuevo`.

    Devuelve la elaboración nueva —presupuesto e informe de auditoría, que se genera siempre
    (principio 7 de NORMAS.md §2)— y el comparativo contra la versión anterior, que sigue intacta
    y reconstruyéndose con su propia lista.

    El presupuesto nuevo se fecha en la vigencia de `lista_nueva`, que es cuando pasan a valer esos
    precios, y conserva la moneda y los cuatro parámetros de costo del anterior: lo único que se
    mueve son los precios. `plan` es el plan de trabajo ya escrito o una función que lo calcula
    sobre el presupuesto valorado (`plan=plan_secuencial`), como en `elaborar`. Sin `plan` no
    lleva curva, y R2 y R7 lo declaran no aplicable como INFO.

    Exige composición para todo renglón del presupuesto anterior antes de elaborar y de guardar
    (`exigir_composiciones`): revalorar no puede dejar renglones pendientes en silencio (INV‑013).
    Los ítems que el anterior ya tenía pendientes (UC‑01 3a) se arrastran: siguen pendientes, el
    informe nuevo los declara y la versión nueva los guarda (INV‑080, D4 = A). El comparativo
    recorre solo los renglones valorados, que son los mismos en las dos versiones.

    No confirma la transacción: como `guardar_presupuesto`, la deja abierta para que el llamador
    acepte la versión nueva o la descarte (UC‑02, flujo 7a). Quien confirma decide mirando
    `Comparativo.insumos_afectados`, no `Comparativo.variacion`: si ningún insumo cambió de precio,
    el presupuesto nuevo es idéntico al anterior y no hay nada que guardar (flujo 3a). Si sí
    cambiaron insumos pero ninguno participa de este presupuesto, `variacion` también da cero,
    pero el cambio es real y su historial (`CambioPrecio`, `IncidenciaCambio`) debe quedar
    registrado igual.

    `detectar_atipicos` (UC‑07, paso 5) recibe el histórico completo de variaciones
    `{id del CambioPrecio: variación}`, ya con los cambios de esta lista, y devuelve las marcas
    atípicas (`ml.anomaly.precios_atipicos` tiene esa forma). De las marcas se toman solo las de
    los cambios de **esta** lista que tocan alguna partida del presupuesto; cada una entra al
    informe de la versión nueva como un hallazgo `CODIGO_ATIPICO` de severidad ADVERTENCIA, que se
    guarda con él. Sin detector (`None`), el informe es la auditoría de siempre. Por eso el
    historial se registra **antes** de guardar la versión nueva: `registrar_cambios` es
    idempotente y solo hace `flush`.
    """
    reglas = tuple(reglas)
    modelo = _buscar(session, proyecto_nombre, codigo_presupuesto)
    if lista_nueva.moneda != modelo.moneda:
        raise ValueError(
            f"la version {codigo_presupuesto} esta en {modelo.moneda} y la lista "
            f"{lista_nueva.nombre!r} en {lista_nueva.moneda}: una version solo se revalora con "
            "una lista de su moneda (RF-65)"
        )
    parametros = _parametros_de(modelo)
    # SF‑E7: el historial compara listas base; una cotización activa de la versión (lista de
    # proyecto) prevalece sobre la lista nueva: se repone sobre ella en otra lista de proyecto.
    lista_anterior = lista_base(session, modelo.lista_precios)
    catalogo = Catalogo(session)
    lista_aplicada = crear_lista_de_proyecto(
        session,
        modelo.proyecto,
        lista_nueva,
        cotizaciones_activas(session, modelo.lista_precios),
        f"{lista_nueva.nombre} + cotizaciones de {modelo.proyecto.nombre} ({codigo_nuevo})",
    )

    anterior = cargar_presupuesto(session, proyecto_nombre, codigo_presupuesto, catalogo)
    items = [partida.item for partida in anterior.partidas]
    # SF‑E6: las líneas son las de la instantánea de la versión (con los precios de la lista
    # nueva); solo una partida sin instantánea se reconstruye del catálogo.
    composiciones = composiciones_revaloradas(
        session,
        modelo,
        catalogo,
        lista_aplicada,
        list(dict.fromkeys(item.codigo_partida for item in items)),
    )
    exigir_composiciones(items, composiciones)
    # SF‑E8: el reparto que se le pasa (escrito o calculado) es el que se guarda con la versión;
    # inferirlo de la curva pierde las partidas repartidas en varios períodos.
    reparto = _CapturaPlan(plan)
    nuevo = elaborar(
        [*items, *_cargar_pendientes(session, modelo)],
        composiciones,
        parametros,
        codigo=codigo_nuevo,
        fecha=lista_nueva.fecha_vigencia,
        moneda=anterior.moneda,
        plan=reparto.para_elaborar(),
        reglas=reglas,
    )
    # SF‑E1: los hallazgos de reglas externas de la versión anterior (p. ej. los de la hoja de
    # espacio) siguen valiendo con los precios nuevos y se arrastran; los atípicos no: son de la
    # lista anterior y los de esta los declara el detector.
    externos = _cargar_externos(session, modelo, reglas, sin=(CODIGO_ATIPICO,))
    nuevo = replace(nuevo, informe=_declarar_externos(nuevo.informe, externos))
    cambios = registrar_cambios(session, lista_anterior, lista_nueva)
    if detectar_atipicos is not None:
        atipicos = _hallazgos_atipicos(
            session, cambios, nuevo.presupuesto, detectar_atipicos, modelo.id
        )
        nuevo = replace(nuevo, informe=_declarar_atipicos(nuevo.informe, atipicos))
    guardar_presupuesto(
        session,
        nuevo.presupuesto,
        nuevo.informe,
        proyecto=modelo.proyecto,
        lista=lista_aplicada,
        parametros=parametros,
        pendientes=nuevo.pendientes,
        plan=reparto.guardable(),
        version_origen=modelo,
        motivo="revaloracion",
        usuario=usuario,
    )

    _registrar_incidencias(session, cambios, anterior, nuevo.presupuesto, modelo.id)
    return nuevo, _comparar(anterior, nuevo.presupuesto, len(cambios))


class _CapturaPlan:
    """Recuerda el reparto con el que se elaboró la versión nueva, sea el plan ya escrito o el
    que calcula un `GeneradorPlan` sobre el presupuesto valorado (SF‑E8)."""

    def __init__(self, plan: Sequence[PeriodoPlan] | GeneradorPlan | None) -> None:
        self._plan = plan
        self._calculado: Sequence[PeriodoPlan] | None = None

    def para_elaborar(self) -> Sequence[PeriodoPlan] | GeneradorPlan | None:
        if not callable(self._plan):
            return self._plan
        generador = self._plan

        def capturar(presupuesto: Presupuesto) -> Sequence[PeriodoPlan]:
            self._calculado = generador(presupuesto)
            return self._calculado

        return capturar

    def guardable(self) -> Sequence[PeriodoPlan] | None:
        return self._calculado if callable(self._plan) else self._plan


def descartar_version(
    session: Session, proyecto_nombre: str, codigo_presupuesto: str, fecha: date
) -> models.DescarteVersion:
    """UC‑02, flujo 7a: marca como descartada la última versión guardada del proyecto.

    La versión sigue guardada y cargándose como documento, y el historial de cambios que la
    produjo (`CambioPrecio`, `IncidenciaCambio`) se conserva (`docs/ERS.md:170`). Solo se descarta
    el último presupuesto guardado del proyecto (el de mayor `id`), si el proyecto tiene al menos
    otro anterior, y una sola vez; en otro caso, `ValueError`. Así el primer presupuesto del
    proyecto nunca se descarta. Límite (expediente C3.2): el esquema no guarda de qué presupuesto
    salió una versión, así que la función no distingue una versión revalorada de un segundo
    presupuesto elaborado aparte en el mismo proyecto; quien la llama (la página de actualización)
    solo la ofrece para la versión que acaba de guardar `actualizar_precios`. No confirma la
    transacción: como `actualizar_precios`, la confirma el llamador.
    """
    modelo = _buscar(session, proyecto_nombre, codigo_presupuesto)
    versiones = session.scalars(
        select(models.Presupuesto.id)
        .where(models.Presupuesto.proyecto_id == modelo.proyecto_id)
        .order_by(models.Presupuesto.id)
    ).all()
    if len(versiones) < 2 or modelo.id != versiones[-1]:
        raise ValueError(
            f"solo se descarta la ultima version revalorada del proyecto {proyecto_nombre!r}, "
            f"y {codigo_presupuesto!r} no lo es"
        )
    if session.get(models.DescarteVersion, modelo.id) is not None:
        raise ValueError(f"la version {codigo_presupuesto!r} ya esta descartada")
    marca = models.DescarteVersion(presupuesto_id=modelo.id, fecha=fecha)
    session.add(marca)
    session.flush()
    return marca


# ---------------------------------------------------------------------------------------------
# Precios atípicos de la lista nueva (UC‑07, paso 5)
# ---------------------------------------------------------------------------------------------


def _hallazgos_atipicos(
    session: Session,
    cambios: Sequence[models.CambioPrecio],
    nuevo: Presupuesto,
    detectar: DetectorAtipicos,
    version_id: int,
) -> list[Hallazgo]:
    """Un hallazgo `CODIGO_ATIPICO` por cambio de esta lista que el detector marca y que toca
    alguna partida del presupuesto; las marcas de otros cambios del histórico no son de él."""
    if not cambios:
        return []
    historico = {str(cambio.id): cambio.variacion for cambio in cambios_precio(session)}
    de_esta_lista = {str(cambio.id): cambio for cambio in cambios}
    marcas = [marca for marca in detectar(historico) if marca.id in de_esta_lista]
    if not marcas:
        return []
    codigos = list(dict.fromkeys(partida.item.codigo_partida for partida in nuevo.partidas))
    partidas = partidas_por_insumo(
        session, version_id, [de_esta_lista[marca.id].insumo_id for marca in marcas], codigos
    )
    hallazgos: list[Hallazgo] = []
    for marca in marcas:
        cambio = de_esta_lista[marca.id]
        usan = partidas.get(cambio.insumo_id, ())
        if not usan:
            continue
        hallazgos.append(
            Hallazgo(
                regla=CODIGO_ATIPICO,
                severidad=Severidad.ADVERTENCIA,
                descripcion=(
                    f"el precio de {cambio.insumo.descripcion} paso de "
                    f"{formatear_decimal(cambio.precio_anterior)} a "
                    f"{formatear_decimal(cambio.precio_nuevo)} "
                    f"({cambio.variacion * CIEN:+.2f} %): se aparta del historico de variaciones "
                    f"de precio (detector de atipicos, puntaje {marca.puntaje:.3f}; RF-29)"
                ),
                origen_ids=tuple(partida.codigo for partida in usan),
                valor_observado=cambio.variacion,
            )
        )
    return hallazgos


# ---------------------------------------------------------------------------------------------
# Incidencia de cada cambio en las partidas del presupuesto
# ---------------------------------------------------------------------------------------------


def _registrar_incidencias(
    session: Session,
    cambios: Sequence[models.CambioPrecio],
    anterior: Presupuesto,
    nuevo: Presupuesto,
    version_id: int,
) -> list[models.IncidenciaCambio]:
    """Una `IncidenciaCambio` por cada par (cambio de precio, partida del presupuesto que lo usa).

    Los dos precios unitarios son los de la partida con la lista anterior y con la nueva, tal como
    define docs/modelo_datos.md §2.2. Cuando varios insumos suben en la misma partida, cada cambio
    registra ese mismo par: repartir el efecto entre ellos exigiría una columna que la entidad no
    tiene, y el reparto ya está en el comparativo.

    Idempotente, como `registrar_cambios`: si esos cambios ya tienen su incidencia registrada,
    devuelve la existente en vez de duplicarla. Repetir UC‑02 con el mismo par de listas es
    normal (el usuario descarta la versión nueva y vuelve a intentarlo) y la tabla que alimentará
    el módulo predictivo de I6 no puede llenarse de filas repetidas.
    """
    if not cambios:
        return []

    registradas = list(
        session.scalars(
            select(models.IncidenciaCambio)
            .where(models.IncidenciaCambio.cambio_id.in_([cambio.id for cambio in cambios]))
            .order_by(models.IncidenciaCambio.id)
        )
    )
    if registradas:
        return registradas

    precios_anteriores = _precio_unitario_por_partida(anterior)
    precios_nuevos = _precio_unitario_por_partida(nuevo)
    partidas = partidas_por_insumo(
        session, version_id, [cambio.insumo_id for cambio in cambios], list(precios_anteriores)
    )

    incidencias = [
        models.IncidenciaCambio(
            cambio_id=cambio.id,
            partida_id=partida.id,
            precio_unitario_anterior=precios_anteriores[partida.codigo],
            precio_unitario_nuevo=precios_nuevos[partida.codigo],
            variacion=variacion_relativa(
                precios_anteriores[partida.codigo], precios_nuevos[partida.codigo]
            ),
        )
        for cambio in cambios
        for partida in partidas.get(cambio.insumo_id, ())
    ]
    session.add_all(incidencias)
    session.flush()
    return incidencias


def _precio_unitario_por_partida(presupuesto: Presupuesto) -> dict[str, Decimal]:
    """Precio unitario de cada código de partida del presupuesto.

    Dos renglones del mismo código comparten APU y, por tanto, precio unitario: el diccionario los
    colapsa sin perder información.
    """
    return {
        partida.item.codigo_partida: partida.resultado.precio_unitario
        for partida in presupuesto.partidas
    }


# ---------------------------------------------------------------------------------------------
# Comparativo
# ---------------------------------------------------------------------------------------------


def _comparar(anterior: Presupuesto, nuevo: Presupuesto, insumos_afectados: int) -> Comparativo:
    """Arma la tabla renglón por renglón. Los dos presupuestos tienen los mismos ítems y orden."""
    total_anterior = anterior.total
    filas = [
        _fila(uno, otro, total_anterior)
        for uno, otro in zip(anterior.partidas, nuevo.partidas, strict=True)
    ]
    return Comparativo(
        tabla=DataFrame(filas, columns=list(COLUMNAS_COMPARATIVO)),
        total_anterior=total_anterior,
        total_nuevo=nuevo.total,
        insumos_afectados=insumos_afectados,
    )


def _fila(
    anterior: PartidaPresupuestada, nuevo: PartidaPresupuestada, total_anterior: Decimal
) -> dict[str, object]:
    if anterior.item.codigo_partida != nuevo.item.codigo_partida:
        raise ValueError(
            "los presupuestos comparados no tienen los mismos renglones: "
            f"{anterior.item.codigo_partida} frente a {nuevo.item.codigo_partida}"
        )
    return {
        "codigo_partida": anterior.item.codigo_partida,
        "descripcion": anterior.item.descripcion,
        "cantidad": anterior.item.cantidad,
        "pu_anterior": anterior.resultado.precio_unitario,
        "pu_nuevo": nuevo.resultado.precio_unitario,
        "variacion_pct": _porcentaje(
            nuevo.resultado.precio_unitario - anterior.resultado.precio_unitario,
            anterior.resultado.precio_unitario,
        ),
        "total_anterior": anterior.total,
        "total_nuevo": nuevo.total,
        "incidencia_pct": _porcentaje(nuevo.total - anterior.total, total_anterior),
    }


def _porcentaje(variacion: Decimal, base: Decimal) -> Decimal:
    """La variación como porcentaje de la base. Una base nula no varía: no hay de qué."""
    return variacion / base * CIEN if base else CERO
