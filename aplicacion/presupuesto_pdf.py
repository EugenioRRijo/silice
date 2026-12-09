"""El presupuesto de la Hoja en PDF y el APU de cada partida (RF-213; ola 2, línea 4, 2026-11-13).

Dos pasos, cada uno con su prueba (`tests/unit/test_presupuesto_pdf.py`):

1. `documento_de_la_hoja` arma un `DocumentoPdf` (solo textos) con las mismas vistas que pinta la
   Hoja (`aplicacion.hoja_vista`): las cifras salen del servidor, del cálculo del borrador vivo, y
   aquí solo se escriben con coma decimal y punto de miles (`aplicacion.cifras.texto_de_cifra`);
   el IVA es el de la pestaña (`aplicacion.impuestos.con_iva` sobre el total exacto).
2. `pdf_en_bytes` lo dibuja con reportlab (extra `informes`, ya en la capa básica del instalador):
   tamaño carta, la letra Vera que trae reportlab incrustada (tildes, «m³», «≤»), el encabezado de
   la tabla repetido en cada página, «Página n de N» y la obra en el pie, y un APU por página.

**El agrupado**: `documento_de_la_hoja` recibe un `Agrupador` que reparte las filas de la vista en
grupos con título; el servidor suma el subtotal de cada grupo con los totales exactos de sus filas.
`sin_agrupar`: un solo grupo sin título ni subtotal. `por_frente(vivo)` (ronda 1 del árbitro de la
ola 2, hallazgo 8): un grupo por frente, como `vistas/frentes` (`aplicacion.frentes`), o el grupo
único si ningún renglón tiene frente; es el de la ruta por omisión. El agrupador se llama bajo el
cerrojo del borrador, con las cifras del mismo `rev`.

**La maquetación** (pasada en navegador de la ola 2, D3; simulación en la bitácora
`2026-11-14-ola2-navegador.md`): un código se parte solo en un guion y la columna lo cabe entero
en los casos de prueba; la unidad «unidad» entra en la suya; un número no se separa de su «%»
(espacio duro); los encabezados se parten en líneas en vez de pisar la columna vecina; y las
unidades se escriben como en la interfaz («m²», «m³», «día»; `comun/unidades.ts`). Con la traza
del desperdicio (`trazas`, las vigentes de la base que pasa la ruta), el APU lleva, como la
pestaña APU, la neta en «Cantidad», el «Desperdicio (%)» y la «Cantidad con desperdicio».

No escribe nada: ni la base, ni el borrador (`rev` no cambia). Sin FastAPI (RM-1).
"""

from __future__ import annotations

import re
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from aplicacion import frentes, hoja_vista
from aplicacion.cifras import CifraInvalida, cifra_escrita, precision_para, texto_de_cifra
from aplicacion.hoja_borradores import BorradorVivo
from aplicacion.hoja_desperdicio import DesperdicioDeLinea, TrazasDePartida
from aplicacion.hoja_vista import FilaDePresupuesto, Monto, ResumenHoja
from aplicacion.impuestos import ALICUOTA_IVA, con_iva
from aplicacion.plural import plural

