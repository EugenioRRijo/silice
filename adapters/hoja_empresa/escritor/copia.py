"""Copia celda a celda de una hoja del libro recibido (openpyxl) al modelo de salida (spec F-D4).

Se copian las mismas posiciones: valores, fórmulas (en crudo; las reescribe `referencias`), estilos,
comentarios (sin autor), anchos de columna, altos de fila, celdas combinadas, validaciones de lista,
formatos condicionales simples (valor de celda y expresión), configuración de impresión básica,
paneles inmovilizados, visibilidad, color de pestaña, zoom, cuadrícula e imágenes.

Límites declarados: los gráficos no se copian (openpyxl no los lee); tampoco los hipervínculos, la
protección de hoja ni los formatos condicionales de barras, escalas o iconos.

Fórmulas peligrosas (revisión de seguridad 1.5): una fórmula del libro recibido que la lista negra
de `formulas.motivo_peligro` rechaza (DDE, WEBSERVICE, HYPERLINK, CALL, REGISTER, EXEC, FILTERXML,
INFO, RTD, vínculo a otro libro) no entra al modelo: la celda se copia con su valor guardado, y la
validación o el formato condicional que la usa se omite. Cada caso se devuelve en `avisos` para
que la devolución lo anote en las transformaciones del calcado.
"""

from __future__ import annotations

import io
from collections.abc import Mapping, MutableSequence
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from adapters.hoja_empresa.escritor.estilos import Estilo, LectorEstilos
from adapters.hoja_empresa.escritor.formulas import col_num, letra, motivo_peligro
from adapters.hoja_empresa.escritor.hoja import CeldaSalida, HojaSalida, Imagen
from adapters.hoja_empresa.modelo import clave

__all__ = [
    "Aviso",
    "aspecto_de_hoja",
    "copiar_hoja",
    "formula_de",
    "tamano_imagen",
    "valor_literal",
]

#: (qué se cambió, celda o rango HOJA!REF, texto original, motivo).
Aviso = tuple[str, str, str, str]

_EMU_PX = 9525
#: Segmentos de un JPEG que se recorren buscando el SOF. SUPUESTO_DECLARADO (depuración del lector,
#: 2026-11-15): un JPEG de cámara o de escáner trae unas decenas (APPn, DQT, DHT...); más allá la
#: cabecera es hostil y la imagen se copia sin escala, como cuando no se puede leer.
_MAX_SEGMENTOS_JPEG = 1_000
_OPERADORES = {
    "equal": "==",
    "notEqual": "!=",
    "greaterThan": ">",
    "lessThan": "<",
    "greaterThanOrEqual": ">=",
    "lessThanOrEqual": "<=",
    "between": "between",
    "notBetween": "not between",
}
_VALIDACIONES = {
    "list": "list",
    "whole": "integer",
    "decimal": "decimal",
    "date": "date",
    "time": "time",
    "textLength": "length",
    "custom": "custom",
}
_OPERADORES_DV = {
    "between": "between",
    "notBetween": "not between",
    "equal": "==",
    "notEqual": "!=",
    "greaterThan": ">",
    "lessThan": "<",
    "greaterThanOrEqual": ">=",
    "lessThanOrEqual": "<=",
}


def formula_de(celda: Any) -> str | None:
    """Texto de la fórmula de una celda openpyxl (con '='), o None."""
    if getattr(celda, "data_type", None) != "f":
        return None
    v = celda.value
    texto = getattr(v, "text", None) or (v if isinstance(v, str) else None)
    if not texto:
        return None
    return texto if texto.startswith("=") else "=" + texto


def valor_literal(v: Any) -> object:
    if v is None or isinstance(v, bool | str | Decimal | datetime | date):
        return v
    if isinstance(v, int | float):
        return Decimal(str(v))
    if isinstance(v, time):
        return v.isoformat()
    return str(v)


