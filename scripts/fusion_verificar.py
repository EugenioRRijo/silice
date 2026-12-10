"""Aceptación de Silice 1.5 sobre los libros reales de la empresa (spec 1.5 §7).

Por qué existe: la 1.5 se construye sin pruebas nuevas (regla del 2026-10-12) y los libros reales
son confidenciales, así que no pueden ser casos de la suite. Este script es la herramienta de
aceptación que se corre A MANO, en el equipo que tiene los libros, contra la carpeta local donde
están (por ejemplo `docs/auditoria/`, ignorada por Git). No es una prueba de pytest y no corre en
la CI.

Qué comprueba, como metas OK/FALLA con su evidencia:

1. **Hallazgos esperados** (tabla del spec §7 y cifras de las causas raíz H1-H18): para cada libro,
   `fusion.proceso.procesar_libro` debe producir la regla esperada en la celda esperada, con la
   severidad y el impacto documentados.
2. **Valores de Silice**: en A, B-1 y B-2 (cuyo PRESUPUESTO cuadra con sus APU) el P.U. de Silice
   es el P guardado de cada partida; los totales de Silice son coherentes y, donde hay cifra
   documentada, iguales a ella (en C-2, el subtotal entregado más los 205,92 de H1).
3. **Devolución**: el libro devuelto (`devolver`) se escribe en `--salida` y se REABRE con openpyxl:
   sin `#REF!`, sin `INDIRECT`, sin vínculos ni nombres rotos, con un valor guardado en cada
   fórmula, con P y totales iguales a los de Silice, con las hojas AUDITORÍA, TRAZABILIDAD y
   ALERTAS USD-Bs, con el rótulo de P.U. en la misma celda en todos los APU y con la huella
   SHA-256 del libro recibido en sus propiedades.
4. **PDF simples** (001 y 002), por `fusion.proceso.auditar_pdf_simple`: la regla L10 con los
   subtipos esperados.
5. **PDF entregados** (L11): cada PDF de la carpeta se identifica con un literal documentado
   (`TOTALES_DOCUMENTADOS`) y la lectura del producto (`leer_totales_impresos`) se compara con ese
   literal (metas `PDF-*.LECTURA`); en cada libro, L11 debe dar ERROR en exactamente los campos en
   que el literal del PDF emparejado difiere del total guardado del libro (openpyxl), con impacto
   = PDF − libro, con su signo.
6. **Conjunto exacto de hallazgos** (meta `CONJUNTO-EXACTO`, control de falsos positivos): el
   multiconjunto (regla, severidad, celdas de origen) de cada libro, B-1 incluido, contra el
   congelado en `expectativas.json`. Sin ese archivo la meta queda PENDIENTE.
7. **Valores conservados** (meta `VALORES-CONSERVADOS`): las filas "Valor guardado conservado" de
   TRAZABILIDAD de la devolución deben ser 0 o estar en la lista blanca local.

Por qué los oráculos no salen de Silice: lo esperado viene de un literal documentado (las cifras
de `docs/auditoria/2026-10-13-causas-raiz-libros-arenaza.md` y del spec 1.5; los totales con IVA
de cada PDF, del encargo V7 de la revisión de calidad), de una memoria aritmética escrita aquí
(H1: 1,82565 × 1,10 × 1,02 por u) o de leer el libro RECIBIDO con openpyxl, aparte del lector del
adaptador (celdas con `#REF!`, nombres con vínculo externo, P guardado, números de partida,
fórmulas de MEDICIONES y de los APU). Comparar Silice contra Silice no demostraría nada: donde una
meta compara la devolución con `ResultadoFusion` (D-P, D-TOTALES), compara además con el oráculo.
La única lectura del producto que se usa para decidir qué esperar es la identificación del libro
por contenido (`FIRMAS`), y solo cuando `expectativas.json` no lo identifica por su SHA-256.

Cómo identifica cada libro sin escribir nombres de clientes en el código: si hay
`expectativas.json`, por la SHA-256 del `.xlsx` (`libros_sha256`) o por su nombre (`libros`); si
no, por su contenido: número de APU y de partidas y subtotal guardado (`FIRMAS`). C-1 y C-2 tienen
el mismo subtotal; C-1 es el que tiene dos APU que reclaman la misma fila (conflicto L2). Cada PDF
se identifica por su SHA-256 (`pdf_sha256`) o, si no figura, por el literal documentado cuyo total
con IVA aparece en su texto (pdfplumber directo, sin el lector del adaptador). El PDF de cada
libro es el que comparte nombre base con el `.xlsx`; para C-2 se cotejan además (L11) los otros
PDF identificados como "C". Nada de lo que imprime lleva nombres de archivo ni de clientes: los
libros se llaman "Libro A", "Libro B-1"… y toda evidencia pasa por un filtro que borra los nombres
reales.

`expectativas.json` (opcional, LOCAL, nunca al repositorio). Por defecto es
`CARPETA/expectativas.json`; `--expectativas RUTA` lo lee (y `--congelar` lo escribe) en otra
ruta. **Aviso:** `.gitignore` cubre las hojas de cálculo y los PDF de `docs/auditoria/**`, no los
`.json`: un `expectativas.json` dentro del repositorio quedaría versionable. Por eso `--congelar`
se niega a escribir dentro de un repositorio de Git en una ruta que Git no ignore, y una corrida
que lee un archivo así lo avisa. Lleva las celdas de los hallazgos de libros confidenciales:
guárdalo fuera del repositorio (o en una ruta ignorada). Formato::

    {"libros_sha256": {"<sha256 del xlsx>": "A", ...},
     "libros": {"<archivo>.xlsx": "A",
                "<otro>.xlsx": {"etiqueta": "C-2", "pdf": ["<impreso>.pdf"]}},
     "pdf_sha256": {"<sha256 del pdf>": "C", ...},
     "hallazgos": {"A": [["L1", "ERROR", "CRONOGRAMA!F10|APU-01!F27"], ...], ...},
     "valores_conservados": {"C-2": ["HOJA!CELDA", ...]},
     "valores_conservados_vistos": {...}}

Las claves de `pdf_sha256` son las de `TOTALES_DOCUMENTADOS` (A, B-1, B-2, C, QA, RC). En
`hallazgos`, el tercer elemento son las celdas de origen normalizadas `HOJA!CELDA` unidas por `|`;
un origen que no es celda (un PDF, un nombre definido) va como `~` + 10 cifras de su SHA-256, para
no escribir rutas ni nombres. `valores_conservados_vistos` lo escribe `--congelar` como ayuda para
la revisión: la lista blanca que cuenta es solo `valores_conservados`, que escribe una persona.

`--congelar` escribe (fusionando con lo que ya tenga el archivo) `libros_sha256`, `pdf_sha256`,
`hallazgos` y `valores_conservados_vistos` con lo que produce la corrida. La primera vez lo
revisa una persona hallazgo por hallazgo: congelar no demuestra nada, por eso en esa corrida
`CONJUNTO-EXACTO` queda PENDIENTE. Desde entonces la meta compara exacto (OK si idéntico, FALLA
con lo que sobra y lo que falta).

Uso::

    uv run python scripts/fusion_verificar.py CARPETA [--salida DIR] [--json]
        [--fecha-libro 2026-07-31] [--fecha-devolucion AAAA-MM-DD] [--pdf-simple RUTA ...]
        [--expectativas RUTA] [--congelar]

Código de salida: 0 si ninguna meta falla (las PENDIENTE no fallan), 1 si alguna falla, 2 si no
se pudo correr (falta `fusion.proceso`, la carpeta no existe o `--congelar` escribiría en una
ruta versionable).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import traceback
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core import reloj  # noqa: E402

# Las capas partidas el 2026-12-09 viven en los modulos hermanos y se reexportan: las pruebas y
# quien importe este archivo toman los nombres de aqui.
from scripts.fusion_verificar_base import (  # noqa: E402, F401
    _CLAVES_EXPECTATIVAS,
    _RE_DIV12,
    _RE_REF,
    _RE_REF_PURA,
    _RE_TITULO_APU,
    _RE_VINCULO_FORMULA,
    ETIQUETAS,
    FECHA_LIBRO,
    FIRMAS,
    FORMULA_CD_H1,
    H1_DELTA_PU,
    H1_FILA,
    HOJA_H1,
    HOJAS_NUEVAS,
    IMPACTO_H1,
    IMPACTO_H2,
    IMPACTO_H3,
    IVA_DOCUMENTADO,
    NOMBRES_TOTALES,
    NS_MAIN,
    NS_PKG_REL,
    NS_REL,
    OTRA_VERSION,
    PDF_SIMPLES,
    PROPIEDAD_SHA,
    ROTULO_PU,
    SALIDA_POR_DEFECTO,
    SUBTOTAL_SILICE,
    TOL_CELDA,
    TOL_CENTIMO,
    TOL_IMPACTO,
    TOTALES_DEL_LIBRO,
    TOTALES_DOCUMENTADOS,
    Caso,
    Expectativas,
    Firma,
    Totales,
    _abrir_wb,
    _apus_en_conflicto,
    _celda_de,
    _celdas,
    _celdas_apu,
    _cerca,
    _clave_hallazgo,
    _de,
    _dec,
    _en_hoja,
    _etiqueta_valida,
    _fila_de,
    _filas_en,
    _firma_de,
    _fmt,
    _formulas,
    _hoja,
    _identificar,
    _identificar_pdf,
    _leer_expectativas,
    _lista,
    _menciona,
    _nombres_definidos,
    _nombres_externos,
    _norm,
    _norm_origen,
    _numeros_duplicados,
    _patron_monto,
    _refs_rotas,
    _t,
    _texto_pdf,
    _valor_nombre,
    _versionable,
)
from scripts.fusion_verificar_comprobaciones import (  # noqa: E402, F401
    _FORMAS_H12,
    _RE_UTIL_30,
    IMPACTO_H18,
    Comprobacion,
    Evaluacion,
    _c1_l3_o_l2,
    _c2_l3_o_parche,
    _celda_nombre,
    _f1_h1,
    _l1_en,
    _l1_rend_b2,
    _l3_filas,
    _l4_h1,
    _l5_nombres,
    _l5_refs,
    _l5_todo,
    _l6_h2,
    _l6_util30_b2,
    _l7_mediciones,
    _l8_c2,
    _l9_procura_b2,
    _l9_resumen_c2,
    _l11,
    _l11_esperado,
    _precios_silice,
    _pu_igual_guardado,
    _pu_oraculo,
    _signo,
    _totales_coherentes,
    _totales_silice,
)
from scripts.fusion_verificar_devolucion import (  # noqa: E402, F401
    _aceptar_por_referencia,
    _conjunto_actual,
    _conjunto_exacto,
    _conservados_vistos,
    _d_hojas_nuevas,
    _d_huella,
    _d_nombres_totales,
    _d_p_igual_silice,
    _d_reabre,
    _d_rotulo_pu,
    _d_sin_indirect,
    _d_sin_ref,
    _d_sin_vinculos,
    _d_valores_conservados,
    _d_valores_guardados,
    _formulas_con_valor_vacio,
    _hojas_xml,
    _requiere_devolucion,
    _texto_vacio_original,
    _totales_oraculo,
)
from scripts.meta_alpha import (  # noqa: E402
    Estado,
    Fila,
    _filas_a_json,
    imprimir_salida,
    render_tabla,
)

# --- Tabla de metas -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class MetaLibro:
    codigo: str
    titulo: str
    comprobar: Comprobacion


METAS_REGLAS: dict[str, tuple[MetaLibro, ...]] = {
    "A": (
        MetaLibro("L1-CRONO", "L1 en CRONOGRAMA (>= 5 partidas)", _l1_en("CRONOGRAMA", 5)),
        MetaLibro("L1-AUX", "L1 en AUX", _l1_en("AUX", 1)),
        MetaLibro("L5-RESUMEN", "L5 en los 4 #REF! de RESUMEN", _l5_refs("RESUMEN", 4)),
        MetaLibro("L5-EXT", "L5 en los 11 nombres externos", _l5_nombres(11)),
    ),
    "B-1": (),
    "B-2": (
        MetaLibro("L1-REND", "L1 en REND de partidas 15 y 16 (F26, F27)", _l1_rend_b2),
        MetaLibro("L1-CRONO", "L1 en CRONOGRAMA", _l1_en("CRONOGRAMA", 1)),
        MetaLibro("L1-AUX", "L1 en AUX", _l1_en("AUX", 1)),
        MetaLibro("L9-PROCURA", "L9 en PROCURA con los 4 Dif. de H7", _l9_procura_b2),
        MetaLibro("L5-RESUMEN", "L5 en los 4 #REF! de RESUMEN", _l5_refs("RESUMEN", 4)),
        MetaLibro("L5-EXT", "L5 en los 11 nombres externos", _l5_nombres(11)),
        MetaLibro("L7", "L7 en MEDICIONES (=9.73*2.75, =2.75*3, *0.28)", _l7_mediciones),
        MetaLibro("L6", "L6 utilidad 30 % en APU-09!G59 (H18, -746,98)", _l6_util30_b2),
    ),
    "C-1": (
        MetaLibro("L2", "L2 del conflicto y parches en filas 23 y 24", _c1_l3_o_l2),
        MetaLibro("F1", "F1 en fila 24, impacto +205,92 (H1)", _f1_h1),
        MetaLibro("L4", "L4 en APU-09 (CD =G12+G21), +205,92", _l4_h1),
        MetaLibro("L6", "L6 utilidad 2 % (+761,62) y /12 en APU-09", _l6_h2),
    ),
    "C-2": (
        MetaLibro("F1", "F1 en fila 24, impacto +205,92 (H1)", _f1_h1),
        MetaLibro("L4", "L4 en APU-07 (CD =G12+G21), +205,92", _l4_h1),
        MetaLibro("L6", "L6 utilidad 2 % (+761,62) y /12 en APU-07", _l6_h2),
        MetaLibro("L8", "L8 en los numeros 6 y 7", _l8_c2),
        MetaLibro("L3-RL7", "L3 o (RL-7) L2 ADV en filas 19 y 22", _c2_l3_o_parche),
        MetaLibro("L9-RESUMEN", "L9 en RESUMEN, +183,53 (H3)", _l9_resumen_c2),
        MetaLibro("L5-CRONO", "L5 en los 6 #REF! de CRONOGRAMA", _l5_refs("CRONOGRAMA", 6)),
    ),
}

#: Partidas documentadas de cada libro (P.U. Silice = P guardado; en C, salvo la fila de H1, que
#: lleva la memoria de H1).
PARTIDAS_DOCUMENTADAS: dict[str, int] = {"A": 5, "B-1": 16, "B-2": 16, "C-1": 9, "C-2": 9}


def _totales_del_libro(ev: Evaluacion) -> tuple[bool, str]:
    """Oráculo de identificación: los totales guardados del libro recibido (openpyxl, por sus
    nombres) son los documentados de ese libro."""
    doc = TOTALES_DOCUMENTADOS[TOTALES_DEL_LIBRO[ev.etiqueta]]
    guardados = [_valor_nombre(ev.orig_f, ev.orig_v, n) for n in NOMBRES_TOTALES]
    ok = all(_cerca(g, d, TOL_CELDA) for g, d in zip(guardados, doc.campos(), strict=True))
    return ok, (
        f"guardados {'/'.join(_fmt(g) for g in guardados)}; documentados "
        f"{'/'.join(_fmt(d) for d in doc.campos())}"
    )


METAS_COMUNES: tuple[MetaLibro, ...] = (
    MetaLibro("TOT-LIBRO", "Totales guardados = documentados", _totales_del_libro),
    MetaLibro("CONJUNTO-EXACTO", "Hallazgos = conjunto congelado", _conjunto_exacto),
    MetaLibro("L5-TODO", "L5 en todo #REF! y nombre externo", _l5_todo),
    MetaLibro("L11", "L11 = literal del PDF vs libro, con signo", _l11),
    MetaLibro("TOT", "Totales de Silice coherentes y documentados", _totales_coherentes),
)

METAS_DEVOLUCION: tuple[MetaLibro, ...] = (
    MetaLibro("D-REABRE", "Devolucion reabre con openpyxl", _d_reabre),
    MetaLibro("D-REF", "Devolucion sin #REF!", _requiere_devolucion(_d_sin_ref)),
    MetaLibro("D-INDIRECT", "Devolucion sin INDIRECT", _requiere_devolucion(_d_sin_indirect)),
    MetaLibro(
        "D-VINCULOS",
        "Devolucion sin vinculos ni nombres rotos",
        _requiere_devolucion(_d_sin_vinculos),
    ),
    MetaLibro(
        "D-VALORES", "Cada formula con valor guardado", _requiere_devolucion(_d_valores_guardados)
    ),
    MetaLibro(
        "VALORES-CONSERVADOS",
        "Valores guardados conservados: 0 o lista blanca",
        _requiere_devolucion(_d_valores_conservados),
    ),
    MetaLibro(
        "D-P", "P de PRESUPUESTO = PU Silice = oraculo", _requiere_devolucion(_d_p_igual_silice)
    ),
    MetaLibro(
        "D-TOTALES",
        "SUBSINIVA/IVATOT/TOTALGEN = Silice = documentado",
        _requiere_devolucion(_d_nombres_totales),
    ),
    MetaLibro(
        "D-HOJAS", "Hojas AUDITORIA, TRAZABILIDAD, ALERTAS", _requiere_devolucion(_d_hojas_nuevas)
    ),
    MetaLibro(
        "D-PU-CELDA", "Rotulo PU en la misma celda en todo APU", _requiere_devolucion(_d_rotulo_pu)
    ),
    MetaLibro("D-SHA", "Propiedad silice_sha256_origen", _requiere_devolucion(_d_huella)),
)


def _metas_de(etiqueta: str) -> tuple[MetaLibro, ...]:
    propias = METAS_REGLAS.get(etiqueta, ())
    pu = MetaLibro(
        "PU", "PU Silice = P guardado (+H1)", _pu_igual_guardado(PARTIDAS_DOCUMENTADAS[etiqueta])
    )
    return (*propias, *METAS_COMUNES, pu, *METAS_DEVOLUCION)


# --- PDF simples (L10) ----------------------------------------------------------------------------

_SUBTIPOS_L10: tuple[tuple[str, str, str], ...] = (
    ("unidades", "suma de unidades distintas", ""),
    ("incoherente", "unidad × cantidad × precio incoherente", ""),
    ("pendiente", "precio pendiente", ""),
    ("MO fuera del total", "nota que contradice el total", "mano de obra"),
)


def _con_subtipo(hallazgos: Iterable[Any], prefijo: str, contiene: str = "") -> list[Any]:
    p, c = _norm(prefijo), _norm(contiene)
    return [
        h
        for h in hallazgos
        if h.regla == "L10" and _norm(h.descripcion).startswith(p) and c in _norm(h.descripcion)
    ]


def _revisar_pdf_simple(datos: bytes, nombre: str) -> tuple[Any, list[Any]]:
    """Por la entrada del producto (`fusion.proceso.auditar_pdf_simple`, la que usan la UI y la
    API); si esa versión de `fusion` aún no la tiene, por el adaptador directamente."""
    try:
        from fusion.proceso import auditar_pdf_simple
    except ImportError:
        from adapters.hoja_empresa.pdf import leer_pdf_simple, reglas_pdf_simple

        pdf = leer_pdf_simple(datos, nombre)
        return pdf, list(reglas_pdf_simple(pdf))
    resultado = auditar_pdf_simple(datos, nombre)
    return resultado.pdf, list(resultado.hallazgos)


def _metas_pdf_simples(rutas: Sequence[Path]) -> list[Fila]:
    filas: list[Fila] = []
    for k, ruta in enumerate(rutas, start=1):
        try:
            pdf, hallazgos = _revisar_pdf_simple(ruta.read_bytes(), f"pdf_simple_{k}.pdf")
        except Exception as e:  # noqa: BLE001 - la meta informa la falla, no la oculta
            filas.append(Fila(f"PDF-{k}.L10", "L10 sobre el PDF simple", Estado.FALLA, _falla(e)))
            continue
        numero = pdf.numero if pdf.numero in ("001", "002") else f"{k:03d}"
        faltan = [n for n, pre, con in _SUBTIPOS_L10 if not _con_subtipo(hallazgos, pre, con)]
        filas.append(
            Fila(
                f"PDF-{numero}.L10",
                "L10: unidades, incoherente, pendiente, MO",
                Estado.FALLA if faltan else Estado.OK,
                f"{len(hallazgos)} L10; "
                + (f"faltan {_lista(faltan)}" if faltan else "los 4 subtipos presentes"),
            )
        )
        if numero != "002":
            continue
        arit = _con_subtipo(hallazgos, "aritmética de fila")
        items = {i for i in (14, 18) if any(f"ITEM {i} " in _norm(h.descripcion) for h in arit)}
        suma = sum((_dec(h.impacto) or Decimal(0) for h in arit), Decimal(0))
        ok = items == {14, 18} and _cerca(suma, Decimal("4.65"), TOL_CELDA)
        filas.append(
            Fila(
                "PDF-002.L10-ARIT",
                "L10 aritmetica en items 14 y 18 (+4,65)",
                Estado.OK if ok else Estado.FALLA,
                f"items {_lista(items) or 'ninguno'}; impacto total {_fmt(suma)} (H17: 4,65)",
            )
        )
        comp = _con_subtipo(hallazgos, "cómputos ≠ presupuesto")
        pares = {(_dec(h.valor_observado), _dec(h.valor_esperado)) for h in comp}
        esperados = {
            (Decimal(90), Decimal(80)),
            (Decimal(4), Decimal(3)),
            (Decimal(5), Decimal(10)),
        }
        faltan_p = [f"{e[1]}->{e[0]}" for e in esperados if e not in pares]
        filas.append(
            Fila(
                "PDF-002.L10-COMP",
                "L10 computos != presupuesto (H16)",
                Estado.FALLA if faltan_p else Estado.OK,
                f"{len(comp)} hallazgos; "
                + (
                    f"faltan {_lista(faltan_p)}" if faltan_p else "80->90 m, 3->4 y 10->5 presentes"
                ),
            )
        )
    return filas


# --- Orquestación ---------------------------------------------------------------------------------


def _falla(e: BaseException) -> str:
    marco = traceback.extract_tb(e.__traceback__)[-1] if e.__traceback__ else None
    donde = f" en {Path(marco.filename).name}:{marco.lineno}" if marco else ""
    return f"{type(e).__name__}{donde}: {str(e)[:160]}"


@dataclass(slots=True)
class PdfCarpeta:
    """Un PDF de la carpeta con su identificación por literal documentado (sin el adaptador)."""

    ruta: Path
    sha: str
    clave: str | None
    como: str  # "sha256", "literal", o por qué no se identificó


def _pdfs(carpeta: Path, exp: Expectativas) -> list[PdfCarpeta]:
    salida = []
    for ruta in sorted(carpeta.glob("*.pdf")):
        datos = ruta.read_bytes()
        try:
            clave, como = _identificar_pdf(datos, exp)
        except Exception as e:  # noqa: BLE001 - un PDF ilegible queda sin identificar
            clave, como = None, f"no se pudo leer ({type(e).__name__})"
        salida.append(PdfCarpeta(ruta, hashlib.sha256(datos).hexdigest(), clave, como))
    return sorted(salida, key=lambda p: p.sha)


def _casos(
    carpeta: Path, exp: Expectativas, pdfs: Sequence[PdfCarpeta]
) -> tuple[dict[str, Caso], list[str]]:
    """Identifica los libros. Devuelve {etiqueta: Caso} y avisos (sin nombres de archivo)."""
    from adapters.hoja_empresa.lector import leer_libro

    id_pdf = {p.ruta: p.clave for p in pdfs}
    casos: dict[str, Caso] = {}
    avisos: list[str] = []
    for ruta in sorted(carpeta.glob("*.xlsx")):
        if ruta.name.startswith("~$"):
            continue
        datos = ruta.read_bytes()
        sha = hashlib.sha256(datos).hexdigest()
        huella = sha[:8]
        pdf_nombres: list[str] = []
        if sha in exp.libros_sha:
            etiqueta, como = exp.libros_sha[sha], "expectativas.json (sha256)"
            pdf_nombres = exp.libros.get(ruta.name.lower(), ("", []))[1]
        elif ruta.name.lower() in exp.libros:
            etiqueta, pdf_nombres = exp.libros[ruta.name.lower()]
            como = "expectativas.json"
        else:
            try:
                encontrada = _identificar(leer_libro(datos, ruta.name))
            except Exception as e:  # noqa: BLE001
                avisos.append(f"libro sha {huella}: el lector fallo ({_falla(e)})")
                continue
            como = "contenido"
            if encontrada is None:
                avisos.append(f"libro sha {huella}: no coincide con ninguna firma (ignorado)")
                continue
            etiqueta = encontrada
        if etiqueta in casos:
            avisos.append(f"libro sha {huella}: otro libro {etiqueta} (se usa el primero)")
            continue
        caso = Caso(etiqueta, ruta, datos, como)
        if pdf_nombres:
            rutas_pdf = [carpeta / n for n in pdf_nombres if (carpeta / n).is_file()]
            caso.pdf, caso.pdf_extra = (rutas_pdf[0], rutas_pdf[1:]) if rutas_pdf else (None, [])
        else:
            caso.pdf = next(
                (p.ruta for p in pdfs if p.ruta.stem.lower() == ruta.stem.lower()), None
            )
            if etiqueta == "C-2":
                # Los otros PDF identificados como "C" (por SHA-256 o literal, no por el lector).
                caso.pdf_extra = [p.ruta for p in pdfs if p.clave == "C" and p.ruta != caso.pdf]
        caso.pdf_id = id_pdf.get(caso.pdf) if caso.pdf else None
        caso.pdf_extra_ids = [id_pdf.get(r) for r in caso.pdf_extra]
        caso.hallazgos_esperados = exp.hallazgos.get(etiqueta)
        caso.lista_blanca = exp.lista_blanca.get(etiqueta, frozenset())
        casos[etiqueta] = caso
    return casos, avisos


def _metas_pdf_entregados(pdfs: Sequence[PdfCarpeta]) -> list[Fila]:
    """Cada PDF de la carpeta: la lectura del producto (`leer_totales_impresos`, el último
    bloque) debe dar el literal documentado con que se identificó el PDF."""
    from adapters.hoja_empresa.pdf import leer_totales_impresos

    filas: list[Fila] = []
    vistos: Counter[str] = Counter()
    for p in pdfs:
        clave = p.clave or "?"
        vistos[clave] += 1
        codigo = f"PDF-{clave}#{vistos[clave]}.LECTURA"
        titulo = "Totales impresos leidos = literal documentado"
        if p.clave is None:
            filas.append(
                Fila(codigo, titulo, Estado.PENDIENTE, f"sha {p.sha[:10]}: sin oraculo ({p.como})")
            )
            continue
        doc = TOTALES_DOCUMENTADOS[p.clave]
        try:
            t = leer_totales_impresos(p.ruta.read_bytes(), "pdf_entregado.pdf")
            leido = [_dec(t.subtotal), _dec(t.iva), _dec(t.total)]
        except Exception as e:  # noqa: BLE001 - la meta informa la falla, no la oculta
            filas.append(Fila(codigo, titulo, Estado.FALLA, _falla(e)))
            continue
        ok = all(_cerca(a, b, TOL_CELDA) for a, b in zip(leido, doc.campos(), strict=True))
        filas.append(
            Fila(
                codigo,
                titulo,
                Estado.OK if ok else Estado.FALLA,
                f"sha {p.sha[:10]} (por {p.como}): leido {'/'.join(_fmt(x) for x in leido)}; "
                f"documentado {'/'.join(_fmt(x) for x in doc.campos())}",
            )
        )
    return filas


def _evaluar_libro(
    caso: Caso,
    procesar: Callable[..., Any],
    devolver: Callable[[Any], bytes],
    args: Any,
    otro: bytes | None = None,
) -> Evaluacion:
    """Procesa un libro con nombres neutros (`libro_A.xlsx`): así ningún nombre de archivo real
    entra en los hallazgos ni en la devolución que se imprime. `otro` es la otra versión del mismo
    libro (B-1 para B-2), para las alertas "contra otra versión" (spec §4.3)."""
    ev = Evaluacion(caso)
    ev.orig_f, ev.orig_v = _abrir_wb(caso.datos, False), _abrir_wb(caso.datos, True)
    pdf = caso.pdf.read_bytes() if caso.pdf else None
    try:
        ev.resultado = procesar(
            caso.datos,
            f"libro_{caso.etiqueta}.xlsx",
            pdf=pdf,
            pdf_nombre=f"libro_{caso.etiqueta}.pdf" if pdf else "",
            contexto=None,
            fecha_libro=args.fecha_libro,
            fecha_devolucion=args.fecha_devolucion,
            otro=otro,
        )
        ev.hallazgos = list(ev.resultado.informe.hallazgos)
    except Exception as e:  # noqa: BLE001
        ev.error = _falla(e)
        return ev
    if caso.pdf_extra:
        from adapters.hoja_empresa.pdf import cotejar_con_libro, leer_totales_impresos

        for k, (ruta, clave) in enumerate(
            zip(caso.pdf_extra, caso.pdf_extra_ids, strict=True), start=1
        ):
            nombre = f"libro_{caso.etiqueta}_extra{k}.pdf"
            t = leer_totales_impresos(ruta.read_bytes(), nombre)
            ev.pdf_extra.append((nombre, clave, cotejar_con_libro(t, ev.resultado.libro)))
    try:
        ev.devolucion = devolver(ev.resultado)
    except Exception as e:  # noqa: BLE001
        ev.error_devolucion = _falla(e)
        return ev
    args.salida.mkdir(parents=True, exist_ok=True)
    ev.ruta_devolucion = args.salida / f"devolucion_libro_{caso.etiqueta}.xlsx"
    ev.ruta_devolucion.write_bytes(ev.devolucion)
    try:
        ev.dev_f = openpyxl.load_workbook(ev.ruta_devolucion, data_only=False)
        ev.dev_v = openpyxl.load_workbook(ev.ruta_devolucion, data_only=True)
    except Exception as e:  # noqa: BLE001
        ev.dev_f = ev.dev_v = None
        ev.error_reabrir = _falla(e)
    return ev


def _congelar(
    exp: Expectativas,
    evaluaciones: Sequence[Evaluacion],
    pdfs: Sequence[PdfCarpeta],
) -> None:
    """Escribe en `exp.ruta` (fusionando con lo que ya tenga) el conjunto actual de hallazgos, la
    identificación por SHA-256 de libros y PDF y los valores conservados vistos. No toca la lista
    blanca `valores_conservados` (la escribe una persona)."""
    crudo = dict(exp.crudo) if exp.existe else {}
    if crudo and not (_CLAVES_EXPECTATIVAS & set(crudo)):
        crudo = {"libros": crudo}  # formato antiguo: se conserva bajo "libros"
    libros_sha = dict(crudo.get("libros_sha256", {}))
    hallazgos = dict(crudo.get("hallazgos", {}))
    vistos = dict(crudo.get("valores_conservados_vistos", {}))
    for ev in evaluaciones:
        if ev.error:
            continue
        libros_sha[hashlib.sha256(ev.caso.datos).hexdigest()] = ev.etiqueta
        hallazgos[ev.etiqueta] = sorted([list(k) for k in _conjunto_actual(ev).elements()])
        vistos[ev.etiqueta] = _conservados_vistos(ev) or []
        ev.caso.congelado_ahora = True
    pdf_sha = dict(crudo.get("pdf_sha256", {}))
    pdf_sha.update({p.sha: p.clave for p in pdfs if p.clave is not None})
    crudo.update(
        {
            "libros_sha256": dict(sorted(libros_sha.items())),
            "pdf_sha256": dict(sorted(pdf_sha.items())),
            "hallazgos": dict(sorted(hallazgos.items())),
            "valores_conservados": crudo.get("valores_conservados", {}),
            "valores_conservados_vistos": dict(sorted(vistos.items())),
        }
    )
    exp.ruta.parent.mkdir(parents=True, exist_ok=True)
    exp.ruta.write_text(json.dumps(crudo, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _filas_de(ev: Evaluacion) -> list[Fila]:
    prefijo = f"{ev.etiqueta}."
    filas = [
        Fila(
            prefijo + "PROCESO",
            f"Libro {ev.etiqueta}: procesar_libro (por {ev.caso.como})",
            Estado.FALLA if ev.error else Estado.OK,
            ev.error or f"{len(ev.hallazgos)} hallazgos",
        )
    ]
    for meta in _metas_de(ev.etiqueta):
        if ev.error:
            filas.append(Fila(prefijo + meta.codigo, meta.titulo, Estado.FALLA, "no se proceso"))
            continue
        try:
            resultado, evidencia = meta.comprobar(ev)
        except Exception as e:  # noqa: BLE001
            resultado, evidencia = False, f"la comprobacion fallo: {_falla(e)}"
        estado = (
            resultado
            if isinstance(resultado, Estado)
            else (Estado.OK if resultado else Estado.FALLA)
        )
        filas.append(Fila(prefijo + meta.codigo, meta.titulo, estado, evidencia))
    return filas


def _prohibidos(carpeta: Path, evaluaciones: Iterable[Evaluacion]) -> list[str]:
    """Textos que no pueden salir por pantalla: nombres de archivo y datos de PORTADA."""
    textos = {p.stem for p in carpeta.iterdir() if p.is_file()}
    for ev in evaluaciones:
        portada = getattr(getattr(ev.resultado, "libro", None), "portada", None)
        for campo in ("cliente", "obra", "contratista", "ubicacion"):
            textos.add(str(getattr(portada, campo, "") or ""))
    return sorted((t for t in textos if len(t.strip()) >= 4), key=len, reverse=True)


def _limpiar(texto: str, prohibidos: Sequence[str]) -> str:
    for p in prohibidos:
        texto = re.sub(re.escape(p), "[...]", texto, flags=re.IGNORECASE)
    return texto


def _resumen(evaluaciones: Sequence[Evaluacion], avisos: Sequence[str], salida: Path) -> str:
    lineas = ["", "RESUMEN"]
    for ev in evaluaciones:
        conteo = Counter(f"{h.regla}/{h.severidad.name[:3]}" for h in ev.hallazgos)
        detalle = ", ".join(f"{k} {v}" for k, v in sorted(conteo.items())) or "sin hallazgos"
        lineas.append(f"  Libro {ev.etiqueta} ({ev.caso.como}): {detalle}")
    for aviso in avisos:
        lineas.append(f"  Aviso: {aviso}")
    if any(ev.ruta_devolucion for ev in evaluaciones):
        lineas.append(f"  Devoluciones en: {salida}")
    return "\n".join(lineas)


def _fecha(texto: str) -> date:
    return date.fromisoformat(texto)


def _parsear_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("carpeta", type=Path, help="carpeta local con los libros .xlsx y sus PDF")
    p.add_argument("--salida", type=Path, default=SALIDA_POR_DEFECTO)
    p.add_argument("--json", action="store_true", help="metas en JSON en vez de tabla")
    p.add_argument("--fecha-libro", type=_fecha, default=FECHA_LIBRO)
    p.add_argument("--fecha-devolucion", type=_fecha, default=reloj.ahora().date())
    p.add_argument("--pdf-simple", type=Path, nargs="*", default=list(PDF_SIMPLES))
    p.add_argument(
        "--expectativas",
        type=Path,
        default=None,
        help="expectativas.json LOCAL a leer (y a escribir con --congelar); por defecto "
        "CARPETA/expectativas.json",
    )
    p.add_argument(
        "--congelar",
        action="store_true",
        help="escribe el conjunto actual de hallazgos en las expectativas (revisarlo a mano)",
    )
    return p.parse_args(argv)


def _importar_proceso() -> tuple[Callable[..., Any], Callable[..., Any]] | None:
    """`(devolver, procesar_libro)` de `fusion.proceso`, o None (con su aviso) si falta."""
    try:
        from fusion.proceso import devolver, procesar_libro
    except ImportError as e:
        print(
            f"Falta fusion.proceso: corre esto cuando V2 este integrada ({type(e).__name__}: {e}).",
            file=sys.stderr,
        )
        return None
    return devolver, procesar_libro


def _cargar_expectativas(args: argparse.Namespace) -> Expectativas | None:
    """Lee las expectativas; None (con su aviso) si `--congelar` apunta a una ruta versionable o
    el archivo no es válido."""
    ruta_exp = args.expectativas or args.carpeta / "expectativas.json"
    if args.congelar and _versionable(ruta_exp):
        print(
            "--congelar no escribe en una ruta que Git podria versionar (esta dentro de un "
            "repositorio y no esta ignorada); usa --expectativas con una ruta fuera del "
            "repositorio o ignorala en .gitignore.",
            file=sys.stderr,
        )
        return None
    try:
        return _leer_expectativas(ruta_exp)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"expectativas.json invalido: {e}", file=sys.stderr)
        return None


def _filas_de_la_corrida(
    casos: Mapping[str, Caso],
    evaluaciones: Sequence[Evaluacion],
    pdfs: Sequence[PdfCarpeta],
    args: argparse.Namespace,
) -> list[Fila]:
    """Las metas de la corrida: la presencia de cada libro, las de cada evaluación y las de PDF."""
    filas: list[Fila] = []
    for etiqueta in ETIQUETAS:
        if etiqueta not in casos:
            filas.append(
                Fila(
                    f"{etiqueta}.PRESENTE",
                    f"Libro {etiqueta} en la carpeta",
                    Estado.FALLA,
                    "no se identifico en la carpeta",
                )
            )
    for ev in evaluaciones:
        filas.extend(_filas_de(ev))
    filas.extend(_metas_pdf_entregados(pdfs))
    filas.extend(_metas_pdf_simples(args.pdf_simple))
    return filas


def main(argv: list[str] | None = None) -> int:
    args = _parsear_args(argv)
    if not args.carpeta.is_dir():
        print(f"No existe la carpeta de libros: {args.carpeta}", file=sys.stderr)
        return 2
    proceso = _importar_proceso()
    if proceso is None:
        return 2
    devolver, procesar_libro = proceso
    exp = _cargar_expectativas(args)
    if exp is None:
        return 2

    pdfs = _pdfs(args.carpeta, exp)
    casos, avisos = _casos(args.carpeta, exp, pdfs)
    if exp.existe and _versionable(exp.ruta):
        avisos.append(
            "expectativas.json esta en una ruta que Git no ignora: no lo anadas al repositorio"
        )
    for p in pdfs:
        if p.clave is None:
            avisos.append(f"PDF sha {p.sha[:8]}: sin literal documentado ({p.como})")
    evaluaciones = [
        _evaluar_libro(
            casos[e],
            procesar_libro,
            devolver,
            args,
            otro=casos[OTRA_VERSION[e]].datos if OTRA_VERSION.get(e) in casos else None,
        )
        for e in ETIQUETAS
        if e in casos
    ]
    if args.congelar:
        _congelar(exp, evaluaciones, pdfs)
        avisos.append(
            f"conjunto de hallazgos congelado en {exp.ruta} (LOCAL; revisarlo a mano antes de "
            "usarlo como oraculo)"
        )
    filas = _filas_de_la_corrida(casos, evaluaciones, pdfs, args)

    prohibidos = _prohibidos(args.carpeta, evaluaciones)
    filas = [Fila(f.codigo, f.titulo, f.estado, _limpiar(f.evidencia, prohibidos)) for f in filas]
    if args.json:
        imprimir_salida(_filas_a_json(filas))
    else:
        imprimir_salida(render_tabla(filas))
        imprimir_salida(_limpiar(_resumen(evaluaciones, avisos, args.salida), prohibidos))
    return 1 if any(f.estado is Estado.FALLA for f in filas) else 0


if __name__ == "__main__":
    raise SystemExit(main())
