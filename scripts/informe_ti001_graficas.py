"""Gráficas, paleta y formato de cifras del informe del caso TI-001 (`scripts/informe_ti001.py`).

Aquí vive todo lo que toca matplotlib: el informe PDF arma las secciones y pide cada figura con los
datos que necesita. Las cifras se muestran con coma decimal y punto de miles (NORMAS §2.3).
"""

from __future__ import annotations

import io
from decimal import ROUND_HALF_UP, Decimal

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import Image  # noqa: E402

# Paleta (instancia de referencia, modo claro): 3 primeras ranuras categoricas
AZUL, NARANJA, AGUA = "#2a78d6", "#eb6834", "#1baf7a"
TINTA, TINTA2, REJILLA = "#0b0b0b", "#52514e", "#e2e1dc"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8.5,
        "axes.edgecolor": REJILLA,
        "axes.labelcolor": TINTA2,
        "xtick.color": TINTA2,
        "ytick.color": TINTA2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": REJILLA,
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "legend.frameon": False,
    }
)


def f(valor, dec: int = 2) -> str:
    """Decimal -> '12 345,67' (redondeo solo al presentar)."""
    if valor is None:
        return ""
    q = Decimal(valor).quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)
    signo = "-" if q < 0 else ""
    entero, _, frac = f"{abs(q):.{dec}f}".partition(".")
    grupos = []
    while len(entero) > 3:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    grupos.insert(0, entero)
    texto = " ".join(grupos)
    return f"{signo}{texto},{frac}" if dec else f"{signo}{texto}"


def figura(fig, ancho_mm=175):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    w, h = fig.get_size_inches()
    ancho = ancho_mm * mm
    return Image(buf, width=ancho, height=ancho * h / w)


def nombre_periodo(etiqueta: str) -> str:
    return etiqueta.split(" [")[0]


def grafica_composicion(grupos, pres):
    """Barras horizontales: el peso de cada partida en el presupuesto."""
    datos = sorted(((g["total"], k) for k, g in grupos.items()), reverse=False)
    fig, ax = plt.subplots(figsize=(7.2, 3.1))
    ys = range(len(datos))
    vals = [float(v) for v, _ in datos]
    ax.barh(ys, vals, color=AZUL, height=0.62)
    ax.set_yticks(list(ys), [f"{k}" for _, k in datos])
    for y, v in zip(ys, vals, strict=True):
        ax.text(
            v + max(vals) * 0.01,
            y,
            f"{f(Decimal(v))}  ({v / float(pres.total) * 100:.1f} %)",
            va="center",
            fontsize=7.5,
            color=TINTA,
        )
    ax.set_xlim(0, max(vals) * 1.28)
    ax.set_xlabel("USD")
    ax.grid(axis="y", visible=False)
    ax.set_title("Peso de cada partida en el presupuesto", loc="left", fontsize=9.5, color=TINTA)
    return figura(fig)


def grafica_gantt(orden, frente, plan):
    """Plan de trabajo: la fracción de cada partida que se ejecuta cada día."""
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    colores = {"Cuadrilla electrica": AZUL, "Tecnico de redes": NARANJA}
    filas = list(reversed(orden))
    for dia, (_etiqueta, reparto) in enumerate(plan):
        for codigo, frac in reparto:
            y = filas.index(codigo)
            ax.barh(y, 0.94, left=dia + 0.03, color=colores[frente[codigo]], height=0.6)
            ax.text(
                dia + 0.5,
                y,
                f"{float(frac) * 100:.0f}%",
                ha="center",
                va="center",
                fontsize=6.5,
                color="white",
            )
    ax.set_yticks(range(len(filas)), filas)
    ax.set_xticks([i + 0.5 for i in range(len(plan))], [e for e, _ in plan])
    ax.set_xlim(0, len(plan))
    ax.grid(axis="y", visible=False)
    from matplotlib.patches import Patch

    ax.legend(
        handles=[Patch(color=col, label=nombre) for nombre, col in colores.items()],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.1),
        ncol=2,
        fontsize=7.5,
    )
    ax.set_title(
        "Plan de trabajo (fraccion de cada partida ejecutada por dia)",
        loc="left",
        fontsize=9.5,
        color=TINTA,
    )
    return figura(fig)