TITULO_PRESUPUESTO = "Presupuesto"
TITULO_APU = "Análisis de precio unitario"
SIN_VERSION = "Borrador sin guardar"
SIN_RENGLONES = "El presupuesto no tiene renglones todavía."
SIN_LINEAS = "Sin líneas"
PENDIENTE = "pendiente"
POR_UNIDAD = "Por unidad de partida"
#: Las columnas del APU que son cifras exactas (se escriben sin redondear) y las que son montos.
_EXACTAS = frozenset({"cantidad", "depreciacion"})
_MONTOS = frozenset({"precio", "sueldo"})
_SEVERIDADES = {
    "CRITICO": ("crítico", "críticos"),
    "ERROR": ("error", "errores"),
    "ADVERTENCIA": ("advertencia", "advertencias"),
    "INFO": ("aviso informativo", "avisos informativos"),
}
_NO_SEGURO = re.compile(r"[^A-Za-z0-9._-]")
_LARGO_MAXIMO = 100
#: Lo que una letra no puede dibujar ni el lector de marcas de reportlab admite: los controles C0
#: (salvo tabulador y salto de línea) y los sustitutos sueltos. Pasan a U+FFFD, como en el Excel.
_PROHIBIDOS = re.compile(
    "[" + chr(0) + "-" + chr(8) + chr(11) + "-" + chr(31) + chr(0xD800) + "-" + chr(0xDFFF) + "]"
)
#: Cómo escribe la interfaz las unidades canónicas del servidor (`frontend-desktop/src/comun/
#: unidades.ts`): solo se presentan así; el valor no cambia.
_UNIDADES = {"m2": "m²", "m3": "m³", "dia": "día"}
#: Un número seguido de « %»: el espacio pasa a ser duro (U+00A0, que reportlab no parte).
_NUMERO_Y_PORCIENTO = re.compile(r"(\d) %")
_ESPACIO_DURO = "\\1\u00a0%"
#: Las columnas del APU con la traza del desperdicio, tras «Cantidad» (como la pestaña APU).
DESPERDICIO = "Desperdicio (%)"
CON_DESPERDICIO = "Cantidad con desperdicio"


class PartidaSinApu(LookupError):  # noqa: N818 (como TasaNoDisponible del núcleo)
    """La partida pedida no tiene un APU valorado en el borrador."""


@dataclass(frozen=True, slots=True)
class Encabezado:
    titulo: str
    obra: str
    version: str
    fecha: str
    emitido: str
    moneda: str
    notas: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Renglon:
    numero: str
    partida: str
    descripcion: str
    unidad: str
    cantidad: str
    precio_unitario: str
    total: str


@dataclass(frozen=True, slots=True)
class Grupo:
    """Un grupo de renglones: sin título (el único grupo de `sin_agrupar`) no lleva subtotal."""

    titulo: str
    renglones: tuple[Renglon, ...]
    subtotal: str | None


@dataclass(frozen=True, slots=True)
class LineaDeCierre:
    concepto: str
    monto: str


@dataclass(frozen=True, slots=True)
class TablaDeApu:
    rotulo: str
    columnas: tuple[str, ...]
    filas: tuple[tuple[str, ...], ...]
    subtotal: str


@dataclass(frozen=True, slots=True)
class ApuDelPdf:
    codigo: str
    descripcion: str
    unidad: str
    rendimiento: str
    parametros: str
    tablas: tuple[TablaDeApu, ...]
    cierre: tuple[LineaDeCierre, ...]


@dataclass(frozen=True, slots=True)
class DocumentoPdf:
    encabezado: Encabezado
    grupos: tuple[Grupo, ...]
    totales: tuple[LineaDeCierre, ...]
    notas_finales: tuple[str, ...]
    apus: tuple[ApuDelPdf, ...]


#: Reparte las filas de la vista del presupuesto en grupos (título, filas), en el orden en que se
#: imprimen. La numeración de los renglones sigue de un grupo al siguiente.
Agrupador = Callable[
    [Sequence[FilaDePresupuesto]], Sequence[tuple[str, Sequence[FilaDePresupuesto]]]
]


def sin_agrupar(filas: Sequence[FilaDePresupuesto]) -> list[tuple[str, list[FilaDePresupuesto]]]:
    """Un solo grupo, sin título: el presupuesto como lo muestra la Hoja hoy."""
    return [("", list(filas))]


def por_frente(vivo: BorradorVivo) -> Agrupador:
    """Un grupo por frente, con los del cálculo del borrador (ver la cabecera del módulo)."""

    def agrupar(filas: Sequence[FilaDePresupuesto]) -> list[tuple[str, list[FilaDePresupuesto]]]:
        return frentes.repartir_por_frente(filas, hoja_vista.calculo(vivo)[0])

    return agrupar


# --- las cifras -----------------------------------------------------------------------------------


