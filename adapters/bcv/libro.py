"""Abre un libro del BCV (.xls con xlrd, .xlsx con openpyxl; ambos importados en la función) y lo
entrega como cuadrícula neutra. Un número que llega como float se lleva a Decimal con repr y se
declara en `Libro.avisos` (S1 §7.2); uno no finito (infinito o NaN, p. ej. una celda `1e999`) llega
como texto, para que los lectores lo rechacen como cifra no numérica."""

from __future__ import annotations

import hashlib
import io
import math
import re
import zipfile
import zlib
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from adapters.bcv.informe import FormatoNoReconocido

Celda = str | Decimal | date | None
LIMITE_BYTES = 20 * 1024 * 1024
FIRMA_OLE2 = bytes.fromhex("D0CF11E0A1B11AE1")
FIRMA_ZIP = b"PK\x03\x04"
MAX_ENTRADAS = 5000
MAX_DESCOMPRIMIDO = 60 * 1024 * 1024
MAX_PIEZA = 30 * 1024 * 1024
MAX_RAZON = 200
MAX_CELDAS_XLS = 2_000_000  # filas x columnas declaradas por hoja de un .xls
MAX_CELDAS_TOTAL = 20_000_000  # celdas leidas entre TODAS las hojas (xls: declaradas; xlsx: vistas)
MAX_NOMBRES_AJENOS = 10  # nombres de hojas ignoradas que el aviso enumera (el resto se cuenta)
MAX_LARGO_NOMBRE = 40
# Hojas del libro: una por dia en la tasa (un trimestre trae hasta 92) y una en el INPC. Solo se
# leen las necesarias (nombre DDMMAAAA o la hoja del INPC); el tope se mide sobre las LEIDAS y,
# aparte, el total declarado se acota para no recorrer los indices de un libro hostil.
MAX_HOJAS_LEIDAS = 100
MAX_HOJAS_DECLARADAS = 256
_HOJA_DE_FECHA = re.compile(r"\d{8}")


def miles(n: int) -> str:
    """Entero con punto de miles (2.000.000). Copia de `aplicacion.cifras.entero_con_miles`, que un
    adaptador no puede importar; `tests/unit/test_paridad_adaptadores.py` vigila que no se aparte.
    """
    return f"{n:,}".replace(",", ".")


def _es_necesaria(nombre: str, hoja_inpc: str) -> bool:
    limpio = nombre.strip()
    return bool(_HOJA_DE_FECHA.fullmatch(limpio)) or limpio.casefold() == hoja_inpc


def _elegir_hojas(nombres: list[str], archivo: str) -> tuple[list[int], tuple[str, ...]]:
    """Indices de las hojas necesarias y avisos; decide sin abrir ninguna hoja."""
    if len(nombres) > MAX_HOJAS_DECLARADAS:
        raise FormatoNoReconocido(
            f"{archivo}: tiene {len(nombres)} hojas; supera el maximo de {MAX_HOJAS_DECLARADAS}"
        )
    from adapters.bcv.formatos import cargar_formatos

    hoja_inpc = cargar_formatos().inpc.hoja.strip().casefold()
    elegidas = [i for i, n in enumerate(nombres) if _es_necesaria(n, hoja_inpc)]
    if not elegidas:
        raise FormatoNoReconocido(
            f"{archivo}: ninguna hoja necesaria (las de fecha DDMMAAAA de la tasa o la del INPC) "
            f"entre sus {len(nombres)} hojas"
        )
    if len(elegidas) > MAX_HOJAS_LEIDAS:
        raise FormatoNoReconocido(
            f"{archivo}: tiene {len(elegidas)} hojas necesarias; supera el maximo de "
            f"{MAX_HOJAS_LEIDAS}"
        )
    usadas = set(elegidas)
    return elegidas, _aviso_de_ajenas([n for i, n in enumerate(nombres) if i not in usadas])


def _nombre_para_aviso(nombre: str) -> str:
    """El nombre de una hoja ajena como se muestra: viene del libro (no es de fiar), asi que sin
    caracteres de control y acotado."""
    limpio = "".join(c for c in nombre if c.isprintable()).strip()
    return limpio[:MAX_LARGO_NOMBRE] + ("..." if len(limpio) > MAX_LARGO_NOMBRE else "")


def _aviso_de_ajenas(ajenas: list[str]) -> tuple[str, ...]:
    """«hojas ajenas no leidas: N (a, b, ...)»: cuales se ignoraron, hasta `MAX_NOMBRES_AJENOS`."""
    if not ajenas:
        return ()
    nombres = ", ".join(_nombre_para_aviso(n) for n in ajenas[:MAX_NOMBRES_AJENOS])
    resto = len(ajenas) - MAX_NOMBRES_AJENOS
    cola = f" y {resto} mas" if resto > 0 else ""
    return (f"hojas ajenas no leidas: {len(ajenas)} ({nombres}{cola})",)


def _demasiadas_celdas(archivo: str) -> FormatoNoReconocido:
    return FormatoNoReconocido(
        f"{archivo}: supera el maximo de {MAX_CELDAS_TOTAL} celdas leidas entre todas las hojas"
    )


