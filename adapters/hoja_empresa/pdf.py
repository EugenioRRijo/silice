"""PDF de presupuestos de la empresa (spec 1.5 §3, reglas L10 y L11).

Hay dos clases de PDF y cada una tiene su lectura:

1. **PDF simple** (los presupuestos 001 y 002): un documento sin modelo de cálculo detrás, con una
   página "COMPUTOS MÉTRICOS" (Items, Descripción, Unidad, Cantidad, "Total computos métricos") y
   una página "Presupuesto" (Items, Descripción, Unidad, Cantidad, Precio Unitario, Total ($),
   "TOTAL PRESUPUESTO"), notas que empiezan con `*` y celdas resaltadas. No hay fórmulas que
   auditar: lo único que se puede comprobar es que el documento no se contradiga a sí mismo, y eso
   es la regla **L10** (`reglas_pdf_simple`).
2. **PDF impreso desde el libro** de Excel: lo que la empresa entregó al cliente. Solo interesa el
   bloque de totales (sin IVA, IVA y total), para cotejarlo con el libro que se audita: si no
   coinciden, el libro no es la versión entregada (regla **L11**, `cotejar_con_libro`).

Por qué las filas se reconstruyen por coordenadas y no con `extract_text`: el texto corrido mezcla
columnas (el número de ítem queda a veces una línea por encima o por debajo de su descripción, y
el monto total de la fila sale antes que la descripción). Se leen las palabras con su caja
(`extract_words`), las columnas salen de la cabecera de la tabla (y de las líneas verticales del
cuadriculado cuando las hay) y las filas, de las líneas horizontales del cuadriculado; sin
cuadriculado, de las líneas de texto. Las coordenadas son `float` porque son posiciones en la
página, no cantidades: todo número del presupuesto es `Decimal` (NORMAS §2.3).

`pdfplumber` (licencia MIT) se importa dentro de las funciones que leen, para que el resto del
adaptador no dependa del extra `pdf`. No se usa PyMuPDF (AGPL).

El PDF viene de fuera (revisión de seguridad 1.5): antes de abrirlo se mira el tamaño (el mismo
tope que el libro, `guardia.MAX_BYTES`), la cabecera `%PDF-` y, en los bytes crudos, `/Encrypt` y
`/JavaScript`; al abrirlo, el número de páginas (≤ 60). Cualquier falla al abrir o leer (pdfminer
lanza tipos muy variados ante un PDF dañado u hostil) se convierte en `ArchivoRechazado` con un
mensaje fijo para el usuario, sin el texto técnico de la excepción.

Lo que no sigue la convención no se adivina: un renglón sin descripción ni cifras se descarta como
fila vacía de la plantilla, un precio escrito como expresión (`3*99.75`) se guarda como texto y no
como número, y un renglón de cómputos que no se empareja con uno del presupuesto se informa en vez
de forzar el emparejamiento.
"""

from __future__ import annotations

import hashlib
import io
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from adapters.hoja_empresa.guardia import MAX_BYTES, ArchivoRechazado
from adapters.hoja_empresa.pdf_base import (
    _RE_MONTO,
    TOLERANCIA,
    UMBRAL_SIMILITUD,
    PdfSimple,
    RenglonPdf,
    TotalesImpresos,
    _fmt,
    _limpiar,
    _normalizar,
    _numero,
)
from adapters.hoja_empresa.pdf_reglas import cotejar_con_libro, reglas_pdf_simple
from adapters.hoja_empresa.pdf_tabla import _leer_tabla, _lineas, _numero_y_fecha, _palabras

__all__ = [
    "MAX_BYTES_INFLADOS",
    "MAX_BYTES_PDF",
    "MAX_PAGINAS_PDF",
    "TOLERANCIA",
    "UMBRAL_SIMILITUD",
    "PdfSimple",
    "RenglonPdf",
    "TotalesImpresos",
    "capa_de_texto",
    "cotejar_con_libro",
    "leer_pdf_simple",
    "leer_totales_impresos",
    "reglas_pdf_simple",
]


#: Tamaño máximo del PDF que se abre. SUPUESTO_DECLARADO: el mismo tope que F-D10 fija para el
#: libro (se reutiliza `guardia.MAX_BYTES`, 25 MiB); el PDF impreso más pesado recibido ronda
#: 6,3 MB.
MAX_BYTES_PDF = MAX_BYTES