def _rotulo_del_subtotal(titulo: str) -> str:
    """«Subtotal de FRENTE A»; el del grupo de los renglones sin frente, «Subtotal (sin frente)»."""
    return f"Subtotal {titulo}" if titulo == frentes.SIN_FRENTE else f"Subtotal de {titulo}"


def _dinero(valor: Decimal) -> str:
    with localcontext() as contexto:
        contexto.prec = precision_para(valor)
        return texto_de_cifra(valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _de_monto(monto: Monto | None) -> str:
    return PENDIENTE if monto is None else texto_de_cifra(Decimal(monto.texto))


def _porcentaje(fraccion: Decimal) -> str:
    return texto_de_cifra((fraccion * 100).normalize())


def unidad_escrita(unidad: str) -> str:
    """«m2» → «m²», «m3» → «m³», «dia» → «día»; las demás, tal cual (como la interfaz)."""
    return _UNIDADES.get(unidad, unidad)


def _celda(clave: str, texto: str) -> str:
    """Una celda del APU: las cifras exactas tal cual; los montos a dos decimales. Las celdas ya
    vienen en es-VE (`composicion.filas_desde_composicion`): se leen con `cifra_escrita`, no con
    `Decimal`, que leería «1.000» como uno."""
    if not texto or (clave not in _EXACTAS and clave not in _MONTOS):
        return texto
    try:
        valor = cifra_escrita(texto)
    except CifraInvalida:
        return texto
    return _dinero(valor) if clave in _MONTOS else texto_de_cifra(valor)


# --- el documento --------------------------------------------------------------------------------


def _version(vivo: BorradorVivo) -> str:
    return SIN_VERSION if vivo.version is None else f"Versión {vivo.version}"


def _auditoria(resumen: hoja_vista.ResumenHoja) -> str:
    if not resumen.hallazgos:
        return "Auditoría de Sílice: sin hallazgos."
    partes = [
        plural(h.total, *_SEVERIDADES.get(h.severidad, (h.severidad.lower(),) * 2))
        for h in resumen.hallazgos
    ]
    lista = partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]
    return f"Auditoría de Sílice: {lista}."


def _notas(vivo: BorradorVivo, resumen: ResumenHoja, pendientes: int) -> tuple[str, ...]:
    notas = []
    if vivo.version is not None and resumen.cambios:
        notas.append(
            f"Versión {vivo.version} con {plural(resumen.cambios, 'cambio', 'cambios')} "
            "sin guardar."
        )
    if pendientes:
        notas.append(
            f"{plural(pendientes, 'partida', 'partidas')} sin precio con la lista de esta versión: "
            "no suman al total."
        )
    notas.append(_auditoria(resumen))
    return tuple(notas)


def _grupos(filas: Sequence[FilaDePresupuesto], agrupar: Agrupador) -> tuple[Grupo, ...]:
    repartidas = list(agrupar(filas))
    solo = len(repartidas) == 1 and not repartidas[0][0]
    numero, grupos = 0, []
    for titulo, del_grupo in repartidas:
        renglones = []
        for fila in del_grupo:
            numero += 1
            renglones.append(
                Renglon(
                    str(numero),
                    fila.partida,
                    fila.descripcion,
                    fila.unidad,
                    fila.cantidad,
                    _de_monto(fila.pu),
                    _de_monto(fila.total),
                )
            )
        subtotal = sum(
            (Decimal(f.total.exacto) for f in del_grupo if f.total is not None), Decimal(0)
        )
        grupos.append(Grupo(titulo, tuple(renglones), None if solo else _dinero(subtotal)))
    return tuple(grupos)


def _totales(total_exacto: str) -> tuple[LineaDeCierre, ...]:
    alicuota = Decimal(str(ALICUOTA_IVA.valor))
    impuestos = con_iva(Decimal(total_exacto), alicuota)
    return (
        LineaDeCierre("Subtotal sin IVA", _dinero(impuestos.subtotal)),
        LineaDeCierre(f"IVA ({_porcentaje(alicuota)} %)", _dinero(impuestos.iva)),
        LineaDeCierre("Total con IVA", _dinero(impuestos.total)),
    )