def _abrir_zip(contenido: bytes, nombre: str) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(io.BytesIO(contenido))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, OSError, EOFError) as exc:
        raise FormatoNoReconocido(
            f"{nombre}: no es un libro .xlsx valido (esta danado o no es de Excel)"
        ) from exc


def _verificar_pieza(e: zipfile.ZipInfo, nombre: str) -> None:
    """Una pieza: compresion anomala primero, tamano propio despues."""
    if e.file_size and (e.compress_size == 0 or e.file_size > MAX_RAZON * e.compress_size):
        raise FormatoNoReconocido(
            f"{nombre}: la pieza {e.filename} tiene compresion anomala (mas de {MAX_RAZON} a 1)"
        )
    if e.file_size > MAX_PIEZA:
        raise FormatoNoReconocido(
            f"{nombre}: la pieza {e.filename} supera el limite de {MAX_PIEZA // 2**20} MB"
        )


def _verificar_tamanos(entradas: list[zipfile.ZipInfo], nombre: str) -> None:
    """Cuantas piezas, cada pieza y, al final, los totales descomprimido y de razon global."""
    if len(entradas) > MAX_ENTRADAS:
        raise FormatoNoReconocido(
            f"{nombre}: tiene {len(entradas)} piezas internas; supera el maximo de {MAX_ENTRADAS}"
        )
    for e in entradas:
        _verificar_pieza(e, nombre)
    total = sum(e.file_size for e in entradas)
    comprimido = sum(e.compress_size for e in entradas)
    if total > MAX_DESCOMPRIMIDO:
        raise FormatoNoReconocido(
            f"{nombre}: tamano descomprimido supera el limite de {MAX_DESCOMPRIMIDO // 2**20} MB"
        )
    if total and (comprimido == 0 or total > MAX_RAZON * comprimido):
        raise FormatoNoReconocido(f"{nombre}: razon de compresion global anomala")


def _verificar_estructura(entradas: list[zipfile.ZipInfo], nombre: str) -> None:
    """Sin macros (vbaProject.bin en cualquier ruta) y con el workbook de un libro de Excel."""
    nombres = {e.filename.replace("\\", "/") for e in entradas}
    if any(n.rsplit("/", 1)[-1].lower() == "vbaproject.bin" for n in nombres):
        raise FormatoNoReconocido(f"{nombre}: contiene macros (vbaProject.bin)")
    if "xl/workbook.xml" not in nombres:
        raise FormatoNoReconocido(f"{nombre}: no tiene la estructura de un libro de Excel")


def _verificar_integridad(zf: zipfile.ZipFile, nombre: str) -> None:
    try:
        fallo = zf.testzip()
        if fallo:
            raise FormatoNoReconocido(f"{nombre}: archivo corrupto en la pieza {fallo}")
    except (zlib.error, zipfile.BadZipFile, RuntimeError, ValueError) as exc:
        raise FormatoNoReconocido(f"{nombre}: error de descompresion ({exc})") from exc


def _verificar_xlsx_seguro(contenido: bytes, nombre: str) -> None:
    """Verifica que el contenedor sea un ZIP válido y seguro antes de pasarlo a openpyxl (SEG-2).
    Protege contra zip corrupto, zip bombs, compresión anómala y macros. El orden de las
    comprobaciones es el de la guardia: el primer rechazo manda."""
    with _abrir_zip(contenido, nombre) as zf:
        entradas = zf.infolist()
        _verificar_tamanos(entradas, nombre)
        _verificar_estructura(entradas, nombre)
        _verificar_integridad(zf, nombre)


@dataclass(frozen=True, slots=True)
class Hoja:
    nombre: str
    filas: tuple[tuple[Celda, ...], ...]


@dataclass(frozen=True, slots=True)
class Libro:
    archivo: str
    huella: str
    hojas: tuple[Hoja, ...]
    avisos: tuple[str, ...] = ()


def abrir_libro(ruta: Path) -> Libro:
    tamano = ruta.stat().st_size
    if tamano > LIMITE_BYTES:
        raise FormatoNoReconocido(f"{ruta.name}: pesa {tamano / 2**20:.1f} MB; el limite es 20 MB")
    contenido = ruta.read_bytes()
    sufijo = ruta.suffix.lower()
    if sufijo == ".xls":
        if not contenido.startswith(FIRMA_OLE2):
            extra = " (es un .xlsx renombrado)" if contenido.startswith(FIRMA_ZIP) else ""
            raise FormatoNoReconocido(
                f"{ruta.name}: la extension .xls no coincide con el contenido{extra}"
            )
        hojas, floats, avisos_hojas = _xls(contenido, ruta.name)
    elif sufijo == ".xlsx":
        if not contenido.startswith(FIRMA_ZIP):
            raise FormatoNoReconocido(
                f"{ruta.name}: la extension .xlsx no coincide con el contenido"
            )
        _verificar_xlsx_seguro(contenido, ruta.name)
        hojas, floats, avisos_hojas = _xlsx(ruta)
    else:
        raise FormatoNoReconocido(f"{ruta.name}: se leen .xls y .xlsx")
    avisos = (
        *avisos_hojas,
        *(
            # E2E-3: dicho para quien carga el libro; el «cómo» (float de Excel llevado a Decimal
            # con repr, sin redondear) queda en este comentario y no en el aviso.
            (
                miles(floats)
                + (" cifra del libro se leyó" if floats == 1 else " cifras del libro se leyeron")
                + " con todos los decimales que guarda Excel.",
            )
            if floats
            else ()
        ),
    )
    return Libro(ruta.name, hashlib.sha256(contenido).hexdigest(), hojas, avisos)


