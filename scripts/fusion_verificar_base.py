"""La base de `fusion_verificar.py`: las tolerancias, los valores documentados de las causas raiz,
los totales de cada libro, la identificacion de los libros y de los PDF, las expectativas, los
ayudantes de hallazgos y los oraculos que leen el libro RECIBIDO con openpyxl, aparte del lector
(partida el 2026-12-09, lote 11 de validacion, sin cambiar conducta). No evalua ninguna meta.
`fusion_verificar.py` la reexporta."""

from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import openpyxl

RAIZ = Path(__file__).resolve().parents[1]


#: Fecha de los libros (PORTADA "Julio 2026" -> último día del mes, spec F-D8). Se pasa explícita
#: para que la corrida no dependa de cómo el lector interprete la portada.
FECHA_LIBRO = date(2026, 7, 31)
SALIDA_POR_DEFECTO = RAIZ / "data" / "confidencial" / "devoluciones"
PDF_SIMPLES = (
    RAIZ / "data" / "samples" / "telecom" / "Presupuesto_1_ARENAZA.pdf",
    RAIZ / "data" / "samples" / "telecom" / "Presupuesto_2_ARENAZA.pdf",
)

#: Tolerancias explícitas: medio céntimo por celda (la unidad impresa es el céntimo) y un céntimo
#: para totales que suman redondeos y para impactos documentados con dos decimales (el literal
#: está redondeado al céntimo: H1 es 205,9236 y se documenta 205,92). Los impactos se comparan
#: CON SU SIGNO: un impacto con el signo opuesto falla.
TOL_CELDA = Decimal("0.005")
TOL_CENTIMO = Decimal("0.01")
TOL_IMPACTO = Decimal("0.01")

#: IVA documentado (causas raíz, cifras de H1: "con IVA (x1,16)").
IVA_DOCUMENTADO = Decimal("0.16")

#: H1 (causas raíz): el CD de la partida del alucobond (PRESUPUESTO fila 24 en C-1 y C-2) omite
#: los equipos, 1,82565 USD/u. Memoria: Silice suma el equipo y conserva la administración del
#: 10 % y la utilidad del 2 % (H2) => P.U. Silice = P guardado + 1,82565 x 1,10 x 1,02
#: = P + 2,0483793 por u; con la cantidad 100,53, impacto 205,9236 (documentado 205,92).
H1_FILA = 24
H1_DELTA_PU = Decimal("1.82565") * Decimal("1.10") * Decimal("1.02")
IMPACTO_H1 = Decimal("205.92")
#: H1 deja fuera de `CD = G12+G21` el equipo: la fórmula literal del CD en el APU de H1.
FORMULA_CD_H1 = "=G12+G21"
HOJA_H1: dict[str, str] = {"C-1": "APU-09", "C-2": "APU-07"}
#: H2: (10 % - 2 %) x 94,7004 x 100,53 = 761,62 (global - local > 0: el libro cobra de menos).
IMPACTO_H2 = Decimal("761.62")
#: H3: RESUMEN, composición del costo (24 495,46) - subtotal (24 311,92) = +183,53; L9 informa
#: impacto = valor de la hoja - SUBSINIVA (`reglas._l9_resumen`), así que el signo es +.
IMPACTO_H3 = Decimal("183.53")


@dataclass(frozen=True, slots=True)
class Totales:
    """Subtotal sin IVA, IVA y total con IVA, tal como se documentan (dos decimales)."""

    subtotal: Decimal
    iva: Decimal
    total: Decimal

    def campos(self) -> tuple[Decimal, Decimal, Decimal]:
        return self.subtotal, self.iva, self.total


def _t(subtotal: str, iva: str, total: str) -> Totales:
    return Totales(Decimal(subtotal), Decimal(iva), Decimal(total))


#: Totales impresos documentados de cada PDF entregado (causas raíz, tabla de alcance y párrafo
#: "PDF entregados"; IVA y total del encargo V7). "C" es el de C-1, C-2 e "IR" (valores
#: idénticos); "QA" la versión de julio; "RC" el ÚLTIMO bloque ("Opción definitiva"), que es el que
#: debe tomar `leer_totales_impresos`.
TOTALES_DOCUMENTADOS: dict[str, Totales] = {
    "A": _t("9955.65", "1592.90", "11548.55"),
    "B-1": _t("12917.54", "2066.81", "14984.34"),
    "B-2": _t("16491.80", "2638.69", "19130.49"),
    "C": _t("24311.92", "3889.91", "28201.83"),
    "QA": _t("14542.09", "2326.73", "16868.82"),
    "RC": _t("15451.69", "2472.27", "17923.97"),
}
#: Totales documentados de lo que guarda cada libro (los de su PDF propio, sin cruzar).
TOTALES_DEL_LIBRO: dict[str, str] = {"A": "A", "B-1": "B-1", "B-2": "B-2", "C-1": "C", "C-2": "C"}