def _parametros(vivo: BorradorVivo) -> str:
    p = vivo.borrador.parametros
    return (
        f"FCAS {texto_de_cifra(p.fcas.normalize())} · Bono de alimentación "
        f"{texto_de_cifra(p.bono_alimentacion.normalize())} · Administración "
        f"{_porcentaje(p.administracion)} % · Utilidad {_porcentaje(p.utilidad)} %"
    )


def _tabla(grupo: hoja_vista.GrupoDeApu, desperdicios: Sequence[DesperdicioDeLinea]) -> TablaDeApu:
    """Un rubro del APU. En Materiales con alguna traza, como la pestaña APU: «Cantidad» es la
    neta de la línea con traza, y tras ella van «Desperdicio (%)» y «Cantidad con desperdicio» (la
    que multiplica el precio); una línea sin traza deja esas dos vacías."""
    claves = [c.clave for c in grupo.columnas]
    columnas = [c.rotulo for c in grupo.columnas]
    filas = [[_celda(c, fila.get(c, "")) for c in claves] for fila in grupo.filas]
    if grupo.clave == "materiales" and desperdicios and "cantidad" in claves:
        donde = claves.index("cantidad")
        columnas[donde + 1 : donde + 1] = [DESPERDICIO, CON_DESPERDICIO]
        por_fila = {d.fila: d for d in desperdicios}
        for numero, fila in enumerate(filas, start=1):
            traza = por_fila.get(numero)
            if traza is None:
                fila[donde + 1 : donde + 1] = ["", ""]
            else:
                fila[donde : donde + 1] = [traza.neta, traza.porcentaje, fila[donde]]
    return TablaDeApu(
        grupo.rotulo,
        tuple(columnas),
        tuple(tuple(fila) for fila in filas),
        _de_monto(grupo.subtotal),
    )


def _detalle_del_apu(
    vivo: BorradorVivo, codigo: str, trazas: TrazasDePartida | None
) -> hoja_vista.DetalleDeApu:
    """El detalle del APU de `codigo`. La vista solo da None sin partidas y `codigo` sale de ella:
    si aun así llega None, es un defecto del programa, no un dato de la persona."""
    detalle = hoja_vista.vista_apu(vivo, codigo, trazas=trazas).detalle
    if detalle is None:
        raise RuntimeError(
            f"La partida «{codigo}» no trae el detalle de su APU: no se puede armar el PDF."
        )
    return detalle


def _apu(detalle: hoja_vista.DetalleDeApu, parametros: str) -> ApuDelPdf:
    return ApuDelPdf(
        codigo=detalle.codigo,
        descripcion=detalle.descripcion,
        unidad=detalle.unidad,
        rendimiento=detalle.rendimiento,
        parametros=parametros,
        tablas=tuple(_tabla(grupo, detalle.desperdicios) for grupo in detalle.grupos),
        cierre=tuple(LineaDeCierre(f.concepto, _de_monto(f.monto)) for f in detalle.cierre),
    )