#: Páginas máximas del PDF. SUPUESTO_DECLARADO (revisión de seguridad 1.5): el PDF real más largo
#: tiene 24 páginas (medido el 2026-10-13); 60 deja margen y acota el trabajo de pdfminer, que
#: analiza cada página entera para extraer sus palabras.
MAX_PAGINAS_PDF = 60

#: Lo máximo que pueden pesar, ya descomprimidos y sumados, los flujos que pdfminer leerá (el
#: contenido de las páginas, los formularios que invocan y, de sus fuentes, los mapas `ToUnicode` y
#: los programas incrustados). Las referencias cruzadas en flujo y los flujos de objetos tienen otro
#: presupuesto igual, el de la pasada acotada (`paginas_con_tope`).
#: SUPUESTO_DECLARADO (revisión T9, H1): el contenido de texto de una página pesa decenas de KiB, y
#: el programa de una fuente incrustada, de decenas de KiB (un subconjunto) a unos pocos MiB (la
#: fuente completa), así que 32 MiB (del orden del tope del PDF crudo) deja holgura de sobra y acota
#: la memoria y el tiempo, porque el tamaño del PDF crudo no dice cuánto se infla.
MAX_BYTES_INFLADOS = 32 * 1024 * 1024

#: Mensaje fijo cuando el PDF no se puede abrir o leer: el texto técnico de pdfminer no le dice
#: nada al usuario y podría mostrar rutas internas.
_PDF_ILEGIBLE = (
    "El PDF «{nombre}» no se pudo leer: está dañado, protegido o no es un PDF de presupuesto. "
    "Imprímalo de nuevo a PDF desde el programa original."
)


#: PDFium no es seguro con hilos y la lectura de cotizaciones corre en el grupo de hilos de FastAPI
#: (un `def` síncrono): cada llamada a PDFium va con este cerrojo tomado (F9, B4 de la segunda
#: revisión de seguridad; el patrón de `aplicacion/presupuesto_pdf.py`).
_CERROJO_DE_PDFIUM = threading.Lock()


def _se_infla(nombre: str) -> ArchivoRechazado:
    return ArchivoRechazado(
        f"El PDF «{nombre}» se infla a más de {MAX_BYTES_INFLADOS // (1024 * 1024)} MiB al "
        "leerlo: no parece un presupuesto. Imprímalo de nuevo a PDF desde el programa original."
    )


def _verificar_bytes(datos: bytes, nombre: str) -> None:
    """Lo que se decide sin abrir el PDF: tamaño, cabecera, cifrado y JavaScript.

    `/Encrypt` y `/JavaScript` se buscan en los bytes crudos: un presupuesto impreso no los
    necesita, y un PDF cifrado no se puede leer sin su clave. Si el PDF los esconde dentro de un
    flujo comprimido, la búsqueda no los ve; no importa, porque pdfplumber no ejecuta JavaScript y
    un PDF cifrado falla al leerse (y esa falla también se rechaza).
    """
    if len(datos) > MAX_BYTES_PDF:
        raise ArchivoRechazado(
            f"El PDF «{nombre}» pesa {f'{len(datos) / 2**20:.1f}'.replace('.', ',')} MiB y supera "
            f"el máximo de {MAX_BYTES_PDF // 2**20} MiB."
        )
    if b"%PDF-" not in datos[:1024]:  # la norma admite bytes previos en el primer kilobyte
        raise ArchivoRechazado(f"El archivo «{nombre}» no es un PDF (no tiene la cabecera %PDF-).")
    if b"/Encrypt" in datos:
        raise ArchivoRechazado(
            f"El PDF «{nombre}» está cifrado o protegido con contraseña. Imprímalo de nuevo a PDF "
            "sin protección."
        )
    if b"/JavaScript" in datos:
        raise ArchivoRechazado(
            f"El PDF «{nombre}» contiene JavaScript, que un presupuesto no necesita. Se rechaza "
            "por seguridad: imprímalo de nuevo a PDF desde el programa original."
        )


