"""Las hojas de Excel de la entrega: cuál es cada clave, sus filas y lo que dice cada columna."""

from __future__ import annotations

import io
import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from adapters.hoja_empresa.guardia import MAX_COLUMNAS_HOJA, MAX_FILAS_HOJA, verificar_archivo
from aplicacion.cifras import entero_con_miles
from core.verification.texto import normalizar_texto
from scripts.medicion_ia.entrega.archivos import Archivo
from scripts.medicion_ia.entrega.revision import Revision
from scripts.medicion_ia.entrega.valores import como_se_ve

__all__ = ["UN_TEXTO", "VACIA", "Columna", "Fila", "filas_de_verdad", "leer_fila", "tabla"]

#: La columna de las notas, que puede faltar: solo se mira para reconocer la fila de ejemplo.
_NOTAS: Final = "notas"
_ENTRE_PARENTESIS: Final = re.compile(r"\([^)]*\)")
#: Hasta qué fila se busca el encabezado de una clave.
_FILAS_DEL_ENCABEZADO: Final = 10
#: Cómo se ve el error de una fórmula: Google Sheets lo exporta como un texto cualquiera.
_ERROR: Final = re.compile(r"#(?:N/A|[¡¿]?[A-Z0/]+[!?])")
#: El formato de una cifra entera con separador de miles, como «36,512».
_CON_MILES: Final = re.compile(r"#,##0(?!\.)")


@dataclass(frozen=True)
class Fila:
    """Una fila de una clave: su número en la hoja, lo que trae cada columna (`None`, vacía) y las
    columnas con una cifra entera que lleva separador de miles."""

    numero: int
    valores: Mapping[str, Any]
    con_miles: Collection[str]


def _sin_blancos(valor: Any) -> Any:
    if isinstance(valor, str):
        return valor.strip() or None
    return valor


def _nombre_de_columna(valor: object) -> str:
    """El encabezado sin tildes, mayúsculas ni lo que va entre paréntesis: «par (solo duplicadas)»
    es «par»."""
    return normalizar_texto(_ENTRE_PARENTESIS.sub("", valor)) if isinstance(valor, str) else ""


@dataclass(frozen=True)
class _Hoja:
    """Una hoja leída dos veces, con los valores guardados y con las fórmulas, y su encabezado."""

    valores: Any
    formulas: Any
    encabezado: int
    nombres: Sequence[str]


#: Todo lo que puede ser, de una vez, y sin el mensaje de la guardia, que cita nombres del libro.
_NO_SE_LEE: Final = (
    "su libro de Excel no se puede leer; ábralo en Excel, quítele la contraseña si tiene, borre "
    "las filas y columnas vacías del final y guárdelo como «Libro de Excel (.xlsx)»"
)


def _hojas(archivo: Archivo, de: str, revision: Revision) -> list[tuple[Any, Any]]:
    """Las hojas de un libro de Excel, cada una con sus valores y con sus fórmulas. Si no se abre,
    se dice de qué entrega es y no cómo se llama: el nombre puede decir lo que trae."""
    import openpyxl

    try:
        verificar_archivo(archivo.datos, archivo.nombre)
        valores, formulas = (
            openpyxl.load_workbook(io.BytesIO(archivo.datos), data_only=solo, keep_links=False)
            for solo in (True, False)
        )
    except Exception:  # noqa: BLE001 (openpyxl lanza tipos muy variados ante un XML dañado)
        revision.problema(de, _NO_SE_LEE)
        return []
    return list(zip(valores.worksheets, formulas.worksheets, strict=True))


def _encabezado(hoja: Any, columnas: Sequence[str]) -> tuple[int, list[str]] | None:
    """La fila de los encabezados y sus nombres: la primera con más de la mitad de `columnas`."""
    for celdas in hoja.iter_rows(max_row=_FILAS_DEL_ENCABEZADO):
        nombres = [_nombre_de_columna(celda.value) for celda in celdas]
        if 2 * len(set(columnas) & set(nombres)) > len(columnas):
            return celdas[0].row, nombres
    return None


def _la_hoja(
    libros: Iterable[Archivo], columnas: Sequence[str], nombre: str, de: str, revision: Revision
) -> _Hoja | None:
    """La única hoja con esas columnas, esté en el libro y en la hoja que esté."""
    encontradas = [
        _Hoja(valores, formulas, *encabezado)
        for archivo in libros
        for valores, formulas in _hojas(archivo, de, revision)
        if (encabezado := _encabezado(valores, columnas)) is not None
    ]
    if not encontradas:
        revision.problema(
            de,
            f"no trae la hoja «{nombre}» de la plantilla en un .xlsx; se reconoce por sus "
            "encabezados",
        )
    if len(encontradas) > 1:
        revision.problema(de, f"la hoja «{nombre}» está más de una vez; deje una sola")
    return encontradas[0] if len(encontradas) == 1 else None


def tabla(
    libros: Iterable[Archivo], columnas: Sequence[str], nombre: str, de: str, revision: Revision
) -> list[Fila] | None:
    """Las filas de la hoja `nombre` de la plantilla; `None` si no se puede leer."""
    hoja = _la_hoja(libros, columnas, nombre, de, revision)
    if hoja is None:
        return None
    faltan = [c for c in columnas if c not in hoja.nombres]
    repetidas = [c for c in columnas if hoja.nombres.count(c) > 1]
    for columna in faltan:
        revision.problema(nombre, f"falta la columna «{columna}»")
    for columna in repetidas:
        revision.problema(nombre, f"la columna «{columna}» está más de una vez")
    if faltan or repetidas or _es_enorme(hoja.valores, nombre, revision):
        return None
    if hoja.valores.merged_cells.ranges:
        revision.problema(
            nombre, "tiene celdas combinadas; sepárelas y escriba el dato en cada fila"
        )
    donde = {c: hoja.nombres.index(c) for c in (*columnas, _NOTAS) if c in hoja.nombres}
    pares = zip(
        hoja.valores.iter_rows(min_row=hoja.encabezado + 1),
        hoja.formulas.iter_rows(min_row=hoja.encabezado + 1),
        strict=True,
    )
    filas = [_fila(valores, formulas, donde, nombre, revision) for valores, formulas in pares]
    return [f for f in filas if any(f.valores.get(c) is not None for c in columnas)]