def documento_de_la_hoja(
    vivo: BorradorVivo,
    hoy: date,
    *,
    partida: str | None = None,
    agrupar: Agrupador = sin_agrupar,
    trazas: TrazasDePartida | None = None,
) -> DocumentoPdf:
    """El documento del borrador vivo: el presupuesto y un APU por partida valorada; con
    `partida`, solo su APU (`PartidaSinApu` si no tiene uno valorado). Todo bajo el cerrojo del
    borrador: las cifras son las de un mismo `rev`. `trazas` da las trazas vigentes del
    desperdicio de una partida (las de la base; las del borrador se leen siempre), como en la
    vista del APU."""
    with vivo.cerrojo:
        resumen = hoja_vista.resumen(vivo)
        vista = hoja_vista.vista_presupuesto(vivo)
        codigos = [p.codigo for p in hoja_vista.vista_apu(vivo).partidas]
        if partida is not None and partida not in codigos:
            raise PartidaSinApu(
                f"La partida «{partida}» no tiene un APU valorado en este borrador."
            )
        parametros = _parametros(vivo)
        apus = tuple(
            _apu(_detalle_del_apu(vivo, codigo, trazas), parametros)
            for codigo in ([partida] if partida is not None else codigos)
        )
        fecha = vivo.borrador.fecha
        grupos = _grupos(vista.filas, agrupar) if partida is None else ()
    pendientes = sum(1 for f in vista.filas if f.pu is None)
    encabezado = Encabezado(
        titulo=TITULO_APU if partida is not None else TITULO_PRESUPUESTO,
        obra=vivo.proyecto,
        version=_version(vivo),
        fecha=f"{fecha:%d/%m/%Y}",
        emitido=f"{hoy:%d/%m/%Y}",
        moneda=vista.moneda,
        notas=_notas(vivo, resumen, pendientes),
    )
    if partida is not None:
        return DocumentoPdf(encabezado, (), (), (), apus)
    return DocumentoPdf(
        encabezado,
        grupos,
        _totales(vista.total.exacto),
        (
            "El IVA va sobre el total del presupuesto, nunca dentro del APU. Alícuota: "
            f"{ALICUOTA_IVA.fuente}.",
        ),
        apus,
    )


def nombre_del_pdf(codigo: str | None, *, partida: str | None = None) -> str:
    """`presupuesto_{código}.pdf` o `apu_{código}_{partida}.pdf`, con cada carácter fuera de
    A-Z a-z 0-9 . _ - cambiado por «_» y cada parte acotada (el recorte va antes)."""

    def seguro(texto: str) -> str:
        return _NO_SEGURO.sub("_", texto[:_LARGO_MAXIMO]) or "version"

    version = "borrador" if codigo is None else seguro(codigo)
    if partida is not None:
        return f"apu_{version}_{seguro(partida)}.pdf"
    return f"presupuesto_{version}.pdf"


# --- el dibujo -----------------------------------------------------------------------------------

# `aplicacion/hallazgos_pdf.py` (el informe de hallazgos de un libro) usa de aquí, sin copiarlos,
# estos privados: `_LETRA`, `_NEGRITA`, `_registrar_letras`, `_limpio`, `_NO_SEGURO`,
# `_LARGO_MAXIMO` y `_SEVERIDADES`. Quien los renombre o los quite debe ajustar ese módulo.
_LETRA, _NEGRITA = "SiliceVera", "SiliceVera-Negrita"
#: Cada petición corre en su hilo: dos descargas en frío a la vez registrarían la letra dos veces
#: (la segunda reemplazaría a la que el primero ya usa).
_CERROJO_DE_LETRAS = threading.Lock()


# reportlab no trae tipos y `types-reportlab` no está entre las dependencias: la primera
# importación de cada módulo suyo en este archivo lleva `# type: ignore[import-untyped]` (mypy
# avisa una vez por módulo) y `_Numerado` hereda de un `Canvas` sin tipos (`misc`).
def _registrar_letras() -> None:
    """La letra Vera que trae reportlab (licencia de Bitstream Vera), incrustada: dibuja las
    tildes, «m³» y «≤», que la Helvetica de la norma PDF no tiene (simulación de la bitácora).
    Segura entre hilos: solo uno la registra."""
    from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
    from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]

    if _LETRA in pdfmetrics.getRegisteredFontNames():
        return
    with _CERROJO_DE_LETRAS:
        if _LETRA not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(_LETRA, "Vera.ttf"))
            pdfmetrics.registerFont(TTFont(_NEGRITA, "VeraBd.ttf"))


def _limpio(texto: str) -> str:
    return _PROHIBIDOS.sub("�", texto)


@dataclass(frozen=True, slots=True)
class _Estilos:
    """Los estilos de párrafo del PDF (reportlab se importa al armarlos, no al cargar el módulo)."""

    normal: Any
    celda: Any
    negrita: Any
    derecha: Any
    titulo_derecha: Any
    titulo: Any
    subtitulo: Any
    rotulo: Any


