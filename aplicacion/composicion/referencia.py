"""La referencia MaPreX: buscar una fila para autocompletar la pantalla y la fila que
completa cada tabla (materiales, equipos y mano de obra).
"""

from __future__ import annotations

import csv
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from aplicacion.composicion.edicion import _decimal_como_texto
from core.verification.texto import normalizar_texto

# --- Búsqueda en la referencia MaPreX (Tarea 2, UC-10/UC-11) -----------------------------------
#
# `data/precios/maprex_2026-07/referencia_{civil,telecom,industrial,sistemas}.csv` (Sesión M0.2,
# `scripts/extraer_maprex.py`) son 111 filas verificadas. A diferencia de la lista canónica de
# cuatro columnas que deriva `scripts/lista_maprex_usd.py`, aquí se leen los CSV crudos porque
# solo ellos traen `factor_depreciacion`, `bono_bs` y `ref_maprex`: el propósito de esta búsqueda
# es sugerir esos datos para autocompletar una fila de la pantalla, no solo un precio.

#: Este módulo está un nivel más abajo que el archivo único de antes (`aplicacion/composicion.py`):
#: la raíz del repositorio es `parents[2]`, no `parents[1]`.
_RAIZ_REPOSITORIO = Path(__file__).resolve().parents[2]


_CARPETA_REFERENCIA = Path("data") / "precios" / "maprex_2026-07"


#: Mismo orden que `scripts/lista_maprex_usd.py` (civil, telecom, industrial, sistemas), para que
#: la posición de una fila en el resultado sea reproducible entre ejecuciones.
_ARCHIVOS_REFERENCIA = (
    "referencia_civil.csv",
    "referencia_telecom.csv",
    "referencia_industrial.csv",
    "referencia_sistemas.csv",
)


@dataclass(frozen=True, slots=True)
class FilaReferencia:
    """Una fila de la referencia MaPreX, como sugerencia editable.

    MaPreX es referencia de mercado, no verdad (spec §3.4): quien presupuesta puede sobrescribir
    el precio con su cotizacion. `factor_depreciacion` solo viene lleno en equipos.
    """

    tipo: str
    descripcion: str
    unidad: str
    precio_usd: Decimal
    factor_depreciacion: Decimal | None
    bono_bs: Decimal | None
    ref_maprex: str


def _decimal_o_nada(texto: str) -> Decimal | None:
    """`Decimal` desde una celda que puede venir vacía (`factor_depreciacion` y `bono_bs` solo se
    llenan para ciertos `tipo`: ver `buscar_referencia`). Construido siempre desde texto.
    """
    texto = texto.strip()
    return Decimal(texto) if texto else None


def _fila_referencia_desde_csv(fila: Mapping[str, str]) -> FilaReferencia:
    return FilaReferencia(
        tipo=fila["tipo"],
        descripcion=fila["insumo"],
        unidad=fila["unidad"],
        precio_usd=Decimal(fila["precio_usd"].strip()),
        factor_depreciacion=_decimal_o_nada(fila["factor_depreciacion"]),
        bono_bs=_decimal_o_nada(fila["bono_bs"]),
        ref_maprex=fila["ref_maprex"],
    )


def buscar_referencia(texto: str, tipo: str, raiz: Path | None = None) -> list[FilaReferencia]:
    """Sugerencias de la referencia MaPreX para autocompletar una fila de la composición.

    MaPreX es referencia de mercado, no verdad (spec §3.4,
    `2026-09-16-prototipo-composicion-apu-design.md`): esta función busca
    y sugiere; la Tarea 3 la muestra en pantalla, y quien compone decide si usa el precio
    sugerido, lo edita o lo ignora. Autocompletar `factor_depreciacion` desde una sola fuente es
    lo que evita que dos personas le den un factor distinto al mismo insumo en dos APU, que es
    exactamente lo que vigila la regla R6 (`CriterioDepreciacion`).

    Lee los cuatro `referencia_*.csv` de `data/precios/maprex_2026-07/` con el módulo `csv` de la
    biblioteca estándar (este módulo no importa `pandas` ni `streamlit`) y filtra por `tipo`
    exacto (`material`, `equipo` o `mano_obra`, los tres únicos que trae el archivo) y por
    coincidencia de subcadena de `texto` contra la descripción (columna `insumo`). Ambos se
    comparan ya normalizados con `normalizar_texto` (`core/verification/texto.py`, la única
    normalización de texto del repositorio) para que "tuberia" encuentre "TUBERÍA" sin importar
    mayúsculas ni acentos.

    Devuelve las filas en el orden en que aparecen leyendo los archivos civil, telecom,
    industrial y sistemas (el mismo orden que `scripts/lista_maprex_usd.py`), o una lista vacía
    si nada coincide: nunca `None` ni una excepción.

    `raiz` es la raíz del repositorio; por defecto, la que resulta de la ubicación de este
    archivo (`aplicacion/composicion/referencia.py` está dos niveles por debajo de la raíz: ver
    `_RAIZ_REPOSITORIO`). Las pruebas pueden pasar otra para apuntar a un directorio distinto.
    """
    carpeta = (raiz if raiz is not None else _RAIZ_REPOSITORIO) / _CARPETA_REFERENCIA
    objetivo = normalizar_texto(texto)
    encontradas: list[FilaReferencia] = []
    for nombre in _ARCHIVOS_REFERENCIA:
        with (carpeta / nombre).open(newline="", encoding="utf-8") as archivo:
            for fila in csv.DictReader(archivo):
                if fila["tipo"] != tipo:
                    continue
                if objetivo not in normalizar_texto(fila["insumo"]):
                    continue
                encontradas.append(_fila_referencia_desde_csv(fila))
    return encontradas


