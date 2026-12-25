"""La entrega de los bancos de evaluación, leída y revisada (carta del 2026-12-12 a quien los arma).

Llegan tres archivos: `catalogos.xlsx` (los tipos de error), `banco_A.zip` (las cotizaciones y su
clave) y `banco_B.zip` (los libros con errores sembrados y su clave). Este módulo los lee de sus
bytes, sin red y sin escribir nada, y anota en una `Revision` todo lo que no cuadra, de una vez.

Quien hace el sistema no puede ver el contenido antes del sello (protocolo §2). Por eso lo anotado
solo nombra el archivo, la hoja, la fila y la columna de la clave: **nunca un valor**, ni una fila
del PRESUPUESTO, ni un tipo agregado al catálogo, ni el mensaje de otro módulo (que los cita).
"""

from __future__ import annotations

import codecs
import io
import re
import warnings
import zipfile
import zlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import PurePosixPath
from typing import Any, Final

from adapters.hoja_empresa.guardia import verificar_archivo
from aplicacion.cifras import texto_de_cifra
from asistente.cotizaciones import entrada
from asistente.cotizaciones.monedas import es_marca, monedas_en
from asistente.cotizaciones.servicio import Formato as FormatoDelServicio
from core.verification.texto import normalizar_texto
from scripts.medicion_ia import (
    TIPO_AGREGADO,
    ErrorSembrado,
    Formato,
    PartidaVista,
    TipoSentido,
    leer_cifra,
)
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD
from scripts.medicion_ia.banco_sentido import vista_de_bytes

__all__ = [
    "BANCO_A",
    "BANCO_B",
    "CATALOGOS",
    "Cotizacion",
    "Libro",
    "Revision",
    "leer_banco_a",
    "leer_banco_b",
    "leer_catalogo",
]

#: Los cuatro tipos del catálogo mínimo (protocolo §4.3), como los nombra la plantilla.
TIPOS_DE_LA_PLANTILLA: Final[Mapping[str, TipoSentido]] = {
    "Falta un componente obligatorio": TipoSentido.COMPONENTE_FALTANTE,
    "Rendimiento fuera de rango": TipoSentido.RENDIMIENTO_FUERA_DE_RANGO,
    "Unidad que no corresponde a la descripción": TipoSentido.UNIDAD_INCORRECTA,
    "Partida duplicada con otra redacción": TipoSentido.PARTIDA_DUPLICADA,
}
#: Lo que puede ocupar un `.zip` descomprimido: 60 cotizaciones de 10 MB, con margen.
MAXIMO_DESCOMPRIMIDO: Final = 700 * 1024 * 1024
#: Los tres archivos de la entrega, con el nombre que les da la carta.
CATALOGOS: Final = "catalogos.xlsx"
BANCO_A: Final = "banco_A.zip"
BANCO_B: Final = "banco_B.zip"
#: El código de una cotización y el de un libro.
_CODIGO_A: Final = re.compile(r"A-\d{3}")
_CODIGO_B: Final = re.compile(r"B-L\d+")
_CLAVE_A: Final = "Clave A"
_CLAVE_B: Final = "Clave B"
#: La columna de las notas, que puede faltar: solo se mira para reconocer la fila de ejemplo.
_NOTAS: Final = "notas"
_ENTRE_PARENTESIS: Final = re.compile(r"\([^)]*\)")
#: Hasta qué fila se busca el encabezado de una clave.
_FILAS_DEL_ENCABEZADO: Final = 10


# --- lo que no cuadra -----------------------------------------------------------------------------

_Hallazgos = dict[tuple[str, str], list[int | str]]


