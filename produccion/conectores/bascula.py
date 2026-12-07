"""Lector de reportes de bascula `.csv` y `.xlsx` (Tarea 4.6; RT-S4-5, RT-S4-6, RNF-25).

Codigo puro: recibe bytes y devuelve `LecturaBascula`; no toca la base, no usa el reloj (la fecha
de referencia la manda el cliente) y no conoce el catalogo de materiales. Por eso un pesaje cuyo
material no existe en el catalogo (`GRAVA9` del oraculo) o que necesita una densidad que no hay sale
aqui como LEIDO y la importacion (Tarea 4.7) lo manda a la bandeja con «material desconocido» o
«sin densidad».

Archivo y formato
-----------------
- La extension (`.csv` o `.xlsx`, sin distinguir mayusculas) decide el lector.
- CSV: UTF-8 con o sin BOM, o Latin-1 si no decodifica. El delimitador (`;`, `,` o tabulador) se
  detecta con `csv.Sniffer` sobre los primeros 4 KiB, con `;` si no se puede decidir.
- XLSX: `openpyxl.load_workbook(read_only=True, data_only=True)`, primera hoja (no la activa), y el
  libro siempre se cierra. Las filas se piden con tope: no se itera sin limite.
- Numeracion: la fila 1 del archivo es la primera fila; `fila` de cada pesaje es la del archivo. Las
  filas en blanco se saltan pero cuentan en la numeracion.
- Mas de `MAX_FILAS` filas de datos o de `MAX_COLUMNAS` columnas: `ReporteRechazado`. Del XLSX se
  leen `MAX_COLUMNAS + 1` columnas: lo que haya mas alla no se lee.

Unidad del peso (RT-S4-6)
-------------------------
Sale del parametro `unidad_peso` (`"kg"` o `"t"`; si se da, manda) o del encabezado de las
columnas de peso. Sin ninguna: `ReporteRechazado("Indique si los pesos están en kg o en t.")`.
Los pesos se devuelven siempre en toneladas (`kg / 1000`) y con `Decimal`.

Numeros de texto
----------------
`1.234,56` y `1,234.56` se leen exactos (el ultimo separador es el decimal si hay de los dos tipos).
Un solo tipo de separador repetido es de miles (`1.234.567`). Un solo separador con exactamente tres
cifras despues y de 1 a 3 cifras antes (sin empezar en 0) es AMBIGUO (`28,300`): no se adivina y la
fila es dudosa. Las celdas numericas nativas de XLSX no son ambiguas. No se admiten espacios
internos.

Orden de reglas por fila (la PRIMERA que salta es el unico motivo de un pesaje dudoso)
--------------------------------------------------------------------------------------
 1. «falta el ticket»                       ticket vacio.
 2. «ticket repetido en el archivo»         el primero se lee o se evalua; los demas son repetidos
                                            aunque el primero haya salido dudoso.
 3. «fecha ilegible»                        no es fecha (ISO `AAAA-MM-DD` o `DD/MM/AAAA`, con hora
                                            opcional, o celda de fecha nativa).
 4. «fecha futura»                          fecha > `fecha_referencia`.
 5. «falta el material»                     material vacio.
 6. «peso ilegible» / «número ambiguo»      primer peso con problema, en el orden bruto, tara, neto.
                                            Un peso vacio es ilegible, salvo el neto cuando existen
                                            bruto y tara (entonces se calcula).
 7. «peso negativo»                         bruto o tara negativos (o el neto sin bruto y tara).
 8. «tara mayor o igual que el bruto»       con bruto y tara; incluye el neto negativo coherente.
 9. «neto distinto de bruto − tara»         solo si el archivo trae neto; tolerancia
                                            `TOLERANCIA_NETO_T` (0: exacto). El signo es U+2212.
Si falta la columna `neto` (o su celda esta vacia) se calcula `bruto − tara` y no hay regla 9. Sin
columna `bruto` o `tara`, ese peso vale 0 y las reglas 8 y 9 no aplican.

Un pesaje bueno nunca es duplicado de otro del mismo archivo; el cruce con la base (reimportar) es
de la importacion, que usa `huella` y el ticket.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from itertools import islice
from pathlib import PurePath

import openpyxl

from produccion.conectores.detector_columnas import (
    CAMPOS,
    MapeoNecesario,
    faltantes,
    mejor_encabezado,
    unidad_de_los_pesos,
)
from produccion.fuentes import (
    FILAS_DE_ENCABEZADO,
    MAX_COLUMNAS,
    MAX_FILAS,
    TOLERANCIA_NETO_T,
)

__all__ = [
    "LecturaBascula",
    "PesajeDudoso",
    "PesajeLeido",
    "ReporteRechazado",
    "leer",
]

_MENSAJE_SIN_UNIDAD = "Indique si los pesos están en kg o en t."
_MOTIVO_NETO = "neto distinto de bruto − tara"
_MILES = Decimal(1000)
_PESO_MAXIMO = Decimal(10) ** 15  # cota de cordura del valor absoluto (kg o t)
_MAX_CIFRAS = 18


@dataclass(frozen=True, slots=True)
class PesajeLeido:
    fila: int
    ticket: str
    fecha: date
    placa: str
    cliente: str
    material: str
    bruto_t: Decimal
    tara_t: Decimal
    neto_t: Decimal


@dataclass(frozen=True, slots=True)
class PesajeDudoso:
    fila: int
    ticket: str
    fecha_texto: str
    placa: str
    material: str
    bruto_texto: str
    tara_texto: str
    neto_texto: str
    motivo: str


@dataclass(frozen=True, slots=True)
class LecturaBascula:
    huella: str
    pesajes: tuple[PesajeLeido, ...]
    dudosos: tuple[PesajeDudoso, ...]


class ReporteRechazado(ValueError):  # noqa: N818 (nombre fijado por el plan)
    """El archivo no se puede importar; el mensaje esta escrito para el usuario."""


class _NumeroIlegibleError(Exception):
    pass


class _NumeroAmbiguoError(Exception):
    pass


# --------------------------------------------------------------------------------------- celdas


def _vacia(celda: object) -> bool:
    return celda is None or (isinstance(celda, str) and not celda.strip())


def _texto(celda: object) -> str:
    """Texto de una celda tal como la ve el usuario (para la bandeja)."""
    if celda is None:
        return ""
    if isinstance(celda, datetime):
        return celda.isoformat(sep=" ")
    if isinstance(celda, date):
        return celda.isoformat()
    if isinstance(celda, float) and celda.is_integer():
        return str(int(celda))
    return str(celda).strip()


_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?")
_DIA_MES_ANIO = re.compile(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:\s.*)?")


def _fecha(celda: object) -> date | None:
    if isinstance(celda, datetime):
        return celda.date()
    if isinstance(celda, date):
        return celda
    if not isinstance(celda, str):
        return None
    texto = celda.strip()
    try:
        if coincide := _ISO.fullmatch(texto):
            return date(int(coincide[1]), int(coincide[2]), int(coincide[3]))
        if coincide := _DIA_MES_ANIO.fullmatch(texto):
            return date(int(coincide[3]), int(coincide[2]), int(coincide[1]))
    except ValueError:
        return None
    return None


def _grupos_de_miles(grupos: Sequence[str]) -> bool:
    primero, *resto = grupos
    return (
        primero.isdigit() and len(primero) <= 3 and all(g.isdigit() and len(g) == 3 for g in resto)
    )


def _valor_con_ambos_separadores(s: str) -> str:
    decimal = "." if s.rfind(".") > s.rfind(",") else ","
    miles = "," if decimal == "." else "."
    if s.count(decimal) != 1:
        raise _NumeroIlegibleError
    entero, fraccion = s.split(decimal)
    grupos = entero.split(miles)
    if not _grupos_de_miles(grupos):
        raise _NumeroIlegibleError
    return "".join(grupos) + "." + fraccion


def _valor_con_un_separador(s: str, separador: str) -> str:
    if s.count(separador) > 1:
        grupos = s.split(separador)
        if not _grupos_de_miles(grupos):
            raise _NumeroIlegibleError
        return "".join(grupos)
    entero, fraccion = s.split(separador)
    if len(fraccion) == 3 and 1 <= len(entero) <= 3 and not entero.startswith("0"):
        raise _NumeroAmbiguoError
    return entero + "." + fraccion


def _numero_de_texto(texto: str) -> Decimal:
    s = texto.strip()
    signo = ""
    if s[:1] in ("+", "-"):
        signo, s = s[0], s[1:]
    if not re.fullmatch(r"[0-9.,]+", s) or s[0] in ".," or s[-1] in ".,":
        raise _NumeroIlegibleError
    puntos, comas = s.count("."), s.count(",")
    if puntos and comas:
        valor = _valor_con_ambos_separadores(s)
    elif puntos or comas:
        valor = _valor_con_un_separador(s, "." if puntos else ",")
    else:
        valor = s
    if sum(c.isdigit() for c in valor) > _MAX_CIFRAS:
        raise _NumeroIlegibleError
    return Decimal(signo + valor)


def _numero(celda: object) -> Decimal:
    """Peso de una celda sin convertir de unidad; si no se puede, lanza un error de numero."""
    if isinstance(celda, bool):
        raise _NumeroIlegibleError
    if isinstance(celda, int):
        valor = Decimal(celda)
    elif isinstance(celda, float):
        if not math.isfinite(celda):
            raise _NumeroIlegibleError
        valor = Decimal(repr(celda))
    elif isinstance(celda, Decimal):
        valor = celda
    elif isinstance(celda, str):
        valor = _numero_de_texto(celda)
    else:
        raise _NumeroIlegibleError
    if not valor.is_finite() or abs(valor) >= _PESO_MAXIMO:
        raise _NumeroIlegibleError
    return valor


# ----------------------------------------------------------------------------------- archivos


def _acotada(fila: Sequence[object]) -> list[object]:
    """Fila sin celdas vacias al final; rechaza la que pasa de `MAX_COLUMNAS` columnas."""
    celdas = list(fila)
    while celdas and _vacia(celdas[-1]):
        celdas.pop()
    if len(celdas) > MAX_COLUMNAS:
        raise ReporteRechazado(
            f"El archivo tiene más de {MAX_COLUMNAS} columnas; deje solo las del reporte."
        )
    return celdas


def _delimitador(texto: str) -> str:
    muestra = texto[:4096]
    if len(texto) > 4096 and "\n" in muestra:
        muestra = muestra[: muestra.rfind("\n")]
    try:
        return csv.Sniffer().sniff(muestra, delimiters=";,\t").delimiter
    except csv.Error:
        return ";"


def _filas_de_csv(datos: bytes, tope: int) -> list[list[object]]:
    if datos.startswith(b"PK\x03\x04"):
        raise ReporteRechazado(
            "El archivo parece un libro de Excel; guárdelo con extensión .xlsx o expórtelo a CSV."
        )
    try:
        texto = datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = datos.decode("latin-1")
    lector = csv.reader(io.StringIO(texto, newline=""), delimiter=_delimitador(texto))
    try:
        return [_acotada(fila) for fila in islice(lector, tope)]
    except csv.Error as error:
        raise ReporteRechazado(
            "No se pudo leer el archivo CSV: tiene un formato inválido."
        ) from error


def _filas_de_xlsx(datos: bytes, tope: int) -> Iterator[list[object]]:
    """Primera hoja del libro, hasta `tope` filas; el libro se cierra al terminar o al fallar."""
    try:
        libro = openpyxl.load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
    except Exception as error:  # archivo ajeno: cualquier fallo del formato es un rechazo
        raise ReporteRechazado("El archivo no es un libro de Excel (.xlsx) válido.") from error
    try:
        if libro.worksheets:
            hoja = libro.worksheets[0]
            # Una columna más que el tope, para rechazar la fila que la usa; lo de más allá no
            # se lee (ninguna columna así puede asignarse a un campo) y una celda con solo
            # formato en XFD ya no cuesta 16.384 valores por fila (decisión (d), 2026-11-12)
            filas = hoja.iter_rows(max_col=MAX_COLUMNAS + 1, values_only=True)
            for fila in islice(filas, tope):
                yield _acotada(fila)
    except ReporteRechazado:
        raise
    except Exception as error:  # hoja corrupta
        raise ReporteRechazado("No se pudo leer la hoja del libro de Excel.") from error
    finally:
        libro.close()


# ------------------------------------------------------------------------------------- mapeo


def _validar_mapeo(mapeo: Mapping[str, int]) -> None:
    for campo, indice in mapeo.items():
        if campo not in CAMPOS:
            raise ReporteRechazado(
                f"Campo desconocido en el mapeo: «{campo}». Los campos son: {', '.join(CAMPOS)}."
            )
        if (
            isinstance(indice, bool)
            or not isinstance(indice, int)
            or not 0 <= indice < MAX_COLUMNAS
        ):
            raise ReporteRechazado(f"La columna indicada para «{campo}» no es válida.")


# --------------------------------------------------------------------------------------- filas


def _celda(fila: Sequence[object], columnas: Mapping[str, int], campo: str) -> object:
    indice = columnas.get(campo)
    if indice is None or indice >= len(fila):
        return None
    return fila[indice]


def _dudoso(numero_de_fila: int, textos: Mapping[str, str], motivo: str) -> PesajeDudoso:
    return PesajeDudoso(
        fila=numero_de_fila,
        ticket=textos["ticket"],
        fecha_texto=textos["fecha"],
        placa=textos["placa"],
        material=textos["material"],
        bruto_texto=textos["bruto"],
        tara_texto=textos["tara"],
        neto_texto=textos["neto"],
        motivo=motivo,
    )


def _motivo_de_fecha(fecha: date | None, fecha_referencia: date) -> str | None:
    if fecha is None:
        return "fecha ilegible"
    if fecha > fecha_referencia:
        return "fecha futura"
    return None


def _pesos_de_fila(
    fila: Sequence[object], columnas: Mapping[str, int], con_bruto_y_tara: bool
) -> dict[str, Decimal] | str:
    """Los pesos de las columnas presentes, o el motivo de duda de la primera que falla."""
    pesos: dict[str, Decimal] = {}
    for campo in ("bruto", "tara", "neto"):
        if campo not in columnas:
            continue
        celda = _celda(fila, columnas, campo)
        if _vacia(celda):
            if campo == "neto" and con_bruto_y_tara:
                continue
            return "peso ilegible"
        try:
            pesos[campo] = _numero(celda)
        except _NumeroAmbiguoError:
            return "número ambiguo"
        except _NumeroIlegibleError:
            return "peso ilegible"
    return pesos


def _motivo_de_pesos(
    bruto: Decimal, tara: Decimal, neto_archivo: Decimal | None, con_bruto_y_tara: bool
) -> str | None:
    if (
        bruto < 0
        or tara < 0
        or (not con_bruto_y_tara and neto_archivo is not None and neto_archivo < 0)
    ):
        return "peso negativo"
    if not con_bruto_y_tara:
        return None
    if tara >= bruto:
        return "tara mayor o igual que el bruto"
    if neto_archivo is not None and abs(neto_archivo - (bruto - tara)) > TOLERANCIA_NETO_T:
        return _MOTIVO_NETO
    return None


def _evaluar(
    fila: Sequence[object],
    columnas: Mapping[str, int],
    *,
    unidad: str,
    fecha_referencia: date,
    vistos: set[str],
    numero_de_fila: int,
) -> PesajeLeido | PesajeDudoso:
    """Aplica las reglas en el orden del docstring del modulo; la primera que salta decide."""
    textos = {campo: _texto(_celda(fila, columnas, campo)) for campo in CAMPOS}
    ticket = textos["ticket"]

    if not ticket:
        return _dudoso(numero_de_fila, textos, "falta el ticket")
    if ticket in vistos:
        return _dudoso(numero_de_fila, textos, "ticket repetido en el archivo")
    vistos.add(ticket)

    fecha = _fecha(_celda(fila, columnas, "fecha"))
    motivo = _motivo_de_fecha(fecha, fecha_referencia)
    if motivo is None and not textos["material"]:
        motivo = "falta el material"
    if motivo is not None or fecha is None:
        return _dudoso(numero_de_fila, textos, motivo or "fecha ilegible")

    con_bruto_y_tara = "bruto" in columnas and "tara" in columnas
    pesos = _pesos_de_fila(fila, columnas, con_bruto_y_tara)
    if isinstance(pesos, str):
        return _dudoso(numero_de_fila, textos, pesos)

    divisor = _MILES if unidad == "kg" else Decimal(1)
    bruto = pesos.get("bruto", Decimal(0)) / divisor
    tara = pesos.get("tara", Decimal(0)) / divisor
    neto_archivo = pesos["neto"] / divisor if "neto" in pesos else None

    motivo = _motivo_de_pesos(bruto, tara, neto_archivo, con_bruto_y_tara)
    if motivo is not None:
        return _dudoso(numero_de_fila, textos, motivo)
    neto = neto_archivo if neto_archivo is not None else bruto - tara
    return PesajeLeido(
        fila=numero_de_fila,
        ticket=ticket,
        fecha=fecha,
        placa=textos["placa"],
        cliente=textos["cliente"],
        material=textos["material"],
        bruto_t=bruto,
        tara_t=tara,
        neto_t=neto,
    )


# ----------------------------------------------------------------------------------------- API


def _validar_argumentos(
    nombre: str, unidad_peso: str | None, mapeo: Mapping[str, int] | None
) -> str:
    """La extension del archivo, tras rechazar lo que ya no depende de su contenido."""
    extension = PurePath(nombre).suffix.lower()
    if extension not in (".csv", ".xlsx"):
        raise ReporteRechazado("El archivo debe ser .csv o .xlsx.")
    if unidad_peso is not None and unidad_peso not in ("kg", "t"):
        raise ReporteRechazado(_MENSAJE_SIN_UNIDAD)
    if mapeo is not None:
        _validar_mapeo(mapeo)
    return extension


def _evaluar_filas(
    filas: Sequence[Sequence[object]],
    desde: int,
    columnas: Mapping[str, int],
    *,
    unidad: str,
    fecha_referencia: date,
) -> tuple[tuple[PesajeLeido, ...], tuple[PesajeDudoso, ...]]:
    pesajes: list[PesajeLeido] = []
    dudosos: list[PesajeDudoso] = []
    vistos: set[str] = set()
    for indice in range(desde, len(filas)):
        fila = filas[indice]
        if all(_vacia(c) for c in fila):
            continue
        resultado = _evaluar(
            fila,
            columnas,
            unidad=unidad,
            fecha_referencia=fecha_referencia,
            vistos=vistos,
            numero_de_fila=indice + 1,
        )
        if isinstance(resultado, PesajeLeido):
            pesajes.append(resultado)
        else:
            dudosos.append(resultado)
    return tuple(pesajes), tuple(dudosos)


def leer(
    datos: bytes,
    nombre: str,
    *,
    fecha_referencia: date,
    unidad_peso: str | None = None,
    mapeo: Mapping[str, int] | None = None,
) -> LecturaBascula:
    """Lee un reporte de bascula; ver el docstring del modulo para formato, unidad y reglas.

    `mapeo` (campo -> indice 0-based) manda sobre la deteccion campo por campo; lo que no mapea se
    sigue detectando. Si faltan columnas indispensables se propaga `MapeoNecesario` (no es rechazo:
    es la peticion de un mapeo). Todo lo demas que impide importar es `ReporteRechazado`.
    """
    extension = _validar_argumentos(nombre, unidad_peso, mapeo)

    huella = hashlib.sha256(datos).hexdigest()
    tope = (
        FILAS_DE_ENCABEZADO + MAX_FILAS + 1
    )  # lo justo para saber si hay una fila de datos de mas
    filas = _filas_de_csv(datos, tope) if extension == ".csv" else list(_filas_de_xlsx(datos, tope))
    if all(not any(not _vacia(c) for c in fila) for fila in filas):
        raise ReporteRechazado("El archivo no tiene filas.")

    fila_encabezado, detectadas = mejor_encabezado(filas)
    if len(filas) - fila_encabezado - 1 > MAX_FILAS:
        raise ReporteRechazado(
            f"El archivo tiene más de {MAX_FILAS} filas de datos; divídalo en reportes menores."
        )
    columnas = {**detectadas, **(mapeo or {})}
    faltan = faltantes(columnas)
    if faltan:
        raise MapeoNecesario(faltan)

    unidad = unidad_peso or unidad_de_los_pesos(filas[fila_encabezado], columnas)
    if unidad is None:
        raise ReporteRechazado(_MENSAJE_SIN_UNIDAD)

    pesajes, dudosos = _evaluar_filas(
        filas, fila_encabezado + 1, columnas, unidad=unidad, fecha_referencia=fecha_referencia
    )
    return LecturaBascula(huella=huella, pesajes=pesajes, dudosos=dudosos)