def _es_enorme(hoja: Any, nombre: str, revision: Revision) -> bool:
    """Si llega más lejos de lo que se recorre: la guardia solo mira lo que la hoja dice de sí."""
    from openpyxl.utils.cell import get_column_letter

    if hoja.max_row <= MAX_FILAS_HOJA and hoja.max_column <= MAX_COLUMNAS_HOJA:
        return False
    fila, columna = entero_con_miles(MAX_FILAS_HOJA), get_column_letter(MAX_COLUMNAS_HOJA)
    revision.problema(
        nombre,
        f"tiene algo escrito después de la fila {fila} o de la columna {columna}; borre lo que "
        "sobra",
    )
    return True


def _fila(
    valores: Sequence[Any],
    formulas: Sequence[Any],
    donde: Mapping[str, int],
    nombre: str,
    revision: Revision,
) -> Fila:
    """Lo que trae cada columna de una fila; sin las que no se pueden leer, que quedan anotadas."""
    numero = valores[0].row
    leidas = {}
    for columna, i in donde.items():
        if motivo := _ilegible(valores[i], formulas[i]):
            revision.problema(nombre, f"«{columna}» {motivo}", numero)
        else:
            leidas[columna] = _sin_blancos(valores[i].value)
    con_miles = [
        columna
        for columna, valor in leidas.items()
        if isinstance(valor, int | float)
        and _CON_MILES.search(valores[donde[columna]].number_format)
    ]
    return Fila(numero, leidas, con_miles)


def _ilegible(valor: Any, formula: Any) -> str | None:
    """Por qué no se sabe lo que vale la celda, si no se sabe. Una fórmula que dio un texto vacío
    (tipo «str») es una celda vacía; la que no guarda resultado, no."""
    if valor.data_type == "e" or (isinstance(valor.value, str) and _ERROR.fullmatch(valor.value)):
        return "tiene un error de fórmula, como #N/A"
    if formula.data_type == "f" and valor.value is None and valor.data_type != "str":
        return (
            "es una fórmula sin su resultado; abra el libro en Excel, guárdelo y vuelva a "
            "comprimirlo"
        )
    return None


def _sin_el_ejemplo(
    filas: Iterable[Fila], ejemplo: Mapping[str, str | None], nombre: str, revision: Revision
) -> list[Fila]:
    """Las filas de verdad: sin la de ejemplo de la plantilla, que se reconoce por su nota. Una
    fila con esa nota y otros datos no se sabe qué es, y se pregunta."""
    de_verdad = []
    for fila in filas:
        nota = fila.valores.get(_NOTAS)
        if not (isinstance(nota, str) and normalizar_texto(nota).startswith("ejemplo")):
            de_verdad.append(fila)
        elif {c: como_se_ve(fila.valores.get(c)) for c in ejemplo} == ejemplo:
            revision.aviso(nombre, "es el ejemplo de la plantilla; no se cuenta", fila.numero)
        else:
            revision.problema(
                nombre,
                "conserva la nota «EJEMPLO: borrar» y no es el ejemplo de la plantilla; si es una "
                "fila de verdad, borre la nota, y si no, bórrela entera",
                fila.numero,
            )
    return de_verdad


def filas_de_verdad(
    libros: Iterable[Archivo],
    ejemplo: Mapping[str, str | None],
    nombre: str,
    de: str,
    revision: Revision,
) -> list[Fila] | None:
    """Las filas que llenó quien armó el banco en la clave `nombre`, que tiene las columnas de su
    `ejemplo`; `None` si no se puede leer."""
    filas = tabla(libros, tuple(ejemplo), nombre, de, revision)
    if filas is None:
        return None
    de_verdad = _sin_el_ejemplo(filas, ejemplo, nombre, revision)
    if not de_verdad:
        revision.problema(nombre, "no tiene ninguna fila")
    return de_verdad


# --- lo que dice cada columna ---------------------------------------------------------------------

VACIA: Final = "está vacía"
UN_TEXTO: Final = "tiene que ser un texto; la hoja lo cambió por otra cosa, como una fecha"


@dataclass(frozen=True)
class Columna:
    """Cómo se lee una columna (`ValueError` si lo escrito no vale), qué se le pide a quien la
    llenó y qué se le dice si la dejó vacía (`None`: puede quedar vacía)."""

    leer: Callable[[object], Any]
    forma: str
    si_falta: str | None = None


def leer_fila(
    fila: Fila, columnas: Mapping[str, Columna], nombre: str, revision: Revision
) -> dict[str, Any]:
    """Lo que dice cada columna de la fila (`None`, vacía); sin las que no valen, que quedan
    anotadas."""
    leida = {}
    for columna, regla in columnas.items():
        if columna not in fila.valores:
            continue  # la celda no se pudo leer y ya se dijo
        valor = fila.valores[columna]
        if valor is None and regla.si_falta is not None:
            revision.problema(nombre, f"«{columna}» {regla.si_falta}", fila.numero)
            continue
        try:
            leida[columna] = None if valor is None else regla.leer(valor)
        except ValueError:
            revision.problema(nombre, f"«{columna}» {regla.forma}", fila.numero)
    return leida