class Revision:
    """Lo que no cuadra en la entrega, sin decir ningún valor. Un **problema** impide preparar los
    bancos; un **aviso** no: lo lee Eugenio y decide. Cada uno dice dónde (el archivo o la hoja) y
    qué pasa; `cuales` son las filas de la clave o los casos donde pasa lo mismo, y salen juntos."""

    def __init__(self) -> None:
        self._problemas: _Hallazgos = {}
        self._avisos: _Hallazgos = {}

    def problema(self, donde: str, texto: str, *cuales: int | str) -> None:
        self._problemas.setdefault((donde, texto), []).extend(cuales)

    def problema_de(self, texto: str, codigos: Iterable[str]) -> None:
        """El mismo problema en cada cotización o libro de `codigos`, si hay alguno."""
        if codigos := sorted(codigos):
            self.problema("", texto, *codigos)

    def aviso(self, donde: str, texto: str, *cuales: int | str) -> None:
        self._avisos.setdefault((donde, texto), []).extend(cuales)

    @property
    def problemas(self) -> list[str]:
        return _escritos(self._problemas)

    @property
    def avisos(self) -> list[str]:
        return _escritos(self._avisos)


def _escritos(hallazgos: _Hallazgos) -> list[str]:
    return [f"{_lugar(donde, cuales)}: {texto}" for (donde, texto), cuales in hallazgos.items()]


def _lugar(donde: str, cuales: Sequence[int | str]) -> str:
    """«banco_A.zip», «Clave A, fila 3», «Clave A, filas 3, 5 y 7» o «A-003 y A-007»."""
    if not cuales:
        return donde
    lista = [str(c) for c in sorted(set(cuales), key=lambda c: (str(type(c)), c))]
    juntos = lista[0] if len(lista) == 1 else f"{', '.join(lista[:-1])} y {lista[-1]}"
    if isinstance(cuales[0], int):
        juntos = f"{'fila' if len(lista) == 1 else 'filas'} {juntos}"
    return f"{donde}, {juntos}" if donde else juntos


# --- los archivos ---------------------------------------------------------------------------------

#: Con qué falla `zipfile` ante un archivo que no es un `.zip`, está cifrado o está dañado.
_NO_SE_ABRE: Final = (
    zipfile.BadZipFile,
    zlib.error,
    RuntimeError,  # una pieza cifrada, o un método de compresión que no conoce (su subclase)
    ValueError,
    OSError,
    EOFError,
)


@dataclass(frozen=True)
class Archivo:
    """Un archivo de un `.zip`, por su nombre sin carpetas."""

    nombre: str
    datos: bytes

    @property
    def codigo(self) -> str:
        """El nombre hasta el primer punto y en mayúsculas: «A-001», «B-L1». También el de
        «A-001.txt.txt», que Windows muestra como «A-001.txt»."""
        return self.nombre.split(".")[0].strip().upper()

    @property
    def extension(self) -> str:
        return PurePosixPath(self.nombre).suffix.lower()


def _es_del_sistema(ruta: PurePosixPath) -> bool:
    """Lo que añaden Windows, macOS o un Excel abierto, y nadie puso."""
    nombre = ruta.name.lower()
    return (
        "__MACOSX" in ruta.parts
        or nombre.startswith((".", "~$"))
        or nombre in ("thumbs.db", "desktop.ini")
    )