HOJAS_NUEVAS = ("AUDITORÍA", "TRAZABILIDAD", "ALERTAS USD-Bs")
ROTULO_PU = "PRECIO UNITARIO TOTAL"
PROPIEDAD_SHA = "silice_sha256_origen"
NOMBRES_TOTALES = ("SUBSINIVA", "IVATOT", "TOTALGEN")
NS_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NS_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
NS_PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"

_RE_REF = re.compile(r"^\$?([A-Z]{1,3})\$?(\d+)")
_RE_DIV12 = re.compile(r"/\s*12(?!\d)")
_RE_TITULO_APU = re.compile(r"PRESUPUESTO'?!\$?[A-Z]{1,3}\$?(\d+)", re.IGNORECASE)
_RE_VINCULO_FORMULA = re.compile(r"\[\d+\]")
_RE_REF_PURA = re.compile(r"^=?\+?(?:'?([^'!]+)'?!)?\$?([A-Z]{1,3})\$?(\d+)$")


# --- Identificación de los libros -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Firma:
    """Lo que distingue a un libro por su contenido (causas raíz, tabla de alcance)."""

    etiqueta: str
    partidas: int
    subtotal: Decimal
    apus: int | None = None
    conflicto_apu: bool | None = None


FIRMAS: tuple[Firma, ...] = (
    Firma("A", 5, Decimal("9955.65"), apus=5),
    Firma("B-1", 16, Decimal("12917.54")),
    Firma("B-2", 16, Decimal("16491.80")),
    Firma("C-1", 9, Decimal("24311.92"), conflicto_apu=True),
    Firma("C-2", 9, Decimal("24311.92"), conflicto_apu=False),
)
ETIQUETAS: tuple[str, ...] = tuple(f.etiqueta for f in FIRMAS)

#: Versión anterior del mismo libro, para las alertas "contra otra versión" (spec §4.3).
OTRA_VERSION: dict[str, str] = {"B-2": "B-1", "C-2": "C-1"}

#: Subtotal sin IVA documentado de lo entregado (causas raíz, tabla de alcance). En C-2, Silice
#: corrige H1 (F-D7) y conserva la utilidad del 2 % (H2): 24 311,92 + 205,92 = 24 517,85
#: (memoria: 1,82565 x 100,53 = 183,5326; x 1,10 x 1,02 = 205,9236; 24 311,9242 + 205,9236).
#: C-1 da lo mismo que C-2: sus hojas que no son APU son idénticas y Silice une cada partida con
#: su APU por el título, así que el APU-09 de C-1 (el de H1) es el de la fila 24, como el APU-07
#: de C-2.
SUBTOTAL_SILICE: dict[str, tuple[Decimal, Decimal]] = {
    "A": (Decimal("9955.65"), TOL_CELDA + Decimal("0.001")),
    "B-1": (Decimal("12917.54"), TOL_CELDA + Decimal("0.001")),
    "B-2": (Decimal("16491.80"), TOL_CELDA + Decimal("0.001")),
    "C-1": (Decimal("24517.85"), TOL_IMPACTO),
    "C-2": (Decimal("24517.85"), TOL_IMPACTO),
}


@dataclass(slots=True)
class Caso:
    """Un libro de la carpeta ya identificado, con lo que `expectativas.json` dice de él."""

    etiqueta: str
    ruta: Path
    datos: bytes
    como: str  # "expectativas.json" o "contenido"
    pdf: Path | None = None
    pdf_extra: list[Path] = field(default_factory=list)
    #: Clave de `TOTALES_DOCUMENTADOS` del PDF emparejado y de cada extra (None: sin identificar).
    pdf_id: str | None = None
    pdf_extra_ids: list[str | None] = field(default_factory=list)
    #: Multiconjunto congelado de (regla, severidad, celdas); None si no hay expectativa.
    hallazgos_esperados: Counter[tuple[str, str, str]] | None = None
    congelado_ahora: bool = False
    lista_blanca: frozenset[str] = frozenset()


def _norm(texto: object) -> str:
    """Mayúsculas, sin acentos, sin NBSP y con espacios simples: para comparar rótulos y hojas."""
    plano = unicodedata.normalize("NFKD", str(texto).replace("\xa0", " "))
    sin_acentos = "".join(c for c in plano if not unicodedata.combining(c))
    return " ".join(sin_acentos.upper().split())