def _celda_xls(xlrd, celda, datemode: int) -> tuple[Celda, bool]:
    """(valor, vino_de_un_float) de una celda de xlrd."""
    if celda.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
        return None, False
    if celda.ctype == xlrd.XL_CELL_TEXT:
        return celda.value.strip() or None, False
    if celda.ctype == xlrd.XL_CELL_NUMBER and math.isfinite(celda.value):
        return Decimal(repr(celda.value)), True
    if celda.ctype == xlrd.XL_CELL_DATE:
        return xlrd.xldate_as_datetime(celda.value, datemode).date(), False
    return str(celda.value), False


def _filas_xls(xlrd, libro, hoja) -> tuple[tuple[tuple[Celda, ...], ...], int]:
    """Las filas de una hoja de xlrd y cuantas celdas eran float."""
    floats = 0
    filas = []
    for r in range(hoja.nrows):
        fila: list[Celda] = []
        for c in range(hoja.ncols):
            valor, era_float = _celda_xls(xlrd, hoja.cell(r, c), libro.datemode)
            floats += era_float
            fila.append(valor)
        filas.append(tuple(fila))
    return tuple(filas), floats


def _acotar_hoja_xls(hoja, nombre: str, declaradas: int) -> int:
    """Rechaza una hoja que declara demasiadas celdas (sola o sumada); devuelve lo declarado."""
    if hoja.nrows * hoja.ncols > MAX_CELDAS_XLS:
        raise FormatoNoReconocido(
            f"{nombre}: la hoja {hoja.name!r} declara {hoja.nrows} filas x {hoja.ncols} "
            f"columnas; supera el maximo de {MAX_CELDAS_XLS} celdas"
        )
    declaradas += hoja.nrows * hoja.ncols
    if declaradas > MAX_CELDAS_TOTAL:
        raise _demasiadas_celdas(nombre)
    return declaradas


def _xls(contenido: bytes, nombre: str) -> tuple[tuple[Hoja, ...], int, tuple[str, ...]]:
    import xlrd  # extra `bcv` (RV‑24), importación diferida

    try:
        libro = xlrd.open_workbook(file_contents=contenido, on_demand=True)
    except Exception as error:  # xlrd lanza varias clases ante un archivo dañado
        raise FormatoNoReconocido(f"{nombre}: no se pudo abrir ({error})") from None
    try:
        elegidas, avisos_hojas = _elegir_hojas(list(libro.sheet_names()), nombre)
        floats, hojas, declaradas = 0, [], 0
        for indice in elegidas:
            hoja = libro.sheet_by_index(indice)
            declaradas = _acotar_hoja_xls(hoja, nombre, declaradas)
            filas, de_float = _filas_xls(xlrd, libro, hoja)
            floats += de_float
            hojas.append(Hoja(hoja.name, filas))
            libro.unload_sheet(indice)
    finally:
        libro.release_resources()
    return tuple(hojas), floats, avisos_hojas


def _xlsx(ruta: Path) -> tuple[tuple[Hoja, ...], int, tuple[str, ...]]:
    import openpyxl

    try:
        libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception as error:
        raise FormatoNoReconocido(f"{ruta.name}: no se pudo abrir ({error})") from error
    floats, hojas, vistas = 0, [], 0
    try:
        elegidas, avisos_hojas = _elegir_hojas(list(libro.sheetnames), ruta.name)
        for indice in elegidas:
            hoja = libro[libro.sheetnames[indice]]
            filas = []
            for valores in hoja.iter_rows(values_only=True):
                vistas += len(valores)
                if vistas > MAX_CELDAS_TOTAL:  # se corta al pasarse, no al terminar de leer
                    raise _demasiadas_celdas(ruta.name)
                fila: list[Celda] = []
                for v in valores:
                    if isinstance(v, float) and math.isfinite(v):
                        floats += 1
                        fila.append(Decimal(repr(v)))
                    elif isinstance(v, int) and not isinstance(v, bool):
                        fila.append(Decimal(v))
                    elif isinstance(v, datetime):
                        fila.append(v.date())
                    elif isinstance(v, str):
                        fila.append(v.strip() or None)
                    else:
                        fila.append(None if v is None else str(v))
                filas.append(tuple(fila))
            hojas.append(Hoja(hoja.title, tuple(filas)))
    finally:
        libro.close()
    return tuple(hojas), floats, avisos_hojas