def _leer_zip(datos: bytes, nombre: str, revision: Revision) -> list[Archivo] | None:
    """Los archivos de un `.zip`, estén en la carpeta que estén; `None` si no se puede abrir. Sus
    rutas nunca se usan para escribir."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as comprimido:
            piezas = [i for i in comprimido.infolist() if not i.is_dir()]
            if sum(i.file_size for i in piezas) > MAXIMO_DESCOMPRIMIDO:
                revision.problema(nombre, "descomprimido pasa de lo que se admite; revise qué trae")
                return None
            rutas = {i: PurePosixPath(i.filename.replace("\\", "/")) for i in piezas}
            return [
                Archivo(ruta.name, comprimido.read(i))
                for i, ruta in rutas.items()
                if not _es_del_sistema(ruta)
            ]
    except _NO_SE_ABRE:
        revision.problema(
            nombre,
            "no se puede abrir; tiene que ser un .zip sin contraseña, como el de «Comprimir en "
            "archivo ZIP» de Windows",
        )
        return None


def _con_codigo(
    archivos: Iterable[Archivo], patron: re.Pattern[str], revision: Revision
) -> dict[str, Archivo | None]:
    """El archivo de cada código que sigue `patron`; `None` si tiene más de uno."""
    por_codigo: dict[str, list[Archivo]] = {}
    for archivo in archivos:
        if patron.fullmatch(archivo.codigo):
            por_codigo.setdefault(archivo.codigo, []).append(archivo)
    for codigo, suyos in por_codigo.items():
        if len(suyos) > 1:
            revision.problema("", "tiene más de un archivo; deje uno solo", codigo)
    return {c: suyos[0] if len(suyos) == 1 else None for c, suyos in sorted(por_codigo.items())}


def _que_no_se_repitan(archivos: Mapping[str, Archivo], revision: Revision) -> None:
    """Dos códigos con el mismo archivo: a uno le falta el suyo."""
    de_cada_contenido: dict[bytes, list[str]] = {}
    for codigo, archivo in archivos.items():
        de_cada_contenido.setdefault(archivo.datos, []).append(codigo)
    for codigos in de_cada_contenido.values():
        if len(codigos) > 1:
            revision.problema(
                _lugar("", codigos), "traen el mismo archivo; falta el de una de las dos"
            )


# --- las hojas de las claves ----------------------------------------------------------------------


@dataclass(frozen=True)
class Fila:
    """Una fila de una clave: su número en la hoja y lo que trae cada columna (`None`, vacía)."""

    numero: int
    valores: Mapping[str, Any]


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


def _hojas(archivo: Archivo, revision: Revision) -> list[tuple[Any, Any]]:
    """Las hojas de un libro de Excel, cada una con sus valores y con sus fórmulas."""
    import openpyxl

    try:
        verificar_archivo(archivo.datos, archivo.nombre)
        with warnings.catch_warnings():  # openpyxl cita en ellos el valor de la celda
            warnings.simplefilter("ignore")
            valores, formulas = (
                openpyxl.load_workbook(io.BytesIO(archivo.datos), data_only=solo, keep_links=False)
                for solo in (True, False)
            )
    except Exception:  # noqa: BLE001 (openpyxl lanza tipos muy variados ante un XML dañado)
        revision.problema(archivo.nombre, "no se puede abrir como un libro de Excel (.xlsx)")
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
        for valores, formulas in _hojas(archivo, revision)
        if (encabezado := _encabezado(valores, columnas)) is not None
    ]
    if not encontradas:
        revision.problema(
            de,
            f"no trae en un .xlsx la hoja «{nombre}» de la plantilla; se reconoce por sus "
            "encabezados",
        )
    if len(encontradas) > 1:
        revision.problema(de, f"la hoja «{nombre}» está más de una vez; deje una sola")
    return encontradas[0] if len(encontradas) == 1 else None


def _tabla(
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
    if faltan or repetidas:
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
    return Fila(numero, leidas)


def _ilegible(valor: Any, formula: Any) -> str | None:
    """Por qué no se sabe lo que vale la celda, si no se sabe. Una fórmula que dio un texto vacío
    (tipo «str») es una celda vacía; la que no guarda resultado, no."""
    if valor.data_type == "e":
        return "tiene un error de Excel, como #N/A"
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
        elif {c: _como_se_ve(fila.valores.get(c)) for c in ejemplo} == ejemplo:
            revision.aviso(nombre, "es el ejemplo de la plantilla; no se cuenta", fila.numero)
        else:
            revision.problema(
                nombre,
                "conserva la nota «EJEMPLO: borrar» y no es el ejemplo de la plantilla; si es una "
                "fila de verdad, borre la nota, y si no, bórrela entera",
                fila.numero,
            )
    return de_verdad


def _filas_de_verdad(
    libros: Iterable[Archivo],
    ejemplo: Mapping[str, str | None],
    nombre: str,
    de: str,
    revision: Revision,
) -> list[Fila] | None:
    """Las filas que llenó quien armó el banco en la clave `nombre`, que tiene las columnas de su
    `ejemplo`; `None` si no se puede leer."""
    filas = _tabla(libros, tuple(ejemplo), nombre, de, revision)
    if filas is None:
        return None
    de_verdad = _sin_el_ejemplo(filas, ejemplo, nombre, revision)
    if not de_verdad:
        revision.problema(nombre, "no tiene ninguna fila")
    return de_verdad


# --- lo que dice una celda ------------------------------------------------------------------------


def _decimal(valor: float) -> Decimal:
    """El número de una celda con las 15 cifras que guarda Excel."""
    return Decimal(f"{valor:.15g}")


def _texto(valor: object) -> str:
    if isinstance(valor, str):
        return valor
    if isinstance(valor, int | float) and not isinstance(valor, bool):
        return texto_de_cifra(_decimal(valor))
    raise ValueError


def _cifra(valor: object) -> str:
    """Una cifra mayor que cero, escrita con coma decimal."""
    escrita = _texto(valor)
    cifra = leer_cifra(escrita)
    if cifra is None or cifra <= 0:
        raise ValueError
    return escrita


def _entero(valor: object) -> int:
    cifra = leer_cifra(_cifra(valor))
    if cifra is None or cifra != cifra.to_integral_value():
        raise ValueError
    return int(cifra)


def _moneda(valor: object) -> str:
    escrita = _texto(valor)
    if not es_marca(escrita):
        raise ValueError
    (moneda,) = monedas_en(escrita)
    return moneda


def _tasa(valor: object) -> str:
    return "BCV" if normalizar_texto(_texto(valor)) == "bcv" else _cifra(valor)


def _fecha(valor: object) -> str:
    escrita = _como_se_ve(valor)
    if escrita is None or date.fromisoformat(escrita).isoformat() != escrita:
        raise ValueError
    return escrita


def _si_no(valor: object) -> bool:
    if isinstance(valor, bool):
        return valor
    respuesta = normalizar_texto(_texto(valor))
    if respuesta not in ("si", "no"):
        raise ValueError
    return respuesta == "si"


def _formato(valor: object) -> Formato:
    return Formato(normalizar_texto(_texto(valor)))


def _codigo(patron: re.Pattern[str]) -> Callable[[object], str]:
    def leer(valor: object) -> str:
        codigo = _texto(valor).upper()
        if not patron.fullmatch(codigo):
            raise ValueError
        return codigo

    return leer


def _como_se_ve(valor: object) -> str | None:
    """Lo que muestra la celda: una fecha, como AAAA-MM-DD, y un número, con coma decimal."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    return valor.isoformat() if isinstance(valor, date) else _texto(valor)


