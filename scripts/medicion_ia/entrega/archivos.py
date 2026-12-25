"""Los archivos que trae un `.zip` de la entrega, reconocidos por el código de su nombre."""

from __future__ import annotations

import io
import re
import zipfile
import zlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Final

from aplicacion.plural import plural
from scripts.medicion_ia.entrega.revision import Revision, lugar

__all__ = [
    "BANCO_A",
    "BANCO_B",
    "CATALOGOS",
    "Archivo",
    "avisar_de_los_que_sobran",
    "con_codigo",
    "leer_zip",
    "que_no_se_repitan",
]

#: Los tres archivos de la entrega, con el nombre que les da la carta.
CATALOGOS: Final = "catalogos.xlsx"
BANCO_A: Final = "banco_A.zip"
BANCO_B: Final = "banco_B.zip"
#: Lo que puede ocupar un `.zip` descomprimido: 60 cotizaciones de 10 MB, con margen.
MAXIMO_DESCOMPRIMIDO: Final = 700 * 1024 * 1024
#: Los métodos que se expanden solo hasta donde se les pide: sin comprimir y el de Windows.
_METODOS: Final = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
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


def leer_zip(datos: bytes, nombre: str, revision: Revision) -> list[Archivo] | None:
    """Los archivos de un `.zip`, estén en la carpeta que estén; `None` si no se puede abrir. Sus
    rutas nunca se usan para escribir, y de cada uno se lee como mucho lo que dice que ocupa."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as comprimido:
            piezas = [i for i in comprimido.infolist() if not i.is_dir()]
            if sum(i.file_size for i in piezas) > MAXIMO_DESCOMPRIMIDO:
                revision.problema(nombre, "descomprimido pasa de lo que se admite; revise qué trae")
                return None
            if any(i.compress_type not in _METODOS for i in piezas):
                raise zipfile.BadZipFile("comprimido con otro método")
            rutas = {i: PurePosixPath(i.filename.replace("\\", "/")) for i in piezas}
            return [
                Archivo(ruta.name, _leer(comprimido, i))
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


def _leer(comprimido: zipfile.ZipFile, pieza: zipfile.ZipInfo) -> bytes:
    """El contenido de una pieza. `ZipFile.read` la expande entera antes de cortarla."""
    with comprimido.open(pieza) as abierta:
        return abierta.read(pieza.file_size)


def con_codigo(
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


def que_no_se_repitan(archivos: Mapping[str, Archivo], revision: Revision) -> None:
    """Dos códigos con el mismo archivo: a uno le falta el suyo."""
    de_cada_contenido: dict[bytes, list[str]] = {}
    for codigo, archivo in archivos.items():
        de_cada_contenido.setdefault(archivo.datos, []).append(codigo)
    for codigos in de_cada_contenido.values():
        if len(codigos) > 1:
            revision.problema(
                lugar("", codigos), "traen el mismo archivo; a uno de los códigos le falta el suyo"
            )


def avisar_de_los_que_sobran(
    archivos: Iterable[Archivo], patron: re.Pattern[str], como: str, de: str, revision: Revision
) -> None:
    """Cuántos archivos no son de ningún código ni el libro de la clave. No se nombran: el nombre
    puede decir lo que traen."""
    sin_codigo = [a for a in archivos if not patron.fullmatch(a.codigo)]
    hay_clave = any(a.extension == ".xlsx" for a in sin_codigo)
    if sobran := len(sin_codigo) - hay_clave:
        cuantos = plural(sobran, "archivo que no se usa", "archivos que no se usan")
        revision.aviso(
            de, f"trae {cuantos}, además de la clave; los que se usan se llaman como {como}"
        )