def _dec(valor: object) -> Decimal | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, int | float):
        return Decimal(str(valor))
    try:
        return Decimal(str(valor).strip())
    except (InvalidOperation, ValueError):
        return None


def _fmt(valor: Decimal | None, decimales: int = 2, signo: bool = False) -> str:
    if valor is None:
        return "-"
    return f"{valor:+.{decimales}f}" if signo else f"{valor:.{decimales}f}"


def _cerca(a: Decimal | None, b: Decimal | None, tol: Decimal) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol


def _firma_de(libro: Any) -> tuple[int, int, Decimal | None, bool]:
    subtotal = _dec(libro.totales.get("SUBSINIVA"))
    filas = Counter(a.fila_presupuesto for a in libro.apus if a.fila_presupuesto is not None)
    conflicto = any(n > 1 for n in filas.values())
    centimos = subtotal.quantize(Decimal("0.01")) if subtotal is not None else None
    return len(libro.apus), len(libro.partidas), centimos, conflicto


def _identificar(libro: Any) -> str | None:
    apus, partidas, subtotal, conflicto = _firma_de(libro)
    for f in FIRMAS:
        if f.partidas != partidas or subtotal != f.subtotal:
            continue
        if f.apus is not None and f.apus != apus:
            continue
        if f.conflicto_apu is not None and f.conflicto_apu != conflicto:
            continue
        return f.etiqueta
    return None


_CLAVES_EXPECTATIVAS = frozenset(
    {
        "libros",
        "libros_sha256",
        "pdf_sha256",
        "hallazgos",
        "valores_conservados",
        "valores_conservados_vistos",
    }
)


@dataclass(slots=True)
class Expectativas:
    """Lo que dice el `expectativas.json` local (vacío si no existe)."""

    ruta: Path
    existe: bool = False
    libros: dict[str, tuple[str, list[str]]] = field(default_factory=dict)  # nombre -> etiqueta
    libros_sha: dict[str, str] = field(default_factory=dict)
    pdf_sha: dict[str, str] = field(default_factory=dict)
    hallazgos: dict[str, Counter[tuple[str, str, str]]] = field(default_factory=dict)
    lista_blanca: dict[str, frozenset[str]] = field(default_factory=dict)
    crudo: dict[str, Any] = field(default_factory=dict)


def _etiqueta_valida(etiqueta: str, validas: Iterable[str], donde: str) -> str:
    if etiqueta not in validas:
        raise ValueError(f"expectativas.json ({donde}): etiqueta desconocida {etiqueta!r}")
    return etiqueta


def _leer_expectativas(ruta: Path) -> Expectativas:
    exp = Expectativas(ruta)
    if not ruta.is_file():
        return exp
    crudo = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(crudo, dict):
        raise ValueError("expectativas.json: se esperaba un objeto JSON")
    exp.existe, exp.crudo = True, crudo
    # Formato antiguo: el objeto entero es el mapa de libros por nombre.
    libros = crudo.get("libros", {}) if _CLAVES_EXPECTATIVAS & set(crudo) else crudo
    for archivo, valor in libros.items():
        if isinstance(valor, str):
            etiqueta, pdfs = valor, []
        else:
            etiqueta = str(valor.get("etiqueta", ""))
            pdf = valor.get("pdf", [])
            pdfs = [pdf] if isinstance(pdf, str) else list(pdf)
        exp.libros[archivo.lower()] = (_etiqueta_valida(etiqueta, ETIQUETAS, "libros"), pdfs)
    for sha, etiqueta in crudo.get("libros_sha256", {}).items():
        exp.libros_sha[sha.lower()] = _etiqueta_valida(etiqueta, ETIQUETAS, "libros_sha256")
    for sha, clave_pdf in crudo.get("pdf_sha256", {}).items():
        exp.pdf_sha[sha.lower()] = _etiqueta_valida(clave_pdf, TOTALES_DOCUMENTADOS, "pdf_sha256")
    for etiqueta, lista in crudo.get("hallazgos", {}).items():
        _etiqueta_valida(etiqueta, ETIQUETAS, "hallazgos")
        exp.hallazgos[etiqueta] = Counter(
            (str(r), str(s), str(c)) for r, s, c in (tuple(x) for x in lista)
        )
    for etiqueta, lista in crudo.get("valores_conservados", {}).items():
        _etiqueta_valida(etiqueta, ETIQUETAS, "valores_conservados")
        exp.lista_blanca[etiqueta] = frozenset(_norm_origen(str(o)) for o in lista)
    return exp