@dataclass(frozen=True)
class _Columna:
    """Cómo se lee una columna (`ValueError` si lo escrito no vale), qué se le pide a quien la
    llenó y qué se le dice si la dejó vacía (`None`: puede quedar vacía)."""

    leer: Callable[[object], Any]
    forma: str
    si_falta: str | None = None


_VACIA: Final = "está vacía"
_VACIA_Y_LEGIBLE: Final = "está vacía y la línea no dice «ilegible»"
_SI_O_NO: Final = _Columna(_si_no, "tiene que ser sí, no o quedar vacía")
_UN_TEXTO: Final = "tiene que ser un texto; Excel lo cambió por otra cosa, como una fecha"


def _leida(
    fila: Fila, columnas: Mapping[str, _Columna], nombre: str, revision: Revision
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


# --- el banco A -----------------------------------------------------------------------------------

#: La fila de ejemplo que trae la clave A en la plantilla, como se ve: todas sus columnas.
_EJEMPLO_A: Final[Mapping[str, str | None]] = {
    "cotizacion_id": "A-001",
    "formato": "texto",
    "linea": "1",
    "insumo": "Cemento gris tipo I (saco 42,5 kg)",
    "unidad": "saco",
    "precio": "12,50",
    "moneda": "USD",
    "tasa_declarada": "BCV",
    "fecha": "2026-12-20",
    "validez_dias": "5",
    "proveedor": "Ferretería Inventada El Ejemplo",
    "iva_incluido": "no",
    "flete_aparte": None,
    "ilegible": None,
}
_DE_LA_LINEA: Final[Mapping[str, _Columna]] = {
    "cotizacion_id": _Columna(_codigo(_CODIGO_A), "tiene que ser un código como A-001", _VACIA),
    "formato": _Columna(_formato, "tiene que ser texto, pdf o imagen", _VACIA),
    "linea": _Columna(_entero, "tiene que ser el número de la línea: 1, 2, 3", _VACIA),
    "ilegible": _SI_O_NO,
}
#: Los `CAMPOS_VERDAD`: lo que la cotización dice de la línea.
_DE_LA_VERDAD: Final[Mapping[str, _Columna]] = {
    "insumo": _Columna(_texto, _UN_TEXTO, _VACIA_Y_LEGIBLE),
    "unidad": _Columna(_texto, _UN_TEXTO),
    "precio": _Columna(
        _cifra, "no es una cifra mayor que cero con coma decimal, como 1250,00", _VACIA_Y_LEGIBLE
    ),
    "moneda": _Columna(_moneda, "tiene que ser Bs o USD", _VACIA_Y_LEGIBLE),
    "tasa_declarada": _Columna(
        _tasa, "tiene que ser BCV, una cifra con coma decimal o quedar vacía"
    ),
    "fecha": _Columna(_fecha, "tiene que ser una fecha como 2026-12-20 o quedar vacía"),
    "validez_dias": _Columna(_entero, "tiene que ser un número entero de días o quedar vacía"),
    "proveedor": _Columna(_texto, _UN_TEXTO),
    "iva_incluido": _SI_O_NO,
    "flete_aparte": _SI_O_NO,
}


#: Lo que la clave dice de una línea, por columna, y su `fila` en la hoja.
_Linea = dict[str, Any]


@dataclass(frozen=True)
class Cotizacion:
    """Una cotización de la entrega: su archivo y las líneas de su clave, en orden."""

    id: str
    formato: Formato
    archivo: str
    datos: bytes
    lineas: Sequence[_Linea]

    @property
    def verdad(self) -> list[dict[str, object]]:
        """Lo que dice cada línea que se puede leer."""
        return [{c: li[c] for c in CAMPOS_VERDAD} for li in self.lineas if not li["ilegible"]]

    @property
    def ilegibles(self) -> int:
        return len(self.lineas) - len(self.verdad)


_FORMATO_DE: Final[Mapping[FormatoDelServicio | None, tuple[Formato, str]]] = {
    None: (Formato.TEXTO, ".txt"),
    FormatoDelServicio.PDF: (Formato.PDF, ".pdf"),
    FormatoDelServicio.PNG: (Formato.IMAGEN, ".png"),
    FormatoDelServicio.JPEG: (Formato.IMAGEN, ".jpg"),
}


def leer_banco_a(datos: bytes, revision: Revision) -> tuple[Cotizacion, ...]:
    """Las cotizaciones de `banco_A.zip` sin ningún problema, en el orden de su código."""
    archivos = _leer_zip(datos, BANCO_A, revision)
    if archivos is None:
        return ()
    suyos = _con_codigo(archivos, _CODIGO_A, revision)
    sanos = {id_: a for id_, a in suyos.items() if a is not None and _sirve(id_, a, revision)}
    _que_no_se_repitan(sanos, revision)
    libros = [a for a in archivos if a.extension == ".xlsx"]
    filas = _filas_de_verdad(libros, _EJEMPLO_A, _CLAVE_A, BANCO_A, revision)
    if filas is None:
        return ()
    lineas = _lineas_de_la_clave(filas, revision)
    revision.problema_de(
        "está en la clave y su archivo no está en banco_A.zip", lineas.keys() - suyos.keys()
    )
    revision.problema_de(
        "su archivo está en banco_A.zip y no está en la clave", suyos.keys() - lineas.keys()
    )
    leidas = (_cotizacion(id_, sanos[id_], lineas[id_], revision) for id_ in sanos if id_ in lineas)
    return tuple(una for una in leidas if una is not None)


def _sirve(id_: str, archivo: Archivo, revision: Revision) -> bool:
    if defecto := _defecto(archivo):
        revision.problema("", defecto, id_)
    return defecto is None


def _defecto(archivo: Archivo) -> str | None:
    """Por qué el archivo de una cotización no sirve, si no sirve. Solo lo que nadie podría leer, o
    lo que no debe salir del equipo: lo que el sistema no acepta (un PDF de seis páginas) es parte
    de lo que se mide, y no se pide cambiarlo."""
    if not archivo.datos.removeprefix(codecs.BOM_UTF8).strip():
        return "su archivo está vacío"
    match entrada.formato_por_firma(archivo.datos):
        case None if archivo.extension == ".txt":
            return None if _es_utf8(archivo.datos) else _NO_ES_UTF8
        case None:
            return (
                "su archivo no es un .txt, un PDF, un PNG ni un JPG; una foto .heic se guarda "
                "antes como .jpg"
            )
        case FormatoDelServicio.PDF:
            abre = _abre_el_pdf(archivo.datos)
            return None if abre else "su PDF no se abre; está dañado o tiene contraseña"
        case _:
            return _defecto_de_la_foto(archivo.datos)


_NO_ES_UTF8: Final = (
    "su texto no está en UTF-8; ábralo en el Bloc de notas y guárdelo con Guardar como, "
    "Codificación: UTF-8"
)


def _es_utf8(datos: bytes) -> bool:
    try:
        return "\0" not in datos.decode("utf-8")
    except UnicodeDecodeError:
        return False


def _abre_el_pdf(datos: bytes) -> bool:
    """Si lo abre PDFium, el lector de Chrome, sin pedir contraseña."""
    import pypdfium2

    try:
        documento = pypdfium2.PdfDocument(datos)
    except pypdfium2.PdfiumError:
        return False
    try:
        return len(documento) > 0
    finally:
        documento.close()


#: Dónde guarda el EXIF los datos del satélite, y entre ellos la latitud.
_GPS, _LATITUD = 0x8825, 2


def _defecto_de_la_foto(datos: bytes) -> str | None:
    from PIL import Image

    tope = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = None  # hay teléfonos con más puntos de los que Pillow admite
    try:
        with Image.open(io.BytesIO(datos)) as foto:
            gps = foto.getexif().get_ifd(_GPS)
            foto.load()
    except Exception:  # noqa: BLE001 (Pillow lanza tipos muy variados ante una imagen dañada)
        return "su imagen está dañada y no se abre"
    finally:
        Image.MAX_IMAGE_PIXELS = tope
    if _LATITUD in gps or b"GPSLatitude" in datos:  # en el EXIF o en el XMP
        return (
            "su foto dice dónde se tomó; en Windows se quita con clic derecho, Propiedades, "
            "Detalles, «Quitar propiedades e información personal»"
        )
    return None


def _lineas_de_la_clave(filas: Iterable[Fila], revision: Revision) -> dict[str, list[_Linea]]:
    """Las líneas de cada cotización según la clave. De una ilegible solo se lee que está: lo
    correcto es no proponer nada por ella (protocolo §3.4)."""
    lineas: dict[str, list[_Linea]] = {}
    for fila in filas:
        linea = _leida(fila, _DE_LA_LINEA, _CLAVE_A, revision)
        if not linea.get("ilegible"):
            linea |= _leida(fila, _DE_LA_VERDAD, _CLAVE_A, revision)
        if "cotizacion_id" in linea:
            lineas.setdefault(linea["cotizacion_id"], []).append(linea | {"fila": fila.numero})
    return lineas


def _cotizacion(
    id_: str, archivo: Archivo, lineas: Sequence[_Linea], revision: Revision
) -> Cotizacion | None:
    """La cotización con su archivo; `None` si una de sus líneas no se entiende o no cuadra."""
    formato, extension = _FORMATO_DE[entrada.formato_por_firma(archivo.datos)]
    if any(linea.get("formato", formato) != formato for linea in lineas):
        revision.problema("", "en la clave, su formato no es el de su archivo", id_)
    numeros = [linea["linea"] for linea in lineas if "linea" in linea]
    if len(numeros) == len(lineas) and sorted(numeros) != list(range(1, len(lineas) + 1)):
        revision.problema(
            "", "en la clave, sus líneas no van 1, 2, 3 sin repetir ni saltar ninguna", id_
        )
    if revision.problemas:
        return None
    en_orden = sorted(lineas, key=lambda linea: linea["linea"])
    return Cotizacion(id_, formato, f"{id_}{extension}", archivo.datos, en_orden)


# --- el catálogo y el banco B ---------------------------------------------------------------------

#: La fila de ejemplo que trae la clave B en la plantilla, como se ve: todas sus columnas.
_EJEMPLO_B: Final[Mapping[str, str | None]] = {
    "libro": "B-L1",
    "fila_presupuesto": "12",
    "celdas": "APU 12!C8",
    "tipo": "Rendimiento fuera de rango",
    "valor_original": "0,25",
    "valor_sembrado": "2,50",
    "par": None,
}


def leer_catalogo(datos: bytes, revision: Revision) -> Mapping[str, str]:
    """El tipo de cada nombre del «Catálogo B»: uno de los cuatro de la plantilla, o el de un tipo
    que agregó quien siembra (`TIPO_AGREGADO`)."""
    de_la_plantilla = {normalizar_texto(n): t for n, t in TIPOS_DE_LA_PLANTILLA.items()}
    filas = _tabla(
        [Archivo(CATALOGOS, datos)], ("tipo", "definicion"), "Catálogo B", CATALOGOS,
        revision,
    )  # fmt: skip
    nombres = [normalizar_texto(_texto(f.valores["tipo"])) for f in filas or ()]
    return {nombre: de_la_plantilla.get(nombre, TIPO_AGREGADO) for nombre in nombres}


@dataclass(frozen=True)
class Libro:
    """Un libro con errores sembrados: sus bytes, su vista y sus errores según la clave."""

    id: str
    datos: bytes
    partidas: Mapping[int, PartidaVista]
    errores: tuple[ErrorSembrado, ...]


def leer_banco_b(datos: bytes, tipos: Mapping[str, str], revision: Revision) -> tuple[Libro, ...]:
    """Los libros de `banco_B.zip`, en el orden de su código."""
    archivos = _leer_zip(datos, BANCO_B, revision)
    if archivos is None:
        return ()
    libros = {a.codigo: a for a in archivos if a.codigo.startswith("B-L")}
    columnas = {
        "libro": _Columna(_codigo(_CODIGO_B), "tiene que ser un código como B-L1", _VACIA),
        "fila_presupuesto": _Columna(_entero, "", _VACIA),
        "celdas": _Columna(_texto, "", _VACIA),
        "tipo": _Columna(lambda valor: tipos[normalizar_texto(_texto(valor))], "", _VACIA),
        "valor_original": _Columna(_como_se_ve, ""),
        "valor_sembrado": _Columna(_como_se_ve, ""),
        "par": _Columna(_entero, ""),
    }
    otros = [a for a in archivos if a.extension == ".xlsx" and a.codigo not in libros]
    filas = _filas_de_verdad(otros, _EJEMPLO_B, _CLAVE_B, BANCO_B, revision)
    if filas is None:
        return ()
    por_libro: dict[str, list[ErrorSembrado]] = {id_: [] for id_ in libros}
    for fila in filas:
        error = _error_sembrado(_leida(fila, columnas, _CLAVE_B, revision))
        por_libro[error.libro].append(error)
    return tuple(
        Libro(
            id_,
            libros[id_].datos,
            {p.fila: p for p in vista_de_bytes(libros[id_].datos, f"{id_}.xlsx", id_)},
            tuple(por_libro[id_]),
        )
        for id_ in sorted(libros)
    )


def _error_sembrado(leida: Mapping[str, Any]) -> ErrorSembrado:
    original, sembrado = (leida[c] or "(vacío)" for c in ("valor_original", "valor_sembrado"))
    return ErrorSembrado(
        leida["libro"],
        leida["fila_presupuesto"],
        leida["tipo"],
        f"{original} -> {sembrado}",
        original,
        tuple(celda.strip() for celda in leida["celdas"].split(",")),
        leida["par"],
    )