def _estilos() -> _Estilos:
    from reportlab.lib.enums import TA_RIGHT  # type: ignore[import-untyped]
    from reportlab.lib.styles import ParagraphStyle  # type: ignore[import-untyped]

    normal = ParagraphStyle("normal", fontName=_LETRA, fontSize=8, leading=10)
    # un código largo se parte en su guion, no a media palabra (D3)
    celda = ParagraphStyle("celda", parent=normal, fontSize=7.5, leading=9, embeddedHyphenation=1)
    negrita = ParagraphStyle("negrita", parent=celda, fontName=_NEGRITA)
    return _Estilos(
        normal=normal,
        celda=celda,
        negrita=negrita,
        derecha=ParagraphStyle("derecha", parent=celda, alignment=TA_RIGHT),
        titulo_derecha=ParagraphStyle("titulo_derecha", parent=negrita, alignment=TA_RIGHT),
        titulo=ParagraphStyle("titulo", parent=normal, fontName=_NEGRITA, fontSize=15, leading=19),
        subtitulo=ParagraphStyle("sub", parent=normal, fontName=_NEGRITA, fontSize=11, leading=14),
        rotulo=ParagraphStyle("rotulo", parent=normal, fontName=_NEGRITA, fontSize=9, leading=12),
    )


def _parrafo(texto: str, estilo: Any) -> Any:
    from reportlab.platypus import Paragraph  # type: ignore[import-untyped]

    return Paragraph(_NUMERO_Y_PORCIENTO.sub(_ESPACIO_DURO, escape(_limpio(texto))), estilo)


def _titulos(textos: Sequence[str], desde: int, estilos: _Estilos) -> list[Any]:
    """Los encabezados de una tabla como párrafos: se parten en líneas en vez de pisar la columna
    vecina; a la derecha desde la columna `desde`, como sus cifras."""
    return [
        _parrafo(x, estilos.titulo_derecha if i >= desde else estilos.negrita)
        for i, x in enumerate(textos)
    ]


