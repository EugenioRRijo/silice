"""Mide un extractor de cotizaciones sobre el banco ficticio de la capacidad A (C3, tarjeta E0-03).

Herramienta LOCAL de la Etapa 0: lee el índice del banco
(`scripts/medicion_ia/banco_cotizaciones.py`), pasa cada cotización por el extractor, la compara
con su verdad (`exactitud_por_campo`, con las líneas emparejadas por insumo normalizado), guarda
un JSON fuera del repositorio e imprime el resumen con coma decimal (compatible con cp1252).

**No llama a ninguna IA.** El extractor de hoy es «reglas», la línea base
(`scripts/medicion_ia/linea_base_cotizaciones.py`). El de IA de la capacidad A (`ia`,
`scripts/medicion_ia/extractor_ia.py`) está registrado en `EXTRACTORES` con la misma interfaz
(`scripts.medicion_ia.Extractor`), pero se mide con `ejecutar_ia`, que reproduce las grabaciones de
la corrida (T11) por clave y sin costo; el adaptador real que las produce es de T12 y, mientras no
exista, `--extractor ia` lo dice y sale con 2.

`ejecutar_ia` agrega, solo para la IA (protocolo §3.5): las rechazadas por la validación, los
errores peligrosos, la estabilidad pass^k, la exactitud media (pass@1) y el costo y el tiempo.

La exactitud se da dos veces: sobre todo el banco (un PDF o una imagen que el extractor no lee
cuenta como fallo en todos sus campos) y solo sobre las cotizaciones en texto. Con el banco de
desarrollo es una referencia, no la cifra de la tesis (protocolo E0-02).

    uv run python scripts/medir_cotizaciones.py --banco tests/fixtures/cotizaciones \\
        --salida D:/medicion --extractor reglas
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import cast

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION  # noqa: E402
from asistente.cotizaciones.servicio import TOPES  # noqa: E402
from asistente.experimento.metricas import wilson  # noqa: E402
from asistente.orquestador import MotivoFin  # noqa: E402
from scripts.medicion_ia import (  # noqa: E402
    BancoInvalido,
    DestinoInvalido,
    Extraccion,
    Extractor,
    Formato,
    dentro_del_banco,
    destino_seguro,
    huella_lf,
    leer_json,
)
from scripts.medicion_ia.banco_cotizaciones import (  # noqa: E402
    VerdadInvalida,
    validar_linea_verdad,
)
from scripts.medicion_ia.extractor_ia import DetalleDeLectura, ExtractorIA  # noqa: E402
from scripts.medicion_ia.linea_base_cotizaciones import (  # noqa: E402
    CAMPOS,
    ExtractorPorReglas,
    aciertos_por_linea,
    exactitud_por_campo,
    lineas_sobrantes,
)
from scripts.medir_auditoria_libro import (  # noqa: E402
    intervalo_wilson,
    porcentaje_de,
)


class AdaptadorDeIANoDisponible(RuntimeError):  # noqa: N818 (nombre de dominio)
    """La IA se mide con las grabaciones del adaptador real de Gemini, que es de T12."""


def _ia_sin_adaptador() -> Extractor:
    raise AdaptadorDeIANoDisponible(
        "La IA se mide con las grabaciones de la corrida oficial, que hace el adaptador de Gemini "
        "de T12: corra «uv run python -m scripts.medicion_ia.peldano_3 medir --carpeta <carpeta "
        "de la corrida>» (o, con grabaciones propias, `ejecutar_ia` con un `ExtractorIA` por "
        "repetición)."
    )


#: Los extractores que se pueden medir, por nombre: cada uno cumple `Extractor`. Ninguno llama a
#: un modelo de lenguaje; `ia` reproduce las grabaciones de la corrida y por eso se mide con
#: `ejecutar_ia`.
EXTRACTORES: dict[str, Callable[[], Extractor]] = {
    "reglas": ExtractorPorReglas,
    "ia": _ia_sin_adaptador,
}
#: Los tres campos que deciden (protocolo §3.5).
CRITICOS = ("precio", "moneda", "tasa_declarada")

_LINEA_BASE = RAIZ / "scripts" / "medicion_ia" / "linea_base_cotizaciones.py"
_NOMBRE_FORMATO = {Formato.TEXTO: "texto", Formato.PDF: "PDF", Formato.IMAGEN: "imagen"}
_CLAVES_INDICE = ("id", "formato", "archivo", "verdad")
_TOPE_DE_TIEMPO = MotivoFin.TOPE_DE_TIEMPO.value


# --- la entrada: el banco se valida una vez, al cargarlo -----------------------------------------


@dataclass(frozen=True)
class Entrada:
    """Una cotización del banco ya validada: su archivo y su verdad."""

    id: str
    formato: Formato
    archivo: Path
    verdad: list[dict]
    #: Las líneas que no se pueden leer ni para una persona. No están en `verdad`: lo correcto es
    #: no proponer nada por ellas (protocolo §3.4), y una propuesta cuenta como inventada.
    ilegibles: int


def _verdad(cot_id: str, ruta: Path) -> tuple[list[dict], int]:
    """Las líneas de la verdad y cuántas ilegibles hay, validadas."""
    cruda = leer_json(ruta)
    lineas, ilegibles = cruda.get("lineas"), cruda.get("ilegibles", 0)
    if type(ilegibles) is not int or ilegibles < 0:
        raise BancoInvalido(f"{cot_id}: «ilegibles» tiene que ser un conteo, no {ilegibles!r}")
    if not isinstance(lineas, list) or not (lineas or ilegibles):
        raise BancoInvalido(f"{cot_id}: la verdad no tiene líneas")
    for linea in lineas:
        if not isinstance(linea, dict):
            raise BancoInvalido(f"{cot_id}: una línea de la verdad no es un objeto")
        try:
            validar_linea_verdad(linea)
        except VerdadInvalida as error:
            raise BancoInvalido(f"{cot_id}: {error}") from None
    return lineas, ilegibles


def _entrada(banco: Path, cruda: object) -> Entrada:
    if not isinstance(cruda, dict) or any(
        not isinstance(cruda.get(c), str) for c in _CLAVES_INDICE
    ):
        raise BancoInvalido(
            f"una entrada del índice no trae {', '.join(_CLAVES_INDICE)}: {cruda!r}"
        )
    try:
        formato = Formato(cruda["formato"])
    except ValueError:
        raise BancoInvalido(f"{cruda['id']}: formato «{cruda['formato']}» desconocido") from None
    archivo, verdad = (
        dentro_del_banco(banco, cruda[c], cruda["id"]) for c in ("archivo", "verdad")
    )
    return Entrada(cruda["id"], formato, archivo, *_verdad(cruda["id"], verdad))


def _comprobar_archivos(entradas: list[Entrada], motor: Extractor) -> None:
    """Cada cotización en un formato que el extractor lee tiene su archivo (los PDF y las
    imágenes pueden faltar si el extractor no los lee: la fixture versionada no los trae)."""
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
    indice = leer_json(ruta_indice)
    crudas = indice.get("cotizaciones")
    if not isinstance(crudas, list) or not crudas:
        raise BancoInvalido("indice.json no lista ninguna cotización")
    return indice, [_entrada(Path(banco), cruda) for cruda in crudas]


# --- la medición ----------------------------------------------------------------------------------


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


# --- las métricas por línea de la §3.5 (F12 del peldaño 3) ----------------------------------------

PorLinea = Sequence[Mapping[str, bool] | None]


def _proporcion(cuenta: int, total: int) -> dict[str, object]:
    """Una proporción con su intervalo de Wilson al 95 % (protocolo §6; nulo con n = 0, como en la
    exactitud por campo)."""
    return {
        "cuenta": cuenta,
        "total": total,
        "proporcion": porcentaje_de(cuenta, total),
        "intervalo_wilson_95": list(wilson(cuenta, total)) if total else None,
    }


def metricas_por_linea(detalle: Sequence[Mapping[str, object]]) -> dict[str, object]:
    """Línea completa correcta, líneas omitidas y líneas inventadas (protocolo §3.5) de un
    `detalle` de cotizaciones, cada una con `por_linea` (la de `aciertos_por_linea`),
    `lineas_propuestas` y `lineas_sobrantes`.

    - Completa: emparejada y con los tres campos críticos bien, sobre las líneas de la verdad.
    - Omitida: sin pareja, sobre las líneas de la verdad (una rechazada por el validador no llega a
      las propuestas: cuenta aquí).
    - Inventada: propuesta sin pareja en la verdad, sobre las propuestas."""
    lineas = [linea for una in detalle for linea in cast("PorLinea", una["por_linea"])]
    completas = sum(1 for ln in lineas if ln is not None and all(ln[c] for c in CRITICOS))
    omitidas = sum(1 for ln in lineas if ln is None)
    propuestas = sum(cast("int", una["lineas_propuestas"]) for una in detalle)
    sobrantes = sum(cast("int", una["lineas_sobrantes"]) for una in detalle)
    return {
        "linea_completa_correcta": _tabla({"linea": [completas, len(lineas)]})["linea"],
        "lineas_omitidas": _proporcion(omitidas, len(lineas)),
        "lineas_inventadas": _proporcion(sobrantes, propuestas),
    }


def _de_cada_formato(
    detalle: Sequence[Mapping[str, object]],
) -> dict[str, list[Mapping[str, object]]]:
    """Las cotizaciones de `detalle` agrupadas por su formato, en el orden en que aparecen."""
    grupos: dict[str, list[Mapping[str, object]]] = {}
    for una in detalle:
        grupos.setdefault(Formato(una["formato"]).value, []).append(una)
    return grupos


def _solo_texto(detalle: Sequence[Mapping[str, object]]) -> list[Mapping[str, object]]:
    """Las cotizaciones en texto: el subconjunto donde compite la regla (protocolo §3.5)."""
    return [una for una in detalle if Formato(una["formato"]) is Formato.TEXTO]


def metricas_por_linea_por_formato(
    detalle: Sequence[Mapping[str, object]],
) -> dict[str, dict[str, object]]:
    """`metricas_por_linea` de cada formato (protocolo §3.5: «todo se informa por formato»)."""
    return {
        formato: metricas_por_linea(grupo) for formato, grupo in _de_cada_formato(detalle).items()
    }


def por_campo_por_formato(detalle: Sequence[Mapping[str, object]]) -> dict[str, object]:
    """La exactitud por campo de cada formato (protocolo §3.5: «por formato y en total»)."""
    tablas: dict[str, object] = {}
    for formato, grupo in _de_cada_formato(detalle).items():
        sumas = {c: [0, 0] for c in CAMPOS}
        for una in grupo:
            _sumar(sumas, cast("Mapping[str, tuple[int, int]]", una["por_campo"]))
        tablas[formato] = _tabla(sumas)
    return tablas


def discordancias(
    ia: Mapping[str, PorLinea], regla: Mapping[str, PorLinea], formatos: Mapping[str, Formato]
) -> dict[str, dict[str, dict[str, int]]]:
    """La tabla 2×2 de cada campo crítico (protocolo §3.5): las líneas de la verdad que acierta
    solo la IA, solo la regla, las dos o ninguna, en todo el banco y solo en texto (la regla solo
    lee texto). Una línea sin pareja no acierta ningún campo. Es descriptiva: sin prueba de
    hipótesis (§6). `ValueError` si las dos no miden la misma verdad."""
    if ia.keys() != regla.keys() or any(len(ia[c]) != len(regla[c]) for c in ia):
        raise ValueError("la IA y la regla tienen que medir la misma verdad (mismas líneas)")

    def acierta(linea: Mapping[str, bool] | None, campo: str) -> bool:
        return linea is not None and linea[campo]

    tablas: dict[str, dict[str, dict[str, int]]] = {}
    for alcance in ("total", "solo_texto"):
        tabla = {
            c: dict.fromkeys(("solo_ia", "solo_regla", "ambos", "ninguno"), 0) for c in CRITICOS
        }
        for cot, lineas_ia in ia.items():
            if alcance == "solo_texto" and formatos[cot] is not Formato.TEXTO:
                continue
            for de_ia, de_regla in zip(lineas_ia, regla[cot], strict=True):
                for campo in CRITICOS:
                    a, b = acierta(de_ia, campo), acierta(de_regla, campo)
                    casilla = (
                        "ambos" if a and b else "solo_ia" if a else "solo_regla" if b else "ninguno"
                    )
                    tabla[campo][casilla] += 1
        tablas[alcance] = tabla
    return tablas


def _medir_una(motor: Extractor, entrada: Entrada) -> dict[str, object]:
    """Lo que el extractor propone para una cotización, comparado con su verdad."""
    return _resultado(entrada, motor.extraer(entrada.archivo, entrada.formato))


def _resultado(entrada: Entrada, extraccion: Extraccion) -> dict[str, object]:
    return {
        "id": entrada.id,
        "formato": entrada.formato,
        "leida": extraccion.leida,
        "motivo": extraccion.motivo,
        "lineas_verdad": len(entrada.verdad),
        "ilegibles_en_la_verdad": entrada.ilegibles,
        "lineas_propuestas": len(extraccion.lineas),
        "lineas_sobrantes": lineas_sobrantes(extraccion.lineas, entrada.verdad),
        "por_campo": exactitud_por_campo(extraccion.lineas, entrada.verdad),
        "por_linea": aciertos_por_linea(extraccion.lineas, entrada.verdad),
    }


def _carga(extractor: str, indice: dict, ruta_indice: Path, detalle: list[dict]) -> dict:
    """El informe: totales por campo (todo el banco y solo texto), sobrantes y no leídas."""
    todo = {c: [0, 0] for c in CAMPOS}
    solo_texto = {c: [0, 0] for c in CAMPOS}
    for una in detalle:
        _sumar(todo, una["por_campo"])
        if una["formato"] is Formato.TEXTO:
            _sumar(solo_texto, una["por_campo"])
    por_formato: dict[str, int] = {}
    for una in detalle:
        por_formato[una["formato"]] = por_formato.get(una["formato"], 0) + 1
    return {
        "extractor": extractor,
        "manifiesto": {
            "semilla_banco": indice.get("semilla"),
            "marca_del_banco": indice.get("banco"),
            "sha256_indice": huella_lf(ruta_indice),
            "sha256_linea_base": huella_lf(_LINEA_BASE),
            "sha256_metrica": huella_lf(Path(__file__)),
        },
        "banco": {
            "cotizaciones": len(detalle),
            "lineas": sum(una["lineas_verdad"] for una in detalle),
            "ilegibles": sum(una["ilegibles_en_la_verdad"] for una in detalle),
            "por_formato": por_formato,
        },
        "por_campo": _tabla(todo),
        "por_campo_solo_texto": _tabla(solo_texto),
        "por_campo_por_formato": por_campo_por_formato(detalle),
        **metricas_por_linea(detalle),
        "lineas_por_formato": metricas_por_linea_por_formato(detalle),
        "lineas_solo_texto": metricas_por_linea(_solo_texto(detalle)),
        "lineas_sobrantes": sum(una["lineas_sobrantes"] for una in detalle),
        "no_leidas": [
            {"id": u["id"], "formato": u["formato"], "motivo": u["motivo"] or ""}
            for u in detalle
            if not u["leida"]
        ],  # fmt: skip
        "cotizaciones": [
            {
                **{k: v for k, v in u.items() if k not in {"motivo", "por_linea"}},
                "por_campo": {c: list(v) for c, v in u["por_campo"].items()},
            }
            for u in detalle
        ],  # fmt: skip
    }


def _de_la_verdad(banco: Mapping) -> str:
    """Cuántas líneas trae la verdad del banco y cuántas son ilegibles."""
    return (
        f"{banco['lineas']} líneas en la verdad y {banco['ilegibles']} ilegibles "
        "(lo correcto es no proponerlas)"
    )


def resumen_pantalla(carga: Mapping, *, destino: Path) -> str:
    """Resumen en español con coma decimal, solo en caracteres cp1252."""
    banco = carga["banco"]
    formatos = ", ".join(
        f"{n} {_NOMBRE_FORMATO.get(f, f)}" for f, n in banco["por_formato"].items()
    )
    lineas = [
        f"Extractor «{carga['extractor']}» sobre {banco['cotizaciones']} cotizaciones "
        f"({formatos}); {_de_la_verdad(banco)}",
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
    lineas.append(aviso_del_banco(carga["manifiesto"].get("marca_del_banco")))
    lineas.append(f"Informe JSON: {destino}")
    return "\n".join(lineas)


def aviso_del_banco(marca: object) -> str:
    """Lo que vale la cifra según el banco (F6 del peldaño 3): el de desarrollo es una referencia;
    el de evaluación, el que se sella antes de la corrida."""
    if marca == MARCA_DE_EVALUACION:
        return "Banco de evaluación, sellado antes de la corrida."
    return "Banco de desarrollo: es una referencia, no la cifra de la tesis."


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


# --- la IA: k corridas reproducidas desde las grabaciones ----------------------------------------


def _cotizacion_ia(
    entrada: Entrada,
    una: Mapping[str, object],
    detalle: DetalleDeLectura,
    peligrosos: Mapping[str, int],
) -> dict[str, object]:
    return {
        "id": entrada.id,
        "formato": entrada.formato,
        "leida": una["leida"],
        "estado": detalle.estado,
        "motivo": detalle.motivo,
        "lineas_verdad": una["lineas_verdad"],
        "ilegibles_en_la_verdad": una["ilegibles_en_la_verdad"],
        "ilegibles_declaradas": detalle.ilegibles,
        "lineas_propuestas": una["lineas_propuestas"],
        "rechazos": [{"causa": r.causa, "motivo": r.motivo} for r in detalle.rechazos],
        "errores_peligrosos": dict(peligrosos),
        "costo_usd": str(detalle.costo),
        "segundos": detalle.segundos,
        "fichas_de_entrada": detalle.fichas_entrada,
        "fichas_de_salida": detalle.fichas_salida,
        "pendiente": detalle.pendiente,
        "sin_servicio": detalle.sin_servicio,
    }


def _una_corrida_ia(
    r: int, motor: ExtractorIA, entradas: Sequence[Entrada], regla: Mapping[str, PorLinea]
) -> tuple[dict[str, object], dict[str, list[dict[str, bool] | None]]]:
    """Una repetición: la tabla por campo, lo propio de la IA y, por cotización, qué línea acertó
    cada campo (para la estabilidad pass^k)."""
    todo = {c: [0, 0] for c in CAMPOS}
    solo_texto = {c: [0, 0] for c in CAMPOS}
    peligrosos_por_campo = dict.fromkeys(CRITICOS, 0)
    sobrantes = 0
    cotizaciones: list[dict[str, object]] = []
    aciertos: dict[str, list[dict[str, bool] | None]] = {}
    resultados: list[dict[str, object]] = []
    for entrada in entradas:
        extraccion = motor.extraer(entrada.archivo, entrada.formato)
        una = _resultado(entrada, extraccion)
        resultados.append(una)
        _sumar(todo, una["por_campo"])  # type: ignore[arg-type]
        if entrada.formato is Formato.TEXTO:
            _sumar(solo_texto, una["por_campo"])  # type: ignore[arg-type]
        sobrantes += una["lineas_sobrantes"]  # type: ignore[operator]
        lineas = cast("list[dict[str, bool] | None]", una["por_linea"])
        aciertos[entrada.id] = lineas
        # Un campo crítico mal en una línea que PASÓ el validador: llegaría al cálculo (§3.5). Una
        # línea que rechazó el validador no está en `lineas`: es omitida, no un error peligroso.
        propios = {
            c: sum(1 for linea in lineas if linea is not None and not linea[c]) for c in CRITICOS
        }
        for campo, n in propios.items():
            peligrosos_por_campo[campo] += n
        detalle = motor.detalles[entrada.archivo.name]
        cotizaciones.append(_cotizacion_ia(entrada, una, detalle, propios))
    lecturas = [motor.detalles[e.archivo.name] for e in entradas]
    corrida: dict[str, object] = {
        "r": r,
        "por_campo": _tabla(todo),
        "por_campo_solo_texto": _tabla(solo_texto),
        "por_campo_por_formato": por_campo_por_formato(resultados),
        **metricas_por_linea(resultados),
        "lineas_por_formato": metricas_por_linea_por_formato(resultados),
        "lineas_solo_texto": metricas_por_linea(_solo_texto(resultados)),
        "discordancias_con_la_regla": discordancias(
            aciertos, regla, {e.id: e.formato for e in entradas}
        ),
        "lineas_sobrantes": sobrantes,
        # F7: las líneas que entraron al emparejamiento (las de una lectura completa), el mismo
        # denominador de las inventadas; una lectura que no queda completa no propone ninguna.
        "lineas_propuestas": sum(cast("int", una["lineas_propuestas"]) for una in resultados),
        "rechazadas_por_la_validacion": sum(len(d.rechazos) for d in lecturas),
        "errores_peligrosos": {
            "total": sum(peligrosos_por_campo.values()),
            "moneda": peligrosos_por_campo["moneda"],
            "por_campo": peligrosos_por_campo,
        },
        "no_leidas": [
            {"id": c["id"], "formato": c["formato"], "estado": c["estado"]}
            for c in cotizaciones
            if not c["leida"]
        ],
        "pendientes": [c["id"] for c in cotizaciones if c["pendiente"]],
        # RNF-32 (decisión del 2026-12-23): el transporte de la corrida espera hasta 300 s, y la
        # lectura que tardó 90 s o más cuenta como `fallida` aunque su respuesta llegara.
        "pasaron_el_tope_de_tiempo": [
            c["id"] for c in cotizaciones if c["motivo"] == _TOPE_DE_TIEMPO
        ],
        # Decisión de Eugenio del 2026-12-24: la que Google no contestó hasta el final de la ventana
        # (solo fallas rápidas) cuenta como `fallida` y se informa aparte.
        "fallas_del_servicio": [c["id"] for c in cotizaciones if c["sin_servicio"]],
        "costo_usd": str(sum((d.costo for d in lecturas), Decimal(0))),
        "segundos": sum(d.segundos for d in lecturas),
        "fichas_de_entrada": sum(d.fichas_entrada for d in lecturas),
        "fichas_de_salida": sum(d.fichas_salida for d in lecturas),
        "cotizaciones": cotizaciones,
    }
    return corrida, aciertos


def _estabilidad(
    por_corrida: Sequence[Mapping[str, Sequence[dict[str, bool] | None]]],
    entradas: Sequence[Entrada],
) -> dict[str, dict[str, object]]:
    """Pass^k: los campos correctos en LAS k corridas sobre los campos de la verdad (protocolo
    §3.5). Una línea sin pareja en una corrida no acierta ningún campo."""
    sumas = {c: [0, 0] for c in CAMPOS}
    for entrada in entradas:
        for i in range(len(entrada.verdad)):
            for campo in CAMPOS:
                sumas[campo][1] += 1
                if all(
                    (linea := corrida[entrada.id][i]) is not None and linea[campo]
                    for corrida in por_corrida
                ):
                    sumas[campo][0] += 1
    return _tabla(sumas)


def _media(corridas: Sequence[Mapping[str, object]]) -> dict[str, dict[str, object]]:
    """La exactitud media (pass@1): los aciertos y los totales de todas las corridas juntos."""
    sumas = {c: [0, 0] for c in CAMPOS}
    for corrida in corridas:
        for campo, fila in corrida["por_campo"].items():  # type: ignore[attr-defined]
            sumas[campo][0] += fila["aciertos"]
            sumas[campo][1] += fila["total"]
    return _tabla(sumas)


def _carga_ia(
    indice: dict,
    ruta_indice: Path,
    entradas: Sequence[Entrada],
    motores: Sequence[ExtractorIA],
    manifiesto: Mapping[str, object] | None,
) -> dict[str, object]:
    corridas: list[dict[str, object]] = []
    aciertos: list[dict[str, list[dict[str, bool] | None]]] = []
    # La regla sobre el mismo banco, una vez: la otra mitad de las discordancias (§3.5).
    regla_por_reglas = ExtractorPorReglas()
    regla = {
        e.id: aciertos_por_linea(regla_por_reglas.extraer(e.archivo, e.formato).lineas, e.verdad)
        for e in entradas
    }
    for r, motor in enumerate(motores, start=1):
        corrida, por_linea = _una_corrida_ia(r, motor, entradas, regla)
        corridas.append(corrida)
        aciertos.append(por_linea)
    peligrosos = [c["errores_peligrosos"]["total"] for c in corridas]  # type: ignore[index]
    rechazadas = [c["rechazadas_por_la_validacion"] for c in corridas]
    pasaron = [len(c["pasaron_el_tope_de_tiempo"]) for c in corridas]  # type: ignore[arg-type]
    sin_servicio = [len(c["fallas_del_servicio"]) for c in corridas]  # type: ignore[arg-type]
    costo = sum((Decimal(str(c["costo_usd"])) for c in corridas), Decimal(0))
    return {
        "extractor": "ia",
        "k": len(motores),
        "manifiesto": {
            "semilla_banco": indice.get("semilla"),
            "marca_del_banco": indice.get("banco"),
            "sha256_indice": huella_lf(ruta_indice),
            "sha256_linea_base": huella_lf(_LINEA_BASE),
            "sha256_metrica": huella_lf(Path(__file__)),
            **(manifiesto or {}),
        },
        "banco": {
            "cotizaciones": len(entradas),
            "lineas": sum(len(e.verdad) for e in entradas),
            "ilegibles": sum(e.ilegibles for e in entradas),
        },
        "corridas": corridas,
        "exactitud_media_pass_1": _media(corridas),
        "estabilidad_pass_k": _estabilidad(aciertos, entradas),
        "estabilidad_pass_k_por_formato": {
            formato: _estabilidad(aciertos, [e for e in entradas if e.formato.value == formato])
            for formato in dict.fromkeys(e.formato.value for e in entradas)
        },
        "rechazadas_por_la_validacion": {"por_corrida": rechazadas, "total": sum(rechazadas)},  # type: ignore[arg-type]
        "errores_peligrosos": {"por_corrida": peligrosos, "maximo": max(peligrosos, default=0)},
        "tope_de_tiempo": {
            "segundos": TOPES.segundos,
            "por_corrida": pasaron,
            "total": sum(pasaron),
        },
        "fallas_del_servicio": {"por_corrida": sin_servicio, "total": sum(sin_servicio)},
        "costo_y_tiempo": {
            "costo_usd": str(costo),
            "segundos": sum(c["segundos"] for c in corridas),  # type: ignore[misc]
        },
    }


def resumen_ia(carga: Mapping, *, destino: Path) -> str:
    """Resumen en español con coma decimal, solo en caracteres cp1252."""
    lineas = [
        f"Extractor «ia» sobre {carga['banco']['cotizaciones']} cotizaciones, "
        f"{carga['k']} corridas; {_de_la_verdad(carga['banco'])}",
        "Exactitud por campo crítico (media pass@1 y estabilidad pass^k):",
    ]
    for campo in CRITICOS:
        media, estable = carga["exactitud_media_pass_1"][campo], carga["estabilidad_pass_k"][campo]
        lineas.append(
            f"- {campo}: media {media['aciertos']} de {media['total']} ({media['exactitud']}); "
            f"pass^k {estable['aciertos']} de {estable['total']} ({estable['exactitud']})"
        )
    completas = [c["linea_completa_correcta"]["exactitud"] for c in carga["corridas"]]
    omitidas = [c["lineas_omitidas"]["proporcion"] for c in carga["corridas"]]
    inventadas = [c["lineas_inventadas"]["proporcion"] for c in carga["corridas"]]
    lineas.append(f"Línea completa correcta por corrida: {', '.join(completas)}")
    lineas.append(
        f"Omitidas por corrida: {', '.join(omitidas)}; inventadas: {', '.join(inventadas)}"
    )
    rechazadas = carga["rechazadas_por_la_validacion"]
    lineas.append(
        f"Rechazadas por la validación: {rechazadas['total']} {rechazadas['por_corrida']}"
    )
    peligrosos = carga["errores_peligrosos"]
    lineas.append(
        f"Errores peligrosos por corrida: {peligrosos['por_corrida']} "
        f"(máximo {peligrosos['maximo']})"
    )
    tope = carga["tope_de_tiempo"]
    lineas.append(
        f"Pasaron el tope de {tope['segundos']} s por lectura (cuentan como fallidas): "
        f"{tope['total']} {tope['por_corrida']}"
    )
    servicio = carga["fallas_del_servicio"]
    lineas.append(
        "Google no las contestó por falla de su servicio (cuentan como fallidas): "
        f"{servicio['total']} {servicio['por_corrida']}"
    )
    gasto = carga["costo_y_tiempo"]
    costo = str(gasto["costo_usd"]).replace(".", ",")
    segundos = f"{gasto['segundos']:.1f}".replace(".", ",")
    lineas.append(f"Costo registrado: {costo} USD; tiempo: {segundos} s")
    lineas.append(aviso_del_banco(carga["manifiesto"].get("marca_del_banco")))
    lineas.append(f"Informe JSON: {destino}")
    return "\n".join(lineas)


def ejecutar_ia(
    banco: Path,
    salida: Path,
    *,
    extractores: Sequence[ExtractorIA],
    ids: Collection[str] | None = None,
    raiz_repo: Path = RAIZ,
    manifiesto: Mapping[str, object] | None = None,
) -> tuple[Path, str]:
    """Mide la IA reproduciendo las grabaciones: un `ExtractorIA` por repetición r (k en total).

    No abre ninguna red ni cuesta nada: cada extractor lee las respuestas ya grabadas por clave
    (`ProveedorGrabado`). `ids` mide solo esas cotizaciones. `manifiesto` agrega la lista única del
    diseño de la corrida (§4) al de la medición."""
    indice, entradas = cargar_banco(Path(banco))
    if ids is not None:
        faltan = set(ids) - {e.id for e in entradas}
        if faltan:
            raise BancoInvalido(f"el banco no tiene las cotizaciones {sorted(faltan)}")
        entradas = [e for e in entradas if e.id in ids]
    if not extractores:
        raise BancoInvalido("la medición de la IA necesita al menos una corrida (k >= 1)")
    for motor in extractores:
        _comprobar_archivos(entradas, motor)
    destino = destino_seguro(Path(salida) / "medicion_cotizaciones_ia.json", Path(raiz_repo))
    carga = _carga_ia(indice, Path(banco) / "indice.json", entradas, extractores, manifiesto)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(carga, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destino, resumen_ia(carga, destino=destino)


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--banco", required=True, help="carpeta del banco (con indice.json)")
    analizador.add_argument("--salida", required=True, help="carpeta fuera del repositorio")
    analizador.add_argument(
        "--extractor", default="reglas", choices=sorted(EXTRACTORES),
        help="extractor a medir («reglas», la línea base; «ia» pide el adaptador de T12)",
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
        AdaptadorDeIANoDisponible,
    ) as error:  # errores de entrada; un defecto sale con traza
        print(error)
        return 2
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