def _paginas_declaradas(doc: Any) -> int | None:
    """El `/Count` del árbol de páginas, sin construir las páginas (None si no se puede leer)."""
    from pdfminer.pdftypes import resolve1

    raiz = resolve1(doc.doc.catalog.get("Pages"))
    cuenta = resolve1(raiz.get("Count")) if isinstance(raiz, dict) else None
    return cuenta if isinstance(cuenta, int) else None


@contextmanager
def _abrir(datos: bytes, nombre: str) -> Iterator[Any]:
    """Abre el PDF para leerlo dentro de un `with`; lanza `ArchivoRechazado` si no se debe abrir
    o si cualquier cosa falla al abrirlo o al leerlo.

    Las páginas se cuentan dos veces: primero el `/Count` que declara el documento (barato, antes
    de que pdfplumber construya cada página) y después `len(doc.pages)`, porque el `/Count` puede
    mentir. Las dos van antes de leer ninguna página. Después se vigila cuánto se infla lo que
    pdfminer va a decodificar (`vigilar_flujos`, `MAX_BYTES_INFLADOS`): el PDF crudo no dice cuánto
    pesa su contenido.
    """
    _verificar_bytes(datos, nombre)
    try:
        import pdfplumber

        from adapters.hoja_empresa.pdf_flujos import (
            FlujoDemasiadoGrande,
            paginas_con_tope,
            vigilar_flujos,
        )
    except ImportError as exc:
        raise ArchivoRechazado(
            "Esta instalación no puede leer PDF: falta el componente pdf."
        ) from exc
    try:  # lo que pdfminer infla al abrir y cada flujo de objetos, con tope, primero (C1 y D1)
        paginas_con_tope(datos, MAX_BYTES_INFLADOS)
    except FlujoDemasiadoGrande:
        raise _se_infla(nombre) from None
    except Exception as exc:  # pdfminer lanza tipos muy variados ante un PDF dañado
        raise ArchivoRechazado(_PDF_ILEGIBLE.format(nombre=nombre)) from exc
    try:
        doc = pdfplumber.open(io.BytesIO(datos))
    except Exception as exc:  # pdfminer lanza tipos muy variados ante un PDF dañado
        raise ArchivoRechazado(_PDF_ILEGIBLE.format(nombre=nombre)) from exc
    try:
        declaradas = _paginas_declaradas(doc)
        paginas = declaradas if declaradas is not None and declaradas > MAX_PAGINAS_PDF else None
        if paginas is None:
            paginas = len(doc.pages)
        if paginas > MAX_PAGINAS_PDF:
            raise ArchivoRechazado(
                f"El PDF «{nombre}» tiene {paginas} páginas y el máximo es {MAX_PAGINAS_PDF}. "
                "No parece un presupuesto."
            )
        try:
            vigilar_flujos(doc, MAX_BYTES_INFLADOS)
        except FlujoDemasiadoGrande:
            raise _se_infla(nombre) from None
        yield doc
    except ArchivoRechazado:
        raise
    except Exception as exc:  # cualquier falla de lectura, dentro del `with` incluida
        raise ArchivoRechazado(_PDF_ILEGIBLE.format(nombre=nombre)) from exc
    finally:
        doc.close()


def _paginas_de_pdfium(datos: bytes) -> int:
    """Las páginas que ve PDFium, con el cerrojo del módulo tomado (B4)."""
    import pypdfium2

    with _CERROJO_DE_PDFIUM:
        documento = pypdfium2.PdfDocument(datos)
        try:
            return len(documento)
        finally:
            documento.close()


def _paginas_reparando(datos: bytes, nombre: str) -> int:
    """Las páginas que vería un lector que repara el archivo (B3 de la segunda revisión): un
    `2 0 obj` huérfano que la tabla `xref` no nombra puede traer otro árbol. Si pdfminer no puede
    reparar (un PDF con las referencias cruzadas en flujo no tiene `trailer`), no suma; lo que se
    infla de más sí se rechaza."""
    from adapters.hoja_empresa.pdf_flujos import FlujoDemasiadoGrande, paginas_con_tope

    try:
        return paginas_con_tope(datos, MAX_BYTES_INFLADOS, reparando=True)
    except FlujoDemasiadoGrande:
        raise _se_infla(nombre) from None
    except Exception:  # noqa: BLE001 (sin reparación posible, cuentan los otros lectores)
        return 0