def _versionable(ruta: Path) -> bool:
    """True si `ruta` está dentro de un repositorio de Git y Git NO la ignora (se podría añadir
    al repositorio por error). Fuera de un repositorio, o ignorada, False."""
    import subprocess

    carpeta = ruta.resolve().parent
    if not carpeta.is_dir():
        return False
    try:
        r = subprocess.run(
            ["git", "-C", str(carpeta), "check-ignore", "-q", ruta.name],
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 1  # 0: ignorada; 1: no ignorada; 128: no es un repositorio


# --- Identificación de los PDF por literal documentado (sin el lector del adaptador) -----------


def _patron_monto(valor: Decimal) -> re.Pattern[str]:
    """El monto tal como puede imprimirse: miles con punto, coma, espacio o nada; decimales con
    coma o punto (`24.311,92`, `24,311.92`, `24 311,92`, `24311.92`)."""
    entero, cent = f"{valor:.2f}".split(".")
    grupos = []
    while entero:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    miles = r"[.,\s  ]?".join(grupos)
    return re.compile(rf"(?<![\d.,]){miles}[.,]{cent}(?!\d)")


def _texto_pdf(datos: bytes) -> str:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(datos)) as doc:
        return "\n".join((p.extract_text() or "") for p in doc.pages)


def _identificar_pdf(datos: bytes, exp: Expectativas) -> tuple[str | None, str]:
    """(clave de `TOTALES_DOCUMENTADOS`, cómo). Por SHA-256 si `expectativas.json` lo nombra; si
    no, el literal cuyo TOTAL con IVA aparece en el texto del PDF (debe ser uno solo)."""
    sha = hashlib.sha256(datos).hexdigest()
    if sha in exp.pdf_sha:
        return exp.pdf_sha[sha], "sha256"
    texto = _texto_pdf(datos)
    hallados = [k for k, t in TOTALES_DOCUMENTADOS.items() if _patron_monto(t.total).search(texto)]
    if len(hallados) == 1:
        return hallados[0], "literal"
    return None, ("ningun literal" if not hallados else f"ambiguo ({', '.join(hallados)})")


# --- Hallazgos: dónde y cuánto --------------------------------------------------------------------


def _celda_de(origen: str) -> tuple[str, str] | None:
    """`HOJA!CELDA` -> (HOJA normalizada, CELDA sin `$`). None si el origen no es una celda."""
    if origen.startswith("PDF:") or "!" not in origen:
        return None
    hoja, ref = origen.rsplit("!", 1)
    return _norm(hoja.strip().strip("'")), ref.replace("$", "").strip().upper()


def _fila_de(ref: str) -> int | None:
    m = _RE_REF.match(ref)
    return int(m.group(2)) if m else None


def _celdas(h: Any) -> set[tuple[str, str]]:
    return {c for o in h.origen_ids if (c := _celda_de(str(o))) is not None}


def _norm_origen(origen: str) -> str:
    """`HOJA!CELDA` normalizada (hoja sin acentos en mayúsculas, celda sin `$`); otro origen, como
    `~` + 10 cifras de su SHA-256 (así no se escriben rutas ni nombres de archivo)."""
    c = _celda_de(origen)
    if c is not None:
        return f"{c[0]}!{c[1]}"
    return "~" + hashlib.sha256(origen.encode("utf-8")).hexdigest()[:10]


def _clave_hallazgo(h: Any) -> tuple[str, str, str]:
    """(regla, severidad, celdas de origen en su orden, unidas por `|`)."""
    celdas = "|".join(_norm_origen(str(o)) for o in h.origen_ids) or "~sin-origen"
    return str(h.regla), str(h.severidad.name), celdas


def _de(hallazgos: Iterable[Any], regla: str, severidad: str | None = None) -> list[Any]:
    return [
        h
        for h in hallazgos
        if h.regla == regla and (severidad is None or h.severidad.name == severidad)
    ]


def _en_hoja(hallazgos: Iterable[Any], hoja: str) -> list[Any]:
    objetivo = _norm(hoja)
    return [h for h in hallazgos if any(c[0] == objetivo for c in _celdas(h))]


def _filas_en(hallazgos: Iterable[Any], hoja: str) -> set[int]:
    objetivo = _norm(hoja)
    return {
        f
        for h in hallazgos
        for c in _celdas(h)
        if c[0] == objetivo and (f := _fila_de(c[1])) is not None
    }


