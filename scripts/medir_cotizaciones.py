"""Mide un extractor de cotizaciones sobre el banco ficticio de la capacidad A (C3, tarjeta E0-03).

Herramienta LOCAL de la Etapa 0: lee el índice del banco
(`scripts/medicion_ia/banco_cotizaciones.py`), pasa cada cotización por el extractor, la compara
con su verdad (`exactitud_por_campo`, con las líneas emparejadas por insumo normalizado), guarda
un JSON fuera del repositorio e imprime el resumen con coma decimal (compatible con cp1252).

**No llama a ninguna IA.** El único extractor de hoy es «reglas», la línea base
(`scripts/medicion_ia/linea_base_cotizaciones.py`). `--extractor` deja el lugar para el extractor
con IA de la capacidad A cuando se autorice el gasto (D3): se registra en `EXTRACTORES`, con la
misma interfaz (`scripts.medicion_ia.Extractor`).

La exactitud se da dos veces: sobre todo el banco (un PDF o una imagen que el extractor no lee
cuenta como fallo en todos sus campos) y solo sobre las cotizaciones en texto. Con el banco de
desarrollo es una referencia, no la cifra de la tesis (protocolo E0-02).

    uv run python scripts/medir_cotizaciones.py --banco tests/fixtures/cotizaciones \\
        --salida D:/medicion --extractor reglas
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from asistente.experimento.metricas import wilson  # noqa: E402
from scripts.medicion_ia import DestinoInvalido, Extractor, destino_seguro  # noqa: E402
from scripts.medicion_ia.banco_cotizaciones import (  # noqa: E402
    FORMATOS,
    VerdadInvalida,
    validar_linea_verdad,
)
from scripts.medicion_ia.linea_base_cotizaciones import (  # noqa: E402
    CAMPOS,
    ExtractorPorReglas,
    exactitud_por_campo,
    lineas_sobrantes,
)
from scripts.medir_auditoria_libro import (  # noqa: E402
    intervalo_wilson,
    porcentaje_de,
)

#: Los extractores que se pueden medir, por nombre: cada uno cumple `Extractor`. Ninguno llama a
#: un modelo de lenguaje; el de IA de la capacidad A se registra aquí cuando se autorice (D3).
EXTRACTORES: dict[str, Callable[[], Extractor]] = {"reglas": ExtractorPorReglas}

_LINEA_BASE = RAIZ / "scripts" / "medicion_ia" / "linea_base_cotizaciones.py"
_NOMBRE_FORMATO = {"texto": "texto", "pdf": "PDF", "png": "imagen"}
_CLAVES_INDICE = ("id", "formato", "archivo", "verdad")


class BancoInvalido(ValueError):  # noqa: N818 (nombre de dominio)
    """El banco no tiene la forma que se mide: falta el índice o una verdad, o una verdad está mal
    formada. Se detecta al cargar, antes de medir y de escribir nada."""


# --- la entrada: el banco se valida una vez, al cargarlo -----------------------------------------


@dataclass(frozen=True)
class Entrada:
    """Una cotización del banco ya validada: su archivo y su verdad."""

    id: str
    formato: str
    archivo: Path
    verdad: list[dict]


def _leer_json(ruta: Path) -> dict:
    try:
        datos = json.loads(ruta.read_bytes().decode("utf-8"))
    except FileNotFoundError:
        raise BancoInvalido(f"falta «{ruta.name}» en el banco") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise BancoInvalido(f"«{ruta.name}» no es un JSON legible") from None
    if not isinstance(datos, dict):
        raise BancoInvalido(f"«{ruta.name}» no es un objeto JSON")
    return datos


def _verdad(cot_id: str, ruta: Path) -> list[dict]:
    lineas = _leer_json(ruta).get("lineas")
    if not isinstance(lineas, list) or not lineas:
        raise BancoInvalido(f"{cot_id}: la verdad no tiene líneas")
    for linea in lineas:
        if not isinstance(linea, dict):
            raise BancoInvalido(f"{cot_id}: una línea de la verdad no es un objeto")
        try:
            validar_linea_verdad(linea)
        except VerdadInvalida as error:
            raise BancoInvalido(f"{cot_id}: {error}") from None
    return lineas


def _entrada(banco: Path, cruda: object) -> Entrada:
    if not isinstance(cruda, dict) or any(
        not isinstance(cruda.get(c), str) for c in _CLAVES_INDICE
    ):
        raise BancoInvalido(
            f"una entrada del índice no trae {', '.join(_CLAVES_INDICE)}: {cruda!r}"
        )
    if cruda["formato"] not in FORMATOS:
        raise BancoInvalido(f"{cruda['id']}: formato «{cruda['formato']}» desconocido")
    archivo, verdad = (_dentro(banco, cruda["id"], cruda[c]) for c in ("archivo", "verdad"))
    return Entrada(cruda["id"], cruda["formato"], archivo, _verdad(cruda["id"], verdad))


def _dentro(banco: Path, cot_id: str, relativa: str) -> Path:
    """La ruta de un archivo del banco; `BancoInvalido` si el índice la saca de la carpeta."""
    ruta = (banco / relativa).resolve()
    if not ruta.is_relative_to(banco.resolve()):
        raise BancoInvalido(f"{cot_id}: «{relativa}» queda fuera del banco")
    return ruta


def _comprobar_archivos(entradas: list[Entrada], motor: Extractor) -> None:
    """Cada cotización en un formato que el extractor lee tiene su archivo (los PDF y las PNG
    pueden faltar si el extractor no los lee: la fixture versionada no los trae)."""
    for entrada in entradas:
        if entrada.formato in motor.formatos and not entrada.archivo.is_file():
            raise BancoInvalido(
                f"{entrada.id}: falta «{entrada.archivo.name}» en el banco; genere el banco "
                "completo con scripts/medicion_ia/banco_cotizaciones.py --destino <carpeta>."
            )


def cargar_banco(banco: Path) -> tuple[dict, list[Entrada]]:
    """El índice y las cotizaciones del banco, validados; `BancoInvalido` si algo no cuadra."""
    ruta_indice = Path(banco) / "indice.json"
    if not ruta_indice.is_file():
        raise BancoInvalido(
            f"«{banco}» no tiene indice.json: genere el banco con "
            "scripts/medicion_ia/banco_cotizaciones.py --destino <carpeta>."
        )
    indice = _leer_json(ruta_indice)
    crudas = indice.get("cotizaciones")
    if not isinstance(crudas, list) or not crudas:
        raise BancoInvalido("indice.json no lista ninguna cotización")
    return indice, [_entrada(Path(banco), cruda) for cruda in crudas]


# --- la medición ----------------------------------------------------------------------------------


def _huella_lf(ruta: Path) -> str:
    """SHA-256 con finales LF: el mismo en Windows (core.autocrlf) y en Linux."""
    return hashlib.sha256(ruta.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _sumar(destino: dict[str, list[int]], parcial: Mapping[str, tuple[int, int]]) -> None:
    for campo, (aciertos, total) in parcial.items():
        destino[campo][0] += aciertos
        destino[campo][1] += total


def _tabla(sumas: Mapping[str, list[int]]) -> dict[str, dict[str, object]]:
    return {
        campo: {
            "aciertos": aciertos,
            "total": total,
            "exactitud": porcentaje_de(aciertos, total),
            "intervalo_wilson_95": list(wilson(aciertos, total)) if total else None,
        }
        for campo, (aciertos, total) in sumas.items()
    }


def _medir_una(motor: Extractor, entrada: Entrada) -> dict[str, object]:
    """Lo que el extractor propone para una cotización, comparado con su verdad."""
    extraccion = motor.extraer(entrada.archivo, entrada.formato)
    return {
        "id": entrada.id,
        "formato": entrada.formato,
        "leida": extraccion.leida,
        "motivo": extraccion.motivo,
        "lineas_verdad": len(entrada.verdad),
        "lineas_propuestas": len(extraccion.lineas),
        "lineas_sobrantes": lineas_sobrantes(extraccion.lineas, entrada.verdad),
        "por_campo": exactitud_por_campo(extraccion.lineas, entrada.verdad),
    }


def _carga(extractor: str, indice: dict, ruta_indice: Path, detalle: list[dict]) -> dict:
    """El informe: totales por campo (todo el banco y solo texto), sobrantes y no leídas."""
    todo = {c: [0, 0] for c in CAMPOS}
    solo_texto = {c: [0, 0] for c in CAMPOS}
    for una in detalle:
        _sumar(todo, una["por_campo"])
        if una["formato"] == "texto":
            _sumar(solo_texto, una["por_campo"])
    por_formato: dict[str, int] = {}
    for una in detalle:
        por_formato[una["formato"]] = por_formato.get(una["formato"], 0) + 1
    return {
        "extractor": extractor,
        "manifiesto": {
            "semilla_banco": indice.get("semilla"),
            "sha256_indice": _huella_lf(ruta_indice),
            "sha256_linea_base": _huella_lf(_LINEA_BASE),
        },
        "banco": {
            "cotizaciones": len(detalle),
            "lineas": sum(una["lineas_verdad"] for una in detalle),
            "por_formato": por_formato,
        },
        "por_campo": _tabla(todo),
        "por_campo_solo_texto": _tabla(solo_texto),
        "lineas_sobrantes": sum(una["lineas_sobrantes"] for una in detalle),
        "no_leidas": [
            {"id": u["id"], "formato": u["formato"], "motivo": u["motivo"] or ""}
            for u in detalle
            if not u["leida"]
        ],  # fmt: skip
        "cotizaciones": [
            {
                **{k: v for k, v in u.items() if k != "motivo"},
                "por_campo": {c: list(v) for c, v in u["por_campo"].items()},
            }
            for u in detalle
        ],  # fmt: skip
    }


def resumen_pantalla(carga: Mapping, *, destino: Path) -> str:
    """Resumen en español con coma decimal, solo en caracteres cp1252."""
    banco = carga["banco"]
    formatos = ", ".join(
        f"{n} {_NOMBRE_FORMATO.get(f, f)}" for f, n in banco["por_formato"].items()
    )
    lineas = [
        f"Extractor «{carga['extractor']}» sobre {banco['cotizaciones']} cotizaciones "
        f"({formatos}); {banco['lineas']} líneas en la verdad",
    ]
    if no_leidas := carga["no_leidas"]:
        lineas.append(f"No leyó {len(no_leidas)} cotizaciones: {no_leidas[0]['motivo']}")
    lineas.append(f"Líneas propuestas que no están en la verdad: {carga['lineas_sobrantes']}")
    for titulo, clave in (("todo el banco", "por_campo"), ("solo texto", "por_campo_solo_texto")):
        lineas.append(f"Exactitud por campo ({titulo}):")
        for campo, fila in carga[clave].items():
            lineas.append(
                f"- {campo}: {fila['aciertos']} de {fila['total']} ({fila['exactitud']}); "
                f"Wilson 95 %: {intervalo_wilson(fila['aciertos'], fila['total'])}"
            )
    lineas.append("Banco de desarrollo: es una referencia, no la cifra de la tesis.")
    lineas.append(f"Informe JSON: {destino}")
    return "\n".join(lineas)


def ejecutar(
    banco: Path,
    salida: Path,
    *,
    extractor: str = "reglas",
    raiz_repo: Path = RAIZ,
) -> tuple[Path, str]:
    """Valida el banco, corre el extractor, mide la exactitud por campo y escribe el JSON."""
    indice, entradas = cargar_banco(Path(banco))
    motor = EXTRACTORES[extractor]()
    _comprobar_archivos(entradas, motor)
    destino = destino_seguro(
        Path(salida) / f"medicion_cotizaciones_{extractor}.json", Path(raiz_repo)
    )
    detalle = [_medir_una(motor, entrada) for entrada in entradas]
    carga = _carga(extractor, indice, Path(banco) / "indice.json", detalle)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(carga, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destino, resumen_pantalla(carga, destino=destino)


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--banco", required=True, help="carpeta del banco (con indice.json)")
    analizador.add_argument("--salida", required=True, help="carpeta fuera del repositorio")
    analizador.add_argument(
        "--extractor", default="reglas", choices=sorted(EXTRACTORES),
        help="extractor a medir (hoy solo «reglas», la línea base; ninguno llama a una IA)",
    )  # fmt: skip
    analizador.add_argument("--raiz-repo", default=str(RAIZ))
    args = analizador.parse_args(argv)
    try:
        _, texto = ejecutar(
            Path(args.banco),
            Path(args.salida),
            extractor=args.extractor,
            raiz_repo=Path(args.raiz_repo),
        )
    except (
        BancoInvalido,
        DestinoInvalido,
    ) as error:  # errores de entrada; un defecto sale con traza
        print(error)
        return 2
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
