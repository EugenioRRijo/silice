"""Las comprobaciones de la devolucion de `fusion_verificar.py`: el libro que Silice devuelve
reabre, no trae referencias rotas, INDIRECT ni vinculos, conserva los valores guardados y los
nombres de totales, y su conjunto de hallazgos coincide con el esperado (partida el 2026-12-09,
lote 11 de validacion, sin cambiar conducta). `fusion_verificar.py` la reexporta."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from collections import Counter
from decimal import Decimal

from defusedxml.ElementTree import fromstring as leer_xml

from scripts.fusion_verificar_base import (
    _RE_REF_PURA,
    _RE_VINCULO_FORMULA,
    H1_FILA,
    HOJA_H1,
    HOJAS_NUEVAS,
    IVA_DOCUMENTADO,
    NOMBRES_TOTALES,
    NS_MAIN,
    NS_PKG_REL,
    NS_REL,
    PROPIEDAD_SHA,
    ROTULO_PU,
    SUBTOTAL_SILICE,
    TOL_CELDA,
    TOL_IMPACTO,
    TOTALES_DOCUMENTADOS,
    Totales,
    _cerca,
    _clave_hallazgo,
    _dec,
    _fmt,
    _formulas,
    _hoja,
    _lista,
    _nombres_definidos,
    _norm,
    _norm_origen,
    _valor_nombre,
)
from scripts.fusion_verificar_comprobaciones import (
    Comprobacion,
    Evaluacion,
    _precios_silice,
    _pu_oraculo,
    _totales_silice,
)
from scripts.fusion_verificar_formulas import _resultados_posibles
from scripts.meta_alpha import (
    Estado,
)

# Comprobaciones de la devolución ---------------------------------------------------------------


def _requiere_devolucion(comprobar: Comprobacion) -> Comprobacion:
    def envuelta(ev: Evaluacion) -> tuple[bool, str]:
        if ev.devolucion is None:
            return False, f"sin devolucion: {ev.error_devolucion or 'no se genero'}"
        if ev.dev_f is None:
            return False, f"no reabre: {ev.error_reabrir}"
        return comprobar(ev)

    return envuelta


def _d_reabre(ev: Evaluacion) -> tuple[bool, str]:
    if ev.devolucion is None:
        return False, f"sin devolucion: {ev.error_devolucion or 'no se genero'}"
    if ev.dev_f is None:
        return False, f"openpyxl no la reabre: {ev.error_reabrir}"
    return True, f"reabre ({len(ev.dev_f.sheetnames)} hojas, {len(ev.devolucion)} bytes)"


def _d_sin_ref(ev: Evaluacion) -> tuple[bool, str]:
    rotas = [f"{h}!{c}" for h, c, f in _formulas(ev.dev_f) if "#REF!" in f.upper()]
    return not rotas, f"{len(rotas)} formulas con #REF!" + (f": {_lista(rotas)}" if rotas else "")


def _d_sin_indirect(ev: Evaluacion) -> tuple[bool, str]:
    con = [f"{h}!{c}" for h, c, f in _formulas(ev.dev_f) if "INDIRECT(" in f.upper()]
    nombres = [n for n, t in _nombres_definidos(ev.dev_f) if "INDIRECT(" in t.upper()]
    malas = con + nombres
    return not malas, f"{len(con)} formulas y {len(nombres)} nombres con INDIRECT" + (
        f": {_lista(malas)}" if malas else ""
    )


def _d_sin_vinculos(ev: Evaluacion) -> tuple[bool, str]:
    nombres = _nombres_definidos(ev.dev_f)
    externos = [n for n, t in nombres if "[" in t]
    rotos = [n for n, t in nombres if "#REF!" in t.upper()]
    with zipfile.ZipFile(io.BytesIO(ev.devolucion or b"")) as z:
        partes = [n for n in z.namelist() if n.startswith("xl/externalLinks/")]
    en_formulas = [f"{h}!{c}" for h, c, f in _formulas(ev.dev_f) if _RE_VINCULO_FORMULA.search(f)]
    ok = not (externos or rotos or partes or en_formulas)
    return ok, (
        f"nombres con '[': {len(externos)}; nombres rotos: {len(rotos)}; "
        f"xl/externalLinks: {len(partes)}; formulas con [n]: {len(en_formulas)}"
        + (f" ({_lista(externos + rotos + en_formulas)})" if not ok else "")
    )


def _hojas_xml(z: zipfile.ZipFile) -> list[tuple[str, str]]:
    """(nombre de hoja, parte XML) leyendo workbook.xml y sus relaciones."""
    libro = leer_xml(z.read("xl/workbook.xml"))
    rels = leer_xml(z.read("xl/_rels/workbook.xml.rels"))
    destino = {r.get("Id"): r.get("Target", "") for r in rels.iter(f"{NS_PKG_REL}Relationship")}
    hojas = []
    for s in libro.iter(f"{NS_MAIN}sheet"):
        target = destino.get(s.get(f"{NS_REL}id"), "")
        parte = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        hojas.append((s.get("name", ""), parte))
    return hojas


def _texto_vacio_original(datos: bytes) -> set[tuple[str, str]]:
    """(hoja normalizada, celda) del libro RECIBIDO cuyo valor guardado es texto vacío: cadena
    compartida vacía, `t="str"`/`inlineStr` sin texto (XML crudo, no openpyxl, que confunde
    texto vacío con celda vacía; una celda vacía en Excel vale 0, no `""`)."""
    salida: set[tuple[str, str]] = set()
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        compartidas: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            raiz = leer_xml(z.read("xl/sharedStrings.xml"))
            compartidas = [
                "".join(t.text or "" for t in si.iter(f"{NS_MAIN}t"))
                for si in raiz.iter(f"{NS_MAIN}si")
            ]
        for nombre, parte in _hojas_xml(z):
            if parte not in z.namelist():
                continue
            for c in leer_xml(z.read(parte)).iter(f"{NS_MAIN}c"):
                tipo, v = c.get("t", "n"), c.find(f"{NS_MAIN}v")
                texto: str | None = None
                if tipo == "s" and v is not None and (v.text or "").strip().isdigit():
                    k = int(v.text or "0")
                    texto = compartidas[k] if k < len(compartidas) else None
                elif tipo == "str":
                    texto = (v.text or "") if v is not None else ""
                elif tipo == "inlineStr":
                    texto = "".join(t.text or "" for t in c.iter(f"{NS_MAIN}t"))
                if texto == "":
                    salida.add((_norm(nombre), str(c.get("r", "")).upper()))
    return salida


def _formulas_con_valor_vacio(
    ev: Evaluacion,
) -> tuple[int, dict[tuple[str, str], str], set[tuple[str, str]]]:
    """Del libro devuelto: cuántas fórmulas hay, las que tienen `<v>` vacío o no lo tienen
    (hoja, celda -> fórmula) y, de ellas, las que no tienen `<v>`."""
    total = 0
    vacias: dict[tuple[str, str], str] = {}  # (hoja, celda) -> fórmula, con <v> vacío o sin <v>
    sin_v: set[tuple[str, str]] = set()
    with zipfile.ZipFile(io.BytesIO(ev.devolucion or b"")) as z:
        for nombre, parte in _hojas_xml(z):
            raiz = leer_xml(z.read(parte))
            for c in raiz.iter(f"{NS_MAIN}c"):
                f = c.find(f"{NS_MAIN}f")
                if f is None:
                    continue
                total += 1
                v = c.find(f"{NS_MAIN}v")
                if v is not None and (v.text or ""):
                    continue
                celda = (_norm(nombre), str(c.get("r", "")).upper())
                vacias[celda] = f.text or ""
                if v is None:
                    sin_v.add(celda)
    return total, vacias, sin_v


def _aceptar_por_referencia(
    resultados: dict[tuple[str, str], list[str]],
    aceptadas: set[tuple[str, str]],
    vacio_original: set[tuple[str, str]],
) -> int:
    """Punto fijo: acepta la fórmula cuyo resultado es una referencia pura a una celda ya aceptada
    o a un texto vacío del libro recibido; devuelve cuántas se aceptaron por el recibido."""
    por_original = 0
    cambio = True
    while cambio:
        cambio = False
        for k, rs in resultados.items():
            if k in aceptadas:
                continue
            for r in rs:
                m = _RE_REF_PURA.match(r)
                if m is None:
                    continue
                destino = (_norm(m.group(1)) if m.group(1) else k[0], f"{m.group(2)}{m.group(3)}")
                if destino in aceptadas or destino in vacio_original:
                    por_original += destino in vacio_original
                    aceptadas.add(k)
                    cambio = True
                    break
    return por_original


def _d_valores_guardados(ev: Evaluacion) -> tuple[bool, str]:
    """Cada `<c>` con `<f>` tiene `<v>`. Un `<v>` vacío es texto vacío: XlsxWriter escribe así un
    resultado `""` (sin `t="str"`). Se acepta solo si la fórmula DEVUELVE texto vacío por su
    forma: entre sus resultados posibles (`_resultados_posibles`, las ramas de IF/IFERROR/…) hay
    un `""` literal, o una referencia pura a una celda que es texto vacío en el libro RECIBIDO o a
    otra celda de la devolución ya aceptada (punto fijo). Un `""` que solo está en una condición
    no cuenta. Un `<v>` vacío en cualquier otra fórmula es un valor que falta."""

    total, vacias, sin_v = _formulas_con_valor_vacio(ev)
    vacio_original = _texto_vacio_original(ev.caso.datos)
    resultados = {k: _resultados_posibles(f) for k, f in vacias.items() if k not in sin_v}
    aceptadas = {k for k, rs in resultados.items() if '""' in rs}
    por_original = _aceptar_por_referencia(resultados, aceptadas, vacio_original)
    sin_valor = [f"{h}!{r}" for h, r in vacias if (h, r) not in aceptadas]
    return not sin_valor and total > 0, (
        f"{total - len(sin_valor)}/{total} formulas con valor guardado "
        f"({len(aceptadas)} texto vacio por su forma, {por_original} por referencia a texto "
        "vacio del recibido)" + (f"; sin valor: {_lista(sin_valor)}" if sin_valor else "")
    )


def _d_valores_conservados(ev: Evaluacion) -> tuple[bool, str]:
    """TRAZABILIDAD de la devolución: cada fila "Valor guardado conservado" es una fórmula que
    el calculador de Silice no evaluó y cuyo valor viene del libro recibido. Se exige 0, o que la
    celda (columna Origen) esté en la lista blanca local `valores_conservados` de
    `expectativas.json`."""
    origenes = _conservados_vistos(ev)
    if origenes is None:
        return False, "la devolucion no tiene TRAZABILIDAD"
    fuera = [o for o in origenes if o not in ev.caso.lista_blanca]
    return not fuera, (
        f"{len(origenes)} valores guardados conservados; {len(origenes) - len(fuera)} en la "
        f"lista blanca local ({len(ev.caso.lista_blanca)} celdas)"
        + (f"; fuera de la lista: {_lista(fuera)}" if fuera else "")
    )


def _d_p_igual_silice(ev: Evaluacion) -> tuple[bool, str]:
    pus = _precios_silice(ev.resultado)
    if pus is None:
        return False, "ResultadoFusion no expone el P.U. de Silice por fila"
    ws = _hoja(ev.dev_v, "PRESUPUESTO")
    if ws is None:
        return False, "la devolucion no tiene PRESUPUESTO"
    malas = []
    for fila, pu in sorted(pus.items()):
        guardado = _dec(ws[f"P{fila}"].value)
        if not _cerca(guardado, pu, TOL_CELDA):
            malas.append(f"P{fila}: {_fmt(guardado, 4)} vs {_fmt(pu, 4)}")
    # Oráculo aparte de Silice: el P del libro recibido (y, en la fila de H1, P + memoria H1).
    oraculo = _pu_oraculo(ev)
    contra_oraculo = [
        f"P{fila}: {_fmt(_dec(ws[f'P{fila}'].value), 4)} vs oraculo {_fmt(esperado, 4)}"
        for fila, esperado in sorted(oraculo.items())
        if not _cerca(_dec(ws[f"P{fila}"].value), esperado, TOL_CELDA)
    ]
    ok = not malas and not contra_oraculo and bool(oraculo)
    return ok, (
        f"{len(pus) - len(malas)}/{len(pus)} P de PRESUPUESTO = PU Silice; "
        f"{len(oraculo) - len(contra_oraculo)}/{len(oraculo)} = oraculo (P recibido"
        + (f", fila {H1_FILA} + H1" if ev.etiqueta in HOJA_H1 else "")
        + ")"
        + (f"; {_lista(malas + contra_oraculo, 4)}" if malas or contra_oraculo else "")
    )


def _totales_oraculo(etiqueta: str) -> tuple[Totales, Decimal] | None:
    """Totales que debe guardar la devolución, sin Silice: en A y B, los documentados del libro
    (Silice no cambia ningún P.U.); en C, el subtotal documentado de Silice (24 517,85) con el IVA
    documentado del 16 %. Tolerancia: medio céntimo más el redondeo del literal en A y B; un
    céntimo en C (el literal 24 517,85 ya está redondeado)."""
    if etiqueta in ("A", "B-1", "B-2"):
        return TOTALES_DOCUMENTADOS[etiqueta], TOL_CELDA + Decimal("0.001")
    esperado = SUBTOTAL_SILICE.get(etiqueta)
    if esperado is None:
        return None
    sub = esperado[0]
    iva = sub * IVA_DOCUMENTADO
    return Totales(sub, iva, sub + iva), TOL_IMPACTO


def _d_nombres_totales(ev: Evaluacion) -> tuple[bool, str]:
    tot = _totales_silice(ev.resultado)
    oraculo = _totales_oraculo(ev.etiqueta)
    partes, ok = [], oraculo is not None
    campos = oraculo[0].campos() if oraculo else (None, None, None)
    for n, esperado in zip(NOMBRES_TOTALES, campos, strict=True):
        valor = _valor_nombre(ev.dev_f, ev.dev_v, n)
        bien = _cerca(valor, tot.get(n), TOL_CELDA)
        bien_o = oraculo is not None and _cerca(valor, esperado, oraculo[1])
        ok = ok and bien and bien_o
        partes.append(
            f"{n} {_fmt(valor)}"
            + ("" if bien else f" vs Silice {_fmt(tot.get(n))}")
            + ("" if bien_o else f" vs oraculo {_fmt(esperado)}")
        )
    return ok, "; ".join(partes) + (
        f" (oraculo documentado +-{oraculo[1]})" if oraculo else " (sin oraculo)"
    )


def _d_hojas_nuevas(ev: Evaluacion) -> tuple[bool, str]:
    faltan = [h for h in HOJAS_NUEVAS if h not in ev.dev_f.sheetnames]
    return not faltan, "AUDITORIA, TRAZABILIDAD y ALERTAS USD-Bs presentes" if not faltan else (
        f"faltan {_lista(faltan)}; hojas: {_lista(ev.dev_f.sheetnames, 30)}"
    )


def _d_rotulo_pu(ev: Evaluacion) -> tuple[bool, str]:
    objetivo = _norm(ROTULO_PU)
    por_hoja: dict[str, str | None] = {}
    for ws in ev.dev_f.worksheets:
        if not _norm(ws.title).startswith("APU"):
            continue
        por_hoja[ws.title] = next(
            (
                c.coordinate
                for fila in ws.iter_rows()
                for c in fila
                if isinstance(c.value, str) and objetivo in _norm(c.value)
            ),
            None,
        )
    sin = [h for h, c in por_hoja.items() if c is None]
    distintas = Counter(c for c in por_hoja.values() if c is not None)
    destinos = {
        coord
        for n, d in ev.dev_f.defined_names.items()
        if re.fullmatch(r"APU_\w+_PU", n)
        for _, coord in d.destinations
    }
    ok = bool(por_hoja) and not sin and len(distintas) == 1
    return ok, (
        f"{len(por_hoja)} APU; rotulo PU en {dict(distintas) or 'ninguna'}"
        + (f"; sin rotulo: {_lista(sin)}" if sin else "")
        + f"; nombres APU_*_PU apuntan a {_lista(destinos) or 'ninguno'}"
    )


def _d_huella(ev: Evaluacion) -> tuple[bool, str]:
    esperada = hashlib.sha256(ev.caso.datos).hexdigest()
    with zipfile.ZipFile(io.BytesIO(ev.devolucion or b"")) as z:
        if "docProps/custom.xml" not in z.namelist():
            return False, "la devolucion no tiene docProps/custom.xml"
        raiz = leer_xml(z.read("docProps/custom.xml"))
    valor = next(
        ("".join(p.itertext()).strip() for p in raiz if p.get("name") == PROPIEDAD_SHA),
        None,
    )
    if valor is None:
        return False, f"sin propiedad {PROPIEDAD_SHA}"
    ok = valor.lower() == esperada
    return ok, f"{PROPIEDAD_SHA} {'=' if ok else '!='} SHA-256 del recibido ({esperada[:12]}...)"


def _conjunto_actual(ev: Evaluacion) -> Counter[tuple[str, str, str]]:
    return Counter(_clave_hallazgo(h) for h in ev.hallazgos)


def _conjunto_exacto(ev: Evaluacion) -> tuple[Estado, str]:
    """Control de falsos positivos: el multiconjunto (regla, severidad, celdas) de los hallazgos
    del libro debe ser IDÉNTICO al congelado y revisado en `expectativas.json`. Sin expectativa,
    PENDIENTE (no FALLA); recién congelado, PENDIENTE (congelar no demuestra nada)."""
    actual = _conjunto_actual(ev)
    if ev.caso.congelado_ahora:
        return Estado.PENDIENTE, (
            f"congelado en esta corrida ({sum(actual.values())} hallazgos): revisarlo a mano y "
            "volver a correr sin --congelar"
        )
    esperado = ev.caso.hallazgos_esperados
    if esperado is None:
        return Estado.PENDIENTE, (
            f"sin conjunto congelado para el libro en expectativas.json ({sum(actual.values())} "
            "hallazgos); generarlo con --congelar y revisarlo"
        )
    sobran = actual - esperado
    faltan = esperado - actual
    if not sobran and not faltan:
        conteo = Counter(f"{r}/{s[:3]}" for r, s, _ in actual.elements())
        return Estado.OK, f"identico al congelado: {sum(actual.values())} hallazgos " + (
            f"({', '.join(f'{k} {v}' for k, v in sorted(conteo.items()))})"
        )

    def fmt(c: Counter[tuple[str, str, str]]) -> str:
        return _lista((f"{r} {s} {celdas}" for r, s, celdas in c.elements()), 6)

    return Estado.FALLA, (
        f"{sum(actual.values())} hallazgos, congelados {sum(esperado.values())}"
        + (f"; sobran (posible falso positivo): {fmt(sobran)}" if sobran else "")
        + (f"; faltan: {fmt(faltan)}" if faltan else "")
    )


def _conservados_vistos(ev: Evaluacion) -> list[str] | None:
    """Origen (`HOJA!CELDA` normalizada) de cada fila "Valor guardado conservado" de la hoja
    TRAZABILIDAD de la devolución (columna A el dato, C el origen). None si no hay TRAZABILIDAD."""
    hojas = ev.dev_v.worksheets if ev.dev_v is not None else []
    ws = next((w for w in hojas if _norm(w.title).startswith("TRAZABILIDAD")), None)
    if ws is None:
        return None
    objetivo = _norm("Valor guardado conservado")
    return sorted(
        _norm_origen(str(ws.cell(f, 3).value or ""))
        for f in range(1, ws.max_row + 1)
        if _norm(ws.cell(f, 1).value or "") == objetivo
    )
