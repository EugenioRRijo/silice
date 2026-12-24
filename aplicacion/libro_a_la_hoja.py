"""Llevar a la Hoja el libro auditado (libro por frentes, ola 2, línea 3, 2026-11-13).

La prueba de punta a punta del 2026-11-13 auditó un libro vial con un APU por hoja y un
presupuesto con una hoja por frente, y después hubo que teclear en la Hoja los APU de cada frente.
Aquí el libro ya auditado (`fusion.apu_por_hoja`, que quien llama corre: `aplicacion` no importa
`fusion`) llega al borrador de la Hoja de una obra **sin teclear**:

1. **El catálogo.** Cada APU que usa algún renglón entra con sus materiales, equipos y mano de obra,
   su rendimiento y sus precios, por la misma puerta que Componer (`Catalogo.cargar_composicion` en
   la lista de `listas_para_armar.lista_de_hoy`, la lista para armar a la fecha del borrador). Si el
   código ya está con la **misma** composición y los mismos precios, se reutiliza (llevar otra vez
   no duplica nada); si está con otra, entra como variante «-B», «-C»… (otro frente con otro precio;
   D6). Cada precio que escribe el libro lleva su referencia: «<libro>, <HOJA!CELDA>»
   (`core.catalog.origen.fijar_referencia`), así la pestaña Precios dice de dónde salió. La
   **traza del desperdicio** (la neta y el porcentaje que imprime la hoja) entra con la composición,
   en la misma transacción, como la guarda Componer (`aplicacion.desperdicio.guardar_trazas`): la
   Hoja y Componer muestran «0,5 + 4 %» y no la cantidad sola, que invitaría a escribir el 4 % otra
   vez (pasada en navegador de la ola 2, D10). Si el código ya estaba con la misma composición, su
   traza se une a la vigente (`hoja_desperdicio.unir`) y llevar otra vez no escribe nada.
2. **Los renglones.** Con presupuesto, uno por renglón enlazado con su APU, con la cantidad del
   presupuesto, su origen (`libro:<HOJA!CELDA>` de la cantidad, TABULAR) y su frente (la hoja del
   presupuesto, `aplicacion.frentes`). Sin presupuesto, uno por APU con la cantidad de su cabecera y
   el frente que se diga. Un renglón sin APU o sin cantidad no se lleva y se dice. Llevar otra vez
   reemplaza los renglones de las mismas hojas; los demás no se tocan.
3. **Los porcentajes.** La Hoja lleva un solo juego de parámetros por obra: los del libro
   (prestaciones como FCAS, bono de alimentación, administración y utilidad) pasan al borrador;
   si las hojas usan juegos distintos, `PorcentajesDistintos` (422) dice cuáles.

Reglas que protegen los precios (D6): el libro se lleva a una obra **sin versiones** (una versión
ya valorada con otra lista dejaría los precios del libro fuera; `ObraConVersiones`, 409), y su
moneda, que declara quien lo lleva, debe ser la de la lista para armar y la de la obra
(`MonedaDistinta`, 409): ningún precio cambia de moneda en silencio. Todo o nada: si algo falla,
el catálogo se deshace y el borrador vuelve a como estaba.

La respuesta dice, por partida, el P.U. impreso en el libro y el que da la Hoja con lo llevado, y si
casan (`TOLERANCIA_PRECIO`, un centavo): un APU con financiamiento o con bono por renglón no casa
(la auditoría ya lo dijo: AH2 y AH3).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from adapters.vial.constantes import TOLERANCIA_PRECIO
from aplicacion import elaboracion, hoja, hoja_borradores, hoja_edicion, importaciones
from aplicacion.cifras import texto_de_cifra
from aplicacion.desperdicio import TrazaDesperdicio, guardar_trazas, trazas_vigentes
from aplicacion.frentes import MENSAJE_RESERVADO, con_frente, es_reservado
from aplicacion.hoja_desperdicio import unir
from aplicacion.listas_para_armar import lista_de_hoy, lista_para_armar
from core import models, reloj
from core.budget.moneda import moneda_del_proyecto
from core.catalog import Catalogo, CatalogoIncompleto
from core.catalog.origen import fijar_referencia
from core.contracts import Dominio, ItemComputo, OrigenTipo
from core.contracts.apu import ComposicionAPU, ParametrosCosto

__all__ = [
    "CLAVE_CODIGO_LIBRO",
    "PREFIJO_LIBRO",
    "ApuDelLibro",
    "LibroLlevado",
    "LibroParaLlevar",
    "LibroSinRenglones",
    "MonedaDistinta",
    "ObraConVersiones",
    "PartidaLlevada",
    "PorcentajesDistintos",
    "RenglonDelLibro",
    "llevar_libro_a_la_hoja",
]

#: El prefijo del `origen_id` de un renglón que vino del libro: «libro:FRENTE A!E4».
PREFIJO_LIBRO = "libro:"
#: La directiva con el código original del APU en el libro (`ItemComputo.especificaciones`).
CLAVE_CODIGO_LIBRO = "_codigo_libro"
#: Largo de `referencia_precio.referencia` (`core/models/entidades.py`).
_LARGO_REFERENCIA = 60
_VARIANTES = "BCDEFGHIJKLMNOPQRSTUVWXYZ"
_CIEN = Decimal(100)


class LibroSinRenglones(ValueError):  # noqa: N818 (identificadores en español, NORMAS.md §3)
    """No queda ningún renglón que llevar (la API responde 422); el mensaje dice por qué."""


class FrenteReservado(ValueError):  # noqa: N818
    """Un frente del libro (una hoja del presupuesto o el frente dicho sin presupuesto) se llama
    como el grupo de los renglones sin frente (`aplicacion.frentes.es_reservado`; R2-N2)."""


class PorcentajesDistintos(ValueError):  # noqa: N818
    """Las hojas del libro usan porcentajes distintos y la Hoja lleva uno por obra (422)."""


class MonedaDistinta(Exception):  # noqa: N818
    """El libro está en otra moneda que la lista para armar de la carpeta o que la obra (409)."""


class ObraConVersiones(Exception):  # noqa: N818
    """La obra ya tiene versiones: el libro se lleva a una obra sin versiones (409)."""


@dataclass(frozen=True, slots=True)
class ApuDelLibro:
    """Una hoja de APU auditada: su composición (con el código del libro) y sus parámetros, el P.U.
    impreso y el que recalculó la auditoría, la cantidad de la cabecera con su celda, la celda del
    precio de cada línea, en el orden canónico (materiales, equipos y mano de obra), y la traza
    del desperdicio de sus materiales."""

    hoja: str
    numero: int | None
    composicion: ComposicionAPU
    parametros: ParametrosCosto
    precio_impreso: Decimal
    cantidad: Decimal | None = None
    celda_cantidad: str | None = None
    celdas_precio: tuple[str, ...] = ()
    trazas: tuple[TrazaDesperdicio, ...] = ()


@dataclass(frozen=True, slots=True)
class RenglonDelLibro:
    """Un renglón del presupuesto: su hoja (el frente), el número que lo enlaza con su APU, la
    cantidad (`None` si la celda no trae un número) y la celda de la cantidad («FRENTE A!E4»)."""

    hoja: str
    numero: int
    cantidad: Decimal | None
    celda_cantidad: str


@dataclass(frozen=True, slots=True)
class LibroParaLlevar:
    """El libro auditado: su nombre, sus APU, los renglones del presupuesto (vacío sin él), la
    moneda que declara quien lo lleva y, sin presupuesto, el frente de todos sus renglones."""

    archivo: str
    apus: tuple[ApuDelLibro, ...]
    renglones: tuple[RenglonDelLibro, ...] = ()
    moneda: str = ""
    frente: str | None = None


@dataclass(frozen=True, slots=True)
class PartidaLlevada:
    """Una partida llevada: su código en Sílice (el del libro o su variante), el del libro, su
    hoja, si entró nueva al catálogo, el P.U. impreso, el de la Hoja (`None` si quedó pendiente) y
    si casan."""

    codigo: str
    codigo_libro: str
    hoja: str
    nueva: bool
    precio_impreso: Decimal
    precio_hoja: Decimal | None
    casa: bool


@dataclass(frozen=True, slots=True)
class LibroLlevado:
    """Lo que quedó en el borrador: su id, cuántos renglones del libro tiene, las partidas, los
    renglones que no se llevaron (sin APU o sin cantidad), la lista y la moneda."""

    borrador_id: str
    renglones: int
    partidas: tuple[PartidaLlevada, ...]
    sin_apu: tuple[str, ...]
    sin_cantidad: tuple[str, ...]
    lista: str
    moneda: str


# --- los renglones y los porcentajes ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Renglon:
    apu: ApuDelLibro
    cantidad: Decimal
    celda: str  # la de la cantidad: el origen del renglón
    frente: str | None


def _renglones(libro: LibroParaLlevar) -> tuple[list[_Renglon], list[str], list[str]]:
    """Los renglones que se llevan, los que no tienen APU y los que no tienen cantidad."""
    por_numero: dict[int, ApuDelLibro] = {}
    for apu in libro.apus:
        if apu.numero is not None:
            por_numero.setdefault(apu.numero, apu)
    llevar: list[_Renglon] = []
    sin_apu: list[str] = []
    sin_cantidad: list[str] = []
    if libro.renglones:
        for r in libro.renglones:
            quien = f"{r.hoja}, renglón {r.numero}"
            del_renglon = por_numero.get(r.numero)
            if del_renglon is None:
                sin_apu.append(quien)
            elif r.cantidad is None:
                sin_cantidad.append(quien)
            else:
                llevar.append(_Renglon(del_renglon, r.cantidad, r.celda_cantidad, r.hoja))
        return llevar, sin_apu, sin_cantidad
    for apu in libro.apus:
        if apu.cantidad is None or apu.celda_cantidad is None:
            sin_cantidad.append(apu.hoja)
        else:
            llevar.append(_Renglon(apu, apu.cantidad, apu.celda_cantidad, libro.frente))
    return llevar, sin_apu, sin_cantidad


def _y(textos: Sequence[str]) -> str:
    return textos[0] if len(textos) == 1 else f"{', '.join(textos[:-1])} y {textos[-1]}"


def _pct(fraccion: Decimal) -> str:
    """La fracción en por ciento, exacta, con coma decimal y punto de miles: 0,125 -> «12,5»."""
    return texto_de_cifra((fraccion * _CIEN).normalize())


def _del_pct(fraccion: Decimal) -> str:
    return f"del {_pct(fraccion)} %"


def _de_monto(monto: Decimal) -> str:
    return f"de {texto_de_cifra(monto.normalize())}"


#: Cada campo de `ParametrosCosto` con su rótulo y cómo se dice su valor: los porcentajes como
#: «del 12 %»; el bono de alimentación, que es un monto diario por obrero, como «de 1.500,5».
_CAMPOS = (
    ("fcas", "unas prestaciones", _del_pct),
    ("bono_alimentacion", "un bono de alimentación", _de_monto),
    ("administracion", "una administración", _del_pct),
    ("utilidad", "una utilidad", _del_pct),
)


def _porcentajes(apus: Sequence[ApuDelLibro]) -> ParametrosCosto:
    """El único juego de porcentajes de las hojas que se llevan; `PorcentajesDistintos` si hay
    más de uno: dice, del juego que usa la mayoría, en qué se apartan las demás hojas."""
    grupos: dict[ParametrosCosto, list[str]] = {}
    for apu in apus:
        grupos.setdefault(apu.parametros, [])
        if apu.hoja not in grupos[apu.parametros]:
            grupos[apu.parametros].append(apu.hoja)
    if len(grupos) == 1:
        return next(iter(grupos))
    mayoria = max(grupos, key=lambda p: len(grupos[p]))
    partes = []
    for parametros, hojas in grupos.items():
        if parametros == mayoria:
            continue
        usa = f"{_y(hojas)} usa{'n' if len(hojas) > 1 else ''}"
        distintos = [c for c in _CAMPOS if getattr(parametros, c[0]) != getattr(mayoria, c[0])]
        if not distintos:  # un campo sin rótulo en `_CAMPOS`: nunca una frase sin nada que nombrar
            partes.append(f"{usa} otros parámetros de costo que las demás")
            continue
        suyo = _y([f"{t} {decir(getattr(parametros, c))}" for c, t, decir in distintos])
        demas = _y([decir(getattr(mayoria, c)) for c, _t, decir in distintos])
        partes.append(f"{usa} {suyo} y las demás {demas}")
    raise PorcentajesDistintos(
        "Las hojas del libro no usan los mismos porcentajes y la Hoja lleva uno solo por obra: "
        + "; ".join(partes)
        + "."
    )


# --- el catálogo --------------------------------------------------------------------------------


def _misma(
    catalogo: Catalogo,
    composicion: ComposicionAPU,
    fecha: date,
    lista: models.ListaPrecios | None,
) -> bool:
    try:
        guardada = catalogo.composicion(composicion.codigo_partida, fecha=fecha, lista=lista)
    except (KeyError, ValueError, CatalogoIncompleto):
        return False
    return guardada == composicion


def _existe(sesion: Session, codigo: str) -> bool:
    return (
        sesion.scalar(select(models.Partida.id).where(models.Partida.codigo == codigo)) is not None
    )


def _al_catalogo(
    sesion: Session,
    apu: ApuDelLibro,
    lista: models.ListaPrecios,
    fecha: date,
    dominio: Dominio,
    archivo: str,
    responsable: str,
) -> tuple[str, bool]:
    """El código con que el APU queda en el catálogo y si entró nuevo (ver la cabecera, punto 1)."""
    catalogo = Catalogo(sesion)
    base = apu.composicion.codigo_partida
    for codigo in (base, *(f"{base}-{letra}" for letra in _VARIANTES)):
        composicion = replace(apu.composicion, codigo_partida=codigo)
        if not _existe(sesion, codigo):
            condiciones = f"Rendimiento del libro «{archivo}», hoja {apu.hoja}"
            catalogo.cargar_composicion(composicion, lista, dominio, fecha, condiciones)
            # `cargar_composicion` agrega los precios sin pasar por `lista.precios`, y
            # `Catalogo.composicion` lee esa colección: si ya se cargó en esta sesión (al
            # comparar otra partida), no los vería. Expediente de `core/` propuesto en la bitácora.
            sesion.expire(lista, ["precios"])
            _referenciar(sesion, codigo, lista, apu, archivo)
            _trazar(sesion, codigo, apu, responsable)
            return codigo, True
        if _misma(catalogo, composicion, fecha, lista):
            _trazar(sesion, codigo, apu, responsable)
            return codigo, False
    raise LibroSinRenglones(f"La partida «{base}» ya tiene demasiadas variantes en el catálogo.")


def _trazar(sesion: Session, codigo: str, apu: ApuDelLibro, responsable: str) -> None:
    """La traza del desperdicio del APU, unida a la vigente de `codigo` (la de otra línea se
    conserva; la de la misma línea, manda la del libro), con quien lleva el libro como su
    `responsable` (acta DS-48g). Sin `commit`: va con el catálogo. Si la unión es ya la vigente
    (llevar otra vez), no escribe nada."""
    if not apu.trazas:
        return
    antes = trazas_vigentes(sesion, codigo)
    unidas = unir(apu.trazas, antes)
    if unidas != antes:
        # la hora solo fecha el rastro de la traza; no entra en ninguna cifra (como Componer)
        ahora = reloj.ahora_sin_zona().replace(microsecond=0)
        guardar_trazas(sesion, codigo, unidas, ahora=ahora, responsable=responsable)


def _referenciar(
    sesion: Session, codigo: str, lista: models.ListaPrecios, apu: ApuDelLibro, archivo: str
) -> None:
    """La referencia de cada precio que el libro puso en la lista (solo si ese precio no tenía
    una: un precio que ya estaba con su fuente la conserva)."""
    partida = sesion.scalars(select(models.Partida).where(models.Partida.codigo == codigo)).one()
    lineas = sesion.scalars(
        select(models.ComposicionAPU)
        .where(models.ComposicionAPU.partida_id == partida.id)
        .order_by(models.ComposicionAPU.orden)
    ).all()
    for linea, celda in zip(lineas, apu.celdas_precio, strict=False):
        precio = sesion.scalars(
            select(models.PrecioInsumo).where(
                models.PrecioInsumo.lista_id == lista.id,
                models.PrecioInsumo.insumo_id == linea.insumo_id,
            )
        ).one_or_none()
        if precio is None or sesion.get(models.ReferenciaPrecio, precio.id) is not None:
            continue
        # La línea apunta a su insumo con una clave foránea: la fila existe.
        insumo = cast(models.Insumo, sesion.get(models.Insumo, linea.insumo_id))
        fijar_referencia(sesion, lista, insumo, f"{archivo}, {celda}"[:_LARGO_REFERENCIA])


# --- llevar ------------------------------------------------------------------------------------


def _hoja_del_origen(origen_id: str) -> str | None:
    if not origen_id.startswith(PREFIJO_LIBRO) or "!" not in origen_id:
        return None
    return origen_id[len(PREFIJO_LIBRO) :].rsplit("!", 1)[0]


def _dominio(proyecto: models.Proyecto) -> Dominio:
    try:
        return Dominio(proyecto.dominio)
    except ValueError:  # una obra sin dominio declarado se presupuesta como obra civil
        return Dominio.CIVIL


def _exigir_moneda(
    sesion: Session, libro: LibroParaLlevar, proyecto: models.Proyecto, fecha: date
) -> models.ListaPrecios:
    """La lista para armar, si el libro está en su moneda **y** en la de la obra: con la obra en la
    otra moneda (choque 16), `hoja_edicion.completar` convertiría cada precio del libro con la tasa
    del BCV de la fecha del borrador, una tasa que el libro no dice (D6)."""
    base = lista_para_armar(sesion, fecha)  # SinListaParaArmar (un ValueError) si no la hay
    if libro.moneda != base.moneda:
        raise MonedaDistinta(
            f"El libro está en {libro.moneda} y esta carpeta arma en {base.moneda} (lista "
            f"«{base.nombre}»): Sílice no cambia la moneda de sus precios. Lleve el libro a una "
            f"carpeta que arme en {libro.moneda}."
        )
    de_la_obra = moneda_del_proyecto(sesion, proyecto)
    if libro.moneda != de_la_obra:
        raise MonedaDistinta(
            f"La obra «{proyecto.nombre}» está en {de_la_obra} y el libro en {libro.moneda}: "
            f"Sílice no convierte los precios del libro. Lleve el libro a una obra en "
            f"{libro.moneda}."
        )
    return base


def _con_versiones(obra: str, vigente: str) -> str:
    return (
        f"La obra «{obra}» ya tiene la versión {vigente}: el libro se lleva a una obra sin "
        "versiones, para que sus precios sean los del libro. Cree una obra nueva para el libro."
    )


def _exigir_mismos_porcentajes(
    borrador: hoja.Borrador, hojas: set[str | None], parametros: ParametrosCosto
) -> None:
    """Los renglones que no vienen de las hojas que se llevan: los propios del borrador y también
    los que salen del espacio de la obra (`items_sin_escribir`). Si los hay, el borrador conserva
    sus porcentajes y no pueden ser otros que los del libro."""
    ajenos = [
        i for i in hoja.items_sin_escribir(borrador) if _hoja_del_origen(i.origen_id) not in hojas
    ]
    if ajenos and borrador.parametros != parametros:
        raise PorcentajesDistintos(
            "El borrador de la obra ya tiene renglones con otros porcentajes: lleve el "
            "libro a una obra nueva o quite esos renglones."
        )


def _item_del_libro(r: _Renglon, codigo: str, dominio: Dominio) -> ItemComputo:
    return con_frente(
        ItemComputo(
            codigo_partida=codigo,
            descripcion=r.apu.composicion.descripcion,
            unidad=r.apu.composicion.unidad,
            cantidad=r.cantidad,
            origen_id=f"{PREFIJO_LIBRO}{r.celda}",
            origen_tipo=OrigenTipo.TABULAR,
            dominio=dominio,
            especificaciones={CLAVE_CODIGO_LIBRO: r.apu.composicion.codigo_partida},
        ),
        r.frente,
    )


def _partidas_llevadas(
    llevado: hoja.Borrador, usados: Sequence[ApuDelLibro], codigos: dict[int, tuple[str, bool]]
) -> list[PartidaLlevada]:
    """Por partida, el P.U. impreso y el de la Hoja, y si casan (dentro de la tolerancia)."""
    precios = {
        p.item.codigo_partida: p.resultado.precio_unitario
        for p in hoja.elaborar_borrador(llevado).elaboracion.presupuesto.partidas
    }
    tolerancia = Decimal(TOLERANCIA_PRECIO.valor)
    partidas = []
    for apu in usados:
        codigo, nueva = codigos[id(apu)]
        en_la_hoja = precios.get(codigo)
        casa = en_la_hoja is not None and abs(en_la_hoja - apu.precio_impreso) <= tolerancia
        partidas.append(
            PartidaLlevada(
                codigo,
                apu.composicion.codigo_partida,
                apu.hoja,
                nueva,
                apu.precio_impreso,
                en_la_hoja,
                casa,
            )
        )
    return partidas


def llevar_libro_a_la_hoja(
    sesion: Session,
    huella: str,
    caso: str,
    proyecto: models.Proyecto,
    libro: LibroParaLlevar,
    *,
    responsable: str,
    hoy: date,
) -> LibroLlevado:
    """Lleva el libro auditado al borrador de la Hoja de `proyecto` (ver la cabecera del módulo) y
    confirma el catálogo. No guarda versión: los renglones quedan como altas del borrador.

    `sesion` es la de escritura (`BEGIN IMMEDIATE` en la primera consulta; tarea A.9, DS-53). El
    orden de los bloqueos es el del guardado (`hoja_guardado.guardar`): primero el cerrojo del
    borrador y luego el bloqueo de escritura. Como el borrador se elige por la obra, que sale del
    caso, la transacción que lo elige (solo lee) se deshace antes de pedir su cerrojo: nadie espera
    el cerrojo con el bloqueo tomado. Bajo el cerrojo, en la transacción que escribe, se vuelve a
    leer todo lo que decide (que la obra siga sin versiones, las monedas)."""
    llevar, sin_apu, sin_cantidad = _renglones(libro)
    if not llevar:
        raise LibroSinRenglones(
            "Ningún renglón del libro se puede llevar: ninguno tiene su hoja de APU y su cantidad."
        )
    if any(es_reservado(r.frente) for r in llevar):
        raise FrenteReservado(MENSAJE_RESERVADO)
    usados = list({id(r.apu): r.apu for r in llevar}.values())
    parametros = _porcentajes(usados)
    existente, vigente = elaboracion.version_del_borrador_de_la_obra(
        sesion, huella, caso, proyecto.nombre
    )
    if vigente is not None:
        raise ObraConVersiones(_con_versiones(proyecto.nombre, vigente))
    fecha = existente.borrador.fecha if existente is not None else hoy
    _exigir_moneda(sesion, libro, proyecto, fecha)
    vivo, nuevo = elaboracion.borrador_de_la_obra(
        sesion, huella, caso, proyecto, responsable=responsable, hoy=hoy
    )
    # La transacción que eligió el borrador no escribió nada: se suelta antes de pedir el cerrojo
    # (DS-53). Si no, un guardado con el cerrojo tomado esperaría este bloqueo hasta el 503.
    sesion.rollback()
    hojas = {_hoja_del_origen(f"{PREFIJO_LIBRO}{r.celda}") for r in llevar}
    with vivo.cerrojo:
        antes = (vivo.borrador, vivo.rev, vivo.calculo, vivo.tamano, vivo.importaciones)
        # Nuevo y sin tocar (`rev` nace en 0): si otra petición lo cambió entre la elección y el
        # cerrojo, en un fallo se restaura `antes` (lo suyo) en vez de descartarlo (DS-58).
        nuevo = nuevo and vivo.rev == 0
        try:
            # Entre la elección y el cerrojo pudo guardarse la primera versión o cambiar una
            # moneda: se vuelve a mirar, ya con el bloqueo de escritura (la primera consulta).
            vigente = hoja.codigo_vigente(sesion, proyecto.nombre)
            if vigente is not None:
                raise ObraConVersiones(_con_versiones(proyecto.nombre, vigente))
            _exigir_moneda(sesion, libro, proyecto, vivo.borrador.fecha)
            # Los renglones que no vienen de las hojas que se llevan: los propios del borrador y
            # también los que salen del espacio de la obra (`items_sin_escribir`).
            _exigir_mismos_porcentajes(vivo.borrador, hojas, parametros)
            lista = lista_de_hoy(sesion, vivo.borrador.fecha, nueva_si_usada=False)
            nombre_de_la_lista = lista.nombre  # tras el commit, leerlo abriría otra transacción
            dominio = _dominio(proyecto)
            codigos: dict[int, tuple[str, bool]] = {}
            for apu in usados:
                codigos[id(apu)] = _al_catalogo(
                    sesion, apu, lista, vivo.borrador.fecha, dominio, libro.archivo, responsable
                )
            items = [_item_del_libro(r, codigos[id(r.apu)][0], dominio) for r in llevar]

            def construir(actual: hoja_borradores.BorradorVivo) -> hoja.Borrador:
                propios = [
                    i
                    for i in actual.borrador.items_base
                    if _hoja_del_origen(i.origen_id) not in hojas
                ]
                return replace(
                    actual.borrador, items_base=(*propios, *items), parametros=parametros
                )

            vivo = hoja_edicion.cambiar_borrador(sesion, huella, vivo.id, vivo.rev, construir)
            faltan = sorted({i.codigo_partida for i in items} - set(vivo.borrador.composiciones))
            if faltan:
                raise LibroSinRenglones(
                    f"La Hoja no pudo valorar {_y([f'«{c}»' for c in faltan])} con la lista "
                    f"«{lista.nombre}»."
                )
            importaciones.anotar(
                vivo,
                importaciones.nueva(
                    "computo",
                    libro.archivo,
                    responsable,
                    f"{importaciones.resumen_de_computo(len(items))} del libro",
                ),
            )
            sesion.commit()
            llevado = vivo.borrador  # fuera del cerrojo otra petición puede cambiarlo
        except BaseException:
            sesion.rollback()
            if nuevo:
                hoja_borradores.descartar(huella, vivo.id)
            else:
                vivo.borrador, vivo.rev, vivo.calculo, vivo.tamano, vivo.importaciones = antes
            raise
    partidas = _partidas_llevadas(llevado, usados, codigos)
    return LibroLlevado(
        borrador_id=vivo.id,
        renglones=len(items),
        partidas=tuple(partidas),
        sin_apu=tuple(sin_apu),
        sin_cantidad=tuple(sin_cantidad),
        lista=nombre_de_la_lista,
        moneda=libro.moneda,
    )
