"""El banco B: el catálogo de tipos de error, los libros sembrados y los errores de la clave."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence, Set
from dataclasses import dataclass
from string import ascii_uppercase
from typing import Any, Final

from aplicacion.plural import plural
from core.verification.texto import normalizar_texto
from scripts.medicion_ia import TIPO_AGREGADO, ErrorSembrado, PartidaVista, TipoSentido
from scripts.medicion_ia.banco_sentido import vista_de_bytes
from scripts.medicion_ia.entrega import valores
from scripts.medicion_ia.entrega.archivos import (
    BANCO_B,
    CATALOGOS,
    Archivo,
    avisar_de_los_que_sobran,
    con_codigo,
    leer_zip,
    que_no_se_repitan,
)
from scripts.medicion_ia.entrega.bases import Cambios, las_que_cambiaron
from scripts.medicion_ia.entrega.hojas import (
    UN_TEXTO,
    VACIA,
    Columna,
    Fila,
    filas_de_verdad,
    leer_fila,
    tabla,
)
from scripts.medicion_ia.entrega.revision import Revision, lugar

__all__ = ["Libro", "leer_banco_b", "leer_catalogo"]

_CODIGO_B: Final = re.compile(r"B-L\d+")
_CLAVE_B: Final = "Clave B"
_CATALOGO_B: Final = "Catálogo B"


# --- el catálogo de errores -----------------------------------------------------------------------

#: Los cuatro tipos del catálogo mínimo (protocolo §4.3), como los nombra la plantilla.
TIPOS_DE_LA_PLANTILLA: Final[Mapping[str, TipoSentido]] = {
    "Falta un componente obligatorio": TipoSentido.COMPONENTE_FALTANTE,
    "Rendimiento fuera de rango": TipoSentido.RENDIMIENTO_FUERA_DE_RANGO,
    "Unidad que no corresponde a la descripción": TipoSentido.UNIDAD_INCORRECTA,
    "Partida duplicada con otra redacción": TipoSentido.PARTIDA_DUPLICADA,
}
_DEL_CATALOGO: Final[Mapping[str, Columna]] = {
    "tipo": Columna(valores.texto, UN_TEXTO, VACIA),
    "definicion": Columna(valores.texto, UN_TEXTO),
}
_DE_LA_PLANTILLA: Final[Mapping[str, str]] = {
    normalizar_texto(nombre): tipo for nombre, tipo in TIPOS_DE_LA_PLANTILLA.items()
}


def leer_catalogo(datos: bytes, revision: Revision) -> Mapping[str, str] | None:
    """El tipo de cada nombre del «Catálogo B»: uno de los cuatro de la plantilla, o el de un tipo
    que agregó quien siembra (`TIPO_AGREGADO`). `None` si no se puede leer."""
    libro = Archivo(CATALOGOS, datos)
    filas = tabla([libro], tuple(_DEL_CATALOGO), _CATALOGO_B, CATALOGOS, revision)
    if filas is None:
        return None
    nombres = set()
    for fila in filas:
        leida = leer_fila(fila, _DEL_CATALOGO, _CATALOGO_B, revision)
        if "tipo" in leida:
            nombres.add(normalizar_texto(leida["tipo"]))
        if "definicion" in leida and leida["definicion"] is None:
            revision.aviso(_CATALOGO_B, "el tipo no tiene su definición", fila.numero)
    for nombre in TIPOS_DE_LA_PLANTILLA:
        if normalizar_texto(nombre) not in nombres:
            revision.problema(
                _CATALOGO_B,
                f"falta el tipo «{nombre}» de la plantilla; se pueden agregar tipos, no quitarlos "
                "ni cambiarles el nombre",
            )
    return dict.fromkeys(nombres, TIPO_AGREGADO) | dict(_DE_LA_PLANTILLA)


# --- el banco B -----------------------------------------------------------------------------------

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
_NUMERO_DE_FILA: Final = "tiene que ser un número de fila"
_TEXTO_O_CIFRA: Final = "tiene que ser un texto o una cifra"
#: El ejemplo de la plantilla (fila 12, hoja «APU 12») invita a confundir los dos números.
_LA_FILA_DE_EXCEL: Final = (
    "va el número de la fila de Excel en la hoja PRESUPUESTO, no el número de la partida"
)
_EN_OTRO_DATO: Final = (
    "su partida cambió, pero su descripción, su unidad, su rendimiento y sus insumos son los del "
    "libro sin errores. La descripción y la unidad se escriben en PRESUPUESTO (la unidad, también "
    "en la hoja de su APU); el rendimiento y los insumos, en la hoja de su APU"
)


@dataclass(frozen=True)
class Libro:
    """Un libro con errores sembrados: sus bytes, sus partidas por fila y sus errores."""

    id: str
    datos: bytes
    partidas: Mapping[int, PartidaVista]
    errores: tuple[ErrorSembrado, ...]


def leer_banco_b(
    datos: bytes,
    tipos: Mapping[str, str] | None,
    bases: Mapping[str, bytes],
    revision: Revision,
) -> tuple[Libro, ...]:
    """Los libros de `banco_B.zip` que se pueden leer, en el orden de su código, con los errores de
    la clave que cuadran. `tipos` es lo que devolvió `leer_catalogo` y `bases`, el libro sin errores
    del que salió cada uno, por su código."""
    archivos = leer_zip(datos, BANCO_B, revision)
    if archivos is None:
        return ()
    suyos = con_codigo(archivos, _CODIGO_B, revision)
    unicos = {id_: archivo for id_, archivo in suyos.items() if archivo is not None}
    que_no_se_repitan(unicos, revision)
    partidas = {id_: _partidas(id_, archivo, revision) for id_, archivo in unicos.items()}
    otros = [a for a in archivos if a.extension == ".xlsx" and a.codigo not in suyos]
    filas = filas_de_verdad(otros, _EJEMPLO_B, _CLAVE_B, BANCO_B, revision)
    if filas is None:
        return ()
    clave = _leer_la_clave(filas, tipos, revision)
    errores = _errores_de_la_clave(clave, partidas, revision)
    revision.problema_de(
        f"está en la clave y su archivo no está en {BANCO_B}", errores.keys() - suyos.keys()
    )
    _avisar_de_lo_que_cambio(clave, unicos, partidas, bases, revision)
    avisar_de_los_que_sobran(archivos, _CODIGO_B, "B-L1.xlsx", BANCO_B, revision)
    _avisar_de_las_cantidades(suyos, errores, filas, tipos, revision)
    return tuple(
        Libro(id_, unicos[id_].datos, las_suyas, tuple(errores.get(id_, ())))
        for id_, las_suyas in partidas.items()
        if las_suyas is not None
    )


def _partidas(id_: str, archivo: Archivo, revision: Revision) -> Mapping[int, PartidaVista] | None:
    """Las partidas del libro por su fila, como las lee el sistema; `None` si no puede."""
    try:
        return {p.fila: p for p in vista_de_bytes(archivo.datos, f"{id_}.xlsx", id_)}
    except ValueError:  # `BancoInvalido`: su mensaje cita lo que hay en el libro
        revision.problema(
            "",
            "no se puede leer; tiene que ser su libro base con los cambios, guardado en Excel "
            "como .xlsx",
            id_,
        )
        return None


def _leer_la_clave(
    filas: Iterable[Fila], tipos: Mapping[str, str] | None, revision: Revision
) -> dict[int, dict[str, Any]]:
    """Lo que se entiende de cada fila de la clave, por su número; sin las que no dicen su libro."""
    columnas = _columnas_b(tipos)
    leidas = {fila.numero: leer_fila(fila, columnas, _CLAVE_B, revision) for fila in filas}
    return {numero: leida for numero, leida in leidas.items() if "libro" in leida}


def _errores_de_la_clave(
    clave: Mapping[int, Mapping[str, Any]],
    partidas: Mapping[str, Mapping[int, PartidaVista] | None],
    revision: Revision,
) -> dict[str, list[ErrorSembrado]]:
    """Los errores de cada libro que nombra la clave: los que se entienden y cuadran con él."""
    errores: dict[str, list[ErrorSembrado]] = {}
    con_su_fila = []
    for numero, leida in clave.items():
        suyos = errores.setdefault(leida["libro"], [])
        error = _error_sembrado(leida, partidas.get(leida["libro"]), numero, revision)
        if error is not None:
            suyos.append(error)
            con_su_fila.append((numero, error))
    _que_no_choquen(con_su_fila, revision)
    return errores


def _columnas_b(tipos: Mapping[str, str] | None) -> Mapping[str, Columna]:
    def tipo(valor: object) -> str:
        nombre = normalizar_texto(valores.texto(valor))
        if tipos is not None and nombre not in tipos:
            raise ValueError
        return (tipos or _DE_LA_PLANTILLA).get(nombre, TIPO_AGREGADO)

    return {
        "libro": Columna(valores.codigo(_CODIGO_B), "tiene que ser un código como B-L1", VACIA),
        "fila_presupuesto": Columna(valores.entero, _NUMERO_DE_FILA, VACIA),
        "celdas": Columna(valores.texto, UN_TEXTO, VACIA),
        "tipo": Columna(tipo, f"no es uno de los de «{_CATALOGO_B}»", VACIA),
        "valor_original": Columna(valores.como_se_ve, _TEXTO_O_CIFRA),
        "valor_sembrado": Columna(valores.como_se_ve, _TEXTO_O_CIFRA),
        "par": Columna(valores.entero, _NUMERO_DE_FILA),
    }


def _error_sembrado(
    leida: Mapping[str, Any],
    partidas: Mapping[int, PartidaVista] | None,
    numero: int,
    revision: Revision,
) -> ErrorSembrado | None:
    """El error de la fila `numero` de la clave; `None` si algo no se entendió o no cuadra con las
    `partidas` de su libro (`None`, si el libro no se pudo leer)."""
    if partidas is None:
        return None
    celdas = _celdas(leida["celdas"]) if "celdas" in leida else ()
    problemas = [
        *_problemas_de_la_fila(leida.get("fila_presupuesto"), partidas, leida, celdas),
        *(_problemas_del_par(leida, partidas) if {"tipo", "par"} <= leida.keys() else ()),
    ]
    for problema in problemas:
        revision.problema(_CLAVE_B, problema, numero)
    if problemas or len(leida) < len(_EJEMPLO_B):
        return None
    original, sembrado = (leida[c] or "(vacío)" for c in ("valor_original", "valor_sembrado"))
    return ErrorSembrado(
        leida["libro"],
        leida["fila_presupuesto"],
        leida["tipo"],
        f"{original} -> {sembrado}",
        original,
        celdas,
        leida["par"],
    )


def _problemas_de_la_fila(
    suya: int | None,
    partidas: Mapping[int, PartidaVista],
    leida: Mapping[str, Any],
    celdas: Sequence[str],
) -> Iterator[str]:
    """Lo que no cuadra entre «fila_presupuesto» (`None`, no se entendió), «celdas» y el libro. En
    una duplicada las celdas pueden ser de cualquiera de las dos: la medición las cuenta igual."""
    if suya is not None and suya not in partidas:
        yield ("«fila_presupuesto» no es la fila de una partida de ese libro; " + _LA_FILA_DE_EXCEL)
    if "celdas" in leida and not celdas:
        yield "«celdas» no dice ninguna celda como APU-03!C8"
    de_quienes = _de_que_partidas(celdas, partidas)
    if suya in partidas and de_quienes and de_quienes.isdisjoint((suya, leida.get("par"))):
        yield "«celdas» son de otra partida que «fila_presupuesto»; " + _LA_FILA_DE_EXCEL


def _problemas_del_par(
    leida: Mapping[str, Any], partidas: Mapping[int, PartidaVista]
) -> Iterator[str]:
    """El par va en la duplicada y solo en ella, y es otra partida del libro."""
    par, duplicada = leida["par"], leida["tipo"] == TipoSentido.PARTIDA_DUPLICADA
    if duplicada and par is None:
        yield "«par» está vacía y la partida es una duplicada"
    elif not duplicada and par is not None:
        yield "«par» va solo en las partidas duplicadas"
    elif duplicada and (par not in partidas or par == leida.get("fila_presupuesto")):
        yield "«par» no es la fila de otra partida de ese libro; " + _LA_FILA_DE_EXCEL


def _que_no_choquen(errores: Iterable[tuple[int, ErrorSembrado]], revision: Revision) -> None:
    """Lo que no cuadra entre dos filas de la clave: una partida lleva un error, y una pareja
    duplicada se cuenta una vez."""
    juntos: dict[tuple[object, str], list[int]] = {}
    for numero, e in errores:
        juntos.setdefault(
            ((e.libro, e.fila), "son varios errores en la misma partida; va uno por partida"), []
        ).append(numero)
        if e.par is None:
            continue
        juntos.setdefault(
            ((e.libro, e.par), "son duplicadas con el mismo «par»; cada una va con el suyo"), []
        ).append(numero)
        juntos.setdefault(
            (
                (e.libro, frozenset((e.fila, e.par))),
                "son la misma pareja duplicada dicha dos veces; deje la fila de la partida que "
                "cambió",
            ),
            [],
        ).append(numero)
    dichas = set()
    for (_, texto), filas in sorted(juntos.items(), key=lambda x: x[1]):
        if len(filas) > 1 and tuple(filas) not in dichas:
            dichas.add(tuple(filas))
            revision.problema(lugar(_CLAVE_B, filas), texto)


def _avisar_de_lo_que_cambio(
    clave: Mapping[int, Mapping[str, Any]],
    libros: Mapping[str, Archivo],
    partidas: Mapping[str, Mapping[int, PartidaVista] | None],
    bases: Mapping[str, bytes],
    revision: Revision,
) -> None:
    """Las filas de la clave cuyo error no está en la partida que nombran, y cuántas partidas
    cambiaron sin que la clave las nombre."""
    for id_, las_suyas in partidas.items():
        if las_suyas is None:
            continue
        cambios = las_que_cambiaron(libros[id_].datos, las_suyas, bases.get(id_))
        if cambios is None:
            revision.aviso(
                "",
                "sin comparar con su libro base, que no está en la carpeta de --bases o no se "
                "puede leer",
                id_,
            )
            continue
        nombradas: set[int] = set()
        for numero in (n for n, leida in clave.items() if leida["libro"] == id_):
            suyas = las_suyas.keys() & {clave[numero].get(c) for c in ("fila_presupuesto", "par")}
            if suyas and (aviso := _por_que_no_esta(clave[numero], suyas, cambios)):
                revision.aviso(_CLAVE_B, aviso, numero)
            nombradas |= suyas
        if sin_nombrar := len(cambios.en_algo - nombradas):
            distintas = plural(
                sin_nombrar,
                "partida distinta de la del libro base no está",
                "partidas distintas de las del libro base no están",
            )
            revision.aviso("", f"{distintas} en la clave; si hay un error ahí, falta su fila", id_)


def _por_que_no_esta(leida: Mapping[str, Any], suyas: Set[int], cambios: Cambios) -> str | None:
    """Por qué el error de una fila de la clave no se puede ver en la partida que nombra, si no se
    puede. De una duplicada basta que se vea en una de las dos. Un tipo agregado puede ir en
    cualquier dato, como un precio; los de la plantilla, no."""
    if suyas.isdisjoint(cambios.en_algo):
        return (
            "su partida es igual a la del libro base; compruebe «fila_presupuesto»: "
            + _LA_FILA_DE_EXCEL
        )
    de_la_plantilla = leida.get("tipo", TIPO_AGREGADO) != TIPO_AGREGADO
    if de_la_plantilla and suyas.isdisjoint(cambios.en_sus_datos):
        return _EN_OTRO_DATO
    return None


#: Lo que pide la carta (protocolo, Anexo P.4).
_LIBROS_PEDIDOS, _ERRORES_PEDIDOS, _DE_CADA_TIPO = 7, 30, 6


def _avisar_de_las_cantidades(
    libros: Mapping[str, object],
    errores: Mapping[str, object],
    filas: Sequence[Fila],
    tipos: Mapping[str, str] | None,
    revision: Revision,
) -> None:
    """Lo que no llega a lo que pide la carta, sin decir en qué libro ni de qué tipo."""
    if len(libros) != _LIBROS_PEDIDOS:
        trae = plural(len(libros), "libro", "libros")
        revision.aviso(BANCO_B, f"trae {trae}; la carta pide {_LIBROS_PEDIDOS}")
    if sanos := len(libros.keys() - errores.keys()):
        trae = plural(sanos, "libro", "libros")
        revision.aviso(BANCO_B, f"trae {trae} sin ningún error en la clave")
    if len(filas) < _ERRORES_PEDIDOS:
        trae = plural(len(filas), "error", "errores")
        revision.aviso(_CLAVE_B, f"trae {trae}; la carta pide {_ERRORES_PEDIDOS} o más")
    de_cada = Counter(normalizar_texto(str(fila.valores.get("tipo"))) for fila in filas)
    if any(de_cada[nombre] < _DE_CADA_TIPO for nombre in tipos or ()):
        revision.aviso(
            _CLAVE_B,
            f"algún tipo del catálogo tiene menos de {_DE_CADA_TIPO} errores; la carta pide "
            f"{_DE_CADA_TIPO} o más de cada uno",
        )


# --- las celdas que nombra la clave B -------------------------------------------------------------

_ENTRE_CELDAS: Final = re.compile(r"[,;\n]|\sy\s", re.IGNORECASE)
_CELDA: Final = re.compile(
    r"(?:'?(?P<hoja>[^'!]+?)'?\s*!\s*)?\$?(?P<c1>[A-Z]{1,3})\$?(?P<f1>\d+)"
    r"(?:\s*:\s*\$?(?P<c2>[A-Z]{1,3})\$?(?P<f2>\d+))?"
)
#: Una hoja con número, como la de un APU: «APU 3», «APU03» y «APU-03» son la misma.
_HOJA_NUMERADA: Final = re.compile(r"([A-Z]+)[\s-]*0*(\d+)")
#: Los nombres de hoja que admite la clave del banco (`banco_sentido`).
_HOJA_QUE_VALE: Final = re.compile(r"[A-Z][A-Z0-9 -]*")
#: Hasta cuántas celdas se admite un rango: el de un APU entero cabe.
_CELDAS_DE_UN_RANGO: Final = 2000


def _celdas(escritas: str) -> tuple[str, ...]:
    """Las celdas que se entienden («APU-03!C8»), en su orden. La que no nombra su hoja sigue en la
    de la anterior."""
    celdas: list[str] = []
    hoja = None
    for pieza in _ENTRE_CELDAS.split(escritas):
        partes = _CELDA.fullmatch(pieza.strip().upper())
        if partes is None:
            continue
        hoja = _hoja(partes["hoja"]) if partes["hoja"] else hoja
        if hoja is not None:
            celdas += [f"{hoja}!{celda}" for celda in _del_rango(partes)]
    return tuple(celdas)


def _hoja(nombre: str) -> str | None:
    nombre = nombre.strip().upper()
    if partes := _HOJA_NUMERADA.fullmatch(nombre):
        return f"{partes[1]}-{int(partes[2]):02d}"
    return nombre if _HOJA_QUE_VALE.fullmatch(nombre) else None


def _del_rango(partes: re.Match[str]) -> list[str]:
    from openpyxl.utils.cell import column_index_from_string, get_column_letter

    columnas = sorted(column_index_from_string(partes[c] or partes["c1"]) for c in ("c1", "c2"))
    filas = sorted(int(partes[f] or partes["f1"]) for f in ("f1", "f2"))
    if (columnas[1] - columnas[0] + 1) * (filas[1] - filas[0] + 1) > _CELDAS_DE_UN_RANGO:
        return []
    return [
        f"{get_column_letter(c)}{f}"
        for f in range(filas[0], filas[1] + 1)
        for c in range(columnas[0], columnas[1] + 1)
    ]


def _de_que_partidas(celdas: Iterable[str], partidas: Mapping[int, PartidaVista]) -> set[int]:
    """Las filas de las partidas a las que pertenecen las celdas: las de su renglón en PRESUPUESTO y
    las de la hoja de su APU. Las demás hojas no dicen de quién son."""
    filas = set()
    for celda in celdas:
        hoja, _, donde = celda.partition("!")
        if hoja == "PRESUPUESTO":
            filas |= {int(donde.lstrip(ascii_uppercase))} & partidas.keys()
        else:
            filas |= {f for f, p in partidas.items() if p.hoja and _hoja(p.hoja) == hoja}
    return filas
