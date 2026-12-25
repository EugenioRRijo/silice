"""Recibe los bancos de evaluación y los deja como los sella el peldaño 3, sin mostrar su contenido.

Quien los arma entrega tres archivos (carta del 2026-12-12): `catalogos.xlsx`, `banco_A.zip` y
`banco_B.zip`, tal como se descargan, en una carpeta. Dos órdenes:

    uv run python -m scripts.medicion_ia.recibir_bancos comprobar --entrega <carpeta>
        --bases <los libros base>
    uv run python -m scripts.medicion_ia.recibir_bancos preparar --entrega <carpeta>
        --bases <los libros base> --carpeta <los bancos>
        --huella-catalogos <H> --huella-a <H> --huella-b <H>

`--bases` es la carpeta de los libros sin errores que se le dieron para sembrar (`BASE-L1.xlsx` es
el de `B-L1.xlsx`): con ellos se comprueba que la clave diga las partidas que cambiaron.

- `comprobar` dice todo lo que no cuadra, los avisos y las tres huellas SHA-256; no guarda nada.
- `preparar` exige además las huellas que llegaron por correo y deja en la carpeta los dos bancos
  (`cotizaciones`, `sentido`), la lista de huellas de cada uno y `entrega.json`: de qué entrega
  salieron. De los mismos tres archivos salen siempre los mismos bytes, así que repetir la orden no
  cambia nada.

Las dos arman los bancos en una carpeta temporal y hacen con ellos el ensayo del peldaño 3 (abrirlos
con sus comprobaciones y armar cada petición, sin enviar nada): lo que `comprobar` da por bueno se
puede sellar. Salen con 0 si está lista, con 2 si hay algo que corregir y con 3 si falla el
programa o se interrumpe; una falla se dice sin su mensaje, que puede citar lo que trae el banco.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
import warnings
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import asdict
from pathlib import Path
from typing import Final

from aplicacion.plural import plural
from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION
from asistente.sentido.preparacion import RevisionNegada
from scripts.destinos import DentroDelRepositorio, destino_fuera_del_repo
from scripts.medicion_ia.capa_gratuita import (
    CarpetaNoPermitida,
    carpeta_de_la_corrida,
    carpetas_de_onedrive,
)
from scripts.medicion_ia.entrega import (
    BANCO_A,
    BANCO_B,
    CATALOGOS,
    Cotizacion,
    Libro,
    Revision,
    contrastar,
    leer_banco_a,
    leer_banco_b,
    leer_catalogo,
)
from scripts.medicion_ia.llevado import Llevado
from scripts.medicion_ia.plan_oficial import plan_de_la_tanda
from scripts.medicion_ia.tanda import huellas_crudas, tanda_actual

__all__ = ["main"]

RAIZ: Final = Path(__file__).resolve().parents[2]
LOS_TRES: Final = (CATALOGOS, BANCO_A, BANCO_B)
#: De qué entrega salieron los bancos; es también la marca de la carpeta.
ENTREGA: Final = "entrega.json"
_HUELLA: Final = re.compile(r"[0-9a-f]{64}")
#: Cómo se llaman las carpetas donde se arman los bancos antes de pasar a su sitio, y a partir de
#: cuántos segundos una es de una orden que se cortó: ninguna tarda una hora.
_TALLER: Final = ".bancos-a-medias-"
_ABANDONADA: Final = 3600
#: Las comillas con que PowerShell cierra un texto; doblada, cada una es ella misma.
_COMILLA: Final = re.compile("(['‘’‚‛])")
#: Las carpetas que proponen las guías: la de los bancos y la de la corrida oficial.
_LOS_BANCOS: Final = r"C:\SiliceCorridas\bancos"
_LA_CORRIDA: Final = r"C:\SiliceCorridas\peldano-3"


# --- lo que llegó ---------------------------------------------------------------------------------


def _leer_los_tres(carpeta: Path, revision: Revision) -> dict[str, bytes]:
    """Los tres archivos, leídos una sola vez: lo que se revisa es lo que se firma."""
    datos = {}
    for nombre in LOS_TRES:
        if (carpeta / nombre).is_file():
            datos[nombre] = (carpeta / nombre).read_bytes()
        else:
            revision.problema(nombre, "no está en la carpeta de la entrega")
    return datos


def _leer_las_bases(carpeta: Path) -> dict[str, bytes]:
    """Los libros base, por el código del libro que sale de cada uno."""
    if not carpeta.is_dir():
        raise CarpetaNoPermitida(f"No existe la carpeta de los libros base «{carpeta}».")
    rutas = carpeta.glob("BASE-L*.xlsx")
    return {ruta.stem.upper().replace("BASE-", "B-"): ruta.read_bytes() for ruta in rutas}


def _exigir_las_del_correo(
    huellas: Mapping[str, str], del_correo: Mapping[str, str], revision: Revision
) -> None:
    """Que cada archivo tenga la huella que llegó por correo antes de abrir los bancos."""
    for nombre, huella in huellas.items():
        esperada = del_correo[nombre].strip().lower()
        if not _HUELLA.fullmatch(esperada):
            revision.problema(
                nombre, "la huella que escribió no está completa; son 64 letras y números"
            )
        elif esperada != huella:
            revision.problema(
                nombre,
                "su huella no es la del correo; se descargó mal o cambió después de sellarse. No "
                "siga y avise a Claude",
            )


def _revisar(
    datos: Mapping[str, bytes], bases: Mapping[str, bytes], revision: Revision
) -> tuple[tuple[Cotizacion, ...], tuple[Libro, ...]]:
    """Los dos bancos, con todo lo que no cuadra anotado de una vez."""
    cotizaciones = leer_banco_a(datos[BANCO_A], revision)
    for una in cotizaciones:
        contrastar(una, revision)
    tipos = leer_catalogo(datos[CATALOGOS], revision)
    return cotizaciones, leer_banco_b(datos[BANCO_B], tipos, bases, revision)


# --- lo que se escribe ----------------------------------------------------------------------------


def _escribir_json(ruta: Path, datos: object) -> None:
    ruta.write_bytes((json.dumps(datos, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def _escribir_banco_a(cotizaciones: Sequence[Cotizacion], carpeta: Path) -> None:
    carpeta.mkdir()
    indice = []
    for una in cotizaciones:
        entrada = {
            "id": una.id,
            "formato": una.formato.value,
            "archivo": una.archivo,
            "verdad": f"{una.id}.json",
        }
        (carpeta / una.archivo).write_bytes(una.datos)
        verdad = {"id": una.id, "lineas": una.verdad, "ilegibles": una.ilegibles}
        _escribir_json(carpeta / entrada["verdad"], verdad)
        indice.append(entrada)
    _escribir_json(
        carpeta / "indice.json",
        {
            "descripcion": "Banco de evaluación de cotizaciones",
            "banco": MARCA_DE_EVALUACION,
            "cotizaciones": indice,
        },
    )


def _escribir_banco_b(libros: Sequence[Libro], carpeta: Path) -> None:
    carpeta.mkdir()
    for libro in libros:
        (carpeta / f"{libro.id}.xlsx").write_bytes(libro.datos)
    errores = [asdict(error) for libro in libros for error in libro.errores]
    _escribir_json(carpeta / "clave.json", {"errores": errores})
    _escribir_json(
        carpeta / "indice.json",
        {
            "descripcion": "Banco de evaluación de sentido",
            "banco": MARCA_DE_EVALUACION,
            "libros": [{"id": libro.id} for libro in libros],
            "clave": "clave.json",
        },
    )


def _escribir_huellas(banco: Path, lista: Path) -> None:
    """La lista que pide `sellar`: `huella  archivo` por cada archivo del banco."""
    lineas = [f"{huella}  {nombre}\n" for nombre, huella in huellas_crudas(banco).items()]
    lista.write_bytes("".join(lineas).encode("utf-8"))


def _armar(
    cotizaciones: Sequence[Cotizacion],
    libros: Sequence[Libro],
    huellas: Mapping[str, str],
    carpeta: Path,
) -> None:
    """Los bancos de la entrega, escritos en `carpeta` (vacía)."""
    _escribir_banco_a(cotizaciones, carpeta / "cotizaciones")
    _escribir_banco_b(libros, carpeta / "sentido")
    for banco in ("cotizaciones", "sentido"):
        _escribir_huellas(carpeta / banco, carpeta / f"huellas-{banco}.txt")
    _escribir_json(carpeta / ENTREGA, {"archivos": huellas})


# --- el ensayo y el sitio -------------------------------------------------------------------------


def _ensayar(bancos: Path) -> tuple[int, int]:
    """Lo que hará el peldaño 3 con los bancos, sin enviar nada: abrirlos con sus comprobaciones y
    armar cada petición. Da cuántas cotizaciones y cuántos libros negaría el servicio."""
    plan = plan_de_la_tanda(tanda_actual(bancos / "cotizaciones", bancos / "sentido", "ensayo"))
    revisiones = plan.ronda(Llevado()).revisiones.items()
    libros = {libro for (libro, _), una in revisiones if isinstance(una, RevisionNegada)}
    return len({id_ for id_, _ in plan.a.negadas}), len(libros)


def _taller(destino: Path | None) -> tempfile.TemporaryDirectory[str]:
    """Una carpeta temporal; junto al `destino`, si lo hay, para que los bancos pasen a él de una
    vez: enteros o nada."""
    temporal = Path(tempfile.gettempdir())
    donde = temporal if destino is None else destino.parent
    donde.mkdir(parents=True, exist_ok=True)
    for carpeta in {temporal, donde}:
        _borrar_las_abandonadas(carpeta)
    return tempfile.TemporaryDirectory(prefix=_TALLER, dir=donde)


def _borrar_las_abandonadas(carpeta: Path) -> None:
    """Las que dejó una orden que se cortó de golpe tienen los bancos a la vista."""
    for resto in carpeta.glob(f"{_TALLER}*"):
        with suppress(OSError):  # la de otra orden, que acaba de terminar
            if time.time() - resto.stat().st_mtime > _ABANDONADA:
                shutil.rmtree(resto)


def _poner_en_su_sitio(armados: Path, destino: Path) -> str:
    """Los bancos `armados` pasan a `destino`, si no están ya. `CarpetaNoPermitida` si tiene otros:
    no se tocan."""
    if (destino / ENTREGA).is_file():
        if huellas_crudas(destino) == huellas_crudas(armados):
            return f"Los bancos ya estaban preparados en {destino}: no se cambió nada."
        raise CarpetaNoPermitida(
            f"Los bancos que hay en «{destino}» no son los de esta entrega, o algo cambió en ellos "
            "después de prepararlos. Elija otra carpeta, nueva o vacía, y avise a Claude."
        )
    if destino.exists():
        destino.rmdir()  # vacía: lo comprobó `carpeta_de_la_corrida`
    armados.rename(destino)
    return f"Los bancos quedaron en {destino}. Las tres huellas son las del correo."


# --- la línea de órdenes --------------------------------------------------------------------------


def _analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(
        prog="python -m scripts.medicion_ia.recibir_bancos",
        description="Recibe los bancos de evaluación sin mostrar su contenido.",
    )
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    comprobar = ordenes.add_parser("comprobar", help="dice lo que no cuadra; no guarda nada")
    preparar = ordenes.add_parser("preparar", help="deja los bancos listos para sellar")
    for orden in (comprobar, preparar):
        orden.add_argument("--entrega", type=Path, required=True)
        orden.add_argument("--bases", type=Path, required=True)
    preparar.add_argument("--carpeta", type=Path, required=True)
    for huella in ("--huella-catalogos", "--huella-a", "--huella-b"):
        preparar.add_argument(huella, required=True)
    return analizador


def main(
    argv: Sequence[str] | None = None,
    *,
    entorno: Mapping[str, str] | None = None,
    raiz_repo: Path = RAIZ,
) -> int:
    argumentos = _analizador().parse_args(argv)
    try:
        with _sin_avisos_ajenos():
            return _atender(argumentos, os.environ if entorno is None else entorno, raiz_repo)
    except (CarpetaNoPermitida, DentroDelRepositorio) as error:
        print(f"No se hizo nada. {error}")
        return 2
    except KeyboardInterrupt:  # su traza enseñaría también el error que se atendía
        print("Se interrumpió la orden. Repítala: da igual en qué punto se cortó.")
        return 3
    except Exception as error:  # noqa: BLE001 (lo que falle se dice sin su mensaje)
        print(_falla(error))
        return 3


@contextmanager
def _sin_avisos_ajenos() -> Iterator[None]:
    """openpyxl y pdfminer citan en sus avisos lo que leen: mientras se atiende la orden, callan."""
    antes = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            yield
    finally:
        logging.disable(antes)


def _falla(error: Exception) -> str:
    """Qué falló y en qué renglón de Sílice, sin el mensaje del error."""
    pasos = traceback.extract_tb(error.__traceback__)
    nuestros = [p for p in pasos if Path(p.filename).is_relative_to(RAIZ)]
    ultimo = [p for p in nuestros if "site-packages" not in p.filename][-1]
    return (
        f"El programa falló ({type(error).__name__}, en {Path(ultimo.filename).name}:"
        f"{ultimo.lineno}) y no guardó nada. Copie este mensaje y páselo a Claude."
    )


def _atender(argumentos: argparse.Namespace, entorno: Mapping[str, str], raiz_repo: Path) -> int:
    entrega = destino_fuera_del_repo(argumentos.entrega, raiz_repo)
    destino = _destino(argumentos, entorno, raiz_repo)
    bases = _leer_las_bases(argumentos.bases)
    revision = Revision()
    datos = _leer_los_tres(entrega, revision)
    huellas = {nombre: hashlib.sha256(d).hexdigest() for nombre, d in datos.items()}
    if destino is not None:
        del_correo = (argumentos.huella_catalogos, argumentos.huella_a, argumentos.huella_b)
        _exigir_las_del_correo(huellas, dict(zip(LOS_TRES, del_correo, strict=True)), revision)
    if revision.problemas:
        return _con_problemas(revision)
    cotizaciones, libros = _revisar(datos, bases, revision)
    if revision.problemas:
        return _con_problemas(revision)
    with _taller(destino) as taller:
        armados = Path(taller) / "bancos"
        armados.mkdir()
        _armar(cotizaciones, libros, huellas, armados)
        negadas = _ensayar(armados)
        if destino is None:
            print("La entrega está lista para preparar los bancos. No se guardó nada.\n")
        else:
            print(_poner_en_su_sitio(armados, destino) + "\n")
    _decir_lo_que_trae(cotizaciones, libros, negadas)
    _decir_avisos(revision)
    _decir_lo_que_sigue(huellas, destino)
    return 0


def _destino(
    argumentos: argparse.Namespace, entorno: Mapping[str, str], raiz_repo: Path
) -> Path | None:
    """Dónde quedan los bancos: fuera del repositorio y de la nube. `comprobar` no los guarda."""
    if argumentos.orden == "comprobar":
        return None
    return carpeta_de_la_corrida(
        argumentos.carpeta, ENTREGA, raiz_repo, nubes=carpetas_de_onedrive(entorno),
        ejemplo=_LOS_BANCOS,
    )  # fmt: skip


# --- lo que se dice -------------------------------------------------------------------------------


def _con_problemas(revision: Revision) -> int:
    print(
        f"La entrega no está lista. Hay {plural(len(revision.problemas), 'cosa', 'cosas')} que "
        "corregir:"
    )
    _decir(revision.problemas)
    _decir_avisos(revision)
    return 2


def _decir_avisos(revision: Revision) -> None:
    if revision.avisos:
        print(
            f"{plural(len(revision.avisos), 'aviso que no impide', 'avisos que no impiden')} "
            "preparar los bancos. Pida a quien los armó que mire lo que sigue y, si está bien así, "
            "que no cambie nada:"
        )
        _decir(revision.avisos)


def _decir(hallazgos: Sequence[str]) -> None:
    print("\n".join(f"- {hallazgo}" for hallazgo in hallazgos), end="\n\n")


def _decir_lo_que_trae(
    cotizaciones: Sequence[Cotizacion], libros: Sequence[Libro], negadas: tuple[int, int]
) -> None:
    legibles = sum(len(una.verdad) for una in cotizaciones)
    ilegibles = sum(una.ilegibles for una in cotizaciones)
    partidas = sum(len(libro.partidas) for libro in libros)
    errores = sum(len(libro.errores) for libro in libros)
    print(
        f"{BANCO_A}: {plural(len(cotizaciones), 'cotización', 'cotizaciones')}, con "
        f"{plural(legibles, 'línea que se lee', 'líneas que se leen')} y "
        f"{plural(ilegibles, 'ilegible', 'ilegibles')}.\n"
        f"{BANCO_B}: {plural(len(libros), 'libro', 'libros')}, con "
        f"{plural(partidas, 'partida', 'partidas')} y {plural(errores, 'error', 'errores')}."
    )
    if any(negadas):
        de_a = plural(negadas[0], "cotización", "cotizaciones")
        de_b = plural(negadas[1], "libro", "libros")
        print(
            f"Por sus límites, el sistema negaría {de_a} y {de_b} sin enviarlos a Google. Es parte "
            "de lo que se mide: no pida que los cambien."
        )
    print()


def _decir_lo_que_sigue(huellas: Mapping[str, str], destino: Path | None) -> None:
    if destino is None:
        print("Las huellas de los tres archivos, para compararlas con las del correo:")
        print("\n".join(f"{huella}  {nombre}" for nombre, huella in huellas.items()))
        return
    rutas = {
        "--carpeta": _LA_CORRIDA,
        "--banco-a": destino / "cotizaciones",
        "--banco-b": destino / "sentido",
        "--huellas-a": destino / "huellas-cotizaciones.txt",
        "--huellas-b": destino / "huellas-sentido.txt",
    }
    print("Para sellarlos, copie esta orden en una sola línea:\n")
    print(
        "uv run python -m scripts.medicion_ia.peldano_3 sellar "
        + " ".join(
            f"{opcion} '{_COMILLA.sub(r'\1\1', str(ruta))}'" for opcion, ruta in rutas.items()
        )
    )


if __name__ == "__main__":
    sys.exit(main())
