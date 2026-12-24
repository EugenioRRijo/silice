"""Informe PDF del caso TI-001: APU, presupuesto, plan, curva, punto de equilibrio y auditoría.

Los datos del caso están en `tests/fixtures/caso_ti001.py`; el cálculo adicional (recálculo,
pruebas de control, sensibilidad, punto de equilibrio) en `scripts/analisis_ti001.py`; la
auditoría del programa del 30/09/2026 en `scripts/auditoria_ti001.py`. Necesita el extra
`informes` (reportlab y matplotlib).

Uso::

    uv run --extra informes python scripts/informe_ti001.py --salida TI-001_informe.pdf
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    CondPageBreak,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.verification.directivas import codigos_en_etiqueta  # noqa: E402
from scripts import analisis_ti001 as an  # noqa: E402
from scripts import auditoria_ti001 as ap  # noqa: E402
from scripts.informe_ti001_graficas import (  # noqa: E402
    AZUL,
    TINTA,
    TINTA2,
    f,
    grafica_composicion,
    grafica_curva,
    grafica_equilibrio,
    grafica_gantt,
    nombre_periodo,
)
from tests.fixtures import caso_ti001 as caso  # noqa: E402

SALIDA_POR_DEFECTO = "TI-001_informe.pdf"


# Colores de reportlab sobre la paleta de `informe_ti001_graficas`
C_AZUL = colors.HexColor(AZUL)
C_CAB = colors.HexColor("#1f3b5c")
C_SUAVE = colors.HexColor("#eef3fa")
C_LINEA = colors.HexColor("#c9ced6")
C_OK = colors.HexColor("#e7f5ee")
C_MAL = colors.HexColor("#fdecea")


# ---------------------------------------------------------------------------------------------
# Formato
# ---------------------------------------------------------------------------------------------


def cant(valor) -> str:
    d = Decimal(valor).normalize()
    dec = max(0, -d.as_tuple().exponent)
    return f(valor, min(dec, 4))


ss = getSampleStyleSheet()
H1 = ParagraphStyle(
    "H1", parent=ss["Heading1"], fontSize=15, textColor=C_CAB, spaceBefore=4, spaceAfter=6
)
H2 = ParagraphStyle(
    "H2", parent=ss["Heading2"], fontSize=11.5, textColor=C_CAB, spaceBefore=8, spaceAfter=4
)
H3 = ParagraphStyle(
    "H3", parent=ss["Heading3"], fontSize=9.5, textColor=C_CAB, spaceBefore=6, spaceAfter=2
)
P = ParagraphStyle("P", parent=ss["BodyText"], fontSize=8.6, leading=11.2, spaceAfter=4)
PS = ParagraphStyle("PS", parent=P, fontSize=7.4, leading=9.2, textColor=colors.HexColor(TINTA2))
CEL = ParagraphStyle("CEL", parent=P, fontSize=7.2, leading=8.6, spaceAfter=0)
CELB = ParagraphStyle("CELB", parent=CEL, fontName="Helvetica-Bold")
CELW = ParagraphStyle("CELW", parent=CEL, fontName="Helvetica-Bold", textColor=colors.white)


def c(texto, estilo=CEL):
    return Paragraph(str(texto), estilo)


def tabla(filas, anchos, cab=True, num_cols=(), total=False, zebra=True, extra=None):
    datos = [
        [
            c(x, CELW) if (cab and i == 0) else (x if isinstance(x, Paragraph) else c(x))
            for x in fila
        ]
        for i, fila in enumerate(filas)
    ]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cab else 0)
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.25, C_LINEA),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if cab:
        estilo.append(("BACKGROUND", (0, 0), (-1, 0), C_CAB))
    if zebra:
        for i in range(1 if cab else 0, len(filas)):
            if i % 2 == 0:
                estilo.append(("BACKGROUND", (0, i), (-1, i), C_SUAVE))
    if total:
        estilo.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dde6f2")))
    t.setStyle(TableStyle(estilo + (extra or [])))
    for col in num_cols:
        for fila in datos[1 if cab else 0 :]:
            if isinstance(fila[col], Paragraph):
                fila[col].style = ParagraphStyle("n", parent=fila[col].style, alignment=2)
    return t


@dataclass
class _Datos:
    """Lo que el informe toma del caso y del análisis; lo comparten todas las secciones."""

    res: Any
    pres: Any
    inf: Any
    grupos: dict
    pe: dict
    controles: list
    sens: list
    verif: list
    par: Any
    num: dict
    cd_total: Decimal
    n_graves: int
    detectados: int
    orden: tuple
    frente: dict
    ancho: float


def _pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor(TINTA2))
    canvas.drawString(
        15 * mm,
        9 * mm,
        "TI-001 - Instalacion de laptops HP, canalizacion, cableado y servidor en rack - Analisis de precios auditado",
    )
    canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"Pagina {doc.page}")
    canvas.setStrokeColor(C_LINEA)
    canvas.line(15 * mm, 12 * mm, A4[0] - 15 * mm, 12 * mm)
    canvas.restoreState()


def _portada(d: _Datos) -> list:
    pres, inf, grupos, pe, controles, cd_total, n_graves, detectados, ancho = (
        d.pres,
        d.inf,
        d.grupos,
        d.pe,
        d.controles,
        d.cd_total,
        d.n_graves,
        d.detectados,
        d.ancho,
    )
    flujo = []
    flujo += [Spacer(1, 18 * mm)]
    flujo += [
        Paragraph(
            "Analisis de Precios Unitarios auditado",
            ParagraphStyle("t0", parent=H1, fontSize=22, leading=26),
        )
    ]
    flujo += [
        Paragraph(
            "Instalacion de 12 laptops HP con red cableada Cat 6, canalizacion EMT y servidor en rack",
            ParagraphStyle(
                "t1", parent=H2, fontSize=13, leading=16, textColor=colors.HexColor(TINTA)
            ),
        )
    ]
    flujo += [Spacer(1, 4 * mm)]
    flujo += [
        Paragraph(
            f"Presupuesto <b>{caso.CODIGO}</b> - fecha {caso.FECHA:%d/%m/%Y} - moneda USD - plazo 10 dias habiles",
            P,
        )
    ]
    flujo += [Spacer(1, 6 * mm)]
    kpis = [
        ["Precio total del contrato", f"{f(pres.total)} USD"],
        ["Costo directo", f"{f(cd_total)} USD"],
        ["Partidas / renglones de computo", f"{len(grupos)} / {len(pres.partidas)}"],
        ["Cierre de la curva de inversion", f"{f(pres.total_curva)} USD (100,00 %)"],
        [
            "Punto de equilibrio",
            f"{f(pe['PE'])} USD - {f(pe['PE_pct'])} % del contrato - {nombre_periodo(pe['periodo'])}",
        ],
        [
            "Auditoria automatica (7 reglas)",
            f"{'CUMPLE' if inf.cumple else 'NO CUMPLE'} - {n_graves} errores, {len(inf.hallazgos)} avisos informativos",
        ],
        [
            "Pruebas de control de la auditoria",
            f"{detectados} de {len(controles)} errores sembrados detectados",
        ],
        ["Auditoria del programa", ap.VEREDICTO_CORTO],
    ]
    t = Table([[c(k, CELB), c(v)] for k, v in kpis], colWidths=[62 * mm, ancho - 62 * mm])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, C_LINEA),
                ("BACKGROUND", (0, 0), (0, -1), C_SUAVE),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    flujo += [t, Spacer(1, 8 * mm)]
    flujo += [
        Paragraph(
            "<b>Naturaleza de los datos.</b> Caso construido con fines academicos: la oficina, la topologia de red, "
            "los rendimientos y el plan son supuestos declarados; no es una obra ejecutada. Los precios de los insumos "
            "son referencias publicadas: listados MaPreX v26.0.0.1 de julio de 2026 (materiales y equipos al 09/07/2026; "
            "mano de obra al 01/07/2026), convertidos de bolivares a USD con la tasa que declara el propio listado, "
            "633,3644 Bs/USD al 01/07/2026. Las laptops y el servidor HP se valoran con la referencia de categoria de "
            "MaPreX (laptop i7, OFI058; servidor en rack i7, OFI131), no con una cotizacion de HP: ver la seccion de sensibilidad.",
            PS,
        ),
        Paragraph(
            "Calculado con el sistema de generacion y auditoria de APU (motor puro en Decimal, sin redondeos intermedios; "
            "redondeo a 2 decimales solo al presentar). Cantidades extraidas de <i>topologia_oficina.csv</i> por el adaptador "
            "telecom; auditoria de las siete reglas R1-R7 generada siempre.",
            PS,
        ),
    ]
    flujo += [PageBreak()]
    return flujo


def _resumen(d: _Datos) -> list:
    pres, inf, grupos, pe, controles, detectados = (
        d.pres,
        d.inf,
        d.grupos,
        d.pe,
        d.controles,
        d.detectados,
    )
    flujo = []
    flujo += [Paragraph("1. Resumen ejecutivo", H1)]
    lap = grupos["TI-LAP"]
    peso_equipos = (
        (
            grupos["TI-LAP"]["total"]
            + grupos["TI-SRV"]["total"]
            + grupos["TI-SW"]["total"]
            + grupos["TI-UPS"]["total"]
            + grupos["TI-RACK"]["total"]
        )
        / pres.total
        * 100
    )
    flujo += [
        Paragraph(
            f"El contrato vale <b>{f(pres.total)} USD</b>. De ese total, {f(peso_equipos, 1)} % es suministro de equipos "
            f"(laptops, servidor, switch, UPS y rack) y el resto es infraestructura pasiva: canalizacion EMT, salidas "
            f"de datos, cable UTP Cat 6 y certificacion. Solo las 12 laptops suman {f(lap['total'])} USD "
            f"({f(lap['total'] / pres.total * 100, 1)} %), asi que su precio de referencia es el supuesto que mas pesa.",
            P,
        ),
        Paragraph(
            f"La auditoria automatica <b>{'cumple' if inf.cumple else 'no cumple'}</b>: ninguna de las siete reglas encuentra errores. "
            f"Los {len(inf.hallazgos)} avisos informativos son de R4. El adaptador guarda el origen y el destino de cada tramo "
            "como especificaciones tecnicas, y R4 no los encuentra en el texto del APU. Se registra como hallazgo del programa "
            "(ver la seccion 2).",
            P,
        ),
        Paragraph(
            f"Se sembraron {len(controles)} errores conocidos para probar la auditoria y se detectaron {detectados}. "
            "El que se escapa revela un defecto de R4, que compara especificaciones por subcadena. "
            f"El punto de equilibrio llega con el {f(pe['PE_pct'])} % del contrato valuado, "
            f"durante el {nombre_periodo(pe['periodo'])} del plan.",
            P,
        ),
    ]
    flujo += [grafica_composicion(d.grupos, d.pres)]
    return flujo


def _auditoria_del_programa(d: _Datos) -> list:
    ancho = d.ancho
    flujo = []
    flujo += [PageBreak(), Paragraph("2. Auditoria del programa", H1)]
    for parrafo in ap.RESUMEN:
        flujo += [Paragraph(parrafo, P)]
    flujo += [Paragraph("2.1 Comprobaciones automaticas", H2)]
    flujo += [
        tabla([["Comprobacion", "Resultado"]] + ap.COMPROBACIONES, [95 * mm, ancho - 95 * mm])
    ]
    flujo += [Paragraph("2.2 Hallazgos", H2)]
    flujo += [
        tabla(
            [["#", "Sev.", "Donde", "Hallazgo y escenario", "Recomendacion"]] + ap.HALLAZGOS,
            [8 * mm, 15 * mm, 34 * mm, 72 * mm, ancho - 129 * mm],
        )
    ]
    if ap.FORTALEZAS:
        flujo += [Paragraph("2.3 Fortalezas", H2)]
        for x in ap.FORTALEZAS:
            flujo += [Paragraph(f"- {x}", P)]
    return flujo


def _premisas(d: _Datos) -> list:
    par, ancho = d.par, d.ancho
    flujo = []
    flujo += [PageBreak(), Paragraph("3. Premisas del calculo", H1)]
    flujo += [
        tabla(
            [
                ["Parametro", "Valor", "Fuente / criterio"],
                [
                    "Tasa de cambio",
                    "633,3644 Bs/USD",
                    "Declarada en el listado MaPreX de mano de obra (01/07/2026)",
                ],
                [
                    "FCAS (prestaciones)",
                    f"{f(par.fcas * 100, 0)} %",
                    "Parametro por defecto del sistema (decision D4: sin fuente normativa)",
                ],
                [
                    "Bono de alimentacion",
                    f"{f(par.bono_alimentacion, 4)} USD/obrero-dia",
                    "Bono MaPreX del electricista de 1ra N5 (19-215); el contrato admite un bono unico",
                ],
                ["Administracion", f"{f(par.administracion * 100, 0)} %", "Sobre el costo directo"],
                [
                    "Utilidad",
                    f"{f(par.utilidad * 100, 0)} %",
                    "En cascada sobre costo directo + administracion (factor 1,265)",
                ],
                [
                    "Rendimientos",
                    "Estimados",
                    "Supuestos declarados del caso; no son rendimientos medidos en obra",
                ],
                [
                    "Equipos",
                    "Precio x factor",
                    "Factor Cop/Depr. de equipos.pdf (1,0 = alquiler diario)",
                ],
                [
                    "Laptops y servidor",
                    "Suministro",
                    "Entran como material (se entregan al cliente); precio de adquisicion de equipos.pdf",
                ],
            ],
            [38 * mm, 36 * mm, ancho - 74 * mm],
        )
    ]
    flujo += [
        Paragraph("Formula aplicada (especificacion del sistema, sin redondeos intermedios)", H3)
    ]
    flujo += [
        Paragraph(
            "materiales = suma(cantidad x precio), sin dividir entre el rendimiento - equipos = suma(cantidad x precio x depreciacion) / rendimiento - "
            "mano de obra = [suma(obreros x jornal x (1 + FCAS)) + bono x obreros] / rendimiento - costo directo = materiales + equipos + mano de obra - "
            "precio unitario = costo directo x 1,15 x 1,10.",
            P,
        )
    ]
    flujo += [Paragraph("Supuestos de ingenieria", H3)]
    for s in [
        "Oficina de una planta con cuarto tecnico: zona A (6 puestos), zona B (5 puestos) y recepcion (1 puesto, impresora y 1 salida de reserva). Son 14 salidas de datos: 12 puestos + 2.",
        "Troncales EMT de 1 pulg desde el cuarto tecnico, porque por una de 3/4 pulg no caben seis cables Cat 6 con 40 % de ocupacion. Bajantes EMT de 3/4 pulg de 3 m por salida. Reserva de canalizacion: 5 %.",
        "Un tramo UTP Cat 6 por salida, desde el rack, sin empalmes. Reserva del 10 % (curvas y holgura en el rack y en la salida). Cada enlace permanente se certifica y se etiqueta en los dos extremos.",
        "Rack de piso cerrado 42U. Aloja el patch panel de 24 puertos, el switch administrable de 48 puertos, la UPS de 3000 VA y el servidor.",
        "Los rendimientos, en unidades por dia, se leen en cada APU. Dos frentes trabajan en paralelo: la cuadrilla electrica y el tecnico de redes.",
    ]:
        flujo += [Paragraph(f"- {s}", P)]
    return flujo


def _computos(d: _Datos) -> list:
    pres, orden, ancho = d.pres, d.orden, d.ancho
    flujo = []
    flujo += [PageBreak(), Paragraph("4. Computos metricos trazables", H1)]
    flujo += [
        Paragraph(
            "Cada cantidad sale de una fila de <i>topologia_oficina.csv</i> (origen_id). Los tramos se calculan con la regla parametrica del adaptador, <i>longitud_m x (1 + reserva)</i>, y R1 la vuelve a evaluar. Las cantidades de salidas y certificaciones las comprueba R5 con los balances {TI-LAP} + 2 y {TI-PTO}.",
            P,
        )
    ]
    filas = [["Origen", "Tipo", "Partida", "Descripcion", "Regla / parametros", "Cantidad", "Und"]]
    for p in sorted(
        pres.partidas, key=lambda x: (orden.index(x.item.codigo_partida), x.item.origen_id)
    ):
        it = p.item
        regla = (
            f"{f(it.parametros['longitud_m'], 1)} x (1 + {f(it.parametros['reserva'], 2)})"
            if it.regla
            else (
                "balance " + it.especificaciones["_balance"]
                if "_balance" in it.especificaciones
                else "tabular"
            )
        )
        filas.append(
            [
                it.origen_id,
                it.origen_tipo.value,
                it.codigo_partida,
                it.descripcion,
                regla,
                cant(it.cantidad),
                it.unidad,
            ]
        )
    flujo += [
        tabla(
            filas,
            [18 * mm, 13 * mm, 17 * mm, 64 * mm, 34 * mm, 17 * mm, ancho - 163 * mm],
            num_cols=(5,),
        )
    ]
    return flujo


def _presupuesto(d: _Datos) -> list:
    pres, grupos, pe, num, cd_total, orden, ancho = (
        d.pres,
        d.grupos,
        d.pe,
        d.num,
        d.cd_total,
        d.orden,
        d.ancho,
    )
    flujo = []
    flujo += [PageBreak(), Paragraph("5. Presupuesto", H1)]
    filas = [["N.", "Codigo", "Descripcion", "Und", "Cantidad", "P.U. (USD)", "Total (USD)", "%"]]
    for codigo in orden:
        g = grupos[codigo]
        filas.append(
            [
                num[codigo],
                codigo,
                g["apu"].descripcion,
                g["apu"].unidad,
                cant(g["cantidad"]),
                f(g["resultado"].precio_unitario),
                f(g["total"]),
                f(g["total"] / pres.total * 100),
            ]
        )
    filas.append(
        [
            "",
            "",
            c("TOTAL DEL PRESUPUESTO (incluye administracion 15 % y utilidad 10 %)", CELB),
            "",
            "",
            "",
            c(f(pres.total), CELB),
            "100,00",
        ]
    )
    flujo += [
        tabla(
            filas,
            [8 * mm, 17 * mm, 72 * mm, 11 * mm, 16 * mm, 19 * mm, 22 * mm, ancho - 165 * mm],
            num_cols=(4, 5, 6, 7),
            total=True,
        )
    ]
    flujo += [Spacer(1, 3 * mm)]
    cd_mat = sum((g["cantidad"] * g["resultado"].materiales for g in grupos.values()), Decimal(0))
    cd_eq = sum((g["cantidad"] * g["resultado"].equipos for g in grupos.values()), Decimal(0))
    cd_mo = sum((g["cantidad"] * g["resultado"].mano_obra for g in grupos.values()), Decimal(0))
    filas = [
        ["Estructura del precio", "USD", "%"],
        ["Materiales y suministros", f(cd_mat), f(cd_mat / pres.total * 100)],
        ["Equipos y herramientas", f(cd_eq), f(cd_eq / pres.total * 100)],
        ["Mano de obra (con FCAS y bono)", f(cd_mo), f(cd_mo / pres.total * 100)],
        ["Costo directo", f(cd_total), f(cd_total / pres.total * 100)],
        ["Administracion (15 % del costo directo)", f(pe["CF"]), f(pe["CF"] / pres.total * 100)],
        [
            "Utilidad (10 % de costo directo + administracion)",
            f(pe["U"]),
            f(pe["U"] / pres.total * 100),
        ],
        ["Total", f(pres.total), "100,00"],
    ]
    flujo += [tabla(filas, [95 * mm, 35 * mm, 25 * mm], num_cols=(1, 2), total=True)]
    return flujo


def _cabecera_de_partida(g: dict, codigo: str, num: dict, ancho: float) -> Table:
    """La banda con el código, la unidad, el rendimiento y la cantidad de la partida."""
    apu = g["apu"]
    cab = Table(
        [
            [
                c(f"<b>Partida {num[codigo]} - {codigo}</b>", CELW),
                c(f"Unidad: <b>{apu.unidad}</b>", CELW),
                c(f"Rendimiento: <b>{cant(apu.rendimiento)} {apu.unidad}/dia</b>", CELW),
                c(f"Cantidad: <b>{cant(g['cantidad'])}</b>", CELW),
            ],
            [c(apu.descripcion, CELB), "", "", ""],
        ],
        colWidths=[62 * mm, 30 * mm, 50 * mm, ancho - 142 * mm],
    )
    cab.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), C_CAB),
                ("SPAN", (0, 1), (-1, 1)),
                ("BACKGROUND", (0, 1), (-1, 1), C_SUAVE),
                ("GRID", (0, 0), (-1, -1), 0.25, C_LINEA),
            ]
        )
    )
    return cab


def _tabla_de_materiales(apu, r, ancho: float) -> Table:
    """Sección 1 del APU: materiales y suministros."""
    filas = [["1. Materiales y suministros (Ref. MaPreX)", "Und", "Cantidad", "Precio", "Total"]]
    for linea in apu.materiales:
        filas.append(
            [
                linea.descripcion,
                linea.unidad,
                cant(linea.cantidad),
                f(linea.precio, 4),
                f(linea.total, 4),
            ]
        )
    filas.append(
        [
            c("Total materiales (no se divide entre el rendimiento)", CELB),
            "",
            "",
            "",
            c(f(r.materiales, 4), CELB),
        ]
    )
    return tabla(
        filas,
        [100 * mm, 14 * mm, 18 * mm, 24 * mm, ancho - 156 * mm],
        num_cols=(2, 3, 4),
        total=True,
        zebra=False,
    )


def _tabla_de_equipos(apu, r, ancho: float) -> Table:
    """Sección 2 del APU: equipos, con la depreciación de cada uno."""
    filas = [["2. Equipos", "Cantidad", "Precio", "Deprec.", "Total"]]
    tot = Decimal(0)
    for linea in apu.equipos:
        tot += linea.total
        filas.append(
            [
                linea.descripcion,
                cant(linea.cantidad),
                f(linea.precio, 4),
                cant(linea.depreciacion),
                f(linea.total, 4),
            ]
        )
    filas.append(
        [
            c(f"Total equipos / rendimiento = {f(tot, 4)} / {cant(apu.rendimiento)}", CELB),
            "",
            "",
            "",
            c(f(r.equipos, 4), CELB),
        ]
    )
    return tabla(
        filas,
        [100 * mm, 18 * mm, 22 * mm, 16 * mm, ancho - 156 * mm],
        num_cols=(1, 2, 3, 4),
        total=True,
        zebra=False,
    )


def _tabla_de_mano_de_obra(apu, r, par, ancho: float) -> Table:
    """Sección 3 del APU: mano de obra con el FCAS y el bono de alimentación."""
    filas = [["3. Mano de obra (jornal MaPreX)", "Obreros", "Jornal", "Total"]]
    suma = Decimal(0)
    for linea in apu.mano_obra:
        suma += linea.total
        filas.append(
            [linea.descripcion, cant(linea.cantidad), f(linea.sueldo, 4), f(linea.total, 4)]
        )
    obreros = apu.total_obreros
    con_fcas = suma * (1 + par.fcas)
    bono = par.bono_alimentacion * obreros
    filas.append(
        [c(f"Jornales x (1 + FCAS {f(par.fcas * 100, 0)} %)", CEL), "", "", f(con_fcas, 4)]
    )
    filas.append(
        [
            c(
                f"Bono de alimentacion {f(par.bono_alimentacion, 4)} x {cant(obreros)} obreros",
                CEL,
            ),
            "",
            "",
            f(bono, 4),
        ]
    )
    filas.append(
        [
            c(
                f"Total mano de obra / rendimiento = {f(con_fcas + bono, 4)} / {cant(apu.rendimiento)}",
                CELB,
            ),
            "",
            "",
            c(f(r.mano_obra, 4), CELB),
        ]
    )
    return tabla(
        filas,
        [116 * mm, 18 * mm, 22 * mm, ancho - 156 * mm],
        num_cols=(1, 2, 3),
        total=True,
        zebra=False,
    )


def _resumen_de_partida(g: dict, ancho: float) -> Table:
    """El cierre del APU: costo directo, administración, utilidad y precio unitario."""
    apu, r = g["apu"], g["resultado"]
    adm = r.con_administracion - r.costo_directo
    uti = r.precio_unitario - r.con_administracion
    res_t = Table(
        [
            [
                c("Costo directo por unidad"),
                c(f(r.costo_directo, 4)),
                c("Administracion 15 %"),
                c(f(adm, 4)),
            ],
            [c("Subtotal"), c(f(r.con_administracion, 4)), c("Utilidad 10 %"), c(f(uti, 4))],
            [
                c("<b>PRECIO UNITARIO</b>", CELB),
                c(f"<b>{f(r.precio_unitario)} USD/{apu.unidad}</b>", CELB),
                c("Total partida", CELB),
                c(f"<b>{f(g['total'])} USD</b>", CELB),
            ],
        ],
        colWidths=[46 * mm, 44 * mm, 46 * mm, ancho - 136 * mm],
    )
    res_t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, C_LINEA),
                ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#dde6f2")),
            ]
        )
    )
    return res_t


def _apus(d: _Datos) -> list:
    flujo = [PageBreak(), Paragraph("6. Analisis de precios unitarios", H1)]
    for codigo in d.orden:
        g = d.grupos[codigo]
        apu, r = g["apu"], g["resultado"]
        bloque = [CondPageBreak(95 * mm), _cabecera_de_partida(g, codigo, d.num, d.ancho)]
        if apu.materiales:
            bloque.append(_tabla_de_materiales(apu, r, d.ancho))
        if apu.equipos:
            bloque.append(_tabla_de_equipos(apu, r, d.ancho))
        if apu.mano_obra:
            bloque.append(_tabla_de_mano_de_obra(apu, r, d.par, d.ancho))
        bloque += [_resumen_de_partida(g, d.ancho), Spacer(1, 5 * mm)]
        flujo += bloque
    return flujo


def _plan(d: _Datos) -> list:
    orden, ancho = d.orden, d.ancho
    flujo = []
    flujo += [PageBreak(), Paragraph("7. Plan de trabajo", H1)]
    flujo += [
        Paragraph(
            "Dos frentes en paralelo: la cuadrilla electrica (canalizacion, salidas, cableado y UPS) y el tecnico de redes (rack, switch, servidor, laptops y certificacion). La certificacion va al final porque necesita el cableado terminado.",
            P,
        )
    ]
    flujo += [grafica_gantt(d.orden, d.frente, caso.PLAN)]
    cab_fila = ["Partida"] + [e.replace("Dia ", "D") for e, _ in caso.PLAN] + ["Total"]
    filas = [cab_fila]
    for codigo in orden:
        fila = [codigo]
        total = Decimal(0)
        for _, reparto in caso.PLAN:
            v = dict(reparto).get(codigo)
            total += v or 0
            fila.append(f"{f(v * 100, 0)}%" if v else "")
        fila.append(f"{f(total * 100, 0)}%")
        filas.append(fila)
    flujo += [
        Spacer(1, 2 * mm),
        tabla(
            filas,
            [22 * mm] + [13.5 * mm] * 10 + [ancho - 22 * mm - 135 * mm],
            num_cols=tuple(range(1, 12)),
        ),
    ]
    return flujo


def _curva(d: _Datos) -> list:
    pres, ancho = d.pres, d.ancho
    flujo = []
    flujo += [PageBreak(), Paragraph("8. Curva de inversion", H1)]
    flujo += [
        Paragraph(
            "El monto de cada dia es la suma de fraccion x total de cada partida que se ejecuta ese dia. El ultimo periodo se calcula como el total menos lo ya repartido, asi que la curva cierra por construccion en el total exacto del presupuesto, y R2 y R7 lo comprueban.",
            P,
        )
    ]
    filas = [["Periodo", "Partidas", "Monto (USD)", "Acumulado (USD)", "% acumulado"]]
    for pt in pres.curva:
        filas.append(
            [
                nombre_periodo(pt.periodo),
                ", ".join(codigos_en_etiqueta(pt.periodo)),
                f(pt.monto),
                f(pt.acumulado),
                f(pt.acumulado / pres.total * 100),
            ]
        )
    flujo += [
        tabla(filas, [18 * mm, 72 * mm, 28 * mm, 30 * mm, ancho - 148 * mm], num_cols=(2, 3, 4))
    ]
    flujo += [Spacer(1, 3 * mm), grafica_curva(d.pres, d.pe)]
    return flujo


def _equilibrio(d: _Datos) -> list:
    pe, ancho = d.pe, d.ancho
    flujo = []
    flujo += [PageBreak(), Paragraph("9. Punto de equilibrio", H1)]
    flujo += [
        Paragraph(
            "El costo directo (materiales, equipos y mano de obra) se trata como costo variable: crece con cada unidad ejecutada. "
            "La administracion (gastos generales, oficina, gerencia, seguros) se trata como costo fijo del contrato. "
            "El margen de contribucion es la parte de cada dolar valuado que queda despues de pagar el costo variable. "
            "El punto de equilibrio es la valuacion acumulada que cubre el costo fijo.",
            P,
        )
    ]
    filas = [
        ["Concepto", "Formula", "Valor"],
        ["Ingresos del contrato (V)", "Total del presupuesto", f"{f(pe['V'])} USD"],
        ["Costo variable (CV)", "Costo directo", f"{f(pe['CV'])} USD"],
        ["Costo fijo (CF)", "15 % x CV", f"{f(pe['CF'])} USD"],
        ["Utilidad (U)", "V - CV - CF", f"{f(pe['U'])} USD"],
        ["Margen de contribucion (m)", "(V - CV) / V", f"{f(pe['m'] * 100)} %"],
        ["Punto de equilibrio (PE)", "CF / m", f"{f(pe['PE'])} USD"],
        ["PE como fraccion del contrato", "PE / V", f"{f(pe['PE_pct'])} %"],
        [
            "Momento del plan",
            "Curva de inversion",
            f"{nombre_periodo(pe['periodo'])} (al {f(pe['fraccion_periodo'] * 100, 0)} % de ese dia)",
        ],
    ]
    flujo += [tabla(filas, [58 * mm, 48 * mm, ancho - 106 * mm], num_cols=(2,))]
    flujo += [Spacer(1, 3 * mm), grafica_equilibrio(d.pe)]
    flujo += [
        Paragraph(
            f"<b>Lectura.</b> Hasta el {f(pe['PE_pct'])} % del contrato valuado ({f(pe['PE'])} USD), lo facturado solo cubre los costos. "
            f"Cada dolar valuado despues de ese punto deja {f(pe['m'] * 100)} centavos de margen, hasta la utilidad de {f(pe['U'])} USD al 100 %. "
            f"Segun el plan, el equilibrio llega durante el {nombre_periodo(pe['periodo'])}, cuando se entregan las laptops. "
            "Como las laptops concentran el valor, la fecha de entrega y la valuacion de los equipos deciden el flujo de caja del contratista, "
            "mas que la obra civil. Se recomienda pactar un anticipo o una valuacion parcial de suministros.",
            P,
        ),
        Paragraph(
            "El modelo supone que el costo fijo se causa completo. Si la administracion se causara proporcional al plazo, el equilibrio llegaria antes.",
            PS,
        ),
    ]
    return flujo


def _informe_de_auditoria(d: _Datos) -> list:
    inf, controles, sens, verif, n_graves, orden, ancho = (
        d.inf,
        d.controles,
        d.sens,
        d.verif,
        d.n_graves,
        d.orden,
        d.ancho,
    )
    flujo = []
    flujo += [PageBreak(), Paragraph("10. Informe de auditoria del presupuesto", H1)]
    flujo += [
        Paragraph(
            f"Resultado: <b>{'CUMPLE' if inf.cumple else 'NO CUMPLE'}</b> - {len(inf.hallazgos)} hallazgos ({n_graves} de severidad ERROR o CRITICO). El sistema genera este informe siempre, sin que se pida.",
            P,
        )
    ]
    filas = [["Regla", "Nombre", "Hallazgos", "Que comprueba en este caso"]]
    explica = {
        "R1": "Cada tramo EMT/UTP: cantidad = longitud x (1 + reserva) reevaluada",
        "R2": "La curva acumula exactamente el total del presupuesto",
        "R3": "Unidad del computo (m, pieza, punto) equivalente a la del APU",
        "R4": "Diametro, categoria, marca, puertos y capacidad presentes en el texto del APU",
        "R5": "Salidas = laptops + 2; certificaciones = salidas",
        "R6": "Cada equipo lleva el mismo factor de depreciacion en todos los APU",
        "R7": "Cada dia del plan concilia con el monto de sus partidas",
    }
    for codigo, nombre, n in inf.cuenta_por_regla_evaluada():
        filas.append([codigo, nombre, str(n), explica.get(codigo, "")])
    flujo += [tabla(filas, [13 * mm, 52 * mm, 18 * mm, ancho - 83 * mm], num_cols=(2,))]
    r4 = [h for h in inf.hallazgos if h.regla == "R4"]
    if r4:
        flujo += [
            Paragraph(
                f"<b>Los {len(r4)} avisos de R4 (INFO)</b> son todos de las claves 'origen' y 'destino' de los tramos. Son topologia, no atributos tecnicos, "
                "y por eso nunca aparecen en el texto del APU. No afectan el precio. Se registran como hallazgo del programa: el adaptador telecom "
                "deberia guardarlas como directivas (prefijo '_') para que R4 las ignore.",
                P,
            )
        ]

    flujo += [Paragraph("10.1 Pruebas de control de la auditoria (errores sembrados)", H2)]
    flujo += [
        Paragraph(
            "Para comprobar que la auditoria funciona en este caso, se siembra cada error conocido en una copia del presupuesto y se verifica que la regla que le corresponde lo detecta con severidad ERROR.",
            P,
        )
    ]
    filas = [["#", "Error sembrado", "Regla esperada", "Reglas que dispararon", "Resultado"]]
    extra = []
    for i, x in enumerate(controles, start=1):
        filas.append(
            [
                str(i),
                x["nombre"],
                ", ".join(x["esperado"]),
                ", ".join(x["detectadas"]) or "ninguna",
                "DETECTADO" if x["ok"] else "NO DETECTADO",
            ]
        )
        extra.append(("BACKGROUND", (4, i), (4, i), C_OK if x["ok"] else C_MAL))
    flujo += [tabla(filas, [7 * mm, 78 * mm, 22 * mm, 32 * mm, ancho - 139 * mm], extra=extra)]
    fallos = [x for x in controles if not x["ok"]]
    if fallos:
        flujo += [
            Paragraph(
                "<b>Por que se escapa el error sembrado en 1/2 pulg.</b> R4 da por buena una especificacion si su texto aparece "
                "como subcadena del texto del APU. El APU de TI-EMT1 cita la 'Dobladora de tubo EMT 1/2 a 1 1/2 pulg', y la cadena "
                "'1/2 pulg' esta dentro de '1 1/2 pulg'. Se reprodujo de forma aislada: una especificacion de 4 pulg contra un APU "
                "de 3/4 pulg (el caso inverso del hallazgo 5 de la linea base), una de 2 pulg contra 1/2 pulg y una de 6 pulg contra 16 pulg "
                "tampoco se detectan. El mismo error, sembrado con 3 pulg, si se detecta. Ver el hallazgo A-1 de la seccion 2.",
                P,
            )
        ]

    flujo += [Paragraph("10.2 Verificacion independiente del motor", H2)]
    flujo += [
        Paragraph(
            "El precio unitario de cada partida se recalculo linea por linea con la formula escrita de nuevo, sin llamar al motor, y se comparo con el resultado del motor.",
            P,
        )
    ]
    filas = [["Partida", "P.U. motor", "P.U. recalculado", "Diferencia"]]
    for codigo, mot, man, dif in sorted(verif, key=lambda x: orden.index(x[0])):
        filas.append([codigo, f(mot, 6), f(man, 6), f(dif, 6)])
    flujo += [tabla(filas, [30 * mm, 45 * mm, 45 * mm, 35 * mm], num_cols=(1, 2, 3))]

    flujo += [Paragraph("10.3 Sensibilidad del precio", H2)]
    filas = [["Escenario", "Total (USD)", "Variacion (USD)", "Variacion %"]]
    for n, tot, dv, pct in sens:
        filas.append([n, f(tot), f(dv), f(pct)])
    flujo += [tabla(filas, [95 * mm, 28 * mm, 28 * mm, ancho - 151 * mm], num_cols=(1, 2, 3))]
    flujo += [
        Paragraph(
            "<b>Lectura.</b> El precio es muy sensible al valor de las laptops y poco sensible a la estructura de mano de obra. "
            "Antes de emitir la oferta, conviene sustituir la referencia de categoria de MaPreX por una cotizacion fechada de HP "
            "(modelo, procesador, memoria y garantia) y declararla como fuente. El bono unico que exige el contrato de parametros "
            "sobrestima el precio en solo unos centavos por partida. Sumar administracion y utilidad en vez de encadenarlas "
            "subvaloraria la oferta en cerca de 1,2 %, y el motor lo impide por construccion.",
            P,
        )
    ]

    flujo += [Paragraph("10.4 Observaciones del auditor sobre el caso", H2)]
    for o in [
        "El switch de referencia (MaPreX ELC059) tiene puertos de acceso 10/100 y solo 2 puertos gigabit. Para un servidor y 12 puestos en Cat 6 conviene cotizar un switch gigabit en todos los puertos. El precio de referencia se mantiene y la especificacion se deja como observacion.",
        "Para 14 salidas bastaria un rack de 24U. Se adopto el de piso cerrado 42U de MaPreX porque es la unica referencia cerrada del listado, y el cerrado protege mejor al servidor. Con un rack abierto (ELC049) la partida TI-RACK bajaria cerca de 780 USD mas indirectos.",
        "Los rendimientos son estimados. Una vez ejecutada la obra deben sustituirse por rendimientos medidos, con referencia a la ejecucion.",
        "El FCAS de 600 % es el parametro por defecto del sistema y no tiene fuente normativa (decision D4). Aplicado al tecnico de redes, cuyo jornal no pertenece al tabulador de la construccion, sobrestima su costo. La sensibilidad muestra que el efecto es menor al 1 %.",
    ]:
        flujo += [Paragraph(f"- {o}", P)]
    return flujo


def _datos() -> _Datos:
    res = an.elaboracion()
    pres = res.presupuesto
    inf = res.informe
    controles = an.pruebas_de_control()
    grupos = an.por_partida(pres)
    return _Datos(
        res=res,
        pres=pres,
        inf=inf,
        grupos=grupos,
        pe=an.punto_equilibrio(pres),
        controles=controles,
        sens=an.sensibilidad(pres),
        verif=an.verificaciones_motor(pres),
        par=caso.PARAMETROS,
        num={codigo: f"{i:02d}" for i, codigo in enumerate(caso.ORDEN, start=1)},
        cd_total=sum(
            (g["cantidad"] * g["resultado"].costo_directo for g in grupos.values()), Decimal(0)
        ),
        n_graves=sum(1 for h in inf.hallazgos if h.severidad >= 3),
        detectados=sum(1 for x in controles if x["ok"]),
        orden=caso.ORDEN,
        frente=caso.FRENTE,
        ancho=A4[0] - 30 * mm,
    )


def construir(salida: Path) -> Path:
    """Arma el PDF completo en `salida` y devuelve la ruta."""
    d = _datos()
    flujo = [
        *_portada(d),
        *_resumen(d),
        *_auditoria_del_programa(d),
        *_premisas(d),
        *_computos(d),
        *_presupuesto(d),
        *_apus(d),
        *_plan(d),
        *_curva(d),
        *_equilibrio(d),
        *_informe_de_auditoria(d),
    ]
    doc = SimpleDocTemplate(
        str(salida),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="APU auditado TI-001 - Laptops HP, cableado y servidor en rack",
        author="Sistema de generacion y auditoria de APU",
    )
    doc.build(flujo, onFirstPage=_pie, onLaterPages=_pie)
    return salida


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--salida", default=SALIDA_POR_DEFECTO, help="ruta del PDF")
    args = analizador.parse_args(argv)
    print(construir(Path(args.salida)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
