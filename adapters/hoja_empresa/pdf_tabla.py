"""Tabla del PDF de la empresa leída por coordenadas: palabras, cajas, cabecera, columnas y filas.

Del texto corrido no se pueden sacar las columnas (el número de ítem queda a veces una línea por
encima o por debajo de su descripción), así que se leen las palabras con su caja, las columnas
salen de la cabecera y de las líneas verticales del cuadriculado, y las filas, de las líneas
horizontales o, sin cuadriculado, de las líneas de texto. Las coordenadas son `float` porque son
posiciones en la página, no cantidades. Recibe las páginas que abrió `pdf` y devuelve `_Tabla`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from adapters.hoja_empresa.pdf_base import (
    _COLUMNAS,
    _RE_FECHA,
    RenglonPdf,
    _limpiar,
    _normalizar,
    _numero,
)

# --- Geometría de la página ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Palabra:
    texto: str
    x0: float
    x1: float
    top: float
    bottom: float

    @property
    def xc(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def yc(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True, slots=True)
class _Caja:
    """Un rectángulo o una línea dibujados en la página (cuadriculado o resaltado)."""

    x0: float
    x1: float
    top: float
    bottom: float


@dataclass(frozen=True, slots=True)
class _Tabla:
    tipo: str  # "computos" o "presupuesto"
    renglones: tuple[RenglonPdf, ...]
    total: Decimal | None
    notas: tuple[str, ...]


def _palabras(page: Any) -> list[_Palabra]:
    salida = []
    for w in page.extract_words(keep_blank_chars=False, use_text_flow=False):
        texto = _limpiar(str(w["text"]))
        if texto:
            salida.append(
                _Palabra(texto, float(w["x0"]), float(w["x1"]), float(w["top"]), float(w["bottom"]))
            )
    return salida


def _lineas(palabras: Iterable[_Palabra], tolerancia: float = 4.0) -> list[list[_Palabra]]:
    """Agrupa palabras en líneas de texto: misma línea si su borde superior difiere ≤ 4 pt (el
    número de ítem suele quedar 1 pt por encima o por debajo de la descripción)."""
    lineas: list[list[_Palabra]] = []
    for p in sorted(palabras, key=lambda p: (p.top, p.x0)):
        if lineas and p.top - lineas[-1][0].top <= tolerancia:
            lineas[-1].append(p)
        else:
            lineas.append([p])
    return [sorted(linea, key=lambda p: p.x0) for linea in lineas]


def _cajas(page: Any) -> list[_Caja]:
    objetos = list(getattr(page, "rects", []) or []) + list(getattr(page, "lines", []) or [])
    return [
        _Caja(float(o["x0"]), float(o["x1"]), float(o["top"]), float(o["bottom"])) for o in objetos
    ]


def _es_amarillo(color: object) -> bool:
    """Amarillo de resaltado en RGB (1, 1, 0) o crema (1, 1, 0,6), o en CMYK. Excluye blanco,
    gris, verde y naranja (las otras rellenos de la plantilla)."""
    if not isinstance(color, (tuple, list)):
        return False
    try:
        valores = tuple(float(c) for c in color)
    except (TypeError, ValueError):
        return False
    if len(valores) == 3:
        r, g, b = valores
        return r >= 0.85 and g >= 0.8 and b <= 0.7 and r - b >= 0.3
    if len(valores) == 4:
        c, m, y, k = valores
        return c <= 0.15 and m <= 0.2 and y >= 0.3 and k <= 0.15
    return False


def _amarillos(page: Any) -> list[_Caja]:
    return [
        _Caja(float(r["x0"]), float(r["x1"]), float(r["top"]), float(r["bottom"]))
        for r in getattr(page, "rects", []) or []
        if r.get("fill", True) and _es_amarillo(r.get("non_stroking_color"))
    ]


def _solapa(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


# --- Tabla: cabecera, columnas, filas -------------------------------------------------------------


def _columna_de(texto_normalizado: str) -> str | None:
    t = texto_normalizado
    if t.startswith("item"):
        return "item"
    if t.startswith("descrip"):
        return "descripcion"
    if t.startswith("unidad"):
        return "unidad"
    if t.startswith("cantidad"):
        return "cantidad"
    if t.startswith("precio") or t.startswith("unitario"):
        return "precio"
    if t.startswith("total"):
        return "total"
    return None


def _cabecera(palabras: Sequence[_Palabra]) -> tuple[dict[str, _Caja], float] | None:
    """Ubica la cabecera de la tabla por la palabra "Items" y devuelve la caja de cada columna y
    el borde inferior de la cabecera. La cabecera ocupa varias líneas ("Precio" encima de
    "Unitario", "Partidas" encima de "Descripción"), por eso se toma una franja alrededor."""
    ancla = next((p for p in palabras if _normalizar(p.texto).startswith("item")), None)
    if ancla is None:
        return None
    franja = [p for p in palabras if ancla.top - 25 <= p.top <= ancla.bottom + 3]
    anclas: dict[str, _Caja] = {}
    for p in franja:
        columna = _columna_de(_normalizar(p.texto))
        if columna is None:
            continue
        previa = anclas.get(columna)
        anclas[columna] = (
            _Caja(p.x0, p.x1, p.top, p.bottom)
            if previa is None
            else _Caja(
                min(previa.x0, p.x0),
                max(previa.x1, p.x1),
                min(previa.top, p.top),
                max(previa.bottom, p.bottom),
            )
        )
    if not {"item", "descripcion", "cantidad"} <= anclas.keys():
        return None
    return anclas, max(p.bottom for p in franja)


def _limites(
    anclas: dict[str, _Caja], verticales: Sequence[_Caja], y0: float, y1: float
) -> tuple[list[str], list[float]]:
    """Fronteras entre columnas: la línea vertical del cuadriculado que separa dos cabeceras; sin
    cuadriculado, un margen a la izquierda de la cabecera siguiente (el número de ítem, en cambio,
    se pega a su cabecera)."""
    orden = [c for c in _COLUMNAS if c in anclas]
    limites: list[float] = []
    for a, b in zip(orden, orden[1:], strict=False):
        izq, der = anclas[a], anclas[b]
        candidatas = [
            v
            for v in verticales
            if izq.x1 - 1 <= (v.x0 + v.x1) / 2 <= der.x0 + 1
            and _solapa(v.top, v.bottom, y0, y1) >= 10
        ]
        if candidatas:
            mejor = max(
                candidatas,
                key=lambda v: (_solapa(v.top, v.bottom, y0, y1), -abs((v.x0 + v.x1) / 2 - der.x0)),
            )
            limites.append((mejor.x0 + mejor.x1) / 2)
        elif a == "item":
            limites.append(izq.x1 + 8)
        else:
            limites.append(der.x0 - 4)
    return orden, limites


def _columna_por_x(x: float, orden: Sequence[str], limites: Sequence[float]) -> str:
    for nombre, limite in zip(orden, limites, strict=False):
        if x < limite:
            return nombre
    return orden[-1]


def _primera_palabra_alfabetica(linea: Sequence[_Palabra]) -> str:
    return next((_normalizar(p.texto) for p in linea if re.search(r"[A-Za-zÁ-ú]", p.texto)), "")


def _monto_de_linea(linea: Sequence[_Palabra]) -> Decimal | None:
    """El número de una línea de total: las palabras a la derecha del último rótulo, unidas sin
    espacio (la impresión parte `$ 1,109.29` en `$`, `1` y `,109.29`)."""
    ultimo_rotulo = max(
        (p.x1 for p in linea if re.search(r"[A-Za-zÁ-ú]", p.texto)), default=float("-inf")
    )
    cifras = "".join(p.texto for p in linea if p.x0 >= ultimo_rotulo)
    return _numero(cifras)


def _notas(lineas: Sequence[Sequence[_Palabra]]) -> list[str]:
    """Notas al pie: una línea que empieza con `*` abre una nota; una línea sin `*` continúa la
    nota anterior si está pegada a ella (≤ 18 pt), y si no abre una nota nueva."""
    notas: list[list[str]] = []
    ultimo_top: float | None = None
    for linea in lineas:
        texto = " ".join(p.texto for p in linea).strip()
        if not texto:
            continue
        top = linea[0].top
        if texto.startswith("*") or not notas or ultimo_top is None or top - ultimo_top > 18:
            notas.append([texto.lstrip("*").strip()])
        else:
            notas[-1].append(texto)
        ultimo_top = top
    return [" ".join(partes).strip() for partes in notas if " ".join(partes).strip()]


def _construir_renglon(
    pagina: int,
    palabras: Sequence[_Palabra],
    orden: Sequence[str],
    limites: Sequence[float],
    amarillos: Sequence[_Caja],
    y0: float,
    y1: float,
) -> RenglonPdf | None:
    celdas: dict[str, list[_Palabra]] = {c: [] for c in orden}
    for p in palabras:
        celdas[_columna_por_x(p.xc, orden, limites)].append(p)

    def texto(columna: str, separador: str = " ") -> str:
        orden_lectura = [p for linea in _lineas(celdas.get(columna, [])) for p in linea]
        return separador.join(p.texto for p in orden_lectura).strip()

    item = texto("item")
    descripcion = texto("descripcion")
    unidad = texto("unidad")
    cantidad_texto = texto("cantidad", "")
    precio_texto = texto("precio")
    total_texto = texto("total", "")
    if not (descripcion or unidad or cantidad_texto or precio_texto or total_texto):
        return None  # fila vacía de la plantilla (solo el número de ítem, o nada)
    x_min = min(limites[0] - 40, min(p.x0 for p in palabras))
    resaltado = any(
        _solapa(c.top, c.bottom, y0, y1) > 0.5 * min(c.bottom - c.top, y1 - y0)
        and _solapa(c.x0, c.x1, x_min, float("inf")) > 0
        for c in amarillos
    )
    return RenglonPdf(
        pagina=pagina,
        item=item,
        descripcion=descripcion,
        unidad=unidad,
        cantidad=_numero(cantidad_texto),
        precio_texto=precio_texto,
        precio=_numero(precio_texto.replace(" ", "")) if precio_texto else None,
        total=_numero(total_texto),
        resaltado=resaltado,
    )


def _grupos_por_bandas(
    palabras: Sequence[_Palabra], horizontales: Sequence[float], y0: float, y1: float
) -> list[tuple[list[_Palabra], float, float]]:
    bordes = [y0, *[y for y in horizontales if y0 < y < y1], y1]
    grupos = []
    for arriba, abajo in zip(bordes, bordes[1:], strict=False):
        dentro = [p for p in palabras if arriba <= p.yc < abajo]
        if dentro:
            grupos.append((dentro, arriba, abajo))
    return grupos


def _grupos_por_lineas(
    palabras: Sequence[_Palabra], orden: Sequence[str], limites: Sequence[float]
) -> list[tuple[list[_Palabra], float, float]]:
    """Sin cuadriculado: una línea con unidad o cifras, o con número de ítem y descripción (una
    partida global como "Micelaneos", sin cantidad), es una fila; una línea con solo
    descripción (descripción en dos líneas) o solo número de ítem se pega a la fila más cercana.
    Un número de ítem suelto a más de 10 pt de toda fila es una fila vacía y se descarta."""
    lineas = _lineas(palabras)
    columnas = [{_columna_por_x(p.xc, orden, limites) for p in linea} for linea in lineas]
    es_fila = [
        bool(cols & {"unidad", "cantidad", "precio", "total"}) or {"item", "descripcion"} <= cols
        for cols in columnas
    ]
    filas: dict[int, list[_Palabra]] = {i: list(lineas[i]) for i, f in enumerate(es_fila) if f}
    for i, linea in enumerate(lineas):
        if es_fila[i] or not filas:
            continue
        yc = sum(p.yc for p in linea) / len(linea)
        destino = min(
            filas, key=lambda j: (abs(sum(p.yc for p in lineas[j]) / len(lineas[j]) - yc), j)
        )
        distancia = abs(sum(p.yc for p in lineas[destino]) / len(lineas[destino]) - yc)
        if columnas[i] == {"item"} and distancia > 10:
            continue
        filas[destino].extend(linea)
    return [
        (ps, min(p.top for p in ps) - 2, max(p.bottom for p in ps) + 2)
        for _, ps in sorted(filas.items())
    ]


def _separadores(
    trazos: Sequence[_Caja], anclas: dict[str, _Caja], y0: float, y1: float
) -> list[float]:
    """Alturas de las líneas horizontales que separan filas.

    Los trazos a la misma altura (±1 pt) se juntan: la plantilla a veces dibuja el borde de una
    fila en dos tramos (sin borde bajo la celda de descripción). Una altura separa filas si sus
    tramos cubren la columna de ítem Y la de cantidad; así el subrayado azul de un vínculo bajo
    una descripción, que no llega a la columna de ítem, no parte una fila en dos.
    """
    item, cantidad = anclas["item"], anclas["cantidad"]
    x_cantidad = (cantidad.x0 + cantidad.x1) / 2
    niveles: list[list[_Caja]] = []
    for t in sorted(trazos, key=lambda t: (t.top + t.bottom) / 2):
        y = (t.top + t.bottom) / 2
        if not y0 - 1 < y < y1 + 1:
            continue
        if niveles and y - (niveles[-1][0].top + niveles[-1][0].bottom) / 2 <= 1:
            niveles[-1].append(t)
        else:
            niveles.append([t])
    return [
        (nivel[0].top + nivel[0].bottom) / 2
        for nivel in niveles
        if any(t.x0 <= item.x0 + 1 for t in nivel)
        and any(t.x0 <= x_cantidad <= t.x1 for t in nivel)
    ]


def _leer_tabla(pagina: int, page: Any, palabras: Sequence[_Palabra]) -> _Tabla | None:
    cabecera = _cabecera(palabras)
    if cabecera is None:
        return None
    anclas, fondo_cabecera = cabecera
    tipo = "presupuesto" if {"precio", "total"} <= anclas.keys() else "computos"
    lineas = _lineas(p for p in palabras if p.top > fondo_cabecera)

    linea_total: list[_Palabra] | None = None
    fin_tabla = float(page.height)
    indice_fin = len(lineas)
    for i, linea in enumerate(lineas):
        if _primera_palabra_alfabetica(linea).startswith("total"):
            linea_total, fin_tabla, indice_fin = linea, min(p.top for p in linea) - 0.5, i + 1
            break
        if linea[0].texto.startswith("*"):
            fin_tabla, indice_fin = min(p.top for p in linea) - 0.5, i
            break

    cajas = _cajas(page)
    verticales = [c for c in cajas if c.x1 - c.x0 <= 2 and c.bottom - c.top >= 10]
    orden, limites = _limites(anclas, verticales, fondo_cabecera, fin_tabla)
    horizontales = _separadores(
        [c for c in cajas if c.bottom - c.top <= 2], anclas, fondo_cabecera, fin_tabla
    )
    cuerpo = [p for p in palabras if fondo_cabecera < p.yc < fin_tabla]
    if len(horizontales) >= 2:
        grupos = _grupos_por_bandas(cuerpo, horizontales, fondo_cabecera, fin_tabla)
    else:
        grupos = _grupos_por_lineas(cuerpo, orden, limites)

    amarillos = _amarillos(page)
    renglones = tuple(
        r
        for ps, y0, y1 in grupos
        if (r := _construir_renglon(pagina, ps, orden, limites, amarillos, y0, y1)) is not None
    )
    total = _monto_de_linea(linea_total) if linea_total is not None else None
    return _Tabla(tipo, renglones, total, tuple(_notas(lineas[indice_fin:])))


def _numero_y_fecha(lineas: Sequence[Sequence[_Palabra]]) -> tuple[str, str]:
    """El número y la fecha que el PDF imprime como `001  Fecha: 18/05/2026`."""
    for linea in lineas:
        for i, p in enumerate(linea):
            if _normalizar(p.texto).rstrip(":") != "fecha":
                continue
            fecha = next((q.texto for q in linea[i + 1 :] if _RE_FECHA.match(q.texto)), "")
            numero = next((q.texto for q in reversed(linea[:i]) if q.texto.isdigit()), "")
            if fecha or numero:
                return numero, fecha
    return "", ""
