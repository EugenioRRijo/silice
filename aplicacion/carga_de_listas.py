"""Cargar una lista de precios desde un archivo y su historial de cambios (UC-02): los casos de uso
de `api/rutas/listas.py`, que solo traduce HTTP (lote 8 de validacion, 2026-12-09; antes vivian
en la ruta). `api/rutas/presupuestos.py` (revalorar e importar) y `api/rutas/precios_empresa.py`
usan de aqui la misma comprobacion del libro y la misma eleccion de desconocidos.

`PrecioLeido` y `ResumenLista` son lo que estos casos de uso devuelven; la ruta los presenta sin
entrar a `core.catalog`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adapters.hoja_empresa.guardia import ArchivoRechazado, verificar_archivo
from adapters.hoja_empresa.lector import comprobar_topes_del_libro
from core.catalog import (
    PrecioLeido,
    cambios_precio,
    crear_lista_desde_archivo,
    insumos_desconocidos,
)
from core.catalog.precios import SUFIJOS_EXCEL
from core.verification.texto import normalizar_texto

if TYPE_CHECKING:
    from datetime import date
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core import models

__all__ = [
    "SUFIJOS_EXCEL",
    "CargaDeLista",
    "PrecioLeido",
    "cambios_de_precio",
    "cargar_lista_de_precios",
    "comprobar_libro_legible",
    "desconocidos_elegidos",
    "insumos_elegidos",
    "desconocidos_del_archivo",
]


@dataclass(frozen=True, slots=True)
class CargaDeLista:
    """Lo que dejo `cargar_lista_de_precios`: la lista creada y las descripciones de lo que no se
    cargo, separadas en ignorados (desconocidos del flujo 2a no elegidos) y rechazados (2b)."""

    lista: models.ListaPrecios
    desconocidos: list[str]
    dados_de_alta: list[str]
    ignorados: list[str]
    rechazados: list[str]


def comprobar_libro_legible(ruta: Path) -> None:
    """`ValueError` (422) con el nombre del archivo si `ruta` es un libro de Excel que la guardia
    rechaza, que openpyxl no puede abrir (bytes que no son un zip, un zip sin las partes de un
    libro, un archivo truncado) o que tiene algo escrito más allá de los topes del lector.

    Ronda 1 de la pista A (H1): sin esta comprobacion, `POST /listas-precios` y
    `POST /presupuestos/importar` respondian 500 ante un .xlsx corrupto. Se abre el libro antes de
    llamar al nucleo, asi que cualquier fallo de esta apertura es del archivo y no se confunde con
    un error del catalogo; la traduccion de fondo, en el lector del nucleo, queda para GC6. Un
    archivo de otro sufijo no se toca: su rechazo es del nucleo.

    Los topes (acta del árbitro de los topes, NOTA 7): el lector del núcleo
    (`core.catalog.precios.leer_tabla`) recorre cada hoja sin tope, y una hoja sin `<dimension>`
    con una celda en A1048576 le hacía recorrer un millón de filas. El núcleo no se toca: aquí se
    recorre antes cada hoja con los topes de `lector.filas_acotadas` (20.000 filas y 100 columnas
    por hoja), sobre los bytes ya leídos, sin dejar el archivo abierto.

    Salió de `api/rutas/listas.py` sin cambios (lote 8 de validación, 2026-12-09).
    """
    if ruta.suffix.lower() not in SUFIJOS_EXCEL:
        return
    datos = ruta.read_bytes()
    try:
        verificar_archivo(datos, ruta.name)
    except ArchivoRechazado as error:
        raise ValueError(f"{ruta.name}: no se puede leer como libro de Excel ({error})") from error
    try:
        comprobar_topes_del_libro(datos, ruta.name)
    except ArchivoRechazado as error:
        # Su aviso ya se explica solo: nombra el libro y, si es un tope, la hoja y el tope (el libro
        # se lee: no se le antepone «no se puede leer»); si una hoja está dañada, lo dice él mismo
        # (simulación de las decisiones de los topes, 2026-11-12; auditoría de Hydrogen, MENOR).
        raise ValueError(str(error)) from error


def insumos_elegidos(
    candidatos: Sequence[PrecioLeido], descripciones: Sequence[str], archivo: str
) -> list[PrecioLeido]:
    """Las filas de la vista previa que nombran `descripciones`. `ValueError` (422) si alguna
    descripcion no es un insumo desconocido de este archivo.

    Se compara con `normalizar_texto`, la identidad del nucleo (`core.catalog.precios`): una
    descripcion elige **todas** las filas de su identidad, con cualquier grafia (mayusculas,
    tildes, espacios), y el nucleo decide si sus precios concuerdan (una sola alta) o no (422).
    Elegir solo la grafia exacta dejaria fuera una fila de la misma identidad, que luego
    sobrescribiria en silencio el precio del alta (ronda 1 de la pista A, H2).
    """
    elegidas = {normalizar_texto(d) for d in descripciones}
    disponibles = {normalizar_texto(c.descripcion) for c in candidatos}
    ajenas = [d for d in descripciones if normalizar_texto(d) not in disponibles]
    if ajenas:
        raise ValueError(
            f"{archivo}: {', '.join(repr(d) for d in ajenas)} no es un insumo desconocido de "
            "este archivo; solo se dan de alta los desconocidos del flujo 2a de UC-02 (un "
            "insumo catalogado o una fila rechazada por unidad no se dan de alta)"
        )
    return [c for c in candidatos if normalizar_texto(c.descripcion) in elegidas]


def desconocidos_elegidos(
    sesion: Session, ruta: Path, descripciones: Sequence[str]
) -> list[PrecioLeido]:
    """Los insumos desconocidos del archivo (`insumos_desconocidos`) que nombran `descripciones`
    (`insumos_elegidos`): los que se dan de alta al revalorar (UC-02, flujo 2a)."""
    return insumos_elegidos(insumos_desconocidos(sesion, ruta), descripciones, ruta.name)


def desconocidos_del_archivo(sesion: Session, ruta: Path) -> list[PrecioLeido]:
    """UC-02, flujo 2a: los insumos del archivo que el catálogo no conoce y se pueden dar de alta,
    antes de revalorar. No escribe nada. El libro se comprueba antes (`comprobar_libro_legible`)."""
    comprobar_libro_legible(ruta)
    return insumos_desconocidos(sesion, ruta)


def cargar_lista_de_precios(
    sesion: Session,
    ruta: Path,
    nombre: str,
    moneda: str,
    fecha_vigencia: date,
    dar_de_alta: Sequence[str],
) -> CargaDeLista:
    """Crea la lista de precios del archivo `ruta` (UC-02), sin confirmar (lo hace quien llama).

    Flujo 2a (INV-090): los insumos desconocidos que nombra `dar_de_alta` se dan de alta con
    codigo nuevo y su precio entra solo en esta lista; los demas desconocidos se ignoran. Una
    descripcion que no sea un desconocido del archivo es `ValueError` sin escribir nada. Los
    ignorados (2a) son los que ofrece la vista previa `insumos_desconocidos`; el resto de
    `ResumenLista.desconocidos`, los rechazados (2b).
    """
    comprobar_libro_legible(ruta)
    candidatos = insumos_desconocidos(sesion, ruta)
    resumen = crear_lista_desde_archivo(
        sesion,
        ruta,
        nombre,
        moneda,
        fecha_vigencia,
        dar_de_alta=insumos_elegidos(candidatos, dar_de_alta, ruta.name),
    )
    return CargaDeLista(
        lista=resumen.lista,
        desconocidos=[leido.descripcion for leido in resumen.desconocidos],
        dados_de_alta=[insumo.descripcion for insumo in resumen.dados_de_alta],
        ignorados=[leido.descripcion for leido in resumen.desconocidos if leido in candidatos],
        rechazados=[leido.descripcion for leido in resumen.desconocidos if leido not in candidatos],
    )


def cambios_de_precio(
    sesion: Session, *, insumo: str | None, desde: date | None, hasta: date | None
) -> list[models.CambioPrecio]:
    """El historial de `CambioPrecio`, filtrable por descripcion de insumo y rango de fecha. La
    consulta vive una sola vez en `core.catalog.cambios_precio`: esta funcion es el puerto de
    `aplicacion/` por el que la ruta la pide sin entrar al nucleo (lote 8 de validacion,
    2026-12-09)."""
    return cambios_precio(sesion, insumo=insumo, desde=desde, hasta=hasta)