def _rangos(sqref: Any) -> list[str]:
    return [str(r) for r in str(sqref).split()]


def copiar_hoja(
    ws: Any,
    estilos: LectorEstilos,
    guardados: Mapping[str, object],
    nombre: str | None = None,
    avisos: MutableSequence[Aviso] | None = None,
) -> HojaSalida:
    """Copia la hoja openpyxl `ws` a una `HojaSalida` (por defecto con el mismo nombre).

    `avisos` recibe lo que no se copió tal cual: fórmulas peligrosas pasadas a valor, validaciones
    y formatos condicionales omitidos (ver el módulo) y paneles con una celda que no es válida.
    """
    h = HojaSalida(nombre or ws.title)
    avisos = avisos if avisos is not None else []
    _celdas(ws, h, estilos, guardados, avisos)
    _dimensiones(ws, h)
    for rango in ws.merged_cells.ranges:
        h.combinadas.append((rango.min_row, rango.min_col, rango.max_row, rango.max_col))
    _validaciones(ws, h, avisos)
    _condicionales(ws, h, estilos, avisos)
    _impresion(ws, h)
    _paneles(ws, h, avisos)
    h.oculta = ws.sheet_state in ("hidden", "veryHidden")
    tab = getattr(ws.sheet_properties, "tabColor", None)
    if tab is not None:
        h.color_pestana = estilos.color(tab)
    _vista(ws, h)
    _imagenes(ws, h)
    return h


def _celdas(
    ws: Any,
    h: HojaSalida,
    estilos: LectorEstilos,
    guardados: Mapping[str, object],
    avisos: MutableSequence[Aviso],
) -> None:
    for (f, c), cel in ws._cells.items():
        estilo = estilos.de_celda(cel) if getattr(cel, "has_style", False) else None
        out = CeldaSalida(estilo=estilo)
        _contenido(ws, cel, f, c, out, guardados, avisos)
        comentario = getattr(cel, "comment", None)
        if comentario is not None and getattr(comentario, "text", None):
            out.comentario = comentario.text
        if out.formula is None and out.valor is None and estilo is None and not out.comentario:
            continue
        h.celdas[(f, c)] = out


def _contenido(
    ws: Any,
    cel: Any,
    f: int,
    c: int,
    out: CeldaSalida,
    guardados: Mapping[str, object],
    avisos: MutableSequence[Aviso],
) -> None:
    """Fórmula (o su valor guardado si es peligrosa) o literal de una celda, hacia `out`."""
    formula = formula_de(cel)
    if formula is None:
        out.valor = valor_literal(cel.value)
        return
    ref = clave(ws.title, f"{letra(c)}{f}")
    motivo = motivo_peligro(formula)
    if motivo is None:
        out.formula = formula
        out.respaldo = guardados.get(ref)
    else:
        out.valor = valor_literal(guardados.get(ref))
        avisos.append(("Fórmula peligrosa pasada a valor", ref, formula, motivo))


def _paneles(ws: Any, h: HojaSalida, avisos: MutableSequence[Aviso]) -> None:
    if not ws.freeze_panes:
        return
    celda = str(ws.freeze_panes)
    col = "".join(ch for ch in celda if ch.isalpha())
    fila = int("".join(ch for ch in celda if ch.isdigit()) or 1)
    try:
        h.paneles = (fila - 1, col_num(col) - 1)
    except ValueError:  # `topLeftCell` sin columna de A a ZZZ (XML ajeno): sin paneles
        motivo = "la celda de los paneles inmovilizados no es una referencia válida"
        avisos.append(("Paneles inmovilizados omitidos", ws.title, celda, motivo))


def _vista(ws: Any, h: HojaSalida) -> None:
    vista = ws.sheet_view
    if vista is None:
        return
    if vista.zoomScale:
        h.zoom = int(vista.zoomScale)
    h.sin_cuadricula = vista.showGridLines is False