def _estilo_base_de_tabla() -> list[tuple[object, ...]]:
    from reportlab.lib import colors  # type: ignore[import-untyped]

    return [
        ("FONT", (0, 0), (-1, -1), _LETRA, 7.5),
        ("FONT", (0, 0), (-1, 0), _NEGRITA, 7.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e0e0")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#a8a8a8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]


def _encabezado_del_pdf(e: Encabezado, estilos: _Estilos) -> list[Any]:
    from reportlab.platypus import Spacer

    normal = estilos.normal
    partes = [
        _parrafo(e.titulo, estilos.titulo),
        _parrafo(e.obra, estilos.subtitulo),
        Spacer(1, 4),
        _parrafo(e.version, normal),
        _parrafo(f"Fecha del presupuesto: {e.fecha}", normal),
        _parrafo(f"Emitido el {e.emitido}", normal),
        _parrafo(f"Moneda: {e.moneda}", normal),
    ]
    partes += [_parrafo(nota, normal) for nota in e.notas]
    return [*partes, Spacer(1, 10)]


def _filas_de_los_grupos(
    grupos: Sequence[Grupo], estilos: _Estilos
) -> tuple[list[list[object]], list[tuple[object, ...]]]:
    """Las filas de la tabla del presupuesto (título, renglones y subtotal de cada grupo) y los
    estilos que piden; sin ningún renglón en ningún grupo, la fila que lo dice."""
    filas: list[list[object]] = []
    estilo: list[tuple[object, ...]] = []
    if not any(g.renglones for g in grupos):
        filas.append([_parrafo(SIN_RENGLONES, estilos.celda), "", "", "", "", "", ""])
        estilo.append(("SPAN", (0, 1), (-1, 1)))
        return filas, estilo
    for grupo in grupos:
        # el índice de fila cuenta la de encabezado que antecede a `filas`
        if grupo.titulo:
            filas.append([_parrafo(grupo.titulo, estilos.negrita), "", "", "", "", "", ""])
            n = len(filas)
            estilo.append(("SPAN", (0, n), (-1, n)))
        for r in grupo.renglones:
            filas.append(
                [
                    r.numero,
                    _parrafo(r.partida, estilos.celda),
                    _parrafo(r.descripcion, estilos.celda),
                    _parrafo(unidad_escrita(r.unidad), estilos.celda),
                    _parrafo(r.cantidad, estilos.derecha),
                    r.precio_unitario,
                    r.total,
                ]
            )
        if grupo.subtotal is not None:
            filas.append(
                [
                    _parrafo(_rotulo_del_subtotal(grupo.titulo), estilos.negrita),
                    "",
                    "",
                    "",
                    "",
                    "",
                    grupo.subtotal,
                ]
            )
            n = len(filas)
            estilo += [("SPAN", (0, n), (-2, n)), ("FONT", (-1, n), (-1, n), _NEGRITA, 7.5)]
    return filas, estilo


def _presupuesto_del_pdf(documento: DocumentoPdf, moneda: str, estilos: _Estilos) -> list[Any]:
    from reportlab.lib import colors
    from reportlab.lib.units import cm  # type: ignore[import-untyped]
    from reportlab.platypus import KeepTogether, Spacer, Table, TableStyle

    # simulación de D3: el código y la unidad «unidad» caben enteros; los montos se ciñen
    anchos = [0.8 * cm, 3.0 * cm, 5.6 * cm, 1.5 * cm, 1.9 * cm, 2.9 * cm, 2.8 * cm]
    encabezados = _titulos(
        [
            "N°",
            "Código",
            "Descripción",
            "Unidad",
            "Cantidad",
            f"Precio unitario ({moneda})",
            f"Total ({moneda})",
        ],
        4,
        estilos,
    )
    filas_de_grupos, estilo_de_grupos = _filas_de_los_grupos(documento.grupos, estilos)
    estilo = _estilo_base_de_tabla() + [("ALIGN", (4, 0), (-1, -1), "RIGHT")] + estilo_de_grupos
    tabla = Table([encabezados, *filas_de_grupos], colWidths=anchos, repeatRows=1)
    tabla.setStyle(TableStyle(estilo))
    totales = Table(
        [
            [
                _parrafo(t.concepto, estilos.negrita),
                _parrafo(f"{t.monto} {moneda}", estilos.derecha),
            ]
            for t in documento.totales
        ],
        colWidths=[5 * cm, 4 * cm],
        hAlign="RIGHT",
    )
    totales.setStyle(TableStyle([("LINEABOVE", (0, -1), (-1, -1), 0.75, colors.black)]))
    notas = [_parrafo(n, estilos.normal) for n in documento.notas_finales]
    return [tabla, Spacer(1, 8), KeepTogether([totales]), Spacer(1, 8), *notas]


def _fila_de_linea_de_apu(
    fila: Sequence[str], unidad: int | None, estilos: _Estilos
) -> list[object]:
    return [
        _parrafo(c, estilos.celda) if i == 0 else unidad_escrita(c) if i == unidad else c
        for i, c in enumerate(fila)
    ]


def _tabla_del_apu(t: TablaDeApu, estilos: _Estilos) -> list[Any]:
    from reportlab.lib.pagesizes import letter  # type: ignore[import-untyped]
    from reportlab.lib.units import cm
    from reportlab.platypus import Spacer, Table, TableStyle

    ancho = letter[0] - 3 * cm
    columnas = len(t.columnas)
    filas: list[list[object]] = [_titulos(t.columnas, 1, estilos)]
    unidad = t.columnas.index("Unidad") if "Unidad" in t.columnas else None
    estilo = _estilo_base_de_tabla() + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]
    if not t.filas:
        filas.append([_parrafo(SIN_LINEAS, estilos.celda)] + [""] * (columnas - 1))
        estilo.append(("SPAN", (0, 1), (-1, 1)))
    filas += [_fila_de_linea_de_apu(f, unidad, estilos) for f in t.filas]
    filas.append(
        [_parrafo(POR_UNIDAD, estilos.negrita)] + [""] * (columnas - 2) + [f"{t.subtotal}"]
    )
    n = len(filas) - 1
    estilo += [("SPAN", (0, n), (-2, n)), ("FONT", (-1, n), (-1, n), _NEGRITA, 7.5)]
    resto = (ancho - 7.5 * cm) / max(columnas - 1, 1)
    tabla = Table(filas, colWidths=[7.5 * cm] + [resto] * (columnas - 1), repeatRows=1)
    tabla.setStyle(TableStyle(estilo))
    return [_parrafo(t.rotulo, estilos.rotulo), tabla, Spacer(1, 6)]


def _apu_del_pdf(a: ApuDelPdf, moneda: str, estilos: _Estilos) -> list[Any]:
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import Spacer, Table, TableStyle

    partes = [
        _parrafo(TITULO_APU, estilos.subtitulo),
        _parrafo(f"{a.codigo} · {a.descripcion}", estilos.rotulo),
        _parrafo(
            f"Unidad: {unidad_escrita(a.unidad)} · Rendimiento: {a.rendimiento} "
            f"{unidad_escrita(a.unidad)} por día",
            estilos.normal,
        ),
        _parrafo(a.parametros, estilos.normal),
        Spacer(1, 6),
    ]
    for t in a.tablas:
        partes += _tabla_del_apu(t, estilos)
    cierre = Table(
        [
            [_parrafo(c.concepto, estilos.celda), _parrafo(f"{c.monto} {moneda}", estilos.derecha)]
            for c in a.cierre
        ],
        colWidths=[6 * cm, 4 * cm],
        hAlign="RIGHT",
    )
    cierre.setStyle(TableStyle([("LINEABOVE", (0, -1), (-1, -1), 0.75, colors.black)]))
    return [*partes, _parrafo("Cierre", estilos.rotulo), cierre]


def _lienzo_numerado(pie: str) -> type:
    """El lienzo que numera «Página n de N»: guarda las páginas y las dibuja al final, cuando ya
    se sabe N."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

    class _Numerado(Canvas):  # type: ignore[misc]  # `Canvas` no tiene tipos: es Any
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, **kwargs)
            self._paginas: list[dict[str, object]] = []

        def showPage(self) -> None:  # noqa: N802 (la API de reportlab)
            self._paginas.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            total = len(self._paginas)
            for numero, estado in enumerate(self._paginas, start=1):
                self.__dict__.update(estado)
                self.setFont(_LETRA, 7)
                self.setFillColor(colors.HexColor("#525252"))
                self.drawString(1.5 * cm, 1 * cm, pie[:150])
                self.drawRightString(letter[0] - 1.5 * cm, 1 * cm, f"Página {numero} de {total}")
                super().showPage()
            super().save()

    return _Numerado


def pdf_en_bytes(documento: DocumentoPdf) -> bytes:
    """El PDF del documento, en carta vertical. Todo texto de la persona se escapa: un «<b>» en una
    descripción se ve tal cual, no se interpreta."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.platypus import PageBreak, SimpleDocTemplate

    _registrar_letras()
    e = documento.encabezado
    moneda = _limpio(e.moneda)
    estilos = _estilos()
    historia = _encabezado_del_pdf(e, estilos)
    if documento.grupos or documento.totales:
        historia += _presupuesto_del_pdf(documento, moneda, estilos)
    for n, a in enumerate(documento.apus):
        if n or documento.grupos or documento.totales:
            historia.append(PageBreak())
        historia += _apu_del_pdf(a, moneda, estilos)
    pie = _limpio(f"Sílice · {e.obra} · {e.version}")
    salida = BytesIO()
    SimpleDocTemplate(
        salida,
        pagesize=letter,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.8 * cm,
        title=_limpio(f"{e.titulo} · {e.obra}"),
        author="Sílice",
        creator="Sílice",
    ).build(historia, canvasmaker=_lienzo_numerado(pie))
    return salida.getvalue()