def _paginas_ciertas(doc: Any, datos: bytes, nombre: str) -> int:
    """Las páginas de un PDF contadas de cuatro maneras (F9, A1 y B3 de las revisiones de
    seguridad): las que construye pdfminer, el `/Count` declarado, las que ve PDFium, el motor de
    Chrome (`pypdfium2`), y las que vería un lector que repara el archivo. Un PDF con hojas sin
    `/Type /Page`, con hojas que son un flujo o con un `/Count` falso le muestra a pdfminer 0 o 1
    página y a otro lector 50 o 200. Si pdfminer y PDFium no ven las mismas o no hay ninguna,
    `ArchivoRechazado`; si no, la mayor de las cuatro."""
    de_pdfium = _paginas_de_pdfium(datos)
    leidas = len(doc.pages)
    if leidas < 1 or leidas != de_pdfium:
        raise ArchivoRechazado(_PDF_ILEGIBLE.format(nombre=nombre))
    declaradas = _paginas_declaradas(doc) or 0
    return max(leidas, de_pdfium, declaradas, _paginas_reparando(datos, nombre))


def capa_de_texto(datos: bytes, nombre: str, *, paginas_maximas: int) -> tuple[str | None, int]:
    """El texto de un PDF, página tras página, y su número de páginas, con las defensas de
    `_abrir` (`ArchivoRechazado` si no se debe abrir o falla al leerse) y las páginas ciertas de
    `_paginas_ciertas`. Con más de `paginas_maximas` no lee ninguna página: `(None, páginas)`. La
    usa la lectura de cotizaciones (capacidad A, T9, y la cota de F9), que lee en el equipo la capa
    de texto de un PDF; los PDF de la empresa (`leer_pdf_simple`, `leer_totales_impresos`) no."""
    with _abrir(datos, nombre) as doc:
        paginas = _paginas_ciertas(doc, datos, nombre)
        if paginas > paginas_maximas:
            return None, paginas
        texto = "\n".join(pagina.extract_text() or "" for pagina in doc.pages)
    return texto, paginas


def leer_pdf_simple(datos: bytes, nombre: str) -> PdfSimple:
    """Lee un PDF simple (cómputos + presupuesto) y reconstruye sus filas.

    Cada página con una cabecera "Items … Cantidad" es una tabla: de presupuesto si la cabecera
    trae "Precio" y "Total", de cómputos si no. El total de cada tabla es la línea que empieza con
    "Total"; lo que sigue son notas. No calcula ni corrige nada: lo que el PDF dice se guarda tal
    cual para que `reglas_pdf_simple` lo contraste.
    """
    computos: list[RenglonPdf] = []
    presupuesto: list[RenglonPdf] = []
    notas: list[str] = []
    total_computos: Decimal | None = None
    total_impreso: Decimal | None = None
    numero = fecha = ""
    with _abrir(datos, nombre) as doc:
        for num, page in enumerate(doc.pages, start=1):
            palabras = _palabras(page)
            if not numero and not fecha:
                numero, fecha = _numero_y_fecha(_lineas(palabras))
            tabla = _leer_tabla(num, page, palabras)
            if tabla is None:
                continue
            if tabla.tipo == "presupuesto":
                presupuesto.extend(tabla.renglones)
                if tabla.total is not None:
                    total_impreso = tabla.total
            else:
                computos.extend(tabla.renglones)
                if tabla.total is not None:
                    total_computos = tabla.total
            notas.extend(tabla.notas)
    return PdfSimple(
        nombre=nombre,
        sha256=hashlib.sha256(datos).hexdigest(),
        computos=tuple(computos),
        presupuesto=tuple(presupuesto),
        total_computos=total_computos,
        total_impreso=total_impreso,
        notas=tuple(notas),
        numero=numero,
        fecha=fecha,
    )


# --- L11: totales impresos del PDF entregado contra el libro --------------------------------------


_RE_SUBTOTAL = re.compile(
    r"total costo de la obra \(sub-? ?total sin iva\)|costo de la obra \(sin iva\)"
)
_RE_IVA = re.compile(r"^iva\b")
_RE_TOTAL = re.compile(r"total presupuesto \(usd\)")
_RE_OPCION = re.compile(r"^opcion\b")


