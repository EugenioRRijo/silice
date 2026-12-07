"""Guardar el borrador como versión, crear la primera, restaurar, cotizar, retirar y convertir.

`guardar_version` es la función de Guardar versión de la barra (SF4):
`core.budget.edicion.guardar_edicion` con el gancho que copia las filas `esp_*` con la clave de la
versión nueva; confirma o deshace todo. `restaurar`, `cotizar` y `retirar_cotizacion` crean una
versión nueva por restauración (RF-54) o cotización (RF-56); su espacio es el de su
`version_origen`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from adapters.espacio import Espacio, crear_esquema_espacio, guardar_espacio
from aplicacion.errores import HojaInvalida
from aplicacion.hoja.cambios import cambios_entre
from aplicacion.hoja.elaborar import elaborar_borrador
from aplicacion.hoja.items import notas_propias
from aplicacion.hoja.modelo import Borrador
from aplicacion.hoja.plan import con_plan_por_rendimientos
from aplicacion.hoja.versiones import VersionAbierta, _modelo, completar_composiciones
from aplicacion.proyectos import proyecto_por_nombre
from aplicacion.tablas_medicion import guardar_notas
from core import models, reloj
from core.budget import (
    cotizar_insumo,
    guardar_edicion,
    guardar_presupuesto,
    restaurar_version,
    siguiente_codigo,
)
from core.budget import retirar_cotizacion as _retirar_cotizacion
from core.budget.moneda import convertir_version, moneda_del_proyecto
from core.catalog import Catalogo, CatalogoIncompleto
from core.catalog.indices import tasa_aplicable
from core.catalog.moneda import TasaDeclarada

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


# --- guardar, restaurar y versiones -------------------------------------------------------------


def motivo_para_no_guardar(
    base: Borrador, actual: Borrador, fuente: str, responsable: str
) -> str | None:
    """Por que no se puede guardar ahora, o `None` si se puede (RF-53).

    Sin cambios no hay nada que guardar (FR-4); con cambios, cada guardado exige la fuente del
    cambio y el responsable (spec §9.3).
    """
    if not cambios_entre(base, actual):
        return "No hay cambios para guardar: edite alguna celda primero."
    if not fuente.strip():
        return "Escriba la fuente del cambio: por qué se cambia y con qué respaldo."
    if not responsable.strip():
        return "Escriba el responsable del cambio: quién lo hace."
    return None


def puede_guardar(base: Borrador, actual: Borrador, fuente: str, responsable: str) -> bool:
    """True si hay cambios y se declararon la fuente y el responsable (`guardar_version`)."""
    return motivo_para_no_guardar(base, actual, fuente, responsable) is None


@dataclass(frozen=True, slots=True)
class VersionGuardada:
    """La version que creo `guardar_version`: su codigo, cuantas celdas registro y su total."""

    codigo: str
    cambios: int
    total: Decimal


def guardar_version(
    sesion: Session,
    catalogo: Catalogo,
    abierta: VersionAbierta,
    borrador: Borrador,
    *,
    fuente: str,
    responsable: str,
    ahora: datetime | None = None,
) -> VersionGuardada | None:
    """Guarda `borrador` como version nueva de la abierta, en UNA sola `Session` (spec §5.3).

    Sin cambios (`cambios_entre` vacio) no hace nada y devuelve `None` (FR-4). Con cambios exige
    `fuente` y `responsable` (`HojaInvalida` antes de tocar la base). En una transaccion:
    `core.budget.edicion.guardar_edicion` crea la version con su informe, la instantanea de sus
    composiciones, su plan y un `RegistroCambio` por celda, y el gancho copia las filas `esp_*` del
    espacio con la clave de la version nueva (`adapters.espacio`). Confirma si todo sale bien; si
    algo falla, deshace todo y propaga el error.
    """
    cambios = cambios_entre(abierta.borrador, borrador)
    if not cambios:
        return None
    motivo = motivo_para_no_guardar(abierta.borrador, borrador, fuente, responsable)
    if motivo is not None:
        raise HojaInvalida(motivo)
    if abierta.solo_lectura:
        raise HojaInvalida(
            "Esta versión está en solo lectura: alguna de sus partidas ya no tiene composición "
            "vigente en el catálogo, así que recalcularla cambiaría sus precios."
        )
    try:
        origen = _modelo(sesion, abierta.proyecto, abierta.codigo)
        borrador = completar_composiciones(catalogo, borrador, lista=origen.lista_precios)
        codigo = siguiente_codigo(sesion, abierta.proyecto)
        resultado = elaborar_borrador(borrador, codigo=codigo)
        con_espacio = borrador.espacio != Espacio()
        if con_espacio:
            crear_esquema_espacio(sesion.connection())

        def copiar_anexos(sesion_: Session, version: models.Presupuesto) -> None:
            """El espacio y las notas de medicion, con la clave de la version nueva."""
            if con_espacio:
                guardar_espacio(sesion_, version.id, borrador.espacio)
            guardar_notas(sesion_, version.proyecto_id, version.codigo, notas_propias(borrador))

        nueva = guardar_edicion(
            sesion,
            abierta.proyecto,
            abierta.codigo,
            resultado.elaboracion,
            borrador.parametros,
            cambios,
            fuente=fuente,
            responsable=responsable,
            plan=resultado.plan,
            ahora=ahora,
            gancho=copiar_anexos,
        )
        sesion.commit()
    except BaseException:
        sesion.rollback()
        raise
    assert nueva is not None  # `cambios` no estaba vacio
    return VersionGuardada(
        codigo=nueva.codigo, cambios=len(cambios), total=resultado.elaboracion.presupuesto.total
    )


def motivo_para_no_crear_primera(borrador: Borrador, fuente: str, responsable: str) -> str | None:
    """Por que no se puede guardar ahora la primera version de un proyecto nuevo, o `None`.

    Es el equivalente de `motivo_para_no_guardar` cuando no hay version abierta: sin espacio, sin
    items ni cantidades escritas no hay nada que guardar."""
    if borrador.espacio == Espacio() and not borrador.items_base and not borrador.cantidades:
        return (
            "La hoja está vacía: describa o importe el espacio antes de guardar la primera versión."
        )
    if not fuente.strip():
        return "Escriba la fuente de la medida: de dónde salen los datos (un plano, un acta)."
    if not responsable.strip():
        return "Escriba el responsable: quién crea esta primera versión."
    return None


def _obra_sin_versiones(sesion: Session, proyecto: str) -> models.Proyecto:
    """La obra `proyecto`, todavia sin versiones, o `HojaInvalida` (`crear_primera_version`)."""
    modelo_proyecto = proyecto_por_nombre(sesion, proyecto)
    if modelo_proyecto is None:
        raise HojaInvalida(
            f"La obra {proyecto!r} no existe: créela desde la barra lateral (Nueva obra)."
        )
    if sesion.scalar(
        select(func.count())
        .select_from(models.Presupuesto)
        .where(models.Presupuesto.proyecto_id == modelo_proyecto.id)
    ):
        raise HojaInvalida(
            f"La obra {proyecto!r} ya tiene versiones: abra una y use Guardar versión."
        )
    return modelo_proyecto


def _lista_de_la_primera(
    catalogo: Catalogo,
    lista: models.ListaPrecios | None,
    fecha: date,
    proyecto: str,
    moneda: str,
) -> models.ListaPrecios:
    """La lista con que se valora la primera version: `lista`, o la vigente a `fecha`; siempre en la
    moneda de la obra (RF-65). `HojaInvalida` si no hay o si es de otra moneda."""
    if lista is None:
        try:
            lista = catalogo.lista_vigente(fecha)
        except CatalogoIncompleto as error:
            raise HojaInvalida(
                f"No hay una lista de precios vigente al {fecha:%d/%m/%Y}: cargue una en "
                "Actualizar precios (o cambie la fecha del presupuesto) y vuelva a guardar."
            ) from error
    if lista.moneda != moneda:
        raise HojaInvalida(
            f"La obra {proyecto!r} está en {moneda} y la lista {lista.nombre!r} en "
            f"{lista.moneda}: una versión solo se valora con una lista de su moneda (RF-65). "
            "Elija una lista en la moneda de la obra (Precios de la empresa) y vuelva a "
            "guardar."
        )
    return lista


def crear_primera_version(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    borrador: Borrador,
    *,
    codigo: str | None = None,
    fuente: str,
    responsable: str,
    fecha: date | None = None,
    ahora: datetime | None = None,
    lista: models.ListaPrecios | None = None,
) -> VersionGuardada:
    """Guarda `borrador` como la PRIMERA version de un proyecto que todavia no tiene ninguna (RI-7).

    Es el camino «crear un presupuesto nuevo a partir del espacio»: `guardar_version` exige una
    version abierta de la que partir y un proyecto recien creado no la tiene. Todo en UNA `Session`
    y con `core` tal como esta (no hay un motivo de creacion en `MOTIVOS_VERSION`):

    * la lista de precios es la **vigente** a `fecha` (por defecto la del borrador): si el catalogo
      no tiene ninguna, `HojaInvalida` lo dice y no se inventa un precio;
    * los parametros son los del borrador (los del contrato por defecto, o los que el usuario ya
      cambio en la pestana Parametros); las composiciones, las del catalogo vigente para cada
      partida derivada (`completar_composiciones`), congeladas en la instantanea de la version;
    * sin plan en el borrador, el plan desde los rendimientos (`con_plan_por_rendimientos`, Tarea
      21): sin el no habria curva ni punto de equilibrio en el tiempo, y el usuario lo edita
      despues;
    * la version nace sin `version_origen` ni motivo (nace de cero) y deja UN `RegistroCambio`
      (`objeto='version'`, `campo='creacion'`) con la fuente y el responsable, obligatorios;
    * el espacio se copia con la clave de la version nueva, en la misma transaccion.

    `HojaInvalida` (sin tocar la base) si falta la fuente o el responsable, si el proyecto no existe
    o ya tiene versiones (guardar dos veces no duplica; desde la segunda se usa `guardar_version`),
    si la hoja esta vacia o si no hay lista de precios. Confirma si todo sale bien; si algo falla,
    deshace todo y propaga el error.
    """
    fuente, responsable = fuente.strip(), responsable.strip()
    if not fuente:
        raise HojaInvalida(
            "Escriba la fuente de la medida: de dónde salen los datos (un plano, un acta)."
        )
    if not responsable:
        raise HojaInvalida("Escriba el responsable: quién crea esta primera versión.")
    modelo_proyecto = _obra_sin_versiones(sesion, proyecto)
    fecha = fecha or borrador.fecha
    moneda = moneda_del_proyecto(sesion, modelo_proyecto)
    lista = _lista_de_la_primera(catalogo, lista, fecha, proyecto, moneda)
    borrador = completar_composiciones(
        catalogo, replace(borrador, fecha=fecha, moneda=moneda), lista=lista
    )
    if borrador.plan is None:
        borrador = con_plan_por_rendimientos(borrador)
    try:
        nuevo_codigo = (codigo or "").strip() or siguiente_codigo(sesion, proyecto)
        resultado = elaborar_borrador(borrador, codigo=nuevo_codigo)
        elaboracion = resultado.elaboracion
        if not elaboracion.presupuesto.partidas and not elaboracion.pendientes:
            raise HojaInvalida(
                "La hoja está vacía: dibuje o importe el espacio (o escriba cantidades) antes de "
                "guardar la primera versión."
            )
        if borrador.espacio != Espacio():
            crear_esquema_espacio(sesion.connection())
        nueva = guardar_presupuesto(
            sesion,
            elaboracion.presupuesto,
            elaboracion.informe,
            proyecto=modelo_proyecto,
            lista=lista,
            parametros=borrador.parametros,
            pendientes=elaboracion.pendientes,
            plan=resultado.plan,
            usuario=responsable,
        )
        sesion.add(
            models.RegistroCambio(
                proyecto_id=modelo_proyecto.id,
                version_origen_id=None,
                version_resultante_id=nueva.id,
                objeto="version",
                clave=nuevo_codigo,
                campo="creacion",
                valor_anterior="",
                valor_nuevo=nuevo_codigo,
                fuente=fuente,
                responsable=responsable,
                fecha_hora=ahora or reloj.ahora_sin_zona(),
            )
        )
        sesion.flush()
        if borrador.espacio != Espacio():
            guardar_espacio(sesion, nueva.id, borrador.espacio)
        guardar_notas(sesion, modelo_proyecto.id, nuevo_codigo, notas_propias(borrador))
        sesion.commit()
    except HojaInvalida:
        sesion.rollback()
        raise
    except ValueError as error:
        sesion.rollback()
        raise HojaInvalida(str(error)) from error
    except BaseException:
        sesion.rollback()
        raise
    return VersionGuardada(codigo=nuevo_codigo, cambios=1, total=elaboracion.presupuesto.total)


def _en_una_transaccion(sesion: Session, accion: Callable[[], str]) -> str:
    """Corre `accion` y confirma; ante cualquier error deshace y, si es un `ValueError` del
    nucleo, lo vuelve `HojaInvalida` con su mismo mensaje."""
    try:
        codigo = accion()
        sesion.commit()
    except HojaInvalida:
        sesion.rollback()
        raise
    except ValueError as error:
        sesion.rollback()
        raise HojaInvalida(str(error)) from error
    except BaseException:
        sesion.rollback()
        raise
    return codigo


def restaurar(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo: str,
    *,
    fuente: str,
    responsable: str,
    ahora: datetime | None = None,
) -> str:
    """RF-54: crea una version nueva, copia de `codigo`, y devuelve su codigo. Nada se borra.

    La nueva pasa a ser la vigente y su espacio es el de la restaurada (no copia filas `esp_*`).
    """

    def accion() -> str:
        nuevo = siguiente_codigo(sesion, proyecto)
        restaurar_version(
            sesion, proyecto, codigo, nuevo, catalogo,
            fuente=fuente, responsable=responsable, ahora=ahora,
        )  # fmt: skip
        return nuevo

    return _en_una_transaccion(sesion, accion)


def cotizar(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo_origen: str,
    *,
    insumo: str,
    precio: Decimal,
    proveedor: str,
    numero: str,
    fecha: date,
    responsable: str,
    fuente: str = "",
    ahora: datetime | None = None,
) -> str:
    """RF-56: cotiza `insumo` (su codigo) para el proyecto y devuelve el codigo de la version
    nueva, que referencia la lista del proyecto y conserva el plan y la curva."""

    def accion() -> str:
        nuevo = siguiente_codigo(sesion, proyecto)
        cotizar_insumo(
            sesion, proyecto, codigo_origen, nuevo, catalogo,
            insumo=insumo, precio=precio, proveedor=proveedor, numero=numero, fecha=fecha,
            responsable=responsable, fuente=fuente, ahora=ahora,
        )  # fmt: skip
        return nuevo

    return _en_una_transaccion(sesion, accion)


def retirar_cotizacion(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo_origen: str,
    *,
    insumo: str,
    fuente: str,
    responsable: str,
    ahora: datetime | None = None,
) -> str:
    """Retira la cotizacion de `insumo` (con su registro) y devuelve el codigo de la version
    nueva, que vuelve al precio de la lista base para ese insumo."""

    def accion() -> str:
        nuevo = siguiente_codigo(sesion, proyecto)
        _retirar_cotizacion(
            sesion, proyecto, codigo_origen, nuevo, catalogo,
            insumo=insumo, fuente=fuente, responsable=responsable, ahora=ahora,
        )  # fmt: skip
        return nuevo

    return _en_una_transaccion(sesion, accion)


def convertir(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo: str,
    moneda: str,
    *,
    lado: str,
    fecha: date,
    fuente: str,
    responsable: str,
) -> str:
    """RF-64 desde Parametros: la version `codigo` convertida a `moneda` con la tasa del BCV
    aplicable a `fecha` (hoy, en pantalla; S1-R1, S1-R2). Devuelve el codigo de la version nueva.
    Sin tasa en los 7 dias anteriores, `HojaInvalida` con el motivo y nada escrito."""
    try:
        tasa = TasaDeclarada.de_importacion(tasa_aplicable(sesion, fecha, lado=lado))
        nuevo = siguiente_codigo(sesion, proyecto)
        convertir_version(
            sesion,
            proyecto,
            codigo,
            nuevo,
            moneda,
            tasa,
            fuente=fuente,
            responsable=responsable,
            catalogo=catalogo,
        )
        sesion.commit()
    except ValueError as error:  # TasaNoDisponible es ValueError
        sesion.rollback()
        raise HojaInvalida(f"No se convirtio nada: {error}") from error
    except BaseException:
        sesion.rollback()
        raise
    return nuevo
