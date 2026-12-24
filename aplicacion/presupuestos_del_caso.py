"""Los presupuestos del caso por la API (UC-01, UC-02, UC-05 y UC-08): lo que las rutas de
presupuestos (`api/rutas/presupuestos.py`, `presupuestos_ayudas.py` y `presupuestos_escenarios.py`)
pedian al nucleo por su cuenta (lote 8 de validacion, 2026-12-09). Las rutas solo traducen HTTP:
validan el cuerpo, buscan el presupuesto pedido (su 409 de ambiguedad es de HTTP) y presentan;
aqui se abre `Catalogo`, se elabora, se guarda, se importa, se revalora y se generan escenarios.

El orden de las validaciones no cambia: lo que la ruta leia de la peticion entre dos llamadas al
nucleo (los parametros de costo despues de las composiciones; los parametros de cada escenario
junto a su escenario) se sigue leyendo en la ruta, entre dos llamadas de aqui.

Los tipos que devuelven estos casos de uso (`Presupuesto`, `Escenario`, `Comparativo`,
`ResultadoElaboracion`) se nombran en las rutas solo bajo `TYPE_CHECKING`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from aplicacion import actualizacion as aplicacion_actualizacion
from aplicacion import elaboracion as aplicacion_elaboracion
from core.budget import (
    actualizar_precios,
    cargar_elaboracion,
    cargar_presupuesto,
    comparar_escenarios,
    comparar_por_partida,
    crear_proyecto,
    elaborar,
    exportar_excel,
    generar_escenario,
    guardar_presupuesto,
    hallazgos_externos,
    importar_presupuesto,
    leer_presupuesto_tabular,
    plan_secuencial,
)
from core.budget.importacion import SUFIJOS_IMPORTABLES
from core.budget.instantanea import composiciones_de_presupuesto
from core.catalog import Catalogo, CatalogoIncompleto

if TYPE_CHECKING:
    from pathlib import Path

    from pandas import DataFrame
    from sqlalchemy.orm import Session

    from core import models
    from core.budget import (
        Comparativo,
        Escenario,
        GeneradorPlan,
        PeriodoPlan,
        ResultadoElaboracion,
    )
    from core.contracts import ComposicionAPU, Dominio, Hallazgo, ItemComputo, ParametrosCosto
    from core.contracts.presupuesto import Presupuesto
    from core.verification.informe import InformeAuditoria

__all__ = [
    "BaseDeEscenarios",
    "ElaboracionPreparada",
    "RendimientosPorDeclarar",
    "SinCambiosDePrecio",
    "actualizar_con_lista",
    "base_de_escenarios",
    "comparar_con_la_base",
    "crear_obra_de_presupuestos",
    "elaborar_sin_guardar",
    "elaborar_y_guardar",
    "escenario_sobre_la_base",
    "exigir_importable",
    "exportar_a_excel",
    "importar_de_tercero",
    "preparar_elaboracion",
    "presupuestos_reconstruidos",
    "presupuesto_guardado",
    "tabla_de_escenarios",
]


class RendimientosPorDeclarar(Exception):  # noqa: N818 (identificadores en español, NORMAS §3)
    """UC-01, flujo 3b (INV-088): al catalogo le falta un rendimiento estimado vigente y el
    historico propone uno por partida (`por_declarar`). La ruta responde 409 con las propuestas.
    Si falta otra cosa (un precio de la lista vigente), sube el `CatalogoIncompleto` de siempre."""

    def __init__(self, por_declarar: Sequence[aplicacion_elaboracion.RendimientoPorDeclarar]):
        super().__init__("sin rendimiento estimado vigente")
        self.por_declarar = tuple(por_declarar)


class SinCambiosDePrecio(Exception):  # noqa: N818
    """UC-02, flujo 3a: ningun insumo cambio de precio entre la lista anterior y la nueva; no hay
    nada que confirmar y no se confirma nada."""


def _por_declarar_o_relanzar(sesion: Session, items: Sequence[ItemComputo], fecha: date) -> None:
    """Dentro de un `except CatalogoIncompleto`: `RendimientosPorDeclarar` si lo que falta son
    rendimientos estimados; si no, nada (quien llama relanza el `CatalogoIncompleto`)."""
    por_declarar = aplicacion_elaboracion.rendimientos_por_declarar(sesion, items, fecha)
    if por_declarar:
        raise RendimientosPorDeclarar(por_declarar)


def crear_obra_de_presupuestos(
    sesion: Session, nombre: str, descripcion: str, dominio: Dominio | str
) -> models.Proyecto:
    """UC-01, paso 1 (INV-086): crea el proyecto y confirma. La validacion es de
    `core.budget.crear_proyecto`: un nombre vacio o repetido, o un dominio que no es de `Dominio`,
    es `ValueError` sin crear nada."""
    proyecto = crear_proyecto(sesion, nombre, descripcion, dominio)
    sesion.commit()
    return proyecto


@dataclass(frozen=True, slots=True)
class ElaboracionPreparada:
    """Las composiciones a la fecha de las partidas que existen y las partidas del catalogo
    (codigo -> descripcion), con el catalogo con que se leyeron."""

    catalogo: Catalogo
    descripciones: dict[str, str]
    composiciones: Mapping[str, ComposicionAPU]


def preparar_elaboracion(
    sesion: Session, items: Sequence[ItemComputo], fecha: date
) -> ElaboracionPreparada:
    """UC-01, flujo 3a (INV-072): solo se piden composiciones de las partidas que existen; las
    demas las deja pendientes `elaborar`, en vez de abortar con el `KeyError` del catalogo (404).
    Sin rendimiento estimado vigente, `RendimientosPorDeclarar`; si falta otra cosa,
    `CatalogoIncompleto`."""
    catalogo = Catalogo(sesion)
    descripciones = {partida.codigo: partida.descripcion for partida in catalogo.partidas()}
    codigos = dict.fromkeys(
        item.codigo_partida for item in items if item.codigo_partida in descripciones
    )
    try:
        composiciones = catalogo.composiciones(codigos, fecha=fecha)
    except CatalogoIncompleto:
        _por_declarar_o_relanzar(sesion, items, fecha)
        raise  # falta otra cosa (un precio de la lista vigente): el 409 de siempre
    return ElaboracionPreparada(catalogo, descripciones, composiciones)


def elaborar_y_guardar(
    sesion: Session,
    preparada: ElaboracionPreparada,
    items: Sequence[ItemComputo],
    parametros: ParametrosCosto,
    *,
    codigo: str,
    fecha: date,
    moneda: str,
    plan: Sequence[PeriodoPlan] | None,
    proyecto: models.Proyecto,
    usuario: str,
) -> ResultadoElaboracion:
    """Elabora (UC-01), audita siempre (UC-05), guarda con la lista vigente a `fecha` y confirma.
    Sin `plan`, `plan_secuencial` (el valor por defecto, que deja la linea base como estaba)."""
    resultado = elaborar(
        items,
        preparada.composiciones,
        parametros,
        codigo,
        fecha,
        moneda,
        plan=plan_secuencial if plan is None else plan,
    )
    guardar_presupuesto(
        sesion,
        resultado.presupuesto,
        resultado.informe,
        proyecto=proyecto,
        lista=preparada.catalogo.lista_vigente(fecha),
        parametros=parametros,
        pendientes=resultado.pendientes,
        usuario=usuario,
    )
    sesion.commit()
    return resultado


def elaborar_sin_guardar(
    sesion: Session,
    items: Sequence[ItemComputo],
    *,
    codigo: str,
    fecha: date,
    moneda: str,
    plan: Sequence[PeriodoPlan] | GeneradorPlan,
    lista: models.ListaPrecios | None,
) -> tuple[ResultadoElaboracion, dict[str, str]]:
    """Elabora con `aplicacion.elaboracion.elaborar_desde_catalogo` sin guardar nada (lo piden
    `POST /presupuestos/calcular` y su Excel). Devuelve el resultado y las partidas del catalogo
    (codigo -> descripcion). Sin rendimiento estimado vigente, `RendimientosPorDeclarar`; si falta
    otra cosa (un precio, una unidad, la lista vigente), `CatalogoIncompleto`."""
    catalogo = Catalogo(sesion)
    try:
        resultado = aplicacion_elaboracion.elaborar_desde_catalogo(
            catalogo, items, codigo, fecha, moneda, plan, lista
        )
    except CatalogoIncompleto:
        _por_declarar_o_relanzar(sesion, items, fecha)
        raise
    descripciones = {partida.codigo: partida.descripcion for partida in catalogo.partidas()}
    return resultado, descripciones


def exigir_importable(ruta: Path) -> None:
    """Rechaza un archivo que no es importable (`core.budget.importacion.SUFIJOS_IMPORTABLES`) con
    el mensaje de `leer_presupuesto_tabular`, antes de leer nada."""
    if ruta.suffix.lower() not in SUFIJOS_IMPORTABLES:
        leer_presupuesto_tabular(ruta)  # rechaza el sufijo antes de leer nada


def importar_de_tercero(
    sesion: Session, ruta: Path, proyecto: models.Proyecto, *, usuario: str
) -> ResultadoElaboracion:
    """RF-24 y UC-05, pasos 1 y 2 (INV-076): importa, audita y guarda el presupuesto tabular de un
    tercero, sin confirmar (lo hace quien llama). Un `ValueError` del nucleo deshace todo y sube."""
    try:
        return importar_presupuesto(sesion, ruta, proyecto, usuario=usuario)
    except ValueError:  # ValueError del núcleo: requiere expediente
        sesion.rollback()
        raise


def presupuestos_reconstruidos(sesion: Session) -> list[tuple[Presupuesto, str]]:
    """Cada presupuesto guardado del caso, por codigo, reconstruido desde el catalogo, con el
    nombre de su obra (`GET /presupuestos`)."""
    catalogo = Catalogo(sesion)
    return [
        (
            cargar_presupuesto(sesion, modelo.proyecto.nombre, modelo.codigo, catalogo),
            modelo.proyecto.nombre,
        )
        for modelo in aplicacion_elaboracion.presupuestos_guardados(sesion)
    ]


def presupuesto_guardado(sesion: Session, proyecto: str, codigo: str) -> ResultadoElaboracion:
    """El presupuesto reconstruido desde el catalogo y su informe, recien evaluado. El informe es
    el del documento emitido (`cargar_elaboracion`): vuelve a declarar los items que quedaron
    pendientes al elaborar (UC-01 3a), asi que `/informe` y `/excel` no pueden declarar CUMPLE un
    presupuesto emitido NO CUMPLE (INV-080)."""
    return cargar_elaboracion(sesion, proyecto, codigo, Catalogo(sesion))


def exportar_a_excel(presupuesto: Presupuesto, informe: InformeAuditoria, ruta: Path) -> Path:
    """El presupuesto, su APU, su curva y su auditoria como libro de Excel en `ruta`.

    Puerto de `aplicacion/` hacia `core.budget.exportar_excel`: la ruta lo llama sin entrar al
    nucleo (lote 8 de validacion, 2026-12-09)."""
    return exportar_excel(presupuesto, informe, ruta)


def actualizar_con_lista(
    sesion: Session,
    proyecto: str,
    codigo: str,
    lista_nueva: models.ListaPrecios,
    codigo_nuevo: str,
    *,
    usuario: str,
) -> Comparativo:
    """UC-02: revalora el presupuesto con `lista_nueva`, guarda la version `codigo_nuevo` y
    confirma. Si ningun insumo cambio de precio, `SinCambiosDePrecio` sin confirmar (flujo 3a).

    UC-07, paso 5 (INV-099): pasa al nucleo el detector de precios atipicos
    (`aplicacion.actualizacion.detector_de_atipicos`)."""
    _nuevo, comparativo = actualizar_precios(
        sesion,
        proyecto,
        codigo,
        lista_nueva,
        codigo_nuevo,
        detectar_atipicos=aplicacion_actualizacion.detector_de_atipicos(),
        usuario=usuario,
    )
    if comparativo.insumos_afectados == 0:
        raise SinCambiosDePrecio
    sesion.commit()
    return comparativo


@dataclass(frozen=True, slots=True)
class BaseDeEscenarios:
    """El presupuesto base de los escenarios (UC-08): su elaboracion guardada, las composiciones
    de la instantanea de su version y los hallazgos de reglas externas que cada escenario vuelve a
    declarar."""

    elaboracion: ResultadoElaboracion
    composiciones: Mapping[str, ComposicionAPU]
    externos: tuple[Hallazgo, ...]


def base_de_escenarios(sesion: Session, proyecto: str, codigo: str) -> BaseDeEscenarios:
    """INV-083: el base se lee con `cargar_elaboracion`, no con `cargar_presupuesto`, porque el
    contrato `Presupuesto` no lleva los pendientes y `generar_escenario` solo recalcula los
    renglones valorados. SF3: las composiciones son las de la instantanea de la version (la hoja
    las edita ahi); los hallazgos de reglas externas (R8 a R10) se vuelven a declarar en cada
    escenario (SF-E1)."""
    catalogo = Catalogo(sesion)
    elaboracion = cargar_elaboracion(sesion, proyecto, codigo, catalogo)
    composiciones = composiciones_de_presupuesto(sesion, proyecto, codigo, catalogo)
    return BaseDeEscenarios(elaboracion, composiciones, hallazgos_externos(elaboracion.informe))


def escenario_sobre_la_base(
    base: BaseDeEscenarios,
    nombre: str,
    parametros: ParametrosCosto,
    precios: Mapping[str, Decimal],
) -> Escenario:
    """El base recalculado con `parametros` y los precios de ensayo, sin guardar nada (UC-08)."""
    return generar_escenario(
        nombre,
        base.elaboracion.presupuesto,
        base.composiciones,
        parametros,
        precios=precios,
        externos=base.externos,
    )


def comparar_con_la_base(base: Presupuesto, escenario: Escenario) -> Comparativo:
    """La variacion del escenario contra el base, por partida (UC-08).

    Puerto de `aplicacion/` hacia `core.budget.comparar_por_partida`: la ruta lo llama sin entrar
    al nucleo (lote 8 de validacion, 2026-12-09)."""
    return comparar_por_partida(base, escenario)


def tabla_de_escenarios(base: Presupuesto, escenarios: Sequence[Escenario]) -> DataFrame:
    """La tabla de RF-31: el base y una fila por escenario.

    Puerto de `aplicacion/` hacia `core.budget.comparar_escenarios`: la ruta lo llama sin entrar al
    nucleo (lote 8 de validacion, 2026-12-09)."""
    return comparar_escenarios(base, escenarios)
