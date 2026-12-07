"""Abrir una versión guardada y leer su historial, en UNA sola `Session` (RF-53, RF-54).

`abrir_version` abre una versión como borrador; crea y registra su instantánea si no la tiene
(UC-15e); reaudita con R8 a R10 sobre la instantánea del espacio, que **reemplaza** los hallazgos
guardados de esas reglas (§8.4).

**Espacio de una versión que no crea la hoja.** Restaurar, cotizar y revalorar no copian filas
`esp_*`: `espacio_de_version` sube por `version_origen` hasta la primera versión con filas propias;
una versión de la hoja o elaborada de cero es el final de la cadena aunque su espacio quede vacío.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from adapters.espacio import Espacio, cargar_espacio
from adapters.espacio.planos.geometria_plano import reglas_plano
from adapters.espacio.reglas import CantidadEscrita, reglas_espacio
from aplicacion.errores import HojaInvalida
from aplicacion.hoja.items import (
    TODAS,
    claves_de_items,
    items_del_borrador,
    notas_propias,
    partidas_sin_composicion,
)
from aplicacion.hoja.modelo import Borrador
from aplicacion.parametros_de_costo import parametros_de_version
from aplicacion.tablas_medicion import notas_de_version
from aplicacion.vial import reglas_viales
from core import models
from core.budget import (
    ResultadoElaboracion,
    ResultadoInstantanea,
    TablaExportable,
    asegurar_instantanea,
    cargar_elaboracion,
    plan_de_version,
    tabla_trazabilidad,
    version_vigente,
)
from core.budget import registros_de_version as registros_de_version_core
from core.budget.instantanea import composiciones_de_version, instantanea_precios
from core.catalog import Catalogo, CatalogoIncompleto
from core.catalog.empresa import lista_de_referencia
from core.catalog.moneda import convertir as convertir_monto
from core.contracts import ComposicionAPU, ItemComputo
from core.verification import REGLAS
from core.verification.precios import reglas_precios

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.contracts.verificacion import ReglaVerificacion


# --- abrir una version guardada -----------------------------------------------------------------

#: Versiones que no copian filas `esp_*`: su espacio es el de su version de origen (spec §5.3).
MOTIVOS_QUE_HEREDAN_EL_ESPACIO = ("restauracion", "cotizacion", "revaloracion", "conversion")


@dataclass(frozen=True, slots=True)
class VersionAbierta:
    """Lo que `abrir_version` entrega: el borrador de partida y la version tal como se guardo.

    * `borrador`: la version como borrador editable (el espacio efectivo, la copia de sus
      composiciones, sus parametros y su plan, los items que no vienen del espacio y las
      cantidades escritas a mano). Es la base con que `cambios_entre` y `guardar_version`
      comparan lo editado.
    * `guardada`: la version recargada con su informe **reauditado** con R8 a R10 sobre la
      instantanea de su espacio (§8.4): reemplaza los hallazgos guardados de esas reglas.
    * `espacio_de`: el codigo de la version cuyas filas `esp_*` aportan el espacio (la misma, o
      la primera de su cadena de `version_origen`); `None` si ninguna tiene.
    * `instantanea`: lo que se congelo al abrir (UC-15e); `solo_lectura` es True si alguna
      partida no tiene composicion vigente: no se puede recalcular sin cambiar su precio.
    """

    proyecto: str
    codigo: str
    lista: str
    borrador: Borrador
    guardada: ResultadoElaboracion
    espacio_de: str | None
    instantanea: ResultadoInstantanea
    solo_lectura: bool = False


def _modelo(sesion: Session, proyecto: str, codigo: str) -> models.Presupuesto:
    modelo = sesion.scalars(
        select(models.Presupuesto)
        .join(models.Proyecto)
        .where(models.Proyecto.nombre == proyecto, models.Presupuesto.codigo == codigo)
    ).one_or_none()
    if modelo is None:
        raise HojaInvalida(
            f"La obra {proyecto!r} no tiene una versión {codigo!r}: elija una de la lista."
        )
    return modelo


def lista_de_version(sesion: Session, proyecto: str, codigo: str) -> models.ListaPrecios:
    """La lista de precios con que se valoro la version (la del proyecto si tiene cotizaciones)."""
    return _modelo(sesion, proyecto, codigo).lista_precios


def espacio_de_version(sesion: Session, modelo: models.Presupuesto) -> tuple[Espacio, str | None]:
    """El espacio de una version y el codigo de la version que lo aporta (spec §5.3).

    Una version con filas `esp_*` propias lo trae; una creada por restaurar, cotizar o revalorar
    (UC-02) no copia filas y hereda el de su `version_origen`, subiendo por la cadena hasta la
    primera que tenga filas propias. Una version de la hoja (edicion) o elaborada de cero es
    siempre la ultima de la cadena: su espacio, aunque haya quedado vacio, es suyo y no sube.
    """
    actual, visitadas = modelo, set()
    while True:
        propio = cargar_espacio(sesion, actual.id)
        if propio != Espacio():
            return propio, actual.codigo
        origen = sesion.get(models.VersionOrigen, actual.id)
        visitadas.add(actual.id)
        if (
            origen is None
            or origen.origen_id is None
            or origen.motivo not in MOTIVOS_QUE_HEREDAN_EL_ESPACIO
            or origen.origen_id in visitadas
        ):
            return Espacio(), None
        siguiente = sesion.get(models.Presupuesto, origen.origen_id)
        if siguiente is None:
            return Espacio(), None
        actual = siguiente


def _composiciones_de_la_version(
    sesion: Session, catalogo: Catalogo, modelo: models.Presupuesto
) -> tuple[dict[str, ComposicionAPU], bool]:
    """La copia de las composiciones de la version (instantanea y, solo donde falta, catalogo)
    y si alguna partida valorada quedo sin ellas."""
    composiciones = dict(composiciones_de_version(sesion, modelo))
    completa = True
    for codigo in dict.fromkeys(r.partida.codigo for r in modelo.partidas):
        if codigo in composiciones:
            continue
        try:
            composiciones[codigo] = catalogo.composicion(
                codigo, fecha=modelo.fecha, lista=modelo.lista_precios
            )
        except (KeyError, ValueError, CatalogoIncompleto):
            completa = False
    return composiciones, completa


def _clasificar(
    espacio: Espacio, guardados: Sequence[ItemComputo]
) -> tuple[tuple[ItemComputo, ...], dict[str, Decimal]]:
    """Los items guardados que no vienen del espacio y las cantidades escritas a mano.

    Un item guardado es del espacio si su clave (`partida|origen_id`) es la de uno que deriva el
    espacio; si ademas su cantidad difiere de la derivada, esa cantidad se escribio a mano.
    """
    derivados = items_del_borrador(espacio, TODAS)
    derivada = dict(zip(claves_de_items(derivados), derivados, strict=True))
    base: list[ItemComputo] = []
    escritas: dict[str, Decimal] = {}
    for clave, item in zip(claves_de_items(guardados), guardados, strict=True):
        calculado = derivada.get(clave)
        if calculado is None:
            base.append(item)
        elif item.cantidad != calculado.cantidad:
            escritas[clave] = item.cantidad
    return tuple(base), escritas


#: Quien responde por lo que la hoja registra al abrir una version sin que nadie lo diga. Solo con
#: el acceso apagado (transicion, RP8-4): con el acceso encendido manda la sesion (RF-82). Es el
#: UNICO lugar de `ui/` con este literal.
RESPONSABLE_POR_OMISION = "sistema"


def abrir_version(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo: str,
    *,
    responsable: str = RESPONSABLE_POR_OMISION,
    ahora: datetime | None = None,
    fecha_evaluacion: date | None = None,
) -> VersionAbierta:
    """Abre una version guardada como borrador editable (RF-52), sea de la hoja o no (FR-5).

    1. `asegurar_instantanea`: una version sin instantanea (clinica, TI-001, importadas) la
       crea desde el catalogo vigente si este todavia reproduce su precio, y lo **registra**
       (UC-15e). Es la unica escritura al abrir y se confirma aqui.
    2. Espacio por `espacio_de_version`; composiciones, parametros y plan de la version.
    3. Los items guardados se separan en los del espacio y los de la version, y las cantidades
       diferentes de la derivada son cantidades escritas a mano.
    4. La version se recarga con `REGLAS + reglas_espacio(espacio)`: R8 a R10 se recalculan
       sobre la instantanea del espacio y reemplazan las guardadas (§8.4).
    5. Con `fecha_evaluacion` (la pantalla pasa hoy, M §3.3), R11 y R12 se evaluan a esa fecha
       sobre la instantanea de precios de la version, **solo en memoria**: entran a la recarga y
       quedan en `borrador.reglas_extra`; ninguna fila guardada cambia (S1 §4.3). Si la version
       tiene tramos viales, VR1 a VR7 entran igual (siempre, con o sin fecha de evaluacion).

    `HojaInvalida` si la version no existe o ya no se puede reconstruir.
    """
    modelo = _modelo(sesion, proyecto, codigo)
    try:
        instantanea = asegurar_instantanea(
            sesion, proyecto, codigo, catalogo, responsable=responsable, ahora=ahora
        )
        sesion.commit()
        espacio, espacio_de = espacio_de_version(sesion, modelo)
        composiciones, completa = _composiciones_de_la_version(sesion, catalogo, modelo)
        emitida = cargar_elaboracion(sesion, proyecto, codigo, catalogo)
        guardados = [p.item for p in emitida.presupuesto.partidas] + list(emitida.pendientes)
        items_base, escritas = _clasificar(espacio, guardados)
        derivados = items_del_borrador(espacio, TODAS)
        derivada = dict(zip(claves_de_items(derivados), derivados, strict=True))
        cantidades = [
            CantidadEscrita(
                derivada[k].codigo_partida, derivada[k].origen_id, derivada[k].cantidad, v
            )
            for k, v in escritas.items()
        ]
        extra: tuple[ReglaVerificacion, ...] = ()
        if fecha_evaluacion is not None:
            extra = reglas_precios(
                instantanea_precios(sesion, modelo, lista_de_referencia(sesion), fecha_evaluacion)
            )
        # VR1 a VR7 (plan vial, Tarea 10): solo si la version tiene tramos (propios o heredados);
        # se evaluan en memoria, como R11 y R12. VR2 queda sin evaluar: la formula de trabajo sale
        # de una receta de la instalacion, que la Hoja no abre.
        extra = (*extra, *reglas_viales(sesion, modelo.id))
        guardada = cargar_elaboracion(
            sesion,
            proyecto,
            codigo,
            catalogo,
            reglas=(*REGLAS, *reglas_espacio(espacio, cantidades), *reglas_plano(espacio), *extra),
        )
    except (ValueError, CatalogoIncompleto, KeyError) as error:
        sesion.rollback()
        raise HojaInvalida(
            f"No se pudo abrir la versión {codigo!r} de la obra {proyecto!r}: {error}"
        ) from error
    plan = plan_de_version(sesion, modelo)
    borrador = Borrador(
        fecha=emitida.presupuesto.fecha,
        moneda=emitida.presupuesto.moneda,
        espacio=espacio,
        items_base=items_base,
        composiciones=composiciones,
        parametros=parametros_de_version(modelo),
        plan=None if plan is None else tuple((e, tuple(r)) for e, r in plan),
        cantidades=escritas,
        reglas_extra=extra,
    )
    # las notas de medicion de sus renglones propios (las de una clave que ya no esta, no)
    borrador = replace(
        borrador,
        notas=notas_propias(
            replace(borrador, notas=notas_de_version(sesion, modelo.proyecto_id, codigo))
        ),
    )
    return VersionAbierta(
        proyecto=proyecto,
        codigo=codigo,
        lista=modelo.lista_precios.nombre,
        borrador=borrador,
        guardada=guardada,
        espacio_de=espacio_de,
        instantanea=instantanea,
        solo_lectura=not completa,
    )


def completar_composiciones(
    catalogo: Catalogo, borrador: Borrador, lista: models.ListaPrecios | None = None
) -> Borrador:
    """El borrador con la composicion de cada partida nueva que el catalogo conoce.

    Editar el espacio puede derivar una partida que la version no tenia: su composicion sale del
    catalogo (con `lista`, o la vigente a la fecha del borrador) y pasa a ser parte de la copia
    de la version. Una partida sin composicion en el catalogo queda pendiente (UC-01 3a).
    """
    nuevas = partidas_sin_composicion(borrador)
    if not nuevas:
        return borrador
    existentes = {p.codigo for p in catalogo.partidas()}
    composiciones = dict(borrador.composiciones)
    for codigo in sorted(nuevas & existentes):
        try:
            composiciones[codigo] = catalogo.composicion(codigo, fecha=borrador.fecha, lista=lista)
        except (KeyError, ValueError, CatalogoIncompleto):
            continue
    return replace(borrador, composiciones=composiciones)


def composicion_convertida(
    composicion: ComposicionAPU, de: str, a: str, tasa: Decimal
) -> ComposicionAPU:
    """El APU con cada precio (material, equipo y sueldo) convertido de `de` a `a` con `tasa`, con
    la misma cuenta que `core.catalog.moneda.copiar_precios` aplica a una lista: es el APU que la
    lista convertida daria, sin escribirla (Tarea 9, ronda 2)."""

    def en(monto: Decimal) -> Decimal:
        return convertir_monto(monto, de, a, tasa)

    return replace(
        composicion,
        materiales=tuple(replace(m, precio=en(m.precio)) for m in composicion.materiales),
        equipos=tuple(replace(e, precio=en(e.precio)) for e in composicion.equipos),
        mano_obra=tuple(replace(o, sueldo=en(o.sueldo)) for o in composicion.mano_obra),
    )


def _mismas_lineas(uno: ComposicionAPU, otro: ComposicionAPU) -> bool:
    return all(
        [linea.descripcion for linea in a] == [linea.descripcion for linea in b]
        for a, b in (
            (uno.materiales, otro.materiales),
            (uno.equipos, otro.equipos),
            (uno.mano_obra, otro.mano_obra),
        )
    )


class ApuSinPreciosDeLaLista(Exception):  # noqa: N818
    """Un APU del borrador no se puede valorar con la lista que la version declara (la partida
    salio del catalogo, le falta un precio o sus lineas cambiaron); el mensaje es el que ve la
    persona y no se guarda nada."""


def con_precios_de_la_lista(
    catalogo: Catalogo, borrador: Borrador, lista: models.ListaPrecios
) -> Borrador:
    """El borrador con los precios de cada APU tomados de `lista` (la que la version declara).

    Para la PRIMERA version (Tarea 9, ronda 2): el borrador en blanco se valoro al agregar y la
    lista se escribe al guardar; si entretanto cambio (una tasa del BCV mas nueva, otra lista para
    armar), los APU congelados deben usar los precios de la lista que se declara. Se conservan el
    rendimiento y las cantidades de cada linea (lo que la persona pudo editar) y se toma el precio
    del catalogo con `lista`.

    Nada cambia en silencio: si la partida salio del catalogo, a un insumo le falta el precio en
    `lista` o las lineas de su APU en el catalogo ya no son las del borrador (se perderian el
    rendimiento y las cantidades editadas), `ApuSinPreciosDeLaLista` con el motivo."""
    composiciones = dict(borrador.composiciones)
    for codigo, actual in borrador.composiciones.items():
        sin_valorar = f"La partida «{codigo}» ya no se puede valorar con la lista «{lista.nombre}»"
        try:
            fresca = catalogo.composicion(codigo, fecha=borrador.fecha, lista=lista)
        except KeyError:
            raise ApuSinPreciosDeLaLista(
                f"{sin_valorar}: ya no está en el catálogo. Quítela del presupuesto o vuelva a "
                "componerla en Componer."
            ) from None
        except (ValueError, CatalogoIncompleto):
            raise ApuSinPreciosDeLaLista(
                f"{sin_valorar}: a uno de sus insumos le falta el precio en esa lista. Cárguelo o "
                "quite la partida del presupuesto."
            ) from None
        if not _mismas_lineas(actual, fresca):
            raise ApuSinPreciosDeLaLista(
                f"El APU de la partida «{codigo}» cambió en el catálogo después de agregarla: "
                "quítela y vuelva a agregarla para valorarla con el APU de ahora."
            )
        composiciones[codigo] = replace(
            actual,
            materiales=tuple(
                replace(m, precio=f.precio)
                for m, f in zip(actual.materiales, fresca.materiales, strict=True)
            ),
            equipos=tuple(
                replace(e, precio=f.precio)
                for e, f in zip(actual.equipos, fresca.equipos, strict=True)
            ),
            mano_obra=tuple(
                replace(o, sueldo=f.sueldo)
                for o, f in zip(actual.mano_obra, fresca.mano_obra, strict=True)
            ),
        )
    return replace(borrador, composiciones=composiciones)


def codigo_vigente(sesion: Session, proyecto: str) -> str | None:
    """El codigo de la version vigente del proyecto (la de mayor id no descartada), o `None`."""
    vigente = version_vigente(sesion, proyecto)
    return None if vigente is None else vigente.codigo


@dataclass(frozen=True, slots=True)
class FilaVersion:
    """Una fila del historial: la version, por que se creo, de cual salio y cuanto cambio.

    `motivo` es `""` si se elaboro de cero; `origen` es el codigo de la version de que salio.
    """

    codigo: str
    fecha: date
    motivo: str
    origen: str
    vigente: bool
    descartada: bool
    cambios: int


def historial_de_versiones(sesion: Session, proyecto: str) -> list[FilaVersion]:
    """Todas las versiones del proyecto, de la mas antigua a la mas reciente (el historial solo
    crece, RF-54)."""
    versiones = list(
        sesion.scalars(
            select(models.Presupuesto)
            .join(models.Proyecto)
            .where(models.Proyecto.nombre == proyecto)
            .order_by(models.Presupuesto.id)
        )
    )
    codigos = {v.id: v.codigo for v in versiones}
    descartadas = set(sesion.scalars(select(models.DescarteVersion.presupuesto_id)))
    registros = dict(
        sesion.execute(
            select(models.RegistroCambio.version_resultante_id, func.count())
            .where(models.RegistroCambio.version_resultante_id.in_(codigos))
            .group_by(models.RegistroCambio.version_resultante_id)
        ).all()
    )
    vigente = codigo_vigente(sesion, proyecto)
    filas = []
    for version in versiones:
        origen = sesion.get(models.VersionOrigen, version.id)
        filas.append(
            FilaVersion(
                codigo=version.codigo,
                fecha=version.fecha,
                motivo=origen.motivo if origen is not None else "",
                origen=codigos.get(origen.origen_id, "") if origen is not None else "",
                vigente=version.codigo == vigente,
                descartada=version.id in descartadas,
                cambios=registros.get(version.id, 0),
            )
        )
    return filas


@dataclass(frozen=True, slots=True)
class FilaRegistro:
    """Un `RegistroCambio` como lo muestra la pestana Trazabilidad."""

    objeto: str
    clave: str
    campo: str
    valor_anterior: str
    valor_nuevo: str
    fuente: str
    responsable: str
    fecha_hora: datetime


def registros_de_version(sesion: Session, proyecto: str, codigo: str) -> list[FilaRegistro]:
    """Los registros que produjeron la version, en el orden en que se guardaron."""
    return [
        FilaRegistro(
            r.objeto,
            r.clave,
            r.campo,
            r.valor_anterior,
            r.valor_nuevo,
            r.fuente,
            r.responsable,
            r.fecha_hora,
        )  # fmt: skip
        for r in registros_de_version_core(sesion, _modelo(sesion, proyecto, codigo))
    ]


def tabla_de_trazabilidad(sesion: Session, proyecto: str, codigo: str) -> TablaExportable:
    """La hoja Trazabilidad del Excel de la version (`core.budget.edicion.tabla_trazabilidad`)."""
    return tabla_trazabilidad(sesion, _modelo(sesion, proyecto, codigo))