# --- Autocompletado de una fila de la pantalla desde una FilaReferencia (Tarea 3) --------------
#
# La página (`ui/paginas/componer.py`) pinta el buscador y decide cuándo agregar una fila; estas
# funciones deciden QUÉ va en esa fila, que es la parte con lógica y por eso vive aquí, no allá
# (spec §4). Los tres `fila_*_desde_referencia` dejan `cantidad` en blanco a propósito: la
# referencia de mercado no puede saber cuánto de ese insumo consume ESTA partida, solo su precio
# (y, para equipos, su factor de depreciación).


def etiqueta_referencia(fila: FilaReferencia) -> str:
    """Rótulo legible de una `FilaReferencia` para el selector de resultados de la búsqueda.

    Un factor de depreciación o un bono de alimentación en cero es un dato (una fracción o un
    bono declarados como cero), no una ausencia: por eso la comparación es `is not None` y no la
    verdad de Python (`Decimal("0.00")` es falsy). Sin esto, las filas de mano de obra de
    `referencia_sistemas.csv` (`bono_bs="0.00"`, a diferencia de las de civil e industrial, que
    traen un monto real) se pintarían como "sin dato" cuando en realidad el dato es cero.
    """
    partes = [f"{fila.descripcion} — {fila.precio_usd} USD/{fila.unidad}"]
    if fila.factor_depreciacion is not None:
        partes.append(f"depreciación {fila.factor_depreciacion}")
    if fila.bono_bs is not None:
        partes.append(f"bono {fila.bono_bs} Bs")
    partes.append(f"ref. {fila.ref_maprex}")
    return " · ".join(partes)


def fila_materiales_desde_referencia(fila: FilaReferencia) -> dict[str, str]:
    """Autocompleta una fila de la tabla de materiales: descripción, unidad y precio.

    El precio queda editable (spec §3.4, MaPreX es referencia de mercado y no verdad): esta
    función solo propone el valor inicial de la celda en el `st.data_editor` de siempre.
    """
    return {
        "descripcion": fila.descripcion,
        "unidad": fila.unidad,
        "cantidad": "",
        "precio": _decimal_como_texto(fila.precio_usd),
    }


def fila_equipos_desde_referencia(fila: FilaReferencia) -> dict[str, str]:
    """Autocompleta una fila de equipos, incluido el factor de depreciación (regla R6).

    Tomar `depreciacion` de una sola fuente para todas las partidas es lo que evita que dos
    personas le den un factor distinto al mismo equipo en dos APU
    (`tests/integration/test_composicion_r6.py`).
    """
    depreciacion = (
        "" if fila.factor_depreciacion is None else _decimal_como_texto(fila.factor_depreciacion)
    )
    return {
        "descripcion": fila.descripcion,
        "cantidad": "",
        "precio": _decimal_como_texto(fila.precio_usd),
        "depreciacion": depreciacion,
    }


def fila_mano_obra_desde_referencia(fila: FilaReferencia) -> dict[str, str]:
    """Autocompleta una fila de mano de obra: `precio_usd` de la referencia es el sueldo diario.

    `modalidad` queda en blanco (el contrato la interpreta como JORNAL, `ModalidadManoObra`):
    a destajo o no es una decisión del proyecto, no un dato de la referencia de mercado.
    """
    return {
        "descripcion": fila.descripcion,
        "cantidad": "",
        "sueldo": _decimal_como_texto(fila.precio_usd),
        "modalidad": "",
    }