def _monto_tras(texto: str, desde: int) -> Decimal | None:
    """El primer monto después del rótulo, saltando porcentajes (`IVA 16% $3,889.91`,
    `… SIN IVA) $24,311.92 100.0%`)."""
    for m in _RE_MONTO.finditer(texto, desde):
        token = m.group(0).strip()
        if token.endswith("%"):
            continue
        valor = _numero(token)
        if valor is not None:
            return valor
    return None


@dataclass(slots=True)
class _Bloque:
    pagina: int
    opcion: str
    subtotal: Decimal | None = None
    iva: Decimal | None = None
    total: Decimal | None = None


def _campo_y_monto(linea: str, siguiente: str | None) -> tuple[str, Decimal] | None:
    """El campo de totales que rotula la línea y su monto (en ella o en la siguiente), o `None`."""
    normal = _normalizar(linea)
    for campo, patron in (("subtotal", _RE_SUBTOTAL), ("total", _RE_TOTAL), ("iva", _RE_IVA)):
        if (encontrado := patron.search(normal)) is not None:
            # `_normalizar` conserva la longitud salvo por acentos: el monto se busca tras el rótulo
            monto = _monto_tras(normal, encontrado.end())
            if monto is None and siguiente is not None:
                monto = _monto_tras(_normalizar(siguiente), 0)
            return None if monto is None else (campo, monto)
    return None


def _bloques_de_totales(doc: Any) -> list[_Bloque]:
    bloques: list[_Bloque] = []
    opcion = ""
    for num, page in enumerate(doc.pages, start=1):
        lineas = [_limpiar(t) for t in (page.extract_text() or "").splitlines()]
        for k, linea in enumerate(lineas):
            if _RE_OPCION.match(_normalizar(linea)):
                opcion = linea
                continue
            hallado = _campo_y_monto(linea, lineas[k + 1] if k + 1 < len(lineas) else None)
            if hallado is None:
                continue
            campo, monto = hallado
            if campo == "subtotal" or not bloques or getattr(bloques[-1], campo) is not None:
                bloques.append(_Bloque(pagina=num, opcion=opcion))
            setattr(bloques[-1], campo, monto)
    return bloques


def leer_totales_impresos(datos: bytes, nombre: str) -> TotalesImpresos:
    """Lee el bloque de totales de un PDF impreso desde el libro.

    Busca, línea por línea, "TOTAL COSTO DE LA OBRA (SUB-TOTAL SIN IVA)" o "Costo de la obra (sin
    IVA)", "IVA …" y "TOTAL PRESUPUESTO (USD)". Un rótulo de subtotal abre un bloque; el IVA y el
    total se agregan al bloque abierto. La portada repite el bloque del resumen: bloques iguales
    cuentan como uno. Se devuelve el ÚLTIMO bloque (el definitivo cuando hay varias opciones).
    """
    with _abrir(datos, nombre) as doc:
        paginas = len(doc.pages)
        bloques = _bloques_de_totales(doc)
    if not bloques:
        return TotalesImpresos(nombre, None, None, None, paginas, nota="sin bloque de totales")
    distintos: dict[tuple[Decimal | None, ...], _Bloque] = {}
    for b in bloques:
        distintos.setdefault((b.subtotal, b.iva, b.total), b)
    elegido = bloques[-1]
    nota = ""
    if len(distintos) > 1:
        rotulos = ", ".join(
            f"{d.opcion or 'sin rótulo'} (p. {d.pagina}: sin IVA "
            f"{_fmt(d.subtotal) if d.subtotal is not None else '—'})"
            for d in distintos.values()
        )
        nota = (
            f"el PDF trae {len(distintos)} bloques de totales distintos: {rotulos}; se toma el "
            f"último (p. {elegido.pagina})"
        )
    return TotalesImpresos(
        nombre=nombre,
        subtotal=elegido.subtotal,
        iva=elegido.iva,
        total=elegido.total,
        paginas=paginas,
        pagina=elegido.pagina,
        bloques=len(distintos),
        opcion=elegido.opcion,
        nota=nota,
    )
