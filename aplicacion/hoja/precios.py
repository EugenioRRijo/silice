"""La pestaña Precios de la Hoja: el precio de cada insumo de la versión, su fuente y su Estado."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select

from aplicacion.hoja.modelo import TEXTO_OK
from aplicacion.hoja.versiones import _modelo
from core import models
from core.budget import TablaExportable
from core.budget.instantanea import instantanea_precios
from core.catalog.empresa import es_heredado, lista_de_referencia
from core.catalog.indices import LADO_POR_DEFECTO, valor_en
from core.catalog.moneda import Erosion, erosion, erosion_por_indice
from core.catalog.origen import origen_de_precios
from core.verification.precios import estado_por_insumo

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.catalog.origen import OrigenPrecio
    from core.verification.precios import PrecioAuditado


# --- precios con su origen ----------------------------------------------------------------------

COLUMNAS_PRECIOS = (
    "Insumo",
    "Código",
    "Tipo",
    "Precio",
    "Lista",
    "Moneda",
    "Fecha del precio",
    "Tasa",
    "Fecha de la tasa",
    "Referencia",
    "Cotización",
    "Moneda original",
    "Precio original",
    "Fuente de la tasa",
    "Fuente",
    "Propio/heredado",
    "Erosión USD",
    "Erosión Bs",
    "Erosión %",
    "Erosión por índice",
    "Estado",
)


@dataclass(frozen=True, slots=True)
class FilaPrecio:
    """El origen del precio de un insumo (pestana Precios, RF-56 y RF-65): lista, referencia,
    fecha **del precio**, moneda y precio originales, tasa con su fecha y su fuente, fuente del
    precio, propio o heredado (lista de empresa) y, con fecha de evaluacion, la erosion en las dos
    monedas, su porcentaje (S1 §5.3) y la erosion por indice; `estado` marca el que no tiene
    fuente o fecha y suma el texto de R11 y R12 de la misma evaluacion."""

    codigo: str
    descripcion: str
    tipo: str
    precio: Decimal
    lista: str
    moneda: str
    fecha: date
    tasa: Decimal | None
    fecha_tasa: date | None
    referencia: str
    cotizacion: str
    alcance: str
    estado: str
    moneda_original: str = ""
    precio_original: Decimal | None = None
    fuente_tasa: str = ""
    fuente: str = ""
    propio: bool | None = None
    erosion_usd: Decimal | None = None
    erosion_bs: Decimal | None = None
    erosion_pct: Decimal | None = None
    erosion_indice: Decimal | None = None


def texto_propio(propio: bool | None) -> str:
    """«propio», «heredado» o vacio (la lista no es de empresa)."""
    return "" if propio is None else ("propio" if propio else "heredado")


def _erosion_de(auditado: PrecioAuditado | None, tasa_evaluacion: Decimal | None) -> Erosion | None:
    """La erosion del precio original con su T0 (declarada o la del BCV a su fecha) y T1 (S1 §5.3);
    `None` sin evaluacion o sin alguna de las dos tasas. Un original en USD da 0 (declarado)."""
    if auditado is None:
        return None
    t0 = auditado.tasa or auditado.tasa_a_su_fecha
    if auditado.moneda_original == "USD":
        return erosion(
            auditado.precio_original, "USD", t0 or Decimal(1), tasa_evaluacion or Decimal(1)
        )
    if t0 is None or tasa_evaluacion is None:
        return None
    return erosion(auditado.precio_original, "Bs", t0, tasa_evaluacion)


def _erosion_por_indice_de(
    sesion: Session, origen: OrigenPrecio, serie: str | None, fecha: date | None
) -> Decimal | None:
    """P·(I1/I0 − 1) en Bs con el indice del mes del precio y el del mes de evaluacion (columna
    aparte, no se suma); `None` sin serie, sin evaluacion, para un original en USD o sin indice."""
    if serie is None or fecha is None or origen.moneda_original != "Bs":
        return None
    desde = origen.fecha_precio or origen.fecha_vigencia
    inicial = valor_en(sesion, serie, date(desde.year, desde.month, 1))
    final = valor_en(sesion, serie, date(fecha.year, fecha.month, 1))
    if inicial is None or final is None or origen.precio_original is None:
        return None
    return erosion_por_indice(origen.precio_original, inicial.valor, final.valor)


def _fuentes_heredadas(sesion: Session, insumos: Iterable[int]) -> dict[int, set[str]]:
    """Por insumo, el `origen` de cada lista que tiene su precio sin `PrecioOrigen` propio: el
    texto que `core.catalog.origen.origenes_efectivos` le da como fuente y que las copias de esa
    lista arrastran a su propia fila. No es una fuente declarada para ese precio (D-17)."""
    heredadas: dict[int, set[str]] = {}
    filas = sesion.execute(
        select(models.PrecioInsumo.insumo_id, models.ListaPrecios.origen)
        .join(models.ListaPrecios, models.ListaPrecios.id == models.PrecioInsumo.lista_id)
        .outerjoin(models.PrecioOrigen, models.PrecioOrigen.precio_id == models.PrecioInsumo.id)
        .where(
            models.PrecioInsumo.insumo_id.in_(list(insumos)),
            models.PrecioOrigen.precio_id.is_(None),
        )
    )
    for insumo_id, origen in filas:
        heredadas.setdefault(insumo_id, set()).add(origen)
    return heredadas


def _estado_de_precio(o: OrigenPrecio, heredadas: Iterable[str] = ()) -> str:
    """«Sin referencia ni cotización» si el precio no trae Ref, ni cotización, ni una fuente
    declarada: la de su `PrecioOrigen` (la fila de una lista de empresa, un precio tecleado) que
    no sea el `origen` de una lista heredado (`_fuentes_heredadas`, D-17 de la prueba de punta a
    punta del 2026-11-13)."""
    avisos = []
    declarada = bool(o.fuente.strip()) and o.fuente not in set(heredadas)
    if not o.referencia and not o.cotizacion and not declarada:
        avisos.append("Sin referencia ni cotización: el precio no tiene fuente")
    if o.tasa is not None and o.fecha_tasa is None:
        avisos.append("La tasa de cambio no declara su fecha")
    return "; ".join(avisos) if avisos else TEXTO_OK


def precios_de_version(
    sesion: Session,
    proyecto: str,
    codigo: str,
    *,
    fecha_evaluacion: date | None = None,
    serie_indice: str | None = None,
    lado: str = LADO_POR_DEFECTO,
) -> list[FilaPrecio]:
    """El origen de cada precio que usa la version, ordenado por codigo de insumo (§9.6).

    Sin `fecha_evaluacion`, el origen (S1 §5.1) sin erosion y el Estado de siempre. Con ella (la
    pantalla pasa hoy), la erosion y el texto de R11 y R12 de **esa** evaluacion, en memoria
    (M §3.3): nada se escribe. Con `serie_indice`, ademas la erosion por indice."""
    modelo = _modelo(sesion, proyecto, codigo)
    lista = modelo.lista_precios
    por_insumo = {precio.insumo_id: precio for precio in lista.precios}
    auditados: dict[int, PrecioAuditado] = {}
    textos: dict[int, list[str]] = {}
    tasa_evaluacion: Decimal | None = None
    if fecha_evaluacion is not None:
        instantanea = instantanea_precios(
            sesion, modelo, lista_de_referencia(sesion), fecha_evaluacion, lado=lado
        )
        auditados = {a.insumo_id: a for a in instantanea.precios}
        textos = estado_por_insumo(instantanea)
        tasa_evaluacion = instantanea.tasa_evaluacion
    filas = []
    origenes = origen_de_precios(sesion, modelo)
    heredadas = _fuentes_heredadas(sesion, (o.insumo_id for o in origenes))
    for o in origenes:
        heredado = es_heredado(sesion, lista, por_insumo[o.insumo_id])
        perdida = _erosion_de(auditados.get(o.insumo_id), tasa_evaluacion)
        estado = _estado_de_precio(o, heredadas.get(o.insumo_id, ()))
        avisos = [aviso for aviso in (estado,) if aviso != TEXTO_OK]
        avisos += textos.get(o.insumo_id, [])
        filas.append(
            FilaPrecio(
                codigo=o.codigo,
                descripcion=o.descripcion,
                tipo=o.tipo,
                precio=o.precio,
                lista=o.lista,
                moneda=o.moneda,
                fecha=o.fecha_precio or o.fecha_vigencia,
                tasa=o.tasa,
                fecha_tasa=o.fecha_tasa,
                referencia=o.referencia,
                cotizacion=o.cotizacion,
                alcance=o.alcance,
                estado="; ".join(avisos) or TEXTO_OK,
                moneda_original=o.moneda_original,
                precio_original=o.precio_original,
                fuente_tasa=o.fuente_tasa,
                fuente=o.fuente,
                propio=None if heredado is None else not heredado,
                erosion_usd=None if perdida is None else perdida.usd,
                erosion_bs=None if perdida is None else perdida.bs,
                erosion_pct=None if perdida is None else perdida.porcentaje,
                erosion_indice=_erosion_por_indice_de(sesion, o, serie_indice, fecha_evaluacion),
            )
        )
    return filas


def tabla_de_precios(precios: Sequence[FilaPrecio]) -> TablaExportable:
    """La hoja Precios: una fila por insumo, con precios, tasas y erosiones como numeros (la
    erosion en porcentaje ya multiplicada por 100)."""
    return TablaExportable(
        "Precios",
        COLUMNAS_PRECIOS,
        tuple(
            (
                p.descripcion,
                p.codigo,
                p.tipo,
                p.precio,
                p.lista,
                p.moneda,
                p.fecha,
                p.tasa,
                p.fecha_tasa,
                p.referencia,
                p.cotizacion,
                p.moneda_original,
                p.precio_original,
                p.fuente_tasa,
                p.fuente,
                texto_propio(p.propio),
                p.erosion_usd,
                p.erosion_bs,
                None if p.erosion_pct is None else p.erosion_pct * 100,
                p.erosion_indice,
                p.estado,
            )  # fmt: skip
            for p in precios
        ),
    )