def aspecto_de_hoja(ws: Any) -> tuple[dict[int, tuple[float | None, bool]], dict[str, Any]]:
    """Anchos de columna e impresión de una hoja (para la maqueta de los APU)."""
    h = HojaSalida(ws.title)
    _dimensiones(ws, h)
    _impresion(ws, h)
    return h.anchos, h.impresion


def _dimensiones(ws: Any, h: HojaSalida) -> None:
    for cd in ws.column_dimensions.values():
        ancho = cd.width if cd.width and (cd.customWidth or cd.width != 13) else None
        if ancho is None and not cd.hidden:
            continue
        ini, fin = cd.min or col_num(cd.index), cd.max or col_num(cd.index)
        for c in range(ini, min(fin, 16384) + 1):
            h.anchos[c] = (ancho, bool(cd.hidden))
    for f, rd in ws.row_dimensions.items():
        if rd.height is None and not rd.hidden:
            continue
        h.altos[f] = (rd.height, bool(rd.hidden))
    fmt = getattr(ws, "sheet_format", None)
    if fmt is not None and fmt.customHeight and fmt.defaultRowHeight:
        h.alto_defecto = float(fmt.defaultRowHeight)


def _peligro_en(opciones: Mapping[str, Any], claves: tuple[str, ...]) -> tuple[str, str] | None:
    """(texto, motivo) de la primera fórmula peligrosa entre `claves` de unas opciones."""
    for k in claves:
        v = opciones.get(k)
        if isinstance(v, str):
            motivo = motivo_peligro(v)
            if motivo is not None:
                return v, motivo
    return None


def _opciones_de_validacion(dv: Any) -> dict[str, Any] | None:
    """Opciones de una validación openpyxl, o None si no se copia (tipo ajeno o sin fórmula)."""
    tipo = _VALIDACIONES.get(dv.type or "")
    if tipo is None:
        return None
    opciones: dict[str, Any] = {"validate": tipo}
    f1 = dv.formula1
    if tipo in ("list", "custom") and f1 is None:
        return None
    if tipo == "list":
        if f1.startswith('"') and f1.endswith('"'):
            opciones["source"] = [x for x in f1[1:-1].split(",")]
        else:
            opciones["source"] = "=" + f1.lstrip("=")
    elif tipo == "custom":
        opciones["value"] = "=" + f1.lstrip("=")
    else:
        opciones["criteria"] = _OPERADORES_DV.get(dv.operator or "between", "between")
        if opciones["criteria"] in ("between", "not between"):
            opciones["minimum"] = _numero_o_formula(f1)
            opciones["maximum"] = _numero_o_formula(dv.formula2)
        else:
            opciones["value"] = _numero_o_formula(f1)
    return opciones


def _mensajes_de_validacion(dv: Any, opciones: dict[str, Any]) -> None:
    opciones["ignore_blank"] = bool(dv.allow_blank)
    if dv.showErrorMessage is False:
        opciones["show_error"] = False
    if dv.error:
        opciones["error_message"] = dv.error[:255]
    if dv.errorTitle:
        opciones["error_title"] = dv.errorTitle[:32]
    if dv.prompt:
        opciones["input_message"] = dv.prompt[:255]
    if dv.promptTitle:
        opciones["input_title"] = dv.promptTitle[:32]


def _validaciones(ws: Any, h: HojaSalida, avisos: MutableSequence[Aviso]) -> None:
    for dv in ws.data_validations.dataValidation:
        opciones = _opciones_de_validacion(dv)
        if opciones is None:
            continue
        peligro = _peligro_en(opciones, ("source", "value", "minimum", "maximum"))
        if peligro is not None:
            for rango in _rangos(dv.sqref):
                avisos.append(("Validación omitida", f"{ws.title}!{rango}", *peligro))
            continue
        _mensajes_de_validacion(dv, opciones)
        for rango in _rangos(dv.sqref):
            h.validaciones.append((rango, dict(opciones)))