def _menciona(h: Any, texto: str) -> bool:
    patron = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(texto)}(?![A-Za-z0-9_])", re.IGNORECASE)
    return bool(patron.search(h.descripcion)) or any(patron.search(str(o)) for o in h.origen_ids)


def _lista(valores: Iterable[object], maximo: int = 6) -> str:
    vistos = sorted({str(v) for v in valores}, key=lambda s: (len(s), s))
    resto = len(vistos) - maximo
    return ", ".join(vistos[:maximo]) + (f" (+{resto})" if resto > 0 else "")


# --- Oráculos sobre el libro RECIBIDO (openpyxl, aparte del lector) ------------------------------


def _abrir_wb(datos: bytes, data_only: bool) -> Any:
    return openpyxl.load_workbook(io.BytesIO(datos), data_only=data_only)


def _hoja(wb: Any, nombre: str) -> Any | None:
    objetivo = _norm(nombre)
    return next((ws for ws in wb.worksheets if _norm(ws.title) == objetivo), None)


def _formulas(wb: Any) -> Iterable[tuple[str, str, str]]:
    for ws in wb.worksheets:
        for fila in ws.iter_rows():
            for c in fila:
                v = c.value
                texto = getattr(v, "text", v)  # ArrayFormula
                if isinstance(texto, str) and texto.startswith("="):
                    yield ws.title, c.coordinate, texto


def _refs_rotas(wb_f: Any) -> list[tuple[str, str]]:
    return [(_norm(h), ref) for h, ref, f in _formulas(wb_f) if "#REF!" in f.upper()]


def _nombres_definidos(wb: Any) -> list[tuple[str, str]]:
    nombres = [(n, d.attr_text or "") for n, d in wb.defined_names.items()]
    for ws in wb.worksheets:
        nombres.extend((n, d.attr_text or "") for n, d in ws.defined_names.items())
    return nombres


def _nombres_externos(wb_f: Any) -> list[str]:
    return [n for n, texto in _nombres_definidos(wb_f) if "[" in texto]


def _numeros_duplicados(wb_v: Any) -> dict[int, list[int]]:
    """Número de partida (PRESUPUESTO col. B) -> filas, solo los repetidos. Una fila es partida si
    B es un entero y E (unidad) tiene texto: así no cuentan los capítulos."""
    ws = _hoja(wb_v, "PRESUPUESTO")
    if ws is None:
        return {}
    por_numero: dict[int, list[int]] = {}
    for fila in range(1, ws.max_row + 1):
        numero = _dec(ws[f"B{fila}"].value)
        unidad = ws[f"E{fila}"].value
        if numero is None or numero != numero.to_integral_value() or not str(unidad or "").strip():
            continue
        por_numero.setdefault(int(numero), []).append(fila)
    return {n: filas for n, filas in por_numero.items() if len(filas) > 1}


def _apus_en_conflicto(wb_f: Any) -> dict[int, list[str]]:
    """Fila de PRESUPUESTO -> hojas APU cuyo título (A2) la nombra, solo si son dos o más."""
    por_fila: dict[int, list[str]] = {}
    for ws in wb_f.worksheets:
        if not _norm(ws.title).startswith("APU"):
            continue
        m = _RE_TITULO_APU.search(str(ws["A2"].value or ""))
        if m:
            por_fila.setdefault(int(m.group(1)), []).append(ws.title)
    return {f: hojas for f, hojas in por_fila.items() if len(hojas) > 1}


def _celdas_apu(wb_f: Any, hoja: str) -> tuple[list[str], list[str]]:
    """En la hoja APU: celdas con el literal 0,02 (utilidad escrita a mano, H2) y fórmulas con
    `/12` (rendimiento literal, H12)."""
    ws = _hoja(wb_f, hoja)
    if ws is None:
        return [], []
    literales, divisiones = [], []
    for fila in ws.iter_rows():
        for c in fila:
            v = c.value
            if (
                isinstance(v, int | float)
                and not isinstance(v, bool)
                and _cerca(_dec(v), Decimal("0.02"), Decimal("0.0000001"))
            ):
                literales.append(c.coordinate)
            if isinstance(v, str) and v.startswith("=") and _RE_DIV12.search(v):
                divisiones.append(c.coordinate)
    return literales, divisiones


def _valor_nombre(wb_f: Any, wb_v: Any, nombre: str) -> Decimal | None:
    definido = wb_f.defined_names.get(nombre)
    if definido is None:
        return None
    for hoja, coord in definido.destinations:
        ws = _hoja(wb_v, hoja)
        if ws is not None:
            return _dec(ws[coord.replace("$", "")].value)
    return None