def grafica_curva(pres, pe):
    """Curva de inversión acumulada, con el punto de equilibrio, y el monto por periodo."""
    dias = [nombre_periodo(p.periodo) for p in pres.curva]
    acum = [float(p.acumulado) for p in pres.curva]
    montos = [float(p.monto) for p in pres.curva]
    x = list(range(1, len(dias) + 1))
    fig, (a1, a2) = plt.subplots(
        2, 1, figsize=(7.2, 5.6), sharex=True, gridspec_kw={"height_ratios": [1.6, 1]}
    )
    a1.plot(
        [0] + x,
        [0] + acum,
        color=AZUL,
        linewidth=2,
        marker="o",
        markersize=4.5,
        label="Inversion acumulada",
    )
    pev = float(pe["PE"])
    a1.axhline(pev, color=NARANJA, linewidth=1.2, linestyle="--")
    a1.text(
        0.1,
        pev + float(pres.total) * 0.02,
        f"Punto de equilibrio {f(pe['PE'])} USD ({float(pe['PE_pct']):.1f} %)",
        color=TINTA,
        fontsize=7.5,
    )
    # interpolacion del cruce
    dia_pe = dias.index(nombre_periodo(pe["periodo"])) + 1
    x_pe = dia_pe - 1 + float(pe["fraccion_periodo"])
    a1.plot(
        [x_pe],
        [pev],
        marker="o",
        markersize=8,
        color=NARANJA,
        markeredgecolor="white",
        markeredgewidth=1.5,
    )
    a1.annotate(
        f"{nombre_periodo(pe['periodo'])} ({float(pe['fraccion_periodo']) * 100:.0f} % del dia)",
        (x_pe, pev),
        xytext=(x_pe + 0.35, pev - float(pres.total) * 0.12),
        fontsize=7.5,
        color=TINTA,
        arrowprops={"arrowstyle": "-", "color": TINTA2, "lw": 0.6},
    )
    a1.text(
        x[-1],
        acum[-1] * 1.03,
        f"{f(pres.total_curva)} USD (100 %)",
        ha="right",
        fontsize=7.5,
        color=TINTA,
    )
    a1.set_ylim(0, float(pres.total) * 1.12)
    a1.set_ylabel("USD acumulados")
    a1.set_title(
        "Curva de inversion (S) y punto de equilibrio", loc="left", fontsize=9.5, color=TINTA
    )
    a2.bar(x, montos, color=AZUL, width=0.62)
    for xi, v in zip(x, montos, strict=True):
        a2.text(
            xi, v + max(montos) * 0.03, f(Decimal(v), 0), ha="center", fontsize=6.8, color=TINTA
        )
    a2.set_ylim(0, max(montos) * 1.2)
    a2.set_ylabel("USD por dia")
    a2.set_xticks(x, dias)
    a2.grid(axis="x", visible=False)
    a2.set_title("Inversion por periodo", loc="left", fontsize=9, color=TINTA)
    fig.tight_layout()
    return figura(fig)


def grafica_equilibrio(pe):
    """Ingresos, costo total y costo fijo contra el avance valuado, con el equilibrio."""
    v, cv, cf = float(pe["V"]), float(pe["CV"]), float(pe["CF"])
    xs = [0, 100]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.plot(
        xs, [0, v], color=AZUL, linewidth=2, label="Ingresos (valuaciones a precio de contrato)"
    )
    ax.plot(xs, [cf, cf + cv], color=NARANJA, linewidth=2, label="Costo total = fijo + variable")
    ax.plot(
        xs,
        [cf, cf],
        color=TINTA2,
        linewidth=1.2,
        linestyle="--",
        label="Costo fijo (administracion)",
    )
    xp = float(pe["PE_pct"])
    ax.plot(
        [xp],
        [float(pe["PE"])],
        marker="o",
        markersize=8,
        color=AGUA,
        markeredgecolor="white",
        markeredgewidth=1.5,
    )
    ax.annotate(
        f"Equilibrio: {xp:.1f} % de ejecucion\n{f(pe['PE'])} USD",
        (xp, float(pe["PE"])),
        xytext=(xp - 43, float(pe["PE"]) + v * 0.18),
        fontsize=7.5,
        color=TINTA,
        arrowprops={"arrowstyle": "-", "color": TINTA2, "lw": 0.6},
    )
    ax.fill_between(
        [xp, 100], [float(pe["PE"]), v], [float(pe["PE"]), cf + cv], color=AGUA, alpha=0.12
    )
    ax.annotate(
        f"Utilidad al 100 %: {f(pe['U'])} USD",
        (99, (v + cf + cv) / 2),
        xytext=(62, v * 0.97),
        fontsize=7.3,
        color=TINTA,
        arrowprops={"arrowstyle": "-", "color": TINTA2, "lw": 0.6},
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(0, v * 1.08)
    ax.set_xlabel("Avance valuado del contrato (%)")
    ax.set_ylabel("USD")
    ax.legend(loc="upper left", fontsize=7.3)
    ax.set_title("Punto de equilibrio del contrato", loc="left", fontsize=9.5, color=TINTA)
    return figura(fig)