def _numero_o_formula(f: str | None) -> object:
    if f is None:
        return 0
    try:
        return float(f)
    except ValueError:
        return "=" + f.lstrip("=")


def _opciones_de_regla(regla: Any) -> dict[str, Any] | None:
    """Opciones de una regla de formato condicional, o None si no se copia."""
    if regla.type == "cellIs" and regla.operator in _OPERADORES and regla.formula:
        op = _OPERADORES[regla.operator]
        opciones: dict[str, Any] = {"type": "cell", "criteria": op}
        if op not in ("between", "not between"):
            opciones["value"] = "=" + regla.formula[0]
        elif len(regla.formula) < 2:
            return None
        else:
            opciones["minimum"] = "=" + regla.formula[0]
            opciones["maximum"] = "=" + regla.formula[1]
        return opciones
    if regla.type == "expression" and regla.formula:
        return {"type": "formula", "criteria": "=" + regla.formula[0]}
    return None


def _condicionales(
    ws: Any, h: HojaSalida, estilos: LectorEstilos, avisos: MutableSequence[Aviso]
) -> None:
    for cf in ws.conditional_formatting:
        for regla in cf.rules:
            estilo = _estilo_dxf(regla.dxf, estilos)
            opciones = _opciones_de_regla(regla)
            if opciones is None:
                continue
            peligro = _peligro_en(opciones, ("value", "minimum", "maximum", "criteria"))
            if peligro is not None:
                for rango in _rangos(cf.sqref):
                    avisos.append(("Formato condicional omitido", f"{ws.title}!{rango}", *peligro))
                continue
            if regla.stopIfTrue:
                opciones["stop_if_true"] = True
            for rango in _rangos(cf.sqref):
                h.condicionales.append((rango, dict(opciones), estilo))


def _estilo_dxf(dxf: Any, estilos: LectorEstilos) -> Estilo | None:
    if dxf is None:
        return None
    e = Estilo()
    f = dxf.font
    if f is not None:
        e = e.con(
            negrita=bool(f.b),
            cursiva=bool(f.i),
            color=estilos.color(f.color),
        )
    fill = dxf.fill
    if fill is not None:
        color = estilos.color(getattr(fill, "bgColor", None)) or estilos.color(
            getattr(fill, "fgColor", None)
        )
        if color:
            e = e.con(patron=1, fondo=color)
    if dxf.numFmt is not None and dxf.numFmt.formatCode:
        e = e.con(formato=dxf.numFmt.formatCode)
    return e


def _entero(valor: Any) -> int | None:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def _impresion(ws: Any, h: HojaSalida) -> None:
    ps = ws.page_setup
    imp: dict[str, Any] = {}
    if ps.orientation in ("landscape", "portrait"):
        imp["orientacion"] = ps.orientation
    papel = _entero(ps.paperSize) if ps.paperSize else None
    if papel is not None:
        imp["papel"] = papel
    pr = getattr(ws.sheet_properties, "pageSetUpPr", None)
    if pr is not None and pr.fitToPage:
        imp["ajuste"] = (int(ps.fitToWidth or 0), int(ps.fitToHeight or 0))
    else:
        escala = _entero(ps.scale) if ps.scale else None
        if escala is not None:
            imp["escala"] = escala
    imp.update(_impresion_de_la_hoja(ws))
    h.impresion = imp


def _impresion_de_la_hoja(ws: Any) -> dict[str, Any]:
    """Área, márgenes, centrado y títulos de impresión que existen en la hoja."""
    imp: dict[str, Any] = {}
    area = ws.print_area
    if area:
        texto = area if isinstance(area, str) else ",".join(area)
        imp["area"] = texto.split(",")[0]
    m = ws.page_margins
    if m is not None:
        imp["margenes"] = (m.left, m.right, m.top, m.bottom)
    if ws.print_options is not None and ws.print_options.horizontalCentered:
        imp["centrar"] = True
    if ws.print_title_rows:
        imp["titulos"] = str(ws.print_title_rows)
    return imp


