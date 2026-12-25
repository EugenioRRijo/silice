"""Recibe los bancos de evaluación y los deja como los sella el peldaño 3, sin mostrar su contenido.

Quien los arma entrega tres archivos (carta del 2026-12-12): `catalogos.xlsx`, `banco_A.zip` y
`banco_B.zip`, tal como se descargan, en una carpeta. Dos órdenes:

    uv run python -m scripts.medicion_ia.recibir_bancos comprobar --entrega <carpeta>
    uv run python -m scripts.medicion_ia.recibir_bancos preparar --entrega <carpeta>
        --carpeta <los bancos> --huella-catalogos <H> --huella-a <H> --huella-b <H>

- `comprobar` dice todo lo que no cuadra y las tres huellas SHA-256; no escribe nada.
- `preparar` exige además las huellas que llegaron por correo y escribe en la carpeta los dos bancos
  (`cotizaciones`, `sentido`), la lista de huellas de cada uno y `entrega.json`: de qué entrega
  salieron. De los mismos tres archivos salen siempre los mismos bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Final

from aplicacion.plural import plural
from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION
from scripts.medicion_ia.entrega import (
    BANCO_A,
    BANCO_B,
    CATALOGOS,
    Cotizacion,
    Libro,
    Revision,
    leer_banco_a,
    leer_banco_b,
    leer_catalogo,
)
from scripts.medicion_ia.tanda import huellas_crudas

__all__ = ["main"]

RAIZ: Final = Path(__file__).resolve().parents[2]
LOS_TRES: Final = (CATALOGOS, BANCO_A, BANCO_B)
#: De qué entrega salieron los bancos; es también la marca de la carpeta.
ENTREGA: Final = "entrega.json"
_HUELLA: Final = re.compile(r"[0-9a-f]{64}")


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
    datos: Mapping[str, bytes], revision: Revision
) -> tuple[tuple[Cotizacion, ...], tuple[Libro, ...]]:
    """Los dos bancos, con todo lo que no cuadra anotado de una vez."""
    cotizaciones = leer_banco_a(datos[BANCO_A], revision)
    tipos = leer_catalogo(datos[CATALOGOS], revision)
    return cotizaciones, leer_banco_b(datos[BANCO_B], tipos, revision)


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


# --- la línea de órdenes --------------------------------------------------------------------------


def _analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(
        prog="python -m scripts.medicion_ia.recibir_bancos",
        description="Recibe los bancos de evaluación sin mostrar su contenido.",
    )
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    comprobar = ordenes.add_parser("comprobar", help="dice lo que no cuadra; no escribe nada")
    preparar = ordenes.add_parser("preparar", help="deja los bancos listos para sellar")
    for orden in (comprobar, preparar):
        orden.add_argument("--entrega", type=Path, required=True)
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
    revision = Revision()
    datos = _leer_los_tres(argumentos.entrega, revision)
    huellas = {n: hashlib.sha256(d).hexdigest() for n, d in datos.items()}
    if argumentos.orden == "preparar":
        del_correo = (argumentos.huella_catalogos, argumentos.huella_a, argumentos.huella_b)
        _exigir_las_del_correo(huellas, dict(zip(LOS_TRES, del_correo, strict=True)), revision)
    if revision.problemas:
        return _con_problemas(revision)
    cotizaciones, libros = _revisar(datos, revision)
    if revision.problemas:
        return _con_problemas(revision)
    if argumentos.orden == "comprobar":
        with tempfile.TemporaryDirectory() as temporal:
            _armar(cotizaciones, libros, huellas, Path(temporal))
    else:
        argumentos.carpeta.mkdir()
        _armar(cotizaciones, libros, huellas, argumentos.carpeta)
    _decir_avisos(revision)
    print("\n".join(f"{huella}  {nombre}" for nombre, huella in huellas.items()))
    return 0


def _con_problemas(revision: Revision) -> int:
    print(f"La entrega no está lista. {_cosas(len(revision.problemas))} que corregir:")
    _decir(revision.problemas)
    _decir_avisos(revision)
    return 2


def _cosas(n: int) -> str:
    return f"Hay {plural(n, 'cosa', 'cosas')}"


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


if __name__ == "__main__":
    sys.exit(main())
