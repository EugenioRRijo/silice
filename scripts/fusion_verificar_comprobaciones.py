"""Las comprobaciones de fondo de `fusion_verificar.py`: la `Evaluacion` de un libro y las metas L,
F y C (hojas, referencias, nombres, mediciones, procura, impactos H1-H3, partidas y totales) que se
comparan con lo documentado (partida el 2026-12-09, lote 11 de validacion, sin cambiar conducta).
`fusion_verificar.py` la reexporta."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from scripts.fusion_verificar_base import (
    FORMULA_CD_H1,
    H1_DELTA_PU,
    H1_FILA,
    HOJA_H1,
    IMPACTO_H1,
    IMPACTO_H2,
    IMPACTO_H3,
    NOMBRES_TOTALES,
    SUBTOTAL_SILICE,
    TOL_CELDA,
    TOL_CENTIMO,
    TOL_IMPACTO,
    TOTALES_DOCUMENTADOS,
    Caso,
    _apus_en_conflicto,
    _celdas,
    _celdas_apu,
    _cerca,
    _de,
    _dec,
    _en_hoja,
    _filas_en,
    _fmt,
    _hoja,
    _lista,
    _menciona,
    _nombres_externos,
    _norm,
    _numeros_duplicados,
    _refs_rotas,
    _valor_nombre,
)
from scripts.meta_alpha import (
    Estado,
)

# --- Lo que se evalúa de un libro -----------------------------------------------------------------


@dataclass(slots=True)
class Evaluacion:
    caso: Caso
    resultado: Any = None
    hallazgos: list[Any] = field(default_factory=list)
    error: str = ""
    orig_f: Any = None
    orig_v: Any = None
    devolucion: bytes | None = None
    ruta_devolucion: Path | None = None
    error_devolucion: str = ""
    dev_f: Any = None
    dev_v: Any = None
    error_reabrir: str = ""
    #: (nombre neutro, clave documentada del PDF o None, hallazgos de `cotejar_con_libro`).
    pdf_extra: list[tuple[str, str | None, list[Any]]] = field(default_factory=list)

    @property
    def etiqueta(self) -> str:
        return self.caso.etiqueta


Comprobacion = Callable[[Evaluacion], tuple[bool | Estado, str]]


def _precios_silice(r: Any) -> dict[int, Decimal] | None:
    """P.U. de Silice por fila de PRESUPUESTO, donde sea que `ResultadoFusion` lo guarde."""
    for fuente in (r, getattr(r, "datos", None), getattr(r, "calculos", None)):
        pu = getattr(fuente, "precios_unitarios", None)
        if isinstance(pu, Mapping) and pu:
            return {int(k): v for k, v in pu.items() if _dec(v) is not None}
    calculos = getattr(r, "calculos", None)
    if isinstance(calculos, Mapping) and calculos:
        por_hoja = {str(k): _dec(getattr(v, "precio_unitario", None)) for k, v in calculos.items()}
        salida = {
            p.fila: pu
            for p in r.libro.partidas
            if p.hoja_apu and (pu := por_hoja.get(p.hoja_apu)) is not None
        }
        return salida or None
    return None


def _totales_silice(r: Any) -> dict[str, Decimal]:
    totales = getattr(r, "totales_silice", None) or {}
    return {str(k): d for k, v in totales.items() if (d := _dec(v)) is not None}


# Comprobaciones de reglas ---------------------------------------------------------------------


def _l1_en(hoja: str, minimo_filas: int) -> Comprobacion:
    def comprobar(ev: Evaluacion) -> tuple[bool, str]:
        en = _en_hoja(_de(ev.hallazgos, "L1", "ERROR"), hoja)
        filas = _filas_en(en, hoja)
        ok = len(en) > 0 and len(filas) >= minimo_filas
        return ok, f"{len(en)} L1 ERROR en {hoja}; filas {_lista(filas) or 'ninguna'}"

    return comprobar


def _l1_rend_b2(ev: Evaluacion) -> tuple[bool, str]:
    esperadas = {("PRESUPUESTO", "F26"), ("PRESUPUESTO", "F27")}
    celdas = {c for h in _de(ev.hallazgos, "L1", "ERROR") for c in _celdas(h)}
    faltan = esperadas - celdas
    vistas = {f"{c[1]}" for c in celdas if c[0] == "PRESUPUESTO"}
    return not faltan, (
        f"L1 en PRESUPUESTO: {_lista(vistas) or 'ninguna'}; faltan {_lista(c[1] for c in faltan)}"
        if faltan
        else "L1 en PRESUPUESTO!F26 y F27 (REND de las partidas 15 y 16)"
    )


def _l5_refs(hoja: str | None, documentadas: int | None) -> Comprobacion:
    """Cada `#REF!` del libro recibido (oráculo openpyxl) tiene un L5 con esa celda."""

    def comprobar(ev: Evaluacion) -> tuple[bool, str]:
        oraculo = [c for c in _refs_rotas(ev.orig_f) if hoja is None or c[0] == _norm(hoja)]
        cubiertas = {c for h in _de(ev.hallazgos, "L5") for c in _celdas(h)}
        faltan = [f"{c[0]}!{c[1]}" for c in oraculo if c not in cubiertas]
        donde = hoja or "el libro"
        texto = f"{len(oraculo) - len(faltan)}/{len(oraculo)} #REF! de {donde} con L5"
        ok = not faltan and len(oraculo) > 0
        if documentadas is not None and len(oraculo) != documentadas:
            ok = False
            texto += f"; el libro tiene {len(oraculo)} y las causas raiz dicen {documentadas}"
        if faltan:
            texto += f"; sin L5: {_lista(faltan)}"
        return ok, texto

    return comprobar


def _l5_nombres(documentados: int | None) -> Comprobacion:
    def comprobar(ev: Evaluacion) -> tuple[bool, str]:
        oraculo = _nombres_externos(ev.orig_f)
        l5 = _de(ev.hallazgos, "L5")
        faltan = [n for n in oraculo if not any(_menciona(h, n) for h in l5)]
        ok = not faltan
        texto = f"{len(oraculo) - len(faltan)}/{len(oraculo)} nombres con vinculo externo con L5"
        if documentados is not None and len(oraculo) != documentados:
            ok = False
            texto += f"; el libro tiene {len(oraculo)} y las causas raiz dicen {documentados}"
        if faltan:
            texto += f"; sin L5: {_lista(faltan)}"
        return ok, texto

    return comprobar


def _l5_todo(ev: Evaluacion) -> tuple[bool, str]:
    ok_refs, t_refs = _l5_refs(None, None)(ev)
    ok_nom, t_nom = _l5_nombres(None)(ev)
    if not _refs_rotas(ev.orig_f):  # un libro sin #REF! no exige L5 por celdas
        ok_refs, t_refs = True, "sin #REF! en el libro"
    return ok_refs and ok_nom, f"{t_refs}; {t_nom}"


#: H12 (causas raíz): medidas escritas dentro de las fórmulas de MEDICIONES. Las tres formas
#: documentadas, cada una en su sección: `=9.73*2.75`, `=2.75*3` y un factor `*0.28`.
_FORMAS_H12: tuple[tuple[str, Callable[[str], bool]], ...] = (
    ("=9.73*2.75", lambda f: f == "=9.73*2.75"),
    ("=2.75*3", lambda f: f == "=2.75*3"),
    ("*0.28", lambda f: re.search(r"\*\s*0?\.28(?!\d)", f) is not None),
)


def _l7_mediciones(ev: Evaluacion) -> tuple[bool, str]:
    """Oráculo: las fórmulas de MEDICIONES leídas con openpyxl. Cada forma documentada de H12
    debe existir en el libro y TODAS sus celdas deben estar en el origen de algún L7."""
    ws = _hoja(ev.orig_f, "MEDICIONES")
    if ws is None:
        return False, "el libro no tiene MEDICIONES"
    l7 = _en_hoja(_de(ev.hallazgos, "L7"), "MEDICIONES")
    partes, ok = [], True
    cubren: set[int] = set()
    for nombre, es in _FORMAS_H12:
        celdas = [
            c.coordinate
            for fila in ws.iter_rows()
            for c in fila
            if isinstance(c.value, str) and es(c.value.replace(" ", ""))
        ]
        por_celda = {
            c: [k for k, h in enumerate(l7) if ("MEDICIONES", c) in _celdas(h)] for c in celdas
        }
        sin = [c for c, hs in por_celda.items() if not hs]
        cubren.update(k for hs in por_celda.values() for k in hs)
        ok = ok and bool(celdas) and not sin
        partes.append(
            f"{nombre} en {_lista(celdas, 3) or 'ninguna celda'}"
            + (f" (sin L7: {_lista(sin, 3)})" if sin else "")
        )
    sev = Counter(h.severidad.name for h in l7)
    return ok, (
        f"oraculo: {'; '.join(partes)}; {len(l7)} L7 en MEDICIONES ({dict(sev) or 'ninguno'}), "
        f"{len(cubren)} cubren las formas documentadas"
    )


def _l9_procura_b2(ev: Evaluacion) -> tuple[bool, str]:
    esperados = (
        Decimal("-6969.49"),
        Decimal("-4861.47"),
        Decimal("-246.69"),
        Decimal("191309.86"),
    )
    impactos = [_dec(h.impacto) for h in _en_hoja(_de(ev.hallazgos, "L9"), "PROCURA")]
    presentes = [i for i in impactos if i is not None]
    faltan = [e for e in esperados if not any(_cerca(i, e, TOL_CENTIMO) for i in presentes)]
    invertidos = [e for e in faltan if any(_cerca(i, -e, TOL_CENTIMO) for i in presentes)]
    texto = f"impactos L9 en PROCURA: {_lista(_fmt(i) for i in presentes) or 'ninguno'}"
    if faltan:
        texto += f"; faltan {_lista(_fmt(e) for e in faltan)}"
    if invertidos:
        texto += f" (con signo opuesto: {_lista(_fmt(e) for e in invertidos)})"
    return not faltan, texto


def _signo(impactos: Iterable[Decimal | None], esperado: Decimal, tol: Decimal) -> str:
    """Nota para la evidencia cuando el impacto solo aparece con el signo opuesto."""
    presentes = [i for i in impactos if i is not None]
    if any(_cerca(i, esperado, tol) for i in presentes):
        return ""
    return " (con signo opuesto)" if any(_cerca(i, -esperado, tol) for i in presentes) else ""


def _f1_h1(ev: Evaluacion) -> tuple[bool, str]:
    """F1 ERROR en la fila de H1 con impacto +205,92 ± 0,01: P.U. Silice - P guardado > 0 (el
    libro cobra de menos; convención de `fusion.proceso._f1`)."""
    f1 = _de(ev.hallazgos, "F1")
    en_fila = [h for h in f1 if H1_FILA in _filas_en([h], "PRESUPUESTO")]
    impactos = [_dec(h.impacto) for h in en_fila]
    ok = any(
        h.severidad.name == "ERROR" and _cerca(i, IMPACTO_H1, TOL_IMPACTO)
        for h, i in zip(en_fila, impactos, strict=True)
    )
    otros = sorted(_filas_en(f1, "PRESUPUESTO"))
    return ok, (
        f"F1 en PRESUPUESTO fila {H1_FILA}: impacto "
        f"{_lista(_fmt(i, 4) for i in impactos) or 'ninguno'} (esperado +{_fmt(IMPACTO_H1)} "
        f"+-{TOL_IMPACTO}){_signo(impactos, IMPACTO_H1, TOL_IMPACTO)}; F1 en filas "
        f"{_lista(otros) or 'ninguna'}"
    )


def _l4_h1(ev: Evaluacion) -> tuple[bool, str]:
    """L4 ERROR en el APU de H1, en la celda del CD que el oráculo (openpyxl) encuentra con la
    fórmula documentada `=G12+G21`, con impacto +205,92 ± 0,01 (la partida queda corta)."""
    hoja = HOJA_H1[ev.etiqueta]
    ws = _hoja(ev.orig_f, hoja)
    oraculo = [
        c.coordinate
        for fila in (ws.iter_rows() if ws is not None else ())
        for c in fila
        if isinstance(c.value, str) and c.value.replace(" ", "").upper() == FORMULA_CD_H1
    ]
    en = _en_hoja(_de(ev.hallazgos, "L4", "ERROR"), hoja)
    celdas = {c[1] for h in en for c in _celdas(h) if c[0] == _norm(hoja)}
    impactos = [_dec(h.impacto) for h in en]
    con_impacto = any(_cerca(i, IMPACTO_H1, TOL_IMPACTO) for i in impactos)
    en_cd = len(oraculo) == 1 and oraculo[0] in celdas
    return con_impacto and en_cd, (
        f"oraculo CD {FORMULA_CD_H1} en {hoja}!{_lista(oraculo) or '-'}; {len(en)} L4 ERROR en "
        f"{hoja} ({_lista(celdas) or 'sin celda'}); impacto "
        f"{_lista(_fmt(i, 4) for i in impactos) or '-'} (esperado +{_fmt(IMPACTO_H1)} "
        f"+-{TOL_IMPACTO}){_signo(impactos, IMPACTO_H1, TOL_IMPACTO)}"
    )


def _l6_h2(ev: Evaluacion) -> tuple[bool, str]:
    """L6 en el APU de H1/H2: la utilidad 0,02 escrita a mano (oráculo openpyxl), con impacto
    (global - local) x base x cantidad = +761,62 ± 0,01 (H2), y el `/12` literal (H12)."""
    hoja = HOJA_H1[ev.etiqueta]
    literales, divisiones = _celdas_apu(ev.orig_f, hoja)
    l6 = _en_hoja(_de(ev.hallazgos, "L6", "ADVERTENCIA"), hoja)
    celdas = {c[1] for h in l6 for c in _celdas(h) if c[0] == _norm(hoja)}
    utilidad = bool(literales) and bool(celdas & set(literales))
    div12 = bool(divisiones) and bool(celdas & set(divisiones))
    en_util = [h for h in l6 if {c[1] for c in _celdas(h)} & set(literales)]
    impactos = [_dec(h.impacto) for h in en_util]
    h2 = any(_cerca(i, IMPACTO_H2, TOL_IMPACTO) for i in impactos)
    return utilidad and div12 and h2, (
        f"L6 en {hoja}: {_lista(celdas) or 'ninguna'}; oraculo utilidad 0,02 en "
        f"{_lista(literales) or '-'} ({'OK' if utilidad else 'falta'}, impacto "
        f"{_lista(_fmt(i) for i in impactos) or '-'}, H2 +{_fmt(IMPACTO_H2)} +-{TOL_IMPACTO}"
        f"{_signo(impactos, IMPACTO_H2, TOL_IMPACTO)}), '/12' en {_lista(divisiones) or '-'} "
        f"({'OK' if div12 else 'falta'})"
    )


#: H18 (causas raíz, V5): en B-2 la utilidad del APU-09 está escrita a mano en 30 %
#: (`G59 = G58*0.3`) y no lee `=UTIL` (10 %). L6 la marca "a confirmar" con impacto informativo
#: (global - local) x base x cantidad = -746,98 USD sin IVA (los 746,98 de más frente al 10 %).
_RE_UTIL_30 = re.compile(r"^=\s*\+?\$?G\$?58\s*\*\s*0?\.30*\s*$", re.IGNORECASE)
IMPACTO_H18 = Decimal("-746.98")


def _l6_util30_b2(ev: Evaluacion) -> tuple[bool, str]:
    ws = _hoja(ev.orig_f, "APU-09")
    formula = str(ws["G59"].value or "") if ws is not None else ""
    oraculo = bool(_RE_UTIL_30.match(formula.replace(" ", "")))
    l6 = [
        h for h in _de(ev.hallazgos, "L6", "ADVERTENCIA") if (_norm("APU-09"), "G59") in _celdas(h)
    ]
    impactos = [_dec(h.impacto) for h in l6]
    con_impacto = any(_cerca(i, IMPACTO_H18, TOL_IMPACTO) for i in impactos)
    invertido = any(_cerca(i, -IMPACTO_H18, TOL_IMPACTO) for i in impactos)
    texto = (
        f"oraculo APU-09!G59 {'= G58*0.3' if oraculo else 'sin G58*0.3'}; "
        f"{len(l6)} L6 ADVERTENCIA en G59; impacto {_lista(_fmt(i) for i in impactos) or '-'} "
        f"(H18: {_fmt(IMPACTO_H18)} +-{TOL_IMPACTO}, informativo)"
    )
    if invertido and not con_impacto:
        texto += " (con signo opuesto)"
    return oraculo and bool(l6) and con_impacto, texto


def _l8_c2(ev: Evaluacion) -> tuple[bool, str]:
    duplicados = _numeros_duplicados(ev.orig_v)
    filas_l8 = _filas_en(_de(ev.hallazgos, "L8", "ADVERTENCIA"), "PRESUPUESTO")
    faltan = [n for n, filas in duplicados.items() if not filas_l8 & set(filas)]
    ok = set(duplicados) == {6, 7} and not faltan
    return ok, (
        f"oraculo: numeros repetidos {dict(sorted(duplicados.items())) or 'ninguno'} "
        f"(documentados 6 y 7); L8 en filas {_lista(filas_l8) or 'ninguna'}"
        + (f"; sin L8: {_lista(faltan)}" if faltan else "")
    )


def _l3_filas(filas: tuple[int, ...]) -> Comprobacion:
    def comprobar(ev: Evaluacion) -> tuple[bool, str]:
        vistas = _filas_en(_de(ev.hallazgos, "L3"), "PRESUPUESTO")
        faltan = [f for f in filas if f not in vistas]
        return not faltan, (
            f"L3 en PRESUPUESTO filas {_lista(vistas) or 'ninguna'}"
            + (f"; faltan {_lista(faltan)}" if faltan else "")
        )

    return comprobar


def _c2_l3_o_parche(ev: Evaluacion) -> tuple[bool, str]:
    """Spec §7 (errata RL-7): L2 ADVERTENCIA en las filas 19 y 22 de C-2 (el original pedía L3).
    RL-7: ningún libro tiene valores guardados desactualizados (lo confirma un oráculo aparte
    sobre las referencias directas de esas filas); el parche manual por fila es L2 ADVERTENCIA."""
    ok_l3, t_l3 = _l3_filas((19, 22))(ev)
    filas_l2 = _filas_en(_de(ev.hallazgos, "L2", "ADVERTENCIA"), "PRESUPUESTO")
    ok_l2 = {19, 22} <= filas_l2
    return ok_l3 or ok_l2, f"{t_l3}; L2 ADVERTENCIA en filas {_lista(filas_l2) or 'ninguna'}"


def _l9_resumen_c2(ev: Evaluacion) -> tuple[bool, str]:
    impactos = [_dec(h.impacto) for h in _en_hoja(_de(ev.hallazgos, "L9", "ERROR"), "RESUMEN")]
    ok = any(_cerca(i, IMPACTO_H3, TOL_IMPACTO) for i in impactos)
    return ok, (
        f"impactos L9 ERROR en RESUMEN: {_lista(_fmt(i) for i in impactos) or 'ninguno'} "
        f"(esperado H3 +{_fmt(IMPACTO_H3)} +-{TOL_IMPACTO}, composicion - subtotal)"
        f"{_signo(impactos, IMPACTO_H3, TOL_IMPACTO)}"
    )


def _c1_l3_o_l2(ev: Evaluacion) -> tuple[bool, str]:
    ok_l3, t_l3 = _l3_filas((23, 24))(ev)
    conflicto = _apus_en_conflicto(ev.orig_f)
    l2 = _de(ev.hallazgos, "L2")
    hojas_conflicto = {_norm(h) for hojas in conflicto.values() for h in hojas}
    ok_l2 = bool(conflicto) and any(
        (_filas_en([h], "PRESUPUESTO") & set(conflicto))
        or ({c[0] for c in _celdas(h)} & hojas_conflicto)
        for h in l2
    )
    # Spec §7 (con la errata RL-7): el conflicto de APU (L2) Y los enlaces parcheados de las
    # filas 23 y 24 (L2 ADVERTENCIA); L3 en esas filas vale en lugar del parche.
    filas_adv = _filas_en(_de(ev.hallazgos, "L2", "ADVERTENCIA"), "PRESUPUESTO")
    ok_parche = ok_l3 or {23, 24} <= filas_adv
    return ok_l2 and ok_parche, (
        f"{t_l3}; L2 ADVERTENCIA en filas {_lista(filas_adv) or 'ninguna'}; "
        f"oraculo conflicto de APU: "
        f"{ {f: len(h) for f, h in conflicto.items()} or 'ninguno' }; {len(l2)} L2"
        f" ({'cubre el conflicto' if ok_l2 else 'no cubre el conflicto'})"
    )


def _celda_nombre(wb_f: Any, nombre: str) -> str | None:
    """`HOJA!CELDA` normalizada a la que apunta un nombre definido (openpyxl)."""
    definido = wb_f.defined_names.get(nombre)
    if definido is None:
        return None
    for hoja, coord in definido.destinations:
        return f"{_norm(hoja)}!{coord.replace('$', '').upper()}"
    return None


def _l11_esperado(
    clave_pdf: str | None, ev: Evaluacion, hallazgos: Sequence[Any]
) -> tuple[bool, str]:
    """L11 contra un PDF cuyo literal documentado es `clave_pdf`: ERROR en exactamente los campos
    (subtotal, IVA, total) en que el literal difiere del total guardado del libro (openpyxl, por
    su nombre definido), cada uno en la celda de ese nombre y con impacto = PDF - libro (con
    signo) ± 0,01; ninguna ADVERTENCIA."""
    if clave_pdf is None:
        return False, "PDF sin identificar por literal ni por SHA-256: no hay oraculo"
    impreso = TOTALES_DOCUMENTADOS[clave_pdf]
    esperados: dict[str, Decimal] = {}
    for nombre, valor_pdf in zip(NOMBRES_TOTALES, impreso.campos(), strict=True):
        guardado = _valor_nombre(ev.orig_f, ev.orig_v, nombre)
        celda = _celda_nombre(ev.orig_f, nombre)
        if guardado is None or celda is None:
            return False, f"el libro no guarda {nombre} (oraculo openpyxl)"
        if abs(valor_pdf - guardado) > TOL_CELDA:
            esperados[celda] = valor_pdf - guardado
    errores = _de(hallazgos, "L11", "ERROR")
    avisos = _de(hallazgos, "L11", "ADVERTENCIA")
    por_celda: dict[str, list[Decimal | None]] = {}
    for h in errores:
        for c in _celdas(h):
            por_celda.setdefault(f"{c[0]}!{c[1]}", []).append(_dec(h.impacto))
    malos = [
        f"{c} {_fmt(d, signo=True)}"
        for c, d in esperados.items()
        if not any(_cerca(i, d, TOL_IMPACTO) for i in por_celda.get(c, []))
    ]
    ok = len(errores) == len(esperados) and not malos and not avisos
    texto = (
        f"PDF '{clave_pdf}' (sin IVA {_fmt(impreso.subtotal)}): esperados {len(esperados)} L11 "
        f"ERROR, hay {len(errores)} ERROR y {len(avisos)} ADVERTENCIA"
    )
    if malos:
        texto += f"; sin el impacto PDF-libro esperado: {_lista(malos, 3)}"
    return ok, texto


def _l11(ev: Evaluacion) -> tuple[bool, str]:
    """L11 debe dispararse si y solo si los totales impresos del PDF emparejado difieren de los
    guardados en el libro. Oráculo independiente: el literal documentado del PDF (identificado por
    SHA-256 o por el literal que contiene su texto, nunca por `leer_totales_impresos`) contra los
    totales del libro leídos con openpyxl. El PDF "del mismo nombre" puede ser de otra versión: en
    los libros B, los nombres de archivo de los PDF están cruzados respecto de los `.xlsx`, y lo
    correcto entonces es que L11 lo diga. Además, lo que Silice leyó del PDF (`pdf_totales`) debe
    ser el literal."""
    if ev.caso.pdf is None:
        return False, "no se encontro el PDF impreso del libro en la carpeta"
    ok, texto = _l11_esperado(ev.caso.pdf_id, ev, ev.hallazgos)
    leido = getattr(ev.resultado, "pdf_totales", None)
    if ev.caso.pdf_id is not None:
        doc = TOTALES_DOCUMENTADOS[ev.caso.pdf_id].campos()
        campos = (getattr(leido, n, None) for n in ("subtotal", "iva", "total"))
        lectura = [_dec(x) for x in campos]
        bien = all(_cerca(a, b, TOL_CELDA) for a, b in zip(lectura, doc, strict=True))
        ok = ok and bien
        if not bien:
            texto += f"; Silice leyo {'/'.join(_fmt(x) for x in lectura)} del PDF"
    for nombre, clave_pdf, hs in ev.pdf_extra:
        ok_e, t_e = _l11_esperado(clave_pdf, ev, hs)
        ok = ok and ok_e
        texto += f"; extra {nombre.rsplit('_', 1)[-1]}: {t_e}"
    return ok, texto


# Comprobaciones de valores de Silice -----------------------------------------------------------


def _pu_oraculo(ev: Evaluacion) -> dict[int, Decimal | None]:
    """P.U. esperado por fila de PRESUPUESTO, sin Silice: el P guardado del libro RECIBIDO
    (openpyxl) y, en la fila de H1 de C-1 y C-2, ese P más la memoria de H1 (`H1_DELTA_PU`).
    Las filas son las partidas del libro (B entero y E con texto, como en `_numeros_duplicados`)."""
    ws = _hoja(ev.orig_v, "PRESUPUESTO")
    if ws is None:
        return {}
    salida: dict[int, Decimal | None] = {}
    for fila in range(1, ws.max_row + 1):
        numero = _dec(ws[f"B{fila}"].value)
        if numero is None or numero != numero.to_integral_value():
            continue
        if not str(ws[f"E{fila}"].value or "").strip():
            continue
        p = _dec(ws[f"P{fila}"].value)
        if ev.etiqueta in HOJA_H1 and fila == H1_FILA and p is not None:
            p += H1_DELTA_PU
        salida[fila] = p
    return salida


def _pu_igual_guardado(partidas_documentadas: int) -> Comprobacion:
    """P.U. de Silice = P guardado (openpyxl) en cada partida; en C-1 y C-2, en las 8 que H1 no
    toca, y en la de H1, P + 1,82565 x 1,10 x 1,02 (memoria de H1)."""

    def comprobar(ev: Evaluacion) -> tuple[bool, str]:
        pus = _precios_silice(ev.resultado)
        if pus is None:
            return False, "ResultadoFusion no expone el P.U. de Silice por fila"
        oraculo = _pu_oraculo(ev)
        malas = [
            f"fila {fila}: {_fmt(pus.get(fila), 4)} vs {_fmt(esperado, 4)}"
            for fila, esperado in oraculo.items()
            if not _cerca(pus.get(fila), esperado, TOL_CELDA)
        ]
        sobran = sorted(set(pus) - set(oraculo))
        ok = not malas and not sobran and len(oraculo) == partidas_documentadas
        h1 = ev.etiqueta in HOJA_H1
        texto = (
            f"{len(oraculo) - len(malas)}/{len(oraculo)} partidas con |PU Silice - oraculo| <= "
            f"0,005" + (f" (fila {H1_FILA}: P + {_fmt(H1_DELTA_PU, 7)} de H1)" if h1 else "")
        )
        if len(oraculo) != partidas_documentadas:
            texto += f" (documentadas {partidas_documentadas})"
        if malas:
            texto += f"; {_lista(malas, 4)}"
        if sobran:
            texto += f"; Silice da P.U. en filas que no son partidas: {_lista(sobran)}"
        return ok, texto

    return comprobar


def _totales_coherentes(ev: Evaluacion) -> tuple[bool, str]:
    tot = _totales_silice(ev.resultado)
    sub, iva, gen = (tot.get(n) for n in NOMBRES_TOTALES)
    if sub is None or iva is None or gen is None:
        return False, f"totales_silice incompletos: {sorted(tot)}"
    problemas = []
    if not _cerca(gen, sub + iva, TOL_CENTIMO):
        problemas.append(f"TOTALGEN {_fmt(gen)} != SUB + IVA {_fmt(sub + iva)}")
    sub_o = _valor_nombre(ev.orig_f, ev.orig_v, "SUBSINIVA")
    iva_o = _valor_nombre(ev.orig_f, ev.orig_v, "IVATOT")
    if sub_o and iva_o is not None:
        razon = iva_o / sub_o
        if not _cerca(iva, sub * razon, TOL_CENTIMO):
            problemas.append(f"IVATOT {_fmt(iva)} != SUB x {_fmt(razon, 4)}")
    pus = _precios_silice(ev.resultado) or {}
    suma = sum(
        (p.cantidad * pus[p.fila] for p in ev.resultado.libro.partidas if p.fila in pus),
        Decimal(0),
    )
    if pus and not _cerca(sub, suma, TOL_CENTIMO):
        problemas.append(f"SUB {_fmt(sub)} != sum(cant x PU) {_fmt(suma)}")
    esperado = SUBTOTAL_SILICE.get(ev.etiqueta)
    if esperado is not None and not _cerca(sub, esperado[0], esperado[1]):
        problemas.append(f"SUB {_fmt(sub)} != documentado {_fmt(esperado[0])}")
    texto = f"SUB {_fmt(sub)} IVA {_fmt(iva)} TOTAL {_fmt(gen)}"
    if esperado is not None:
        texto += f" (documentado {_fmt(esperado[0])})"
    return not problemas, texto + (f"; {'; '.join(problemas)}" if problemas else "")