def _imagenes(ws: Any, h: HojaSalida) -> None:
    for img in getattr(ws, "_images", []):
        try:
            datos = img._data()
        except Exception:  # imagen ilegible: se omite (límite declarado)
            continue
        anc = img.anchor
        desde = getattr(anc, "_from", None)
        if desde is None:
            continue
        opciones: dict[str, Any] = {
            "x_offset": int((desde.colOff or 0) / _EMU_PX),
            "y_offset": int((desde.rowOff or 0) / _EMU_PX),
            "object_position": 2,
        }
        tam = tamano_imagen(datos)
        if tam is not None and img.width and img.height:
            opciones["x_scale"] = img.width / tam[0]
            opciones["y_scale"] = img.height / tam[1]
        h.imagenes.append(Imagen(desde.row + 1, desde.col + 1, datos, opciones))


def tamano_imagen(datos: bytes) -> tuple[int, int] | None:
    """Ancho y alto en píxeles de un PNG, GIF o JPEG, leídos de la cabecera (sin Pillow). `None`
    si la cabecera no lo dice o dice un lado en cero (un PNG sin el IHDR primero, un JPEG cuyo
    primer SOF es 0×0): la imagen se copia sin escala en vez de dividir por cero (hallazgo 5 del
    2026-11-20)."""
    tamano = _tamano_de_la_cabecera(datos)
    if tamano is None or tamano[0] <= 0 or tamano[1] <= 0:
        return None
    return tamano


#: Códigos de marca JPEG que son un SOF (cabecera de cuadro con el tamaño de la imagen).
_SOF_JPEG = frozenset(
    (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF)
)


def _tamano_de_la_cabecera(datos: bytes) -> tuple[int, int] | None:
    if datos[:8] == b"\x89PNG\r\n\x1a\n" and len(datos) >= 24:
        if datos[12:16] != b"IHDR":  # la norma PNG lo exige primero; si no, no se adivina
            return None
        return int.from_bytes(datos[16:20], "big"), int.from_bytes(datos[20:24], "big")
    if datos[:6] in (b"GIF87a", b"GIF89a") and len(datos) >= 10:
        return int.from_bytes(datos[6:8], "little"), int.from_bytes(datos[8:10], "little")
    if datos[:2] == b"\xff\xd8":
        return _tamano_jpeg(datos)
    return None


def _codigo_de_marca(flujo: io.BytesIO) -> int | None:
    """Código del siguiente segmento JPEG (saltando el relleno 0xFF), o None si no hay marca."""
    if flujo.read(1) != b"\xff":
        return None
    codigo = flujo.read(1)
    for _ in range(64):
        if codigo != b"\xff":
            break
        codigo = flujo.read(1)
    if not codigo or codigo == b"\xff":
        return None
    return codigo[0]


def _tamano_jpeg(datos: bytes) -> tuple[int, int] | None:
    flujo = io.BytesIO(datos)
    flujo.read(2)
    for _ in range(_MAX_SEGMENTOS_JPEG):
        marca_tipo = _codigo_de_marca(flujo)
        if marca_tipo is None:
            return None
        crudo = flujo.read(2)
        largo = int.from_bytes(crudo, "big")
        # El largo cuenta sus propios 2 bytes: menos que eso (o el archivo acabado tras la
        # marca) volvería a leer la misma marca sin fin.
        if len(crudo) < 2 or largo < 2:
            return None
        if marca_tipo in _SOF_JPEG:
            bloque = flujo.read(5)
            if len(bloque) < 5:
                return None
            return int.from_bytes(bloque[3:5], "big"), int.from_bytes(bloque[1:3], "big")
        flujo.seek(largo - 2, io.SEEK_CUR)
    return None
