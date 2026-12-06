"""La hoja del proyecto, sin Streamlit: borrador, versiones, guardado, cotizacion y Excel.

**Copia del Plan C (T10, 3b-1).** Este modulo es una COPIA de `ui/hoja.py`, que esta en el
congelado del experimento (RS-9) y no se toca: cambian solo las tres importaciones de `ui`
(`ui.composicion`, `ui.estilo`, `ui.subidas`), que aqui vienen de `aplicacion/`. `Borrador` es OTRA
clase que `ui.hoja.Borrador`. La paridad se vigila en `tests/unit/test_aplicacion_hoja_paridad.py`;
solo se corrige esta copia, y se borra el dia en que se retire Streamlit (deuda declarada en
`docs/especificaciones/2026-10-19-hoja-react-design.md`, §5.6).

Orquesta lo que la pantalla `ui/paginas/hoja.py` solo pinta (spec del sprint final, §5.3, §9.2 a
§9.6) sobre `core.budget` y `adapters.espacio`; no tiene logica de negocio propia.

**1. El borrador (`Borrador`).** Reune lo que la hoja edita sin persistir: el espacio, la copia de
las composiciones de la version (DA-SF-7), los parametros, el plan y las cantidades escritas a mano
(DA-SF-5). El espacio se edita como tablas de texto (`COLUMNAS`): `filas_desde_espacio` y
`espacio_desde_filas` (una fila mala es un `HojaInvalida` con la fila y el campo; la pantalla
conserva el ultimo borrador valido). Las celdas se leen con `ui.composicion.texto_de_celda`.
`elaborar_borrador` deriva, valora, ajusta el plan (`ajustar_plan`), audita con `REGLAS +
reglas_espacio(espacio, cantidades_escritas)` y calcula el punto de equilibrio y el Estado por fila
(`estado_de_filas`, `estado_de_items`): es el recalculo de RF-52 y lo que mide `scripts/medir_rnf11.py`.

**2. Versiones, en UNA sola `Session`** (RF-53, RF-54, RF-56):

| Funcion | Que hace |
|---|---|
| `abrir_version(sesion, catalogo, proyecto, codigo)` | abre una version como borrador; crea y registra su instantanea si no la tiene (UC-15e); reaudita con R8 a R10 sobre la instantanea del espacio, que **reemplaza** los hallazgos guardados de esas reglas (§8.4) |
| `puede_guardar` / `motivo_para_no_guardar(base, actual, fuente, responsable)` | sin cambios no hay nada que guardar (FR-4); con cambios se exigen fuente y responsable |
| `guardar_version(sesion, catalogo, abierta, borrador, fuente=, responsable=)` | **la funcion de Guardar version de la barra de SF4**: `core.budget.edicion.guardar_edicion` con el gancho que copia las filas `esp_*` con la clave de la version nueva; confirma o deshace todo |
| `restaurar(...)`, `cotizar(...)`, `retirar_cotizacion(...)` | version nueva por restauracion (RF-54) o cotizacion (RF-56); su espacio es el de su `version_origen` |
| `exportar_excel(ruta, resultado, borrador, ...)`, `excel_de_hoja_en_bytes(...)` | **la funcion de Exportar Excel de la barra**: el libro de `exportar_hoja` con las `TablaExportable` del espacio y de los precios; solo se llama al pulsar Exportar |
| `espacio_de_version`, `historial_de_versiones`, `registros_de_version`, `codigo_vigente`, `precios_de_version` | lecturas para las pestanas Trazabilidad y Precios |

**3. Espacio de una version que no crea la hoja.** Restaurar, cotizar y revalorar no copian filas
`esp_*`: `espacio_de_version` sube por `version_origen` hasta la primera version con filas propias; una
version de la hoja o elaborada de cero es el final de la cadena aunque su espacio quede vacio.

Un presupuesto sin espacio (la clinica, TI-001) abre igual que antes de la hoja (FR-5): espacio
vacio, ningun item derivado, solo `items_base`. La hoja deriva agua, datos y electricidad (`TODAS`).

Sin Streamlit, sin `pandas` y sin `ui.caso`; lo vigila
`tests/unit/test_arquitectura.py::test_ui_respeta_sus_importaciones_prohibidas`.
"""  # noqa: E501 (la tabla de funciones lleva una fila por linea)

from __future__ import annotations

import re
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal
from difflib import SequenceMatcher
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from adapters.espacio import (
    ESPECIALIDADES,
    Ambiente,
    Circuito,
    Coord,
    Espacio,
    Especialidad,
    Fuente,
    ModoRecorrido,
    OrigenMedida,
    Punto,
    Recorrido,
    SuperficiePunto,
    SuperficieTramo,
    TipoFuente,
    TipoOrigen,
    TipoPunto,
    Tramo,
    cargar_espacio,
    crear_esquema_espacio,
    derivar,
    guardar_espacio,
)
from adapters.espacio.planos import (
    EstadoImportacion,
    ItemInforme,
    ResultadoImportacion,
    TipoItem,
    cargar_alturas,
    declarar_circuitos,
    fusionar,
)
from adapters.espacio.planos.geometria_plano import reglas_plano
from adapters.espacio.reglas import CantidadEscrita, reglas_espacio
from aplicacion.cifras import CifraInvalida, cifra_escrita, texto_de_cifra
from aplicacion.composicion import (
    ComposicionInvalida,
    decimal_desde_texto,
    filas_desde_composicion,
    texto_de_celda,
)
from aplicacion.errores import HojaInvalida
from aplicacion.estilo import porcentaje
from aplicacion.parametros_de_costo import parametros_de_version
from aplicacion.plan_rendimientos import PlanDemasiadoLargo, plan_que_cabe
from aplicacion.plural import plural
from aplicacion.proyectos import proyecto_por_nombre
from aplicacion.subidas import Subida, guardar_subida
from aplicacion.tablas_medicion import guardar_notas, notas_de_version
from aplicacion.vial import reglas_viales
from core import models
from core.budget import (
    CODIGO_PENDIENTE,
    CambioEditado,
    EstadoEquilibrio,
    PuntoEquilibrio,
    ResultadoElaboracion,
    ResultadoInstantanea,
    TablaExportable,
    asegurar_instantanea,
    cargar_elaboracion,
    cotizar_insumo,
    elaborar,
    exportar_hoja,
    guardar_edicion,
    guardar_presupuesto,
    plan_de_version,
    plan_secuencial,
    punto_equilibrio,
    restaurar_version,
    siguiente_codigo,
    tabla_trazabilidad,
    version_vigente,
)
from core.budget import registros_de_version as registros_de_version_core
from core.budget import retirar_cotizacion as _retirar_cotizacion
from core.budget.curva import FORMATO_PERIODO
from core.budget.instantanea import composiciones_de_version, instantanea_precios
from core.budget.moneda import convertir_version, moneda_del_proyecto
from core.budget.presupuesto import MONEDA_POR_DEFECTO
from core.catalog import Catalogo, CatalogoIncompleto
from core.catalog.empresa import es_heredado, lista_de_referencia
from core.catalog.indices import LADO_POR_DEFECTO, tasa_aplicable, valor_en
from core.catalog.moneda import Erosion, TasaDeclarada, erosion, erosion_por_indice
from core.catalog.moneda import convertir as convertir_monto
from core.catalog.origen import origen_de_precios
from core.contracts import ComposicionAPU, ItemComputo, ParametrosCosto, Severidad
from core.contracts.apu import ResultadoAPU
from core.contracts.item_computo import OrigenTipo
from core.contracts.presupuesto import Presupuesto
from core.verification import REGLAS
from core.verification.informe import DECIMALES_PRESENTACION
from core.verification.precios import estado_por_insumo, reglas_precios
from core.verification.texto import formatear_decimal, normalizar_texto

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.budget import GeneradorPlan, PeriodoPlan
    from core.catalog.origen import OrigenPrecio
    from core.contracts.verificacion import Hallazgo, ReglaVerificacion
    from core.verification.informe import InformeAuditoria
    from core.verification.precios import PrecioAuditado

#: Columnas de cada tabla editable del borrador: la clave interna de cada celda, no su rotulo.
COLUMNAS: dict[str, tuple[str, ...]] = {
    "origenes": ("id", "tipo", "referencia"),
    "ambientes": ("id", "nombre", "x0", "y0", "largo", "ancho", "alto", "origen_id"),
    "fuentes": ("id", "especialidad", "tipo", "ambiente_id", "x", "y", "z", "origen_id"),
    "puntos": (
        "id",
        "nombre",
        "especialidad",
        "tipo",
        "ambiente_id",
        "superficie",
        "x",
        "y",
        "z",
        "fuente_id",
        "circuito_id",
        "especificaciones",
        "origen_id",
    ),
    "tramos": (
        "recorrido_id",
        "punto_id",
        "circuito_id",
        "orden",
        "superficie",
        "empotrado",
        "pendiente",
        "vertices",
    ),
}

#: Rotulo de cada tabla en los mensajes de error.
ROTULOS: dict[str, str] = {
    "origenes": "origenes de medida",
    "ambientes": "ambientes",
    "fuentes": "fuentes",
    "puntos": "puntos",
    "tramos": "vertices de recorridos",
}

#: Tablas editables que muestran la columna Estado, con el prefijo de sus claves `esp_*`.
TABLAS_CON_ESTADO = {"ambientes": "esp_ambientes", "fuentes": "esp_fuentes", "puntos": "esp_puntos"}

#: Rotulo en espanol de cada columna de las tablas editables, para quien no conoce los nombres
#: internos (`ambiente_id`). Solo es de pantalla: los datos y los nombres de columna del editor no
#: cambian (`COLUMNAS`).
ROTULOS_DE_COLUMNA: dict[str, dict[str, str]] = {
    "origenes": {"id": "Código", "tipo": "Tipo de origen", "referencia": "Referencia"},
    "ambientes": {
        "id": "Código",
        "nombre": "Nombre",
        "x0": "Esquina X (m)",
        "y0": "Esquina Y (m)",
        "largo": "Largo (m)",
        "ancho": "Ancho (m)",
        "alto": "Alto (m)",
        "origen_id": "Origen de la medida",
    },
    "fuentes": {
        "id": "Código",
        "especialidad": "Especialidad",
        "tipo": "Tipo de fuente",
        "ambiente_id": "Ambiente",
        "x": "Posición X (m)",
        "y": "Posición Y (m)",
        "z": "Altura (m)",
        "origen_id": "Origen de la medida",
    },
    "puntos": {
        "id": "Código",
        "nombre": "Nombre",
        "especialidad": "Especialidad",
        "tipo": "Tipo de punto",
        "ambiente_id": "Ambiente",
        "superficie": "Superficie",
        "x": "Posición X (m)",
        "y": "Posición Y (m)",
        "z": "Altura (m)",
        "fuente_id": "Fuente que lo alimenta",
        "circuito_id": "Circuito",
        "especificaciones": "Especificaciones",
        "origen_id": "Origen de la medida",
    },
    "tramos": {
        "recorrido_id": "Recorrido",
        "punto_id": "Punto",
        "circuito_id": "Circuito",
        "orden": "Orden del vértice",
        "superficie": "Superficie",
        "empotrado": "Empotrado",
        "pendiente": "Pendiente",
        "vertices": "Vértices",
    },
}

#: Rotulo en espanol de cada valor de las listas cerradas (tipos, especialidades, superficies).
ROTULOS_DE_VALOR: dict[str, str] = {
    # tipo de origen
    "plano": "Plano",
    "dxf": "Archivo DXF",
    "ifc": "Archivo IFC",
    "levantamiento": "Levantamiento en obra",
    "supuesto": "Supuesto",
    "ia": "Propuesta de IA",
    # especialidad
    "agua": "Agua",
    "datos": "Datos",
    "electricidad": "Electricidad",
    # tipo de fuente
    "acometida_agua": "Acometida de agua",
    "montante_agua": "Montante de agua fría",
    "colector_drenaje": "Colector de drenaje",
    "rack": "Rack de datos",
    "tablero": "Tablero eléctrico",
    # tipo de punto ("datos" ya es la especialidad; el punto se llama igual)
    "agua_fria": "Agua fría",
    "drenaje": "Drenaje",
    "tomacorriente": "Tomacorriente",
    "iluminacion": "Iluminación",
    # superficie
    "pared": "Pared",
    "techo": "Techo",
    "piso": "Piso",
    "plafon": "Plafón",
    "bandeja": "Bandeja",
    # empotrado
    "si": "Sí",
    "no": "No",
}


def rotulo_de_valor(valor: str) -> str:
    """El valor interno de una lista cerrada con el nombre que el usuario reconoce; el que no tiene
    rotulo (o el vacio) se devuelve tal cual."""
    return ROTULOS_DE_VALOR.get(valor, valor)


#: Estado de una fila que ningun hallazgo toca.
TEXTO_OK = "OK"

#: Prefijo del `origen_id` de una partida propuesta por el asistente de IA (`ia:<sesion>:<id>`,
#: S4 §5.4): el asistente lo escribe y el Estado de la fila lo muestra como «Propuesta de IA».
PREFIJO_ORIGEN_IA = "ia:"

#: Estado de una fila cuyos items citan partidas sin APU en el catalogo (no es error de medida).
TEXTO_PENDIENTE = "PENDIENTE: sin APU en el catálogo"

_SI, _NO = "si", "no"


@dataclass(frozen=True, slots=True)
class EstadoFila:
    """Estado de una fila editable: su peor severidad (`None` si esta limpia) y un solo texto."""

    severidad: Severidad | None
    texto: str


@dataclass(frozen=True, slots=True)
class ResultadoHoja:
    """Lo que la pantalla pinta de un borrador (spec §5.3).

    `items` son los derivados del espacio (como antes de SF3); `todos` son los que se elaboraron
    (los de la version que no vienen del espacio mas los derivados, con las cantidades escritas a
    mano ya aplicadas) y `estado_items` es el Estado de cada uno por su clave (`claves_de_items`).
    `estado` es el de las filas editables del espacio. `plan` es el plan efectivo con que se hizo
    la curva (ya ajustado a las partidas del presupuesto) y `equilibrio` el punto de equilibrio.
    """

    items: list[ItemComputo]
    elaboracion: ResultadoElaboracion
    estado: dict[str, EstadoFila]
    equilibrio: PuntoEquilibrio
    plan: tuple[PeriodoPlan, ...] | None = None
    todos: list[ItemComputo] = field(default_factory=list)
    estado_items: dict[str, EstadoFila] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class Borrador:
    """Lo que la hoja edita sin persistir (spec §5.3 y §9.2): el borrador completo de una version.

    * `espacio`: el modelo espacial (pestana Espacio y metrajes);
    * `items_base`: los items de la version que no vienen del espacio (la clinica, TI-001);
    * `composiciones`: **la copia de la version** de los APU (DA-SF-7): cantidades de linea,
      insumo elegido y rendimiento se editan aqui, nunca en el catalogo;
    * `parametros`: los de `ParametrosCosto` (FCAS, bono, administracion y utilidad);
    * `plan`: el reparto de cada partida por periodo (`None`: la version no tiene plan);
    * `cantidades`: las cantidades escritas a mano (DA-SF-5), por la clave de su item
      (`claves_de_items`). R8 las marca.
    * `reglas_extra`: R11 y R12 evaluadas al abrir, a la fecha de hoy (S1 §4.3); no son un cambio
      (no cuentan para "cambios sin guardar").
    * `notas`: la nota de medición de cada renglón agregado a mano, por su clave
      (`aplicacion.hoja_partidas`); texto libre que no entra en el cálculo. Se guarda con la
      version (`aplicacion.tablas_medicion`) y vuelve al abrirla.

    Es inmutable: cada edicion produce otro borrador con `dataclasses.replace`, y la pantalla
    compara el vigente con el abierto (`cambios_entre`) para saber si hay algo sin guardar.
    """

    fecha: date
    moneda: str = MONEDA_POR_DEFECTO
    espacio: Espacio = field(default_factory=Espacio)
    items_base: tuple[ItemComputo, ...] = ()
    composiciones: Mapping[str, ComposicionAPU] = field(default_factory=dict)
    parametros: ParametrosCosto = field(default_factory=ParametrosCosto)
    plan: tuple[PeriodoPlan, ...] | None = None
    cantidades: Mapping[str, Decimal] = field(default_factory=dict)
    reglas_extra: tuple[ReglaVerificacion, ...] = field(default=(), compare=False)
    notas: Mapping[str, str] = field(default_factory=dict)


# --- filas -> modelo ----------------------------------------------------------------------------


def _numero(valor: Decimal) -> str:
    """Un decimal sin ceros de relleno ni notacion cientifica (`2.500` -> `2.5`, `1E+1` -> `10`)."""
    texto = format(valor.normalize(), "f")
    return "0" if texto in {"-0", ""} else texto


# --- cifras tecleadas en la hoja (regla de Eugenio, 2026-10-25; resuelve D-8) --------------------
#
# Lo que la persona escribe en una celda o un cuadro de la hoja se lee con la regla única
# (`aplicacion.cifras.cifra_escrita`: coma decimal, punto de miles) y lo que la vista pone en esas
# celdas se escribe igual (`texto_editable`), para que una celda que nadie toca vuelva sin cambio.
# Las tablas de solo lectura, el Excel y los cambios siguen con `_numero` (punto decimal).

#: Las columnas de cifra de las tablas del espacio. `vertices` NO: es la lista «x,y,z; x,y,z» cuya
#: coma separa las coordenadas, así que conserva el punto decimal (decisión declarada en
#: `docs/bitacora/2026-10-25-coma-decimal-punto-miles.md`).
COLUMNAS_CIFRA: dict[str, tuple[str, ...]] = {
    "ambientes": ("x0", "y0", "largo", "ancho", "alto"),
    "fuentes": ("x", "y", "z"),
    "puntos": ("x", "y", "z"),
    "tramos": ("pendiente",),
}


def cifra_de_celda(texto: str, campo: str) -> Decimal:
    """Una cifra tecleada en la hoja, o `ComposicionInvalida` con el campo delante (el prefijo
    «campo: » es el que la pantalla usa para ubicar la celda)."""
    limpio = texto.strip()
    try:
        return cifra_escrita(limpio)
    except CifraInvalida as error:
        if not limpio:
            raise ComposicionInvalida(f"{campo}: {error}") from error
        raise ComposicionInvalida(
            f"{campo}: «{limpio}» no se entiende como número. {error}"
        ) from error


def texto_editable(valor: Decimal) -> str:
    """Un decimal en una celda editable de la hoja: sin ceros de relleno (`_numero`) y con coma
    decimal y punto de miles (`texto_de_cifra`); `cifra_de_celda` lo vuelve a leer igual."""
    return texto_de_cifra(Decimal(_numero(valor)))


def _coords_a_texto(vertices: Iterable[Coord]) -> str:
    return "; ".join(f"{_numero(v.x)},{_numero(v.y)},{_numero(v.z)}" for v in vertices)


def _pares_a_texto(pares: Iterable[tuple[str, str]]) -> str:
    return "; ".join(f"{k}={v}" for k, v in pares)


def _bool_a_texto(valor: bool | None) -> str:
    return "" if valor is None else (_SI if valor else _NO)


def filas_editables_del_espacio(espacio: Espacio) -> dict[str, list[dict[str, str]]]:
    """`filas_desde_espacio` para el editor: las columnas de cifra (`COLUMNAS_CIFRA`) con coma
    decimal y punto de miles (`texto_editable`), como las teclea la persona."""
    filas = filas_desde_espacio(espacio)
    for tabla, columnas in COLUMNAS_CIFRA.items():
        for fila in filas[tabla]:
            for columna in columnas:
                if fila[columna]:
                    fila[columna] = texto_editable(Decimal(fila[columna]))
    return filas


def filas_desde_espacio(espacio: Espacio) -> dict[str, list[dict[str, str]]]:
    """Las cinco tablas editables del borrador, con las celdas como texto exacto."""
    tramos = [
        {
            "recorrido_id": r.id,
            "punto_id": r.punto_id or "",
            "circuito_id": r.circuito_id or "",
            "orden": str(t.orden),
            "superficie": t.superficie.value,
            "empotrado": _bool_a_texto(t.empotrado),
            "pendiente": "" if t.pendiente is None else _numero(t.pendiente),
            "vertices": _coords_a_texto(t.vertices),
        }
        for r in espacio.recorridos
        if r.modo is ModoRecorrido.DECLARADO
        for t in r.tramos
    ]
    return {
        "origenes": [
            {"id": o.id, "tipo": o.tipo.value, "referencia": _pares_a_texto(o.referencia)}
            for o in espacio.origenes
        ],
        "ambientes": [
            {
                "id": a.id,
                "nombre": a.nombre,
                "x0": _numero(a.x0),
                "y0": _numero(a.y0),
                "largo": _numero(a.largo),
                "ancho": _numero(a.ancho),
                "alto": _numero(a.alto),
                "origen_id": a.origen_id,
            }
            for a in espacio.ambientes
        ],
        "fuentes": [
            {
                "id": f.id,
                "especialidad": f.especialidad.value,
                "tipo": f.tipo.value,
                "ambiente_id": f.ambiente_id,
                "x": _numero(f.posicion.x),
                "y": _numero(f.posicion.y),
                "z": _numero(f.posicion.z),
                "origen_id": f.origen_id,
            }
            for f in espacio.fuentes
        ],
        "puntos": [
            {
                "id": p.id,
                "nombre": p.nombre,
                "especialidad": p.especialidad.value,
                "tipo": p.tipo.value,
                "ambiente_id": p.ambiente_id,
                "superficie": p.superficie.value,
                "x": _numero(p.posicion.x),
                "y": _numero(p.posicion.y),
                "z": _numero(p.posicion.z),
                "fuente_id": p.fuente_id or "",
                "circuito_id": p.circuito_id or "",
                "especificaciones": _pares_a_texto(p.especificaciones),
                "origen_id": p.origen_id,
            }
            for p in espacio.puntos
        ],
        "tramos": tramos,
    }


def _enum[E: StrEnum](clase: type[E], valor: str, campo: str) -> E:
    try:
        return clase(valor)
    except ValueError:
        validos = ", ".join(m.value for m in clase)
        raise ValueError(f"{campo}: {valor!r} no es un valor válido ({validos})") from None


def _pares_desde_texto(texto: str, campo: str) -> dict[str, str]:
    pares: dict[str, str] = {}
    for trozo in texto.split(";"):
        if not trozo.strip():
            continue
        clave, igual, valor = trozo.partition("=")
        if not igual or not clave.strip():
            raise ValueError(f"{campo}: {trozo.strip()!r} no tiene la forma clave=valor")
        pares[clave.strip()] = valor.strip()
    return pares


#: Cómo se lee una cifra de una celda del espacio: `cifra_de_celda` (lo que teclea la persona en
#: el editor) o `decimal_desde_texto` (texto de máquina con punto decimal: el asistente de IA, el
#: banco del experimento). Lo elige `espacio_desde_filas(..., tecleado=...)`.
LectorDeCifra = Callable[[str, str], Decimal]


def _coord(x: str, y: str, z: str, campo: str, leer: LectorDeCifra) -> Coord:
    return Coord(leer(x, f"{campo} x"), leer(y, f"{campo} y"), leer(z, f"{campo} z"))


def _vertices(texto: str) -> tuple[Coord, ...]:
    puntos = [p for p in texto.split(";") if p.strip()]
    vertices = []
    for p in puntos:
        partes = p.split(",")
        if len(partes) != 3:
            raise ValueError(f"vertices: {p.strip()!r} no tiene la forma x,y,z")
        # la coma separa coordenadas: los decimales de los vertices van siempre con punto
        vertices.append(_coord(*partes, campo="vertices", leer=decimal_desde_texto))
    if len(vertices) < 2:
        raise ValueError("vertices: un tramo necesita dos vértices x,y,z o más, separados por «;»")
    return tuple(vertices)


def _tri(texto: str, campo: str) -> bool | None:
    if not texto:
        return None
    if texto.lower() not in {_SI, _NO}:
        raise ValueError(f"{campo}: {texto!r} debe ser «si», «no» o quedar vacio")
    return texto.lower() == _SI


def _opcional(texto: str) -> str | None:
    return texto or None


def _celdas(fila: Mapping[str, object], tabla: str) -> dict[str, str]:
    return {c: texto_de_celda(fila, c) for c in COLUMNAS[tabla]}


def _construir[T](
    tabla: str,
    filas: Sequence[Mapping[str, object]],
    fabrica: Callable[[dict[str, str]], T],
) -> list[T]:
    """Una entidad por fila con datos; una fila dinamica en blanco no es un error."""
    construidas: list[T] = []
    for numero, fila in enumerate(filas, start=1):
        celdas = _celdas(fila, tabla)
        if not any(celdas.values()):
            continue
        try:
            construidas.append(fabrica(celdas))
        except (ValueError, TypeError, ComposicionInvalida) as error:
            raise HojaInvalida(f"{ROTULOS[tabla]}, fila {numero}: {error}") from error
    return construidas


def _origen(c: dict[str, str]) -> OrigenMedida:
    return OrigenMedida(
        id=c["id"],
        tipo=_enum(TipoOrigen, c["tipo"], "tipo"),
        referencia=_pares_desde_texto(c["referencia"], "referencia"),
    )


def _ambiente(c: dict[str, str], leer: LectorDeCifra) -> Ambiente:
    d = {k: leer(c[k], k) for k in COLUMNAS_CIFRA["ambientes"]}
    return Ambiente(id=c["id"], nombre=c["nombre"], origen_id=c["origen_id"], **d)


def _fuente(c: dict[str, str], leer: LectorDeCifra) -> Fuente:
    return Fuente(
        id=c["id"],
        especialidad=_enum(Especialidad, c["especialidad"] or "agua", "especialidad"),
        tipo=_enum(TipoFuente, c["tipo"], "tipo"),
        ambiente_id=c["ambiente_id"],
        posicion=_coord(c["x"], c["y"], c["z"], "posicion", leer),
        origen_id=c["origen_id"],
    )


def _punto(c: dict[str, str], leer: LectorDeCifra) -> Punto:
    return Punto(
        id=c["id"],
        nombre=c["nombre"],
        especialidad=_enum(Especialidad, c["especialidad"] or "agua", "especialidad"),
        tipo=_enum(TipoPunto, c["tipo"], "tipo"),
        ambiente_id=c["ambiente_id"],
        superficie=_enum(SuperficiePunto, c["superficie"], "superficie"),
        posicion=_coord(c["x"], c["y"], c["z"], "posicion", leer),
        fuente_id=_opcional(c["fuente_id"]),
        circuito_id=_opcional(c["circuito_id"]),
        especificaciones=_pares_desde_texto(c["especificaciones"], "especificaciones"),
        origen_id=c["origen_id"],
    )


def _tramo(c: dict[str, str], leer: LectorDeCifra) -> tuple[str, str | None, str | None, Tramo]:
    if not c["recorrido_id"]:
        raise ValueError("recorrido_id: el tramo debe nombrar su recorrido")
    try:
        orden = int(c["orden"])
    except ValueError:
        raise ValueError(f"orden: {c['orden']!r} no es un entero") from None
    tramo = Tramo(
        orden=orden,
        superficie=_enum(SuperficieTramo, c["superficie"], "superficie"),
        vertices=_vertices(c["vertices"]),
        empotrado=_tri(c["empotrado"], "empotrado"),
        pendiente=leer(c["pendiente"], "pendiente") if c["pendiente"] else None,
    )
    return c["recorrido_id"], _opcional(c["punto_id"]), _opcional(c["circuito_id"]), tramo


def _destino(punto: str | None, circuito: str | None) -> str:
    if punto and circuito:
        return f"al punto {punto!r} y al circuito {circuito!r}"
    if punto:
        return f"al punto {punto!r}"
    return f"al circuito {circuito!r}" if circuito else "a ningún punto ni circuito"


def _recorridos_declarados(
    filas: Sequence[Mapping[str, object]], leer: LectorDeCifra
) -> list[Recorrido]:
    """Los recorridos de la tabla de vértices: el destino de un recorrido es el de su primer tramo;
    un tramo que no nombra destino lo sigue y uno que nombra otro es `HojaInvalida` (L7)."""
    por_recorrido: dict[str, tuple[str | None, str | None, list[Tramo]]] = {}
    for rid, punto, circuito, tramo in _construir("tramos", filas, partial(_tramo, leer=leer)):
        primero, primer_circuito, tramos = por_recorrido.setdefault(rid, (punto, circuito, []))
        if (punto or circuito) and (punto, circuito) != (primero, primer_circuito):
            raise HojaInvalida(
                f"{ROTULOS['tramos']}: el recorrido {rid!r} va "
                f"{_destino(primero, primer_circuito)} en un tramo y {_destino(punto, circuito)} "
                "en otro; todos sus tramos van al mismo punto o circuito"
            )
        tramos.append(tramo)
    try:
        return [
            Recorrido(
                id=rid,
                modo=ModoRecorrido.DECLARADO,
                punto_id=punto,
                circuito_id=circuito,
                tramos=tuple(tramos),
            )
            for rid, (punto, circuito, tramos) in por_recorrido.items()
        ]
    except ValueError as error:
        raise HojaInvalida(f"{ROTULOS['tramos']}: {error}") from error


def espacio_desde_filas(
    filas: Mapping[str, Sequence[Mapping[str, object]]],
    base: Espacio | None = None,
    *,
    tecleado: bool = False,
) -> Espacio:
    """El borrador que describen las tablas del editor, o `HojaInvalida` con la fila culpable.

    `base` aporta lo que el editor no muestra: circuitos, sobrescrituras de segmento y recorridos
    propuestos (los declarados salen de la tabla de vertices). Una tabla ausente de `filas` cuenta
    como vacia.

    `tecleado=True` es el editor de la hoja: las columnas de cifra (`COLUMNAS_CIFRA`) se leen con
    la regla de lo que teclea la persona (coma decimal, punto de miles; `cifra_de_celda`). Sin él,
    las celdas son texto de máquina con punto decimal (`filas_desde_espacio`, el asistente de IA):
    leerlas con la regla convertiría «1.125» metros en mil ciento veinticinco.
    """
    base = base if base is not None else Espacio()
    leer: LectorDeCifra = cifra_de_celda if tecleado else decimal_desde_texto
    declarados = _recorridos_declarados(filas.get("tramos", ()), leer)
    nombres = {r.id for r in declarados}
    puntos = tuple(_construir("puntos", filas.get("puntos", ()), partial(_punto, leer=leer)))
    existentes = {p.id for p in puntos}
    # un recorrido propuesto no guarda datos: solo marca que el punto usa el camino que propone la
    # hoja; si el punto se quita de la tabla, su recorrido propuesto se va con el
    propuestos = [
        r
        for r in base.recorridos
        if r.modo is ModoRecorrido.PROPUESTO
        and r.id not in nombres
        and (r.punto_id is None or r.punto_id in existentes)
    ]
    try:
        return Espacio(
            origenes=tuple(_construir("origenes", filas.get("origenes", ()), _origen)),
            ambientes=tuple(
                _construir("ambientes", filas.get("ambientes", ()), partial(_ambiente, leer=leer))
            ),
            fuentes=tuple(
                _construir("fuentes", filas.get("fuentes", ()), partial(_fuente, leer=leer))
            ),
            circuitos=base.circuitos,
            puntos=puntos,
            recorridos=(*propuestos, *declarados),
            sobrescrituras=base.sobrescrituras,
        )
    except ValueError as error:
        if isinstance(error, HojaInvalida):
            raise
        raise HojaInvalida(str(error)) from error


# --- derivacion y elaboracion -------------------------------------------------------------------


def borrador_de_version(sesion: Session, version_id: int) -> Espacio:
    """El espacio guardado de una version; vacio si no tiene o si la base es anterior a la hoja.

    Lee y no escribe (FR-5): una clinica o TI-001 sin tablas `esp_*` abren con la hoja vacia.
    """
    return cargar_espacio(sesion, version_id)


#: Las tres especialidades que deriva la hoja (agua, datos y electricidad), en este orden.
TODAS: tuple[str, ...] = ESPECIALIDADES


def items_del_borrador(
    espacio: Espacio, especialidad: str | Iterable[str] = Especialidad.AGUA.value
) -> list[ItemComputo]:
    """Los `ItemComputo` que deriva el borrador para una especialidad o para varias, en el orden
    pedido (`TODAS` pide las tres). Vacio si no hay espacio (FR-1)."""
    if isinstance(especialidad, str):
        return derivar(espacio, especialidad)
    return [item for una in especialidad for item in derivar(espacio, una)]


def composiciones_del_catalogo(
    catalogo: Catalogo, items: Sequence[ItemComputo], fecha: date
) -> dict[str, ComposicionAPU]:
    """Las composiciones que el catalogo tiene para los codigos de `items`, a `fecha`.

    Un codigo sin partida no esta en el resultado: `elaborar` lo deja pendiente y el informe lo
    declara (UC-01 3a), igual que `ui.elaboracion.elaborar_desde_catalogo`.
    """
    existentes = {partida.codigo for partida in catalogo.partidas()}
    codigos = [c for c in dict.fromkeys(i.codigo_partida for i in items) if c in existentes]
    return catalogo.composiciones(codigos, fecha=fecha)


def elaborar_hoja(
    espacio: Espacio,
    composiciones: Mapping[str, ComposicionAPU],
    *,
    codigo: str,
    fecha: date,
    especialidad: str | Iterable[str] = Especialidad.AGUA.value,
    items_base: Sequence[ItemComputo] = (),
    parametros: ParametrosCosto | None = None,
    moneda: str = MONEDA_POR_DEFECTO,
    plan: Sequence[PeriodoPlan] | GeneradorPlan | None = plan_secuencial,
    cantidades: Mapping[str, Decimal] | None = None,
    reglas_extra: Sequence[ReglaVerificacion] = (),
) -> ResultadoHoja:
    """Deriva, elabora y audita el borrador: `REGLAS + reglas_espacio(espacio)`, siempre.

    `items_base` son los items de la version que no vienen del espacio (la clinica, TI-001, o las
    cantidades escritas a mano): se elaboran junto a los derivados. Con espacio vacio y sin
    `items_base` el presupuesto sale vacio y el Estado, `{}` (FR-1).

    `cantidades` son las cantidades escritas a mano por clave de item (DA-SF-5): el item deja de
    ser de regla y R8 lo marca. Un `plan` ya escrito se ajusta a las partidas valoradas
    (`ajustar_plan`); sin plan (`None`) no hay curva. El punto de equilibrio sale siempre.
    """
    parametros = parametros if parametros is not None else ParametrosCosto()
    derivados = items_del_borrador(espacio, especialidad)
    sin_escribir = [*items_base, *derivados]
    todos = _con_cantidades(sin_escribir, cantidades or {})
    escritas = _cantidades_escritas(sin_escribir, cantidades or {})
    if plan is not None and not callable(plan):
        valoradas = [i.codigo_partida for i in todos if i.codigo_partida in composiciones]
        plan = ajustar_plan(plan, valoradas)
    usado: list[tuple[PeriodoPlan, ...]] = []
    plan_final: Sequence[PeriodoPlan] | GeneradorPlan | None = plan
    if callable(plan):
        generador = plan

        def plan_capturado(presupuesto):
            reparto = tuple(generador(presupuesto))
            usado.append(reparto)
            return reparto

        plan_final = plan_capturado
    elaboracion = elaborar(
        todos,
        composiciones,
        parametros,
        codigo=codigo,
        fecha=fecha,
        moneda=moneda,
        plan=plan_final,
        reglas=(*REGLAS, *reglas_espacio(espacio, escritas), *reglas_plano(espacio), *reglas_extra),
    )
    if usado:
        efectivo: tuple[PeriodoPlan, ...] | None = usado[0]
    else:
        efectivo = None if plan_final is None else tuple(plan_final)
    return ResultadoHoja(
        items=derivados,
        elaboracion=elaboracion,
        estado=estado_de_filas(espacio, elaboracion.informe),
        equilibrio=punto_equilibrio(elaboracion.presupuesto, parametros),
        plan=efectivo,
        todos=todos,
        estado_items=estado_de_items(todos, elaboracion.informe),
    )


def elaborar_borrador(
    borrador: Borrador, codigo: str = "HOJA", especialidad: str | Iterable[str] = TODAS
) -> ResultadoHoja:
    """Elabora el borrador completo (RF-52): lo que cambia al aplicar una edicion, sin persistir.

    Es la unica via de la pantalla, de `guardar_version` y de `scripts/medir_rnf11.py`: deriva,
    valora con la copia de composiciones del borrador, ajusta el plan, audita con R1 a R10 y
    calcula el punto de equilibrio. `codigo` es el de la version que saldra si se guarda.
    """
    return elaborar_hoja(
        borrador.espacio,
        borrador.composiciones,
        codigo=codigo,
        fecha=borrador.fecha,
        especialidad=especialidad,
        items_base=borrador.items_base,
        parametros=borrador.parametros,
        moneda=borrador.moneda,
        plan=borrador.plan,
        cantidades=borrador.cantidades,
        reglas_extra=borrador.reglas_extra,
    )


# --- items, claves y cantidades escritas a mano -------------------------------------------------


def claves_de_items(items: Sequence[ItemComputo]) -> list[str]:
    """La clave estable de cada item: `partida|origen_id`, con `#2`, `#3`... si se repite.

    Es la identidad con que se escribe una cantidad a mano y con que el Estado y el registro de
    cambios nombran un renglon del presupuesto.
    """
    vistas: dict[str, int] = {}
    claves: list[str] = []
    for item in items:
        base = f"{item.codigo_partida}|{item.origen_id}"
        veces = vistas.get(base, 0) + 1
        vistas[base] = veces
        claves.append(base if veces == 1 else f"{base}#{veces}")
    return claves


def _con_cantidades(
    items: Sequence[ItemComputo], cantidades: Mapping[str, Decimal]
) -> list[ItemComputo]:
    """Los items con las cantidades escritas aplicadas. Un item escrito a mano deja de ser de
    la regla que lo derivo y declara como regla su propio valor (`"9"`): R1 compara la cantidad
    con su regla (seria un falso ERROR) o, sin regla, advierte que es manual, y la marca de la
    cantidad escrita es de R8 (DA-SF-5), no de R1. Una clave sin item se ignora."""
    if not cantidades:
        return list(items)
    return [
        replace(
            item,
            cantidad=cantidades[clave],
            origen_tipo=OrigenTipo.MANUAL,
            regla=_numero(cantidades[clave]),
            parametros={},
        )
        if clave in cantidades and cantidades[clave] != item.cantidad
        else item
        for clave, item in zip(claves_de_items(items), items, strict=True)
    ]


def _cantidades_escritas(
    items: Sequence[ItemComputo], cantidades: Mapping[str, Decimal]
) -> list[CantidadEscrita]:
    return [
        CantidadEscrita(item.codigo_partida, item.origen_id, item.cantidad, cantidades[clave])
        for clave, item in zip(claves_de_items(items), items, strict=True)
        if clave in cantidades and cantidades[clave] != item.cantidad
    ]


def items_sin_escribir(borrador: Borrador) -> list[ItemComputo]:
    """Los items del borrador con la cantidad calculada o guardada (sin lo escrito a mano): el
    valor con que `cantidades_desde_filas` compara cada fila de la tabla del Presupuesto."""
    return [*borrador.items_base, *items_del_borrador(borrador.espacio, TODAS)]


def items_elaborados(borrador: Borrador) -> list[ItemComputo]:
    """Los items que se elaboran: los de la version que no vienen del espacio, los derivados del
    espacio y las cantidades escritas a mano ya aplicadas (DA-SF-5)."""
    return _con_cantidades(items_sin_escribir(borrador), borrador.cantidades)


def claves_propias(borrador: Borrador) -> list[str]:
    """Las claves de los renglones de la version que no vienen del espacio (`items_base`), en su
    orden: los que se quitan con «Quitar» y los unicos que llevan nota de medicion."""
    return claves_de_items(items_sin_escribir(borrador))[: len(borrador.items_base)]


def notas_propias(borrador: Borrador) -> dict[str, str]:
    """Las notas de medicion del borrador que son de un renglon propio (las que se guardan)."""
    propias = set(claves_propias(borrador))
    return {clave: nota for clave, nota in borrador.notas.items() if clave in propias}


def partidas_sin_composicion(borrador: Borrador) -> set[str]:
    """Los codigos de las partidas que se elaboran y todavia no tienen composicion en el
    borrador: las que `completar_composiciones` busca en el catalogo."""
    return {
        i.codigo_partida
        for i in items_elaborados(borrador)
        if i.codigo_partida not in borrador.composiciones
    }


def cantidades_escritas(borrador: Borrador) -> list[CantidadEscrita]:
    """Las cantidades que el borrador escribe a mano y difieren de la calculada o guardada."""
    return _cantidades_escritas(items_sin_escribir(borrador), borrador.cantidades)


def cantidades_desde_filas(
    filas: Sequence[Mapping[str, object]], items: Sequence[ItemComputo]
) -> dict[str, Decimal]:
    """Las cantidades escritas a mano que describe la tabla del Presupuesto, por clave de item.

    La tabla tiene la `clave` de cada item y su `cantidad` editable; solo cuentan las filas cuyo
    valor difiere del calculado (`items`, los de `items_sin_escribir`). `HojaInvalida` con la fila
    culpable si no es un numero no negativo.
    """
    por_clave = dict(zip(claves_de_items(items), items, strict=True))
    escritas: dict[str, Decimal] = {}
    for numero, fila in enumerate(filas, start=1):
        clave = texto_de_celda(fila, "clave")
        item = por_clave.get(clave)
        if item is None:
            continue
        donde = f"presupuesto, fila {numero} ({item.codigo_partida})"
        try:
            valor = cifra_de_celda(texto_de_celda(fila, "cantidad"), "cantidad")
        except ComposicionInvalida as error:
            raise HojaInvalida(f"{donde}: {error}") from error
        if valor < 0:
            raise HojaInvalida(
                f"{donde}: la cantidad no puede ser negativa; escriba cero o una cantidad positiva"
            )
        if valor != item.cantidad:
            escritas[clave] = valor
    return escritas


# --- edicion del APU en la copia de la version (DA-SF-7) -----------------------------------------


def filas_de_apu(
    composicion: ComposicionAPU,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Las tres tablas de texto de un APU (materiales, equipos, mano de obra) para el editor.

    Solo la `cantidad` de cada linea y el rendimiento se editan en la hoja: el resto de las
    columnas son del insumo (su precio sale de la lista de la version, pestana Precios)."""
    return filas_desde_composicion(composicion)


def filtrar_partidas(
    codigos: Sequence[str], descripciones: Mapping[str, str], texto: str
) -> list[str]:
    """Los codigos cuyo codigo o descripcion contienen `texto`, sin acentos ni mayusculas
    (PLAN_SILICE_UI, tarea 6). Sin texto, todos; el orden de `codigos` se conserva."""
    buscado = normalizar_texto(texto).strip()
    if not buscado:
        return list(codigos)
    return [
        c
        for c in codigos
        if buscado in normalizar_texto(c) or buscado in normalizar_texto(descripciones.get(c, ""))
    ]


def filas_de_cierre(
    r: ResultadoAPU, parametros: ParametrosCosto, moneda: str
) -> list[dict[str, str]]:
    """El cierre de una partida, del costo directo al precio unitario, con la misma cascada de
    `core.costing.motor.calcular_apu` (montos por unidad de partida)."""

    def monto(valor: Decimal) -> str:
        return f"{formatear_decimal(valor, DECIMALES_PRESENTACION)} {moneda}"

    return [
        {"Concepto": "Materiales", "Monto": monto(r.materiales), "Nota": "completos"},
        {"Concepto": "Equipos", "Monto": monto(r.equipos), "Nota": "entre el rendimiento"},
        {
            "Concepto": "Mano de obra",
            "Monto": monto(r.mano_obra),
            "Nota": (
                f"FCAS {texto_numero(parametros.fcas)} y bono "
                f"{texto_numero(parametros.bono_alimentacion)}, entre el rendimiento"
            ),
        },
        {"Concepto": "= Costo directo", "Monto": monto(r.costo_directo), "Nota": ""},
        {
            "Concepto": "+ Administración",
            "Monto": monto(r.con_administracion - r.costo_directo),
            "Nota": f"{porcentaje(parametros.administracion)} del costo directo",
        },
        {"Concepto": "= Con administración", "Monto": monto(r.con_administracion), "Nota": ""},
        {
            "Concepto": "+ Utilidad",
            "Monto": monto(r.precio_unitario - r.con_administracion),
            "Nota": f"{porcentaje(parametros.utilidad)} en cascada",
        },
        {"Concepto": "= Precio unitario", "Monto": monto(r.precio_unitario), "Nota": ""},
    ]


def _cantidades_de_tabla(
    filas: Sequence[Mapping[str, object]], grupo: str, esperadas: int
) -> list[Decimal]:
    if len(filas) != esperadas:
        raise HojaInvalida(
            f"{grupo}: la tabla tiene {plural(len(filas), 'línea', 'líneas')} y el APU "
            f"{esperadas}; en la hoja solo se edita la cantidad de cada línea (para agregar o "
            "quitar una, use Componer)"
        )
    cantidades = []
    for numero, fila in enumerate(filas, start=1):
        donde = f"{grupo}, fila {numero}"
        try:
            valor = cifra_de_celda(texto_de_celda(fila, "cantidad"), f"{donde}: cantidad")
        except ComposicionInvalida as error:
            raise HojaInvalida(str(error)) from error
        if valor < 0:
            raise HojaInvalida(f"{donde}: la cantidad no puede ser negativa")
        cantidades.append(valor)
    return cantidades


def composicion_con_cantidades(
    base: ComposicionAPU,
    materiales: Sequence[Mapping[str, object]],
    equipos: Sequence[Mapping[str, object]],
    mano_obra: Sequence[Mapping[str, object]],
    rendimiento: str,
) -> ComposicionAPU:
    """El APU `base` con las cantidades de linea de las tres tablas y el rendimiento escritos.

    Solo cambian la cantidad de cada linea y el rendimiento; descripcion, unidad, precio y
    depreciacion son los de `base`. `HojaInvalida` dice la tabla, la fila y el campo.
    """
    cant_m = _cantidades_de_tabla(materiales, "materiales", len(base.materiales))
    cant_e = _cantidades_de_tabla(equipos, "equipos", len(base.equipos))
    cant_o = _cantidades_de_tabla(mano_obra, "mano de obra", len(base.mano_obra))
    try:
        valor = cifra_de_celda(rendimiento, "rendimiento")
        return replace(
            base,
            rendimiento=valor,
            materiales=tuple(
                replace(linea, cantidad=c) for linea, c in zip(base.materiales, cant_m, strict=True)
            ),
            equipos=tuple(
                replace(linea, cantidad=c) for linea, c in zip(base.equipos, cant_e, strict=True)
            ),
            mano_obra=tuple(
                replace(linea, cantidad=c) for linea, c in zip(base.mano_obra, cant_o, strict=True)
            ),
        )
    except (ComposicionInvalida, ValueError) as error:
        raise HojaInvalida(str(error)) from error


@dataclass(frozen=True, slots=True)
class FilaInsumo:
    """Un insumo del catalogo con el precio que tiene en la lista de la version."""

    codigo: str
    descripcion: str
    unidad: str
    precio: Decimal


#: Los tres tipos de linea de un APU, como los llama el catalogo.
TIPOS_DE_LINEA = ("material", "equipo", "mano_obra")


def insumos_candidatos(
    sesion: Session, proyecto: str, codigo: str, tipo: str, texto: str, limite: int = 20
) -> list[FilaInsumo]:
    """Los insumos de `tipo` cuya descripcion contiene `texto` y que la lista de la version
    valora, con ese precio: los que se pueden elegir para una linea de un APU (spec §9.2).

    Ordenados por descripcion; a lo sumo `limite`. Sin `texto`, los primeros.
    """
    lista = _modelo(sesion, proyecto, codigo).lista_precios
    consulta = (
        select(models.Insumo, models.PrecioInsumo.precio)
        .join(models.PrecioInsumo, models.PrecioInsumo.insumo_id == models.Insumo.id)
        .where(models.PrecioInsumo.lista_id == lista.id, models.Insumo.tipo == tipo)
        .order_by(models.Insumo.descripcion, models.Insumo.id)
        .limit(limite)
    )
    if texto.strip():
        consulta = consulta.where(models.Insumo.descripcion.ilike(f"%{texto.strip()}%"))
    return [
        FilaInsumo(insumo.codigo, insumo.descripcion, insumo.unidad or "", precio)
        for insumo, precio in sesion.execute(consulta)
    ]


def cambiar_insumo(
    composicion: ComposicionAPU, tipo: str, indice: int, insumo: FilaInsumo
) -> ComposicionAPU:
    """El APU con la linea `indice` (desde 0) del grupo `tipo` apuntando a otro insumo: toma su
    descripcion, su unidad y su precio; conserva la cantidad (y la depreciacion de un equipo)."""
    if tipo not in TIPOS_DE_LINEA:
        raise HojaInvalida(f"tipo de línea {tipo!r} desconocido; se espera uno de {TIPOS_DE_LINEA}")
    grupo = {
        "material": composicion.materiales,
        "equipo": composicion.equipos,
        "mano_obra": composicion.mano_obra,
    }[tipo]
    if not 0 <= indice < len(grupo):
        raise HojaInvalida(
            f"la línea {indice + 1} no existe: el grupo {tipo} tiene "
            f"{plural(len(grupo), 'línea', 'líneas')}"
        )
    linea = grupo[indice]
    if tipo == "material":
        nueva = replace(
            linea, descripcion=insumo.descripcion, unidad=insumo.unidad, precio=insumo.precio
        )
    elif tipo == "equipo":
        nueva = replace(linea, descripcion=insumo.descripcion, precio=insumo.precio)
    else:
        nueva = replace(linea, descripcion=insumo.descripcion, sueldo=insumo.precio)
    cambiado = (*grupo[:indice], nueva, *grupo[indice + 1 :])
    campo = {"material": "materiales", "equipo": "equipos", "mano_obra": "mano_obra"}[tipo]
    try:
        return replace(composicion, **{campo: cambiado})
    except ValueError as error:
        raise HojaInvalida(str(error)) from error


# --- tablas calculadas de la pantalla -----------------------------------------------------------


def filas_del_presupuesto(resultado: ResultadoHoja) -> list[dict[str, str]]:
    """Una fila por renglon del presupuesto, como texto: `clave`, `partida`, `descripcion`,
    `unidad`, `cantidad` (exacta), `pu`, `total` (a dos decimales) y `estado`.

    Una partida sin APU (pendiente) sale sin `pu` ni `total`. Las columnas `pu`, `total` y
    `estado` son calculadas: la pantalla las pinta aparte de la `cantidad`, que es la editable.
    """
    valorados = resultado.elaboracion.presupuesto.partidas
    por_clave = dict(zip(claves_de_items([p.item for p in valorados]), valorados, strict=True))
    filas = []
    for clave, item in zip(claves_de_items(resultado.todos), resultado.todos, strict=True):
        renglon = por_clave.get(clave)
        estado = resultado.estado_items.get(clave, EstadoFila(None, TEXTO_OK))
        filas.append(
            {
                "clave": clave,
                "partida": item.codigo_partida,
                "descripcion": item.descripcion,
                "unidad": item.unidad,
                "cantidad": _numero(item.cantidad),
                "pu": ""
                if renglon is None
                else formatear_decimal(renglon.resultado.precio_unitario, DECIMALES_PRESENTACION),
                "total": ""
                if renglon is None
                else formatear_decimal(renglon.total, DECIMALES_PRESENTACION),
                "estado": estado.texto,
            }
        )
    return filas


def filas_de_curva(presupuesto: Presupuesto) -> list[dict[str, str]]:
    """La curva de inversion como texto: `periodo` (sin los codigos de partida), `monto`,
    `acumulado` y `porcentaje` acumulado, a dos decimales."""
    filas = []
    for punto in presupuesto.curva:
        porcion = punto.acumulado / presupuesto.total * 100 if presupuesto.total else Decimal(0)
        filas.append(
            {
                "periodo": _CODIGOS_AL_FINAL.sub("", punto.periodo),
                "monto": formatear_decimal(punto.monto, DECIMALES_PRESENTACION),
                "acumulado": formatear_decimal(punto.acumulado, DECIMALES_PRESENTACION),
                "porcentaje": formatear_decimal(porcion, DECIMALES_PRESENTACION),
            }
        )
    return filas


# --- parametros ---------------------------------------------------------------------------------

#: Los campos de `ParametrosCosto` que la pestana Parametros edita (no se agregan nuevos).
CAMPOS_PARAMETROS = ("fcas", "bono_alimentacion", "administracion", "utilidad")


def parametros_desde_texto(textos: Mapping[str, str]) -> ParametrosCosto:
    """Los `ParametrosCosto` que escriben los cuadros de texto; `HojaInvalida` dice el campo."""
    try:
        return ParametrosCosto(
            **{c: cifra_de_celda(textos.get(c, ""), c) for c in CAMPOS_PARAMETROS}
        )
    except (ComposicionInvalida, ValueError) as error:
        raise HojaInvalida(f"parametros: {error}") from error


# --- plan ---------------------------------------------------------------------------------------


def ajustar_plan(plan: Sequence[PeriodoPlan], codigos: Iterable[str]) -> list[PeriodoPlan]:
    """El plan con exactamente las partidas `codigos`: conserva el reparto de las que ya estaban,
    quita las que ya no estan (y los periodos que quedan vacios) y agrega un periodo de cierre
    por cada partida nueva, ejecutada al 100 %.

    Asi editar el espacio (agregar o quitar una partida) no rompe la curva con `PlanInvalido`.
    """
    codigos = list(dict.fromkeys(codigos))
    presentes = set(codigos)
    periodos: list[PeriodoPlan] = []
    for etiqueta, reparto in plan:
        filtrado = tuple((c, f) for c, f in reparto if c in presentes)
        if filtrado or not reparto:
            periodos.append((etiqueta, filtrado))
    cubiertos = {c for _, reparto in periodos for c, _ in reparto}
    siguiente = len(plan)
    for codigo in codigos:
        if codigo not in cubiertos:
            siguiente += 1
            periodos.append((FORMATO_PERIODO.format(n=siguiente), ((codigo, Decimal(1)),)))
    return periodos


def con_plan_secuencial(borrador: Borrador) -> Borrador:
    """El borrador con un plan secuencial: una partida por periodo, al 100 %, en el orden del
    presupuesto (`core.budget.plan_secuencial`). Para una version que no tiene plan."""
    presupuesto = elaborar_borrador(replace(borrador, plan=None)).elaboracion.presupuesto
    return replace(borrador, plan=tuple(plan_secuencial(presupuesto)))


def con_plan_por_rendimientos(borrador: Borrador) -> Borrador:
    """El borrador con el plan desde los rendimientos (Tarea 21): la duracion de cada partida es
    su cantidad entre el rendimiento de su APU, una cuadrilla, encadenadas en el orden del
    presupuesto. El que se propone al guardar la primera version (decision 4 del plan, choque 10).

    Va en la primera unidad que cabe en la matriz, dias, semanas o meses
    (`aplicacion.plan_rendimientos.plan_que_cabe`, D-2 de la prueba de punta a punta del
    2026-11-13), como la ruta del producto (`aplicacion.hoja_guardado`); si ni en meses cabe,
    `HojaInvalida` con la salida."""
    try:
        plan, _, _ = plan_que_cabe(items_elaborados(borrador), borrador.composiciones)
    except PlanDemasiadoLargo as error:
        raise HojaInvalida(str(error)) from None
    return replace(borrador, plan=tuple(plan))


def plan_como_filas(
    plan: Sequence[PeriodoPlan], codigos: Sequence[str]
) -> tuple[list[str], list[dict[str, str]]]:
    """La matriz del plan para el editor: una fila por partida y una columna por periodo.

    Devuelve las etiquetas de los periodos (unicas: si dos coinciden, la segunda lleva ` (2)`) y
    las filas `{"partida": codigo, etiqueta: fraccion}` con la fraccion como texto.
    """
    etiquetas: list[str] = []
    for etiqueta, _ in plan:
        candidata, n = etiqueta, 1
        while candidata in etiquetas:
            n += 1
            candidata = f"{etiqueta} ({n})"
        etiquetas.append(candidata)
    filas = []
    for codigo in codigos:
        fila = {"partida": codigo}
        for etiqueta, (_, reparto) in zip(etiquetas, plan, strict=True):
            fila[etiqueta] = _numero(sum((f for c, f in reparto if c == codigo), Decimal(0)))
        filas.append(fila)
    return etiquetas, filas


def plan_desde_filas(
    filas: Sequence[Mapping[str, object]], etiquetas: Sequence[str]
) -> list[PeriodoPlan]:
    """El plan que describe la matriz del editor, o `HojaInvalida`: cada periodo lleva su propia
    etiqueta (L5), cada partida debe sumar exactamente 1 y ninguna fraccion puede ser negativa. Una
    celda vacia es 0."""
    repetida = next((e for i, e in enumerate(etiquetas) if e in etiquetas[:i]), None)
    if repetida is not None:
        raise HojaInvalida(
            f"plan: el período «{repetida}» está repetido: cada período lleva su propia etiqueta"
        )
    reparto: dict[str, list[tuple[str, Decimal]]] = {etiqueta: [] for etiqueta in etiquetas}
    for fila in filas:
        codigo = texto_de_celda(fila, "partida")
        if not codigo:
            continue
        suma = Decimal(0)
        for etiqueta in etiquetas:
            texto = texto_de_celda(fila, etiqueta) or "0"
            try:
                fraccion = cifra_de_celda(texto, etiqueta)
            except ComposicionInvalida as error:
                raise HojaInvalida(f"plan, partida {codigo}: {error}") from error
            if fraccion < 0:
                raise HojaInvalida(
                    f"plan, partida {codigo}: la fracción de {etiqueta} no puede ser negativa"
                )
            suma += fraccion
            if fraccion > 0:
                reparto[etiqueta].append((codigo, fraccion))
        if suma != Decimal(1):
            raise HojaInvalida(
                f"plan, partida {codigo}: las fracciones suman {texto_editable(suma)} y deben "
                "sumar exactamente 1; repártala entre los períodos hasta completar 1"
            )
    return [(etiqueta, tuple(reparto[etiqueta])) for etiqueta in etiquetas]


# --- punto de equilibrio ------------------------------------------------------------------------

_CODIGOS_AL_FINAL = re.compile(r"\s*\[[^\[\]]*\]\s*$")


def texto_equilibrio(pe: PuntoEquilibrio) -> str:
    """La salida declarada de cada caso del punto de equilibrio (spec §9.4), en una frase."""
    if pe.estado is EstadoEquilibrio.NO_APLICABLE:
        return "El presupuesto no tiene ventas: el punto de equilibrio no aplica."
    if pe.estado is EstadoEquilibrio.NO_EXISTE:
        return (
            "No existe punto de equilibrio: el margen de contribución no es positivo "
            "(los costos directos igualan o superan las ventas)."
        )
    if pe.estado is EstadoEquilibrio.NO_SE_ALCANZA:
        punto = formatear_decimal(pe.punto, DECIMALES_PRESENTACION)
        venta = formatear_decimal(pe.venta, DECIMALES_PRESENTACION)
        return f"El punto de equilibrio ({punto}) no se alcanza dentro del contrato ({venta})."
    if pe.periodo is None or pe.fraccion_periodo is None:
        return "Sin curva de inversión: el punto de equilibrio no se ubica en el plan."
    periodo = _CODIGOS_AL_FINAL.sub("", pe.periodo)
    avance = formatear_decimal(pe.fraccion_periodo * 100, 0)
    return f"Se alcanza en {periodo}, al {avance} % de ese período."


# --- cambios entre dos borradores ---------------------------------------------------------------

_TABLAS_ESP = {
    "origenes": "esp_origenes",
    "ambientes": "esp_ambientes",
    "fuentes": "esp_fuentes",
    "puntos": "esp_puntos",
    "tramos": "esp_tramos",
}
_LLAVES = {
    "origenes": ("id",),
    "ambientes": ("id",),
    "fuentes": ("id",),
    "puntos": ("id",),
    "tramos": ("recorrido_id", "orden"),
}


def _clave_de_fila(tabla: str, fila: Mapping[str, str]) -> str:
    return _TABLAS_ESP[tabla] + ":" + "#".join(fila[c] for c in _LLAVES[tabla])


def _resumen_de_fila(fila: Mapping[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in fila.items() if v)


def _cambios_de_metraje(base: Espacio, actual: Espacio) -> list[CambioEditado]:
    antes, despues = filas_desde_espacio(base), filas_desde_espacio(actual)
    cambios: list[CambioEditado] = []
    for tabla in COLUMNAS:
        previas = {_clave_de_fila(tabla, f): f for f in antes[tabla]}
        nuevas = {_clave_de_fila(tabla, f): f for f in despues[tabla]}
        for clave in [*previas, *(k for k in nuevas if k not in previas)]:
            if clave not in nuevas:
                resumen = _resumen_de_fila(previas[clave])
                cambios.append(CambioEditado("metraje", clave, "fila", resumen, ""))
            elif clave not in previas:
                resumen = _resumen_de_fila(nuevas[clave])
                cambios.append(CambioEditado("metraje", clave, "fila", "", resumen))
            else:
                cambios += [
                    CambioEditado(
                        "metraje", clave, columna, previas[clave][columna], nuevas[clave][columna]
                    )
                    for columna in COLUMNAS[tabla]
                    if previas[clave][columna] != nuevas[clave][columna]
                ]
    return cambios


#: Una linea de un APU para comparar: `(descripcion, cantidad, precio)`.
_Linea = tuple[str, Decimal, Decimal]


def _lineas(composicion: ComposicionAPU) -> list[tuple[str, list[_Linea]]]:
    """Las lineas de un APU por rubro, `(tipo, [(descripcion, cantidad, precio), ...])`:
    materiales, equipos y mano de obra, en ese orden."""
    return [
        ("material", [(m.descripcion, m.cantidad, m.precio) for m in composicion.materiales]),
        ("equipo", [(e.descripcion, e.cantidad, e.precio) for e in composicion.equipos]),
        ("mano_obra", [(o.descripcion, o.cantidad, o.sueldo) for o in composicion.mano_obra]),
    ]


def _cambios_de_linea(codigo: str, antes: _Linea, despues: _Linea) -> list[CambioEditado]:
    """Lo que cambio de una linea que sigue en el APU: insumo, cantidad y precio, con la clave
    `{partida}|{descripcion de antes}`."""
    (d0, c0, p0), (d1, c1, p1) = antes, despues
    clave = f"{codigo}|{d0}"
    cambios = []
    if d0 != d1:
        cambios.append(CambioEditado("apu", clave, "insumo", d0, d1))
    if c0 != c1:
        cambios.append(CambioEditado("apu", clave, "cantidad", _numero(c0), _numero(c1)))
    if p0 != p1:
        cambios.append(CambioEditado("apu", clave, "precio", _numero(p0), _numero(p1)))
    return cambios


def _cambios_de_rubro(
    codigo: str, tipo: str, antes: Sequence[_Linea], despues: Sequence[_Linea]
) -> list[CambioEditado]:
    """Los cambios de un rubro del APU (Tarea 26). Las lineas se alinean primero enteras
    (descripcion, cantidad y precio: dos homonimas se desempatan asi) y, en lo que no coincide, por
    su descripcion (`SequenceMatcher`): una que sale es una `baja` y una que entra un `alta`, con la
    clave `{partida}|{tipo}|{n}` (n, su posicion desde 1 en el rubro de antes o de despues); las
    que siguen, o cambian de insumo en su lugar (`cambiar_insumo`), dicen su insumo, cantidad y
    precio como siempre. Antes se emparejaban por posicion (`zip(strict=False)`) y la de mas se
    perdia."""
    cambios: list[CambioEditado] = []
    enteras = SequenceMatcher(None, list(antes), list(despues), autojunk=False)
    for operacion, a1, a2, b1, b2 in enteras.get_opcodes():
        if operacion != "equal":
            cambios.extend(_cambios_de_tramo(codigo, tipo, antes, despues, (a1, a2), (b1, b2)))
    return cambios


def _cambios_de_tramo(
    codigo: str,
    tipo: str,
    antes: Sequence[_Linea],
    despues: Sequence[_Linea],
    de_antes: tuple[int, int],
    de_despues: tuple[int, int],
) -> list[CambioEditado]:
    """Los cambios de un tramo que no coincide entero, alineado por la descripcion de sus lineas
    (las posiciones de la clave son las del rubro completo)."""
    (a1, a2), (b1, b2) = de_antes, de_despues
    cambios: list[CambioEditado] = []
    alineacion = SequenceMatcher(
        None, [d for d, _, _ in antes[a1:a2]], [d for d, _, _ in despues[b1:b2]], autojunk=False
    )
    for _, x1, x2, y1, y2 in alineacion.get_opcodes():
        i1, i2, j1, j2 = a1 + x1, a1 + x2, b1 + y1, b1 + y2
        pares = min(i2 - i1, j2 - j1)
        for k in range(pares):
            cambios.extend(_cambios_de_linea(codigo, antes[i1 + k], despues[j1 + k]))
        cambios.extend(
            CambioEditado("apu", f"{codigo}|{tipo}|{i + 1}", "baja", antes[i][0], "")
            for i in range(i1 + pares, i2)
        )
        cambios.extend(
            CambioEditado("apu", f"{codigo}|{tipo}|{j + 1}", "alta", "", despues[j][0])
            for j in range(j1 + pares, j2)
        )
    return cambios


def _cambios_de_apu(
    base: Mapping[str, ComposicionAPU], actual: Mapping[str, ComposicionAPU]
) -> list[CambioEditado]:
    cambios: list[CambioEditado] = []
    for codigo, despues in actual.items():
        if codigo not in base:  # partida nueva traida del catalogo: no es una celda editada
            continue
        antes = base[codigo]
        if antes.rendimiento != despues.rendimiento:
            cambios.append(
                CambioEditado(
                    "apu",
                    codigo,
                    "rendimiento",
                    _numero(antes.rendimiento),
                    _numero(despues.rendimiento),
                )
            )
        for (tipo, de_antes), (_, de_despues) in zip(_lineas(antes), _lineas(despues), strict=True):
            cambios.extend(_cambios_de_rubro(codigo, tipo, de_antes, de_despues))
    return cambios


def _cambios_de_parametros(base: ParametrosCosto, actual: ParametrosCosto) -> list[CambioEditado]:
    return [
        CambioEditado(
            "parametro", campo, "valor", str(getattr(base, campo)), str(getattr(actual, campo))
        )
        for campo in CAMPOS_PARAMETROS
        if getattr(base, campo) != getattr(actual, campo)
    ]


def plan_efectivo(borrador: Borrador) -> tuple[PeriodoPlan, ...] | None:
    """El plan del borrador ajustado a las partidas que se valoran (el que se guarda)."""
    if borrador.plan is None:
        return None
    valoradas = [
        i.codigo_partida
        for i in items_elaborados(borrador)
        if i.codigo_partida in borrador.composiciones
    ]
    return tuple(ajustar_plan(borrador.plan, valoradas))


def _celdas_del_plan(plan: Sequence[PeriodoPlan] | None) -> dict[tuple[str, str], Decimal]:
    celdas: dict[tuple[str, str], Decimal] = {}
    for etiqueta, reparto in plan or ():
        for codigo, fraccion in reparto:
            celdas[(codigo, etiqueta)] = celdas.get((codigo, etiqueta), Decimal(0)) + fraccion
    return celdas


def _cambios_de_plan(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    plan_base = plan_efectivo(base)
    antes, despues = _celdas_del_plan(plan_base), _celdas_del_plan(plan_efectivo(actual))
    vacio = "" if plan_base is None else "0"
    orden = [*antes, *(k for k in despues if k not in antes)]
    return [
        CambioEditado(
            "plan",
            codigo,
            etiqueta,
            _numero(antes[(codigo, etiqueta)]) if (codigo, etiqueta) in antes else vacio,
            _numero(despues[(codigo, etiqueta)]) if (codigo, etiqueta) in despues else "0",
        )
        for codigo, etiqueta in orden
        if antes.get((codigo, etiqueta)) != despues.get((codigo, etiqueta))
    ]


def _cambios_de_cantidades(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    """Las cantidades que cambiaron y, despues, los renglones de la version (no del espacio) que
    se quitaron (`baja`, con su cantidad antes) o se agregaron (`alta`, con su cantidad despues).

    Cambia la cantidad de una clave escrita a mano o de un renglon de la version que esta antes y
    despues con otra cantidad efectiva (al quitar el primero de dos repetidos, «X|o#2» pasa a ser
    «X|o»). Un renglon que entra o sale no lleva ademas cambio de cantidad."""

    def efectivas(b: Borrador) -> tuple[dict[str, Decimal], list[str]]:
        sin = items_sin_escribir(b)
        claves = claves_de_items(sin)
        cantidades = {
            clave: b.cantidades.get(clave, item.cantidad)
            for clave, item in zip(claves, sin, strict=True)
        }
        return cantidades, claves[: len(b.items_base)]

    (antes, propias_antes), (despues, propias_despues) = efectivas(base), efectivas(actual)
    claves = list(dict.fromkeys([*base.cantidades, *actual.cantidades, *propias_antes]))
    return [
        *(
            CambioEditado(
                "cantidad", clave, "cantidad", _numero(antes[clave]), _numero(despues[clave])
            )
            for clave in claves
            if clave in antes and clave in despues and antes[clave] != despues[clave]
        ),
        *(
            CambioEditado("cantidad", clave, "baja", _numero(antes[clave]), "")
            for clave in propias_antes
            if clave not in despues
        ),
        *(
            CambioEditado("cantidad", clave, "alta", "", _numero(despues[clave]))
            for clave in propias_despues
            if clave not in antes
        ),
    ]


def _especificaciones_propias(b: Borrador) -> dict[str, Mapping[str, str]]:
    """Las especificaciones de cada renglon de la version (no del espacio), por su clave."""
    sin = items_sin_escribir(b)
    claves = claves_de_items(sin)[: len(b.items_base)]
    return {clave: item.especificaciones for clave, item in zip(claves, sin, strict=False)}


def _cambios_de_especificaciones(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    """Los renglones de la version que estan antes y despues con otras especificaciones (p. ej. la
    directiva `_frente`, ola 2 del 2026-11-13): un cambio por renglon, objeto `cantidad` (el
    renglon), campo `especificaciones` y los pares `clave=valor` ordenados."""
    antes, despues = _especificaciones_propias(base), _especificaciones_propias(actual)
    return [
        CambioEditado(
            "cantidad",
            clave,
            "especificaciones",
            _pares_a_texto(sorted(antes[clave].items())),
            _pares_a_texto(sorted(despues[clave].items())),
        )
        for clave in antes
        if clave in despues and dict(antes[clave]) != dict(despues[clave])
    ]


def cambios_entre(base: Borrador, actual: Borrador) -> list[CambioEditado]:
    """Las celdas que cambiaron del borrador abierto (`base`) al vigente (`actual`), una por celda,
    en el orden metraje, APU, cantidad, especificaciones del renglon, parametro y plan (§9.3).

    Cada `CambioEditado` lleva objeto, clave de fila, campo y los dos valores como texto. Lo
    arma la hoja, que conoce las claves `esp_*`: `core` no las interpreta. Sin cambios, lista
    vacia (y guardar no hace nada: FR-4).
    """
    return [
        *_cambios_de_metraje(base.espacio, actual.espacio),
        *_cambios_de_apu(base.composiciones, actual.composiciones),
        *_cambios_de_cantidades(base, actual),
        *_cambios_de_especificaciones(base, actual),
        *_cambios_de_parametros(base.parametros, actual.parametros),
        *_cambios_de_plan(base, actual),
    ]


# --- Estado por fila ----------------------------------------------------------------------------

_PREFIJO_ESP = "esp_"


def _claves_de_filas(espacio: Espacio) -> list[str]:
    return (
        [f"esp_ambientes:{a.id}" for a in espacio.ambientes]
        + [f"esp_fuentes:{f.id}" for f in espacio.fuentes]
        + [f"esp_puntos:{p.id}" for p in espacio.puntos]
    )


def _claves_citadas(origen_ids: Iterable[str]) -> list[str]:
    """Las claves `esp_*` de unos `origen_ids`, tambien dentro de un `origen_id` compuesto.

    Un item de la derivacion separa sus fuentes con «;» (y un resumen `+N`); el hallazgo de una
    regla del nucleo cita ese texto entero.
    """
    return [
        trozo.strip()
        for origen in origen_ids
        for trozo in origen.split(";")
        if trozo.strip().startswith(_PREFIJO_ESP)
    ]


def estado_de_filas(espacio: Espacio, informe: InformeAuditoria) -> dict[str, EstadoFila]:
    """El Estado de cada fila editable (ambiente, fuente, punto): el peor hallazgo que la toca.

    La clave es la de `adapters.espacio.clave_esp` (`esp_puntos:P1`). Una fila sin hallazgos es
    `EstadoFila(None, TEXTO_OK)`. Los hallazgos de una fila van agrupados por severidad, de la
    mas grave a la menos, cada severidad con su rotulo una sola vez: `ADVERTENCIA: a; b`.

    Un item sin APU en el catalogo (hallazgo `PENDIENTE` del nucleo, ERROR) no es un error de la
    medida: la fila lo dice aparte, `PENDIENTE: sin APU en el catálogo (AF-SALIDA; ...)`, con las
    partidas que faltan, y va despues del `ERROR:` de medida si lo hay. La severidad de la fila
    sigue siendo la del informe.
    """
    por_fila: dict[str, dict[Severidad, list[str]]] = {}
    sin_apu: dict[str, list[str]] = {}
    for hallazgo in informe.hallazgos:
        for clave in dict.fromkeys(_claves_citadas(hallazgo.origen_ids)):
            if hallazgo.regla == CODIGO_PENDIENTE:
                partida = hallazgo.origen_ids[0]
                if partida not in sin_apu.setdefault(clave, []):
                    sin_apu[clave].append(partida)
                continue
            textos = por_fila.setdefault(clave, {}).setdefault(hallazgo.severidad, [])
            if hallazgo.descripcion not in textos:
                textos.append(hallazgo.descripcion)
    return {
        clave: _estado_de(por_fila.get(clave, {}), sin_apu.get(clave))
        for clave in _claves_de_filas(espacio)
    }


def _estado_de(
    grupos: Mapping[Severidad, Sequence[str]], partidas: Sequence[str] | None
) -> EstadoFila:
    """El Estado de una fila a partir de sus hallazgos por severidad y de sus partidas sin APU."""
    if not grupos and not partidas:
        return EstadoFila(None, TEXTO_OK)
    segmentos = [(s, f"{s.name}: {'; '.join(grupos[s])}") for s in grupos]
    if partidas:
        segmentos.append((Severidad.ERROR, f"{TEXTO_PENDIENTE} ({'; '.join(sorted(partidas))})"))
    # de la mas grave a la menos; a igual severidad la medida va antes que la partida pendiente
    segmentos.sort(key=lambda sg: (-sg[0], sg[1].startswith(TEXTO_PENDIENTE)))
    return EstadoFila(segmentos[0][0], " | ".join(t for _, t in segmentos))


def _con_procedencia(estado: EstadoFila, origen_id: str) -> EstadoFila:
    """La procedencia de una partida propuesta por la IA, junto a su Estado (S4 §5.4)."""
    if not origen_id.startswith(PREFIJO_ORIGEN_IA):
        return estado
    sesion = origen_id.split(":")[1] if origen_id.count(":") >= 2 else "?"
    return replace(estado, texto=f"{estado.texto} | Propuesta de IA (sesion {sesion})")


def estado_de_items(
    items: Sequence[ItemComputo], informe: InformeAuditoria
) -> dict[str, EstadoFila]:
    """El Estado de cada renglon del presupuesto, por su clave (`claves_de_items`).

    Un hallazgo toca un item si cita su `origen_id` o, si no cita ningun renglon de `items`, si el
    informe lo atribuye a su partida (`InformeAuditoria.partida_de`): el que ya cita su renglon no
    se reparte a los demas renglones de la misma partida (E2E-3f de la prueba de punta a punta del
    2026-11-13). Un hallazgo `PENDIENTE` es solo del item que cita (partida y origen). Mismo
    formato que `estado_de_filas`.
    """
    por_origen: dict[str, list[Hallazgo]] = {}
    por_partida: dict[str, list[Hallazgo]] = {}
    pendientes: dict[tuple[str, ...], bool] = {}
    renglones = {item.origen_id for item in items}
    for hallazgo in informe.hallazgos:
        if hallazgo.regla == CODIGO_PENDIENTE:
            pendientes[hallazgo.origen_ids] = True
            continue
        for origen in hallazgo.origen_ids:
            por_origen.setdefault(origen, []).append(hallazgo)
        if renglones.intersection(hallazgo.origen_ids):
            continue
        partida = informe.partida_de(hallazgo)
        if partida is not None:
            por_partida.setdefault(partida, []).append(hallazgo)
    estado: dict[str, EstadoFila] = {}
    for clave, item in zip(claves_de_items(items), items, strict=True):
        grupos: dict[Severidad, list[str]] = {}
        vistos: set[int] = set()
        for hallazgo in [
            *por_origen.get(item.origen_id, ()),
            *por_partida.get(item.codigo_partida, ()),
        ]:
            if id(hallazgo) in vistos:
                continue
            vistos.add(id(hallazgo))
            textos = grupos.setdefault(hallazgo.severidad, [])
            if hallazgo.descripcion not in textos:
                textos.append(hallazgo.descripcion)
        falta_apu = (item.codigo_partida, item.origen_id) in pendientes
        estado[clave] = _con_procedencia(
            _estado_de(grupos, [item.codigo_partida] if falta_apu else None), item.origen_id
        )
    return estado


# --- abrir una version guardada -----------------------------------------------------------------

#: Versiones que no copian filas `esp_*`: su espacio es el de su version de origen (spec §5.3).
MOTIVOS_QUE_HEREDAN_EL_ESPACIO = ("restauracion", "cotizacion", "revaloracion", "conversion")


@dataclass(frozen=True, slots=True)
class VersionAbierta:
    """Lo que `abrir_version` entrega: el borrador de partida y la version tal como se guardo.

    * `borrador`: la version como borrador editable (el espacio efectivo, la copia de sus
      composiciones, sus parametros y su plan, los items que no vienen del espacio y las
      cantidades escritas a mano). Es la base con que `cambios_entre` y `guardar_version`
      comparan lo editado.
    * `guardada`: la version recargada con su informe **reauditado** con R8 a R10 sobre la
      instantanea de su espacio (§8.4): reemplaza los hallazgos guardados de esas reglas.
    * `espacio_de`: el codigo de la version cuyas filas `esp_*` aportan el espacio (la misma, o
      la primera de su cadena de `version_origen`); `None` si ninguna tiene.
    * `instantanea`: lo que se congelo al abrir (UC-15e); `solo_lectura` es True si alguna
      partida no tiene composicion vigente: no se puede recalcular sin cambiar su precio.
    """

    proyecto: str
    codigo: str
    lista: str
    borrador: Borrador
    guardada: ResultadoElaboracion
    espacio_de: str | None
    instantanea: ResultadoInstantanea
    solo_lectura: bool = False


def _modelo(sesion: Session, proyecto: str, codigo: str) -> models.Presupuesto:
    modelo = sesion.scalars(
        select(models.Presupuesto)
        .join(models.Proyecto)
        .where(models.Proyecto.nombre == proyecto, models.Presupuesto.codigo == codigo)
    ).one_or_none()
    if modelo is None:
        raise HojaInvalida(
            f"La obra {proyecto!r} no tiene una versión {codigo!r}: elija una de la lista."
        )
    return modelo


def lista_de_version(sesion: Session, proyecto: str, codigo: str) -> models.ListaPrecios:
    """La lista de precios con que se valoro la version (la del proyecto si tiene cotizaciones)."""
    return _modelo(sesion, proyecto, codigo).lista_precios


def texto_numero(valor: Decimal) -> str:
    """Un decimal como lo teclea una persona: sin ceros de relleno ni notacion cientifica."""
    return _numero(valor)


def espacio_de_version(sesion: Session, modelo: models.Presupuesto) -> tuple[Espacio, str | None]:
    """El espacio de una version y el codigo de la version que lo aporta (spec §5.3).

    Una version con filas `esp_*` propias lo trae; una creada por restaurar, cotizar o revalorar
    (UC-02) no copia filas y hereda el de su `version_origen`, subiendo por la cadena hasta la
    primera que tenga filas propias. Una version de la hoja (edicion) o elaborada de cero es
    siempre la ultima de la cadena: su espacio, aunque haya quedado vacio, es suyo y no sube.
    """
    actual, visitadas = modelo, set()
    while True:
        propio = cargar_espacio(sesion, actual.id)
        if propio != Espacio():
            return propio, actual.codigo
        origen = sesion.get(models.VersionOrigen, actual.id)
        visitadas.add(actual.id)
        if (
            origen is None
            or origen.origen_id is None
            or origen.motivo not in MOTIVOS_QUE_HEREDAN_EL_ESPACIO
            or origen.origen_id in visitadas
        ):
            return Espacio(), None
        siguiente = sesion.get(models.Presupuesto, origen.origen_id)
        if siguiente is None:
            return Espacio(), None
        actual = siguiente


def _composiciones_de_la_version(
    sesion: Session, catalogo: Catalogo, modelo: models.Presupuesto
) -> tuple[dict[str, ComposicionAPU], bool]:
    """La copia de las composiciones de la version (instantanea y, solo donde falta, catalogo)
    y si alguna partida valorada quedo sin ellas."""
    composiciones = dict(composiciones_de_version(sesion, modelo))
    completa = True
    for codigo in dict.fromkeys(r.partida.codigo for r in modelo.partidas):
        if codigo in composiciones:
            continue
        try:
            composiciones[codigo] = catalogo.composicion(
                codigo, fecha=modelo.fecha, lista=modelo.lista_precios
            )
        except (KeyError, ValueError, CatalogoIncompleto):
            completa = False
    return composiciones, completa


def _clasificar(
    espacio: Espacio, guardados: Sequence[ItemComputo]
) -> tuple[tuple[ItemComputo, ...], dict[str, Decimal]]:
    """Los items guardados que no vienen del espacio y las cantidades escritas a mano.

    Un item guardado es del espacio si su clave (`partida|origen_id`) es la de uno que deriva el
    espacio; si ademas su cantidad difiere de la derivada, esa cantidad se escribio a mano.
    """
    derivados = items_del_borrador(espacio, TODAS)
    derivada = dict(zip(claves_de_items(derivados), derivados, strict=True))
    base: list[ItemComputo] = []
    escritas: dict[str, Decimal] = {}
    for clave, item in zip(claves_de_items(guardados), guardados, strict=True):
        calculado = derivada.get(clave)
        if calculado is None:
            base.append(item)
        elif item.cantidad != calculado.cantidad:
            escritas[clave] = item.cantidad
    return tuple(base), escritas


#: Quien responde por lo que la hoja registra al abrir una version sin que nadie lo diga. Solo con
#: el acceso apagado (transicion, RP8-4): con el acceso encendido manda la sesion (RF-82). Es el
#: UNICO lugar de `ui/` con este literal.
RESPONSABLE_POR_OMISION = "sistema"


def abrir_version(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo: str,
    *,
    responsable: str = RESPONSABLE_POR_OMISION,
    ahora: datetime | None = None,
    fecha_evaluacion: date | None = None,
) -> VersionAbierta:
    """Abre una version guardada como borrador editable (RF-52), sea de la hoja o no (FR-5).

    1. `asegurar_instantanea`: una version sin instantanea (clinica, TI-001, importadas) la
       crea desde el catalogo vigente si este todavia reproduce su precio, y lo **registra**
       (UC-15e). Es la unica escritura al abrir y se confirma aqui.
    2. Espacio por `espacio_de_version`; composiciones, parametros y plan de la version.
    3. Los items guardados se separan en los del espacio y los de la version, y las cantidades
       diferentes de la derivada son cantidades escritas a mano.
    4. La version se recarga con `REGLAS + reglas_espacio(espacio)`: R8 a R10 se recalculan
       sobre la instantanea del espacio y reemplazan las guardadas (§8.4).
    5. Con `fecha_evaluacion` (la pantalla pasa hoy, M §3.3), R11 y R12 se evaluan a esa fecha
       sobre la instantanea de precios de la version, **solo en memoria**: entran a la recarga y
       quedan en `borrador.reglas_extra`; ninguna fila guardada cambia (S1 §4.3). Si la version
       tiene tramos viales, VR1 a VR7 entran igual (siempre, con o sin fecha de evaluacion).

    `HojaInvalida` si la version no existe o ya no se puede reconstruir.
    """
    modelo = _modelo(sesion, proyecto, codigo)
    try:
        instantanea = asegurar_instantanea(
            sesion, proyecto, codigo, catalogo, responsable=responsable, ahora=ahora
        )
        sesion.commit()
        espacio, espacio_de = espacio_de_version(sesion, modelo)
        composiciones, completa = _composiciones_de_la_version(sesion, catalogo, modelo)
        emitida = cargar_elaboracion(sesion, proyecto, codigo, catalogo)
        guardados = [p.item for p in emitida.presupuesto.partidas] + list(emitida.pendientes)
        items_base, escritas = _clasificar(espacio, guardados)
        derivados = items_del_borrador(espacio, TODAS)
        derivada = dict(zip(claves_de_items(derivados), derivados, strict=True))
        cantidades = [
            CantidadEscrita(
                derivada[k].codigo_partida, derivada[k].origen_id, derivada[k].cantidad, v
            )
            for k, v in escritas.items()
        ]
        extra: tuple[ReglaVerificacion, ...] = ()
        if fecha_evaluacion is not None:
            extra = reglas_precios(
                instantanea_precios(sesion, modelo, lista_de_referencia(sesion), fecha_evaluacion)
            )
        # VR1 a VR7 (plan vial, Tarea 10): solo si la version tiene tramos (propios o heredados);
        # se evaluan en memoria, como R11 y R12. VR2 queda sin evaluar: la formula de trabajo sale
        # de una receta de la instalacion, que la Hoja no abre.
        extra = (*extra, *reglas_viales(sesion, modelo.id))
        guardada = cargar_elaboracion(
            sesion,
            proyecto,
            codigo,
            catalogo,
            reglas=(*REGLAS, *reglas_espacio(espacio, cantidades), *reglas_plano(espacio), *extra),
        )
    except (ValueError, CatalogoIncompleto, KeyError) as error:
        sesion.rollback()
        raise HojaInvalida(
            f"No se pudo abrir la versión {codigo!r} de la obra {proyecto!r}: {error}"
        ) from error
    plan = plan_de_version(sesion, modelo)
    borrador = Borrador(
        fecha=emitida.presupuesto.fecha,
        moneda=emitida.presupuesto.moneda,
        espacio=espacio,
        items_base=items_base,
        composiciones=composiciones,
        parametros=parametros_de_version(modelo),
        plan=None if plan is None else tuple((e, tuple(r)) for e, r in plan),
        cantidades=escritas,
        reglas_extra=extra,
    )
    # las notas de medicion de sus renglones propios (las de una clave que ya no esta, no)
    borrador = replace(
        borrador,
        notas=notas_propias(
            replace(borrador, notas=notas_de_version(sesion, modelo.proyecto_id, codigo))
        ),
    )
    return VersionAbierta(
        proyecto=proyecto,
        codigo=codigo,
        lista=modelo.lista_precios.nombre,
        borrador=borrador,
        guardada=guardada,
        espacio_de=espacio_de,
        instantanea=instantanea,
        solo_lectura=not completa,
    )


def completar_composiciones(
    catalogo: Catalogo, borrador: Borrador, lista: models.ListaPrecios | None = None
) -> Borrador:
    """El borrador con la composicion de cada partida nueva que el catalogo conoce.

    Editar el espacio puede derivar una partida que la version no tenia: su composicion sale del
    catalogo (con `lista`, o la vigente a la fecha del borrador) y pasa a ser parte de la copia
    de la version. Una partida sin composicion en el catalogo queda pendiente (UC-01 3a).
    """
    nuevas = partidas_sin_composicion(borrador)
    if not nuevas:
        return borrador
    existentes = {p.codigo for p in catalogo.partidas()}
    composiciones = dict(borrador.composiciones)
    for codigo in sorted(nuevas & existentes):
        try:
            composiciones[codigo] = catalogo.composicion(codigo, fecha=borrador.fecha, lista=lista)
        except (KeyError, ValueError, CatalogoIncompleto):
            continue
    return replace(borrador, composiciones=composiciones)


def composicion_convertida(
    composicion: ComposicionAPU, de: str, a: str, tasa: Decimal
) -> ComposicionAPU:
    """El APU con cada precio (material, equipo y sueldo) convertido de `de` a `a` con `tasa`, con
    la misma cuenta que `core.catalog.moneda.copiar_precios` aplica a una lista: es el APU que la
    lista convertida daria, sin escribirla (Tarea 9, ronda 2)."""

    def en(monto: Decimal) -> Decimal:
        return convertir_monto(monto, de, a, tasa)

    return replace(
        composicion,
        materiales=tuple(replace(m, precio=en(m.precio)) for m in composicion.materiales),
        equipos=tuple(replace(e, precio=en(e.precio)) for e in composicion.equipos),
        mano_obra=tuple(replace(o, sueldo=en(o.sueldo)) for o in composicion.mano_obra),
    )


def _mismas_lineas(uno: ComposicionAPU, otro: ComposicionAPU) -> bool:
    return all(
        [linea.descripcion for linea in a] == [linea.descripcion for linea in b]
        for a, b in (
            (uno.materiales, otro.materiales),
            (uno.equipos, otro.equipos),
            (uno.mano_obra, otro.mano_obra),
        )
    )


class ApuSinPreciosDeLaLista(Exception):  # noqa: N818
    """Un APU del borrador no se puede valorar con la lista que la version declara (la partida
    salio del catalogo, le falta un precio o sus lineas cambiaron); el mensaje es el que ve la
    persona y no se guarda nada."""


def con_precios_de_la_lista(
    catalogo: Catalogo, borrador: Borrador, lista: models.ListaPrecios
) -> Borrador:
    """El borrador con los precios de cada APU tomados de `lista` (la que la version declara).

    Para la PRIMERA version (Tarea 9, ronda 2): el borrador en blanco se valoro al agregar y la
    lista se escribe al guardar; si entretanto cambio (una tasa del BCV mas nueva, otra lista para
    armar), los APU congelados deben usar los precios de la lista que se declara. Se conservan el
    rendimiento y las cantidades de cada linea (lo que la persona pudo editar) y se toma el precio
    del catalogo con `lista`.

    Nada cambia en silencio: si la partida salio del catalogo, a un insumo le falta el precio en
    `lista` o las lineas de su APU en el catalogo ya no son las del borrador (se perderian el
    rendimiento y las cantidades editadas), `ApuSinPreciosDeLaLista` con el motivo."""
    composiciones = dict(borrador.composiciones)
    for codigo, actual in borrador.composiciones.items():
        sin_valorar = f"La partida «{codigo}» ya no se puede valorar con la lista «{lista.nombre}»"
        try:
            fresca = catalogo.composicion(codigo, fecha=borrador.fecha, lista=lista)
        except KeyError:
            raise ApuSinPreciosDeLaLista(
                f"{sin_valorar}: ya no está en el catálogo. Quítela del presupuesto o vuelva a "
                "componerla en Componer."
            ) from None
        except (ValueError, CatalogoIncompleto):
            raise ApuSinPreciosDeLaLista(
                f"{sin_valorar}: a uno de sus insumos le falta el precio en esa lista. Cárguelo o "
                "quite la partida del presupuesto."
            ) from None
        if not _mismas_lineas(actual, fresca):
            raise ApuSinPreciosDeLaLista(
                f"El APU de la partida «{codigo}» cambió en el catálogo después de agregarla: "
                "quítela y vuelva a agregarla para valorarla con el APU de ahora."
            )
        composiciones[codigo] = replace(
            actual,
            materiales=tuple(
                replace(m, precio=f.precio)
                for m, f in zip(actual.materiales, fresca.materiales, strict=True)
            ),
            equipos=tuple(
                replace(e, precio=f.precio)
                for e, f in zip(actual.equipos, fresca.equipos, strict=True)
            ),
            mano_obra=tuple(
                replace(o, sueldo=f.sueldo)
                for o, f in zip(actual.mano_obra, fresca.mano_obra, strict=True)
            ),
        )
    return replace(borrador, composiciones=composiciones)


# --- guardar, restaurar y versiones -------------------------------------------------------------


def motivo_para_no_guardar(
    base: Borrador, actual: Borrador, fuente: str, responsable: str
) -> str | None:
    """Por que no se puede guardar ahora, o `None` si se puede (RF-53).

    Sin cambios no hay nada que guardar (FR-4); con cambios, cada guardado exige la fuente del
    cambio y el responsable (spec §9.3).
    """
    if not cambios_entre(base, actual):
        return "No hay cambios para guardar: edite alguna celda primero."
    if not fuente.strip():
        return "Escriba la fuente del cambio: por qué se cambia y con qué respaldo."
    if not responsable.strip():
        return "Escriba el responsable del cambio: quién lo hace."
    return None


def puede_guardar(base: Borrador, actual: Borrador, fuente: str, responsable: str) -> bool:
    """True si hay cambios y se declararon la fuente y el responsable (`guardar_version`)."""
    return motivo_para_no_guardar(base, actual, fuente, responsable) is None


@dataclass(frozen=True, slots=True)
class VersionGuardada:
    """La version que creo `guardar_version`: su codigo, cuantas celdas registro y su total."""

    codigo: str
    cambios: int
    total: Decimal


def guardar_version(
    sesion: Session,
    catalogo: Catalogo,
    abierta: VersionAbierta,
    borrador: Borrador,
    *,
    fuente: str,
    responsable: str,
    ahora: datetime | None = None,
) -> VersionGuardada | None:
    """Guarda `borrador` como version nueva de la abierta, en UNA sola `Session` (spec §5.3).

    Sin cambios (`cambios_entre` vacio) no hace nada y devuelve `None` (FR-4). Con cambios exige
    `fuente` y `responsable` (`HojaInvalida` antes de tocar la base). En una transaccion:
    `core.budget.edicion.guardar_edicion` crea la version con su informe, la instantanea de sus
    composiciones, su plan y un `RegistroCambio` por celda, y el gancho copia las filas `esp_*` del
    espacio con la clave de la version nueva (`adapters.espacio`). Confirma si todo sale bien; si
    algo falla, deshace todo y propaga el error.
    """
    cambios = cambios_entre(abierta.borrador, borrador)
    if not cambios:
        return None
    motivo = motivo_para_no_guardar(abierta.borrador, borrador, fuente, responsable)
    if motivo is not None:
        raise HojaInvalida(motivo)
    if abierta.solo_lectura:
        raise HojaInvalida(
            "Esta versión está en solo lectura: alguna de sus partidas ya no tiene composición "
            "vigente en el catálogo, así que recalcularla cambiaría sus precios."
        )
    try:
        origen = _modelo(sesion, abierta.proyecto, abierta.codigo)
        borrador = completar_composiciones(catalogo, borrador, lista=origen.lista_precios)
        codigo = siguiente_codigo(sesion, abierta.proyecto)
        resultado = elaborar_borrador(borrador, codigo=codigo)
        con_espacio = borrador.espacio != Espacio()
        if con_espacio:
            crear_esquema_espacio(sesion.connection())

        def copiar_anexos(sesion_: Session, version: models.Presupuesto) -> None:
            """El espacio y las notas de medicion, con la clave de la version nueva."""
            if con_espacio:
                guardar_espacio(sesion_, version.id, borrador.espacio)
            guardar_notas(sesion_, version.proyecto_id, version.codigo, notas_propias(borrador))

        nueva = guardar_edicion(
            sesion,
            abierta.proyecto,
            abierta.codigo,
            resultado.elaboracion,
            borrador.parametros,
            cambios,
            fuente=fuente,
            responsable=responsable,
            plan=resultado.plan,
            ahora=ahora,
            gancho=copiar_anexos,
        )
        sesion.commit()
    except BaseException:
        sesion.rollback()
        raise
    assert nueva is not None  # `cambios` no estaba vacio
    return VersionGuardada(
        codigo=nueva.codigo, cambios=len(cambios), total=resultado.elaboracion.presupuesto.total
    )


def motivo_para_no_crear_primera(borrador: Borrador, fuente: str, responsable: str) -> str | None:
    """Por que no se puede guardar ahora la primera version de un proyecto nuevo, o `None`.

    Es el equivalente de `motivo_para_no_guardar` cuando no hay version abierta: sin espacio, sin
    items ni cantidades escritas no hay nada que guardar."""
    if borrador.espacio == Espacio() and not borrador.items_base and not borrador.cantidades:
        return (
            "La hoja está vacía: describa o importe el espacio antes de guardar la primera versión."
        )
    if not fuente.strip():
        return "Escriba la fuente de la medida: de dónde salen los datos (un plano, un acta)."
    if not responsable.strip():
        return "Escriba el responsable: quién crea esta primera versión."
    return None


def _obra_sin_versiones(sesion: Session, proyecto: str) -> models.Proyecto:
    """La obra `proyecto`, todavia sin versiones, o `HojaInvalida` (`crear_primera_version`)."""
    modelo_proyecto = proyecto_por_nombre(sesion, proyecto)
    if modelo_proyecto is None:
        raise HojaInvalida(
            f"La obra {proyecto!r} no existe: créela desde la barra lateral (Nueva obra)."
        )
    if sesion.scalar(
        select(func.count())
        .select_from(models.Presupuesto)
        .where(models.Presupuesto.proyecto_id == modelo_proyecto.id)
    ):
        raise HojaInvalida(
            f"La obra {proyecto!r} ya tiene versiones: abra una y use Guardar versión."
        )
    return modelo_proyecto


def _lista_de_la_primera(
    catalogo: Catalogo,
    lista: models.ListaPrecios | None,
    fecha: date,
    proyecto: str,
    moneda: str,
) -> models.ListaPrecios:
    """La lista con que se valora la primera version: `lista`, o la vigente a `fecha`; siempre en la
    moneda de la obra (RF-65). `HojaInvalida` si no hay o si es de otra moneda."""
    if lista is None:
        try:
            lista = catalogo.lista_vigente(fecha)
        except CatalogoIncompleto as error:
            raise HojaInvalida(
                f"No hay una lista de precios vigente al {fecha:%d/%m/%Y}: cargue una en "
                "Actualizar precios (o cambie la fecha del presupuesto) y vuelva a guardar."
            ) from error
    if lista.moneda != moneda:
        raise HojaInvalida(
            f"La obra {proyecto!r} está en {moneda} y la lista {lista.nombre!r} en "
            f"{lista.moneda}: una versión solo se valora con una lista de su moneda (RF-65). "
            "Elija una lista en la moneda de la obra (Precios de la empresa) y vuelva a "
            "guardar."
        )
    return lista


def crear_primera_version(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    borrador: Borrador,
    *,
    codigo: str | None = None,
    fuente: str,
    responsable: str,
    fecha: date | None = None,
    ahora: datetime | None = None,
    lista: models.ListaPrecios | None = None,
) -> VersionGuardada:
    """Guarda `borrador` como la PRIMERA version de un proyecto que todavia no tiene ninguna (RI-7).

    Es el camino «crear un presupuesto nuevo a partir del espacio»: `guardar_version` exige una
    version abierta de la que partir y un proyecto recien creado no la tiene. Todo en UNA `Session`
    y con `core` tal como esta (no hay un motivo de creacion en `MOTIVOS_VERSION`):

    * la lista de precios es la **vigente** a `fecha` (por defecto la del borrador): si el catalogo
      no tiene ninguna, `HojaInvalida` lo dice y no se inventa un precio;
    * los parametros son los del borrador (los del contrato por defecto, o los que el usuario ya
      cambio en la pestana Parametros); las composiciones, las del catalogo vigente para cada
      partida derivada (`completar_composiciones`), congeladas en la instantanea de la version;
    * sin plan en el borrador, el plan desde los rendimientos (`con_plan_por_rendimientos`, Tarea
      21): sin el no habria curva ni punto de equilibrio en el tiempo, y el usuario lo edita
      despues;
    * la version nace sin `version_origen` ni motivo (nace de cero) y deja UN `RegistroCambio`
      (`objeto='version'`, `campo='creacion'`) con la fuente y el responsable, obligatorios;
    * el espacio se copia con la clave de la version nueva, en la misma transaccion.

    `HojaInvalida` (sin tocar la base) si falta la fuente o el responsable, si el proyecto no existe
    o ya tiene versiones (guardar dos veces no duplica; desde la segunda se usa `guardar_version`),
    si la hoja esta vacia o si no hay lista de precios. Confirma si todo sale bien; si algo falla,
    deshace todo y propaga el error.
    """
    fuente, responsable = fuente.strip(), responsable.strip()
    if not fuente:
        raise HojaInvalida(
            "Escriba la fuente de la medida: de dónde salen los datos (un plano, un acta)."
        )
    if not responsable:
        raise HojaInvalida("Escriba el responsable: quién crea esta primera versión.")
    modelo_proyecto = _obra_sin_versiones(sesion, proyecto)
    fecha = fecha or borrador.fecha
    moneda = moneda_del_proyecto(sesion, modelo_proyecto)
    lista = _lista_de_la_primera(catalogo, lista, fecha, proyecto, moneda)
    borrador = completar_composiciones(
        catalogo, replace(borrador, fecha=fecha, moneda=moneda), lista=lista
    )
    if borrador.plan is None:
        borrador = con_plan_por_rendimientos(borrador)
    try:
        nuevo_codigo = (codigo or "").strip() or siguiente_codigo(sesion, proyecto)
        resultado = elaborar_borrador(borrador, codigo=nuevo_codigo)
        elaboracion = resultado.elaboracion
        if not elaboracion.presupuesto.partidas and not elaboracion.pendientes:
            raise HojaInvalida(
                "La hoja está vacía: dibuje o importe el espacio (o escriba cantidades) antes de "
                "guardar la primera versión."
            )
        if borrador.espacio != Espacio():
            crear_esquema_espacio(sesion.connection())
        nueva = guardar_presupuesto(
            sesion,
            elaboracion.presupuesto,
            elaboracion.informe,
            proyecto=modelo_proyecto,
            lista=lista,
            parametros=borrador.parametros,
            pendientes=elaboracion.pendientes,
            plan=resultado.plan,
            usuario=responsable,
        )
        sesion.add(
            models.RegistroCambio(
                proyecto_id=modelo_proyecto.id,
                version_origen_id=None,
                version_resultante_id=nueva.id,
                objeto="version",
                clave=nuevo_codigo,
                campo="creacion",
                valor_anterior="",
                valor_nuevo=nuevo_codigo,
                fuente=fuente,
                responsable=responsable,
                fecha_hora=ahora or datetime.now(),
            )
        )
        sesion.flush()
        if borrador.espacio != Espacio():
            guardar_espacio(sesion, nueva.id, borrador.espacio)
        guardar_notas(sesion, modelo_proyecto.id, nuevo_codigo, notas_propias(borrador))
        sesion.commit()
    except HojaInvalida:
        sesion.rollback()
        raise
    except ValueError as error:
        sesion.rollback()
        raise HojaInvalida(str(error)) from error
    except BaseException:
        sesion.rollback()
        raise
    return VersionGuardada(codigo=nuevo_codigo, cambios=1, total=elaboracion.presupuesto.total)


def _en_una_transaccion(sesion: Session, accion: Callable[[], str]) -> str:
    """Corre `accion` y confirma; ante cualquier error deshace y, si es un `ValueError` del
    nucleo, lo vuelve `HojaInvalida` con su mismo mensaje."""
    try:
        codigo = accion()
        sesion.commit()
    except HojaInvalida:
        sesion.rollback()
        raise
    except ValueError as error:
        sesion.rollback()
        raise HojaInvalida(str(error)) from error
    except BaseException:
        sesion.rollback()
        raise
    return codigo


def restaurar(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo: str,
    *,
    fuente: str,
    responsable: str,
    ahora: datetime | None = None,
) -> str:
    """RF-54: crea una version nueva, copia de `codigo`, y devuelve su codigo. Nada se borra.

    La nueva pasa a ser la vigente y su espacio es el de la restaurada (no copia filas `esp_*`).
    """

    def accion() -> str:
        nuevo = siguiente_codigo(sesion, proyecto)
        restaurar_version(
            sesion, proyecto, codigo, nuevo, catalogo,
            fuente=fuente, responsable=responsable, ahora=ahora,
        )  # fmt: skip
        return nuevo

    return _en_una_transaccion(sesion, accion)


def cotizar(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo_origen: str,
    *,
    insumo: str,
    precio: Decimal,
    proveedor: str,
    numero: str,
    fecha: date,
    responsable: str,
    fuente: str = "",
    ahora: datetime | None = None,
) -> str:
    """RF-56: cotiza `insumo` (su codigo) para el proyecto y devuelve el codigo de la version
    nueva, que referencia la lista del proyecto y conserva el plan y la curva."""

    def accion() -> str:
        nuevo = siguiente_codigo(sesion, proyecto)
        cotizar_insumo(
            sesion, proyecto, codigo_origen, nuevo, catalogo,
            insumo=insumo, precio=precio, proveedor=proveedor, numero=numero, fecha=fecha,
            responsable=responsable, fuente=fuente, ahora=ahora,
        )  # fmt: skip
        return nuevo

    return _en_una_transaccion(sesion, accion)


def retirar_cotizacion(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo_origen: str,
    *,
    insumo: str,
    fuente: str,
    responsable: str,
    ahora: datetime | None = None,
) -> str:
    """Retira la cotizacion de `insumo` (con su registro) y devuelve el codigo de la version
    nueva, que vuelve al precio de la lista base para ese insumo."""

    def accion() -> str:
        nuevo = siguiente_codigo(sesion, proyecto)
        _retirar_cotizacion(
            sesion, proyecto, codigo_origen, nuevo, catalogo,
            insumo=insumo, fuente=fuente, responsable=responsable, ahora=ahora,
        )  # fmt: skip
        return nuevo

    return _en_una_transaccion(sesion, accion)


def convertir(
    sesion: Session,
    catalogo: Catalogo,
    proyecto: str,
    codigo: str,
    moneda: str,
    *,
    lado: str,
    fecha: date,
    fuente: str,
    responsable: str,
) -> str:
    """RF-64 desde Parametros: la version `codigo` convertida a `moneda` con la tasa del BCV
    aplicable a `fecha` (hoy, en pantalla; S1-R1, S1-R2). Devuelve el codigo de la version nueva.
    Sin tasa en los 7 dias anteriores, `HojaInvalida` con el motivo y nada escrito."""
    try:
        tasa = TasaDeclarada.de_importacion(tasa_aplicable(sesion, fecha, lado=lado))
        nuevo = siguiente_codigo(sesion, proyecto)
        convertir_version(
            sesion,
            proyecto,
            codigo,
            nuevo,
            moneda,
            tasa,
            fuente=fuente,
            responsable=responsable,
            catalogo=catalogo,
        )
        sesion.commit()
    except ValueError as error:  # TasaNoDisponible es ValueError
        sesion.rollback()
        raise HojaInvalida(f"No se convirtio nada: {error}") from error
    except BaseException:
        sesion.rollback()
        raise
    return nuevo


def codigo_vigente(sesion: Session, proyecto: str) -> str | None:
    """El codigo de la version vigente del proyecto (la de mayor id no descartada), o `None`."""
    vigente = version_vigente(sesion, proyecto)
    return None if vigente is None else vigente.codigo


@dataclass(frozen=True, slots=True)
class FilaVersion:
    """Una fila del historial: la version, por que se creo, de cual salio y cuanto cambio.

    `motivo` es `""` si se elaboro de cero; `origen` es el codigo de la version de que salio.
    """

    codigo: str
    fecha: date
    motivo: str
    origen: str
    vigente: bool
    descartada: bool
    cambios: int


def historial_de_versiones(sesion: Session, proyecto: str) -> list[FilaVersion]:
    """Todas las versiones del proyecto, de la mas antigua a la mas reciente (el historial solo
    crece, RF-54)."""
    versiones = list(
        sesion.scalars(
            select(models.Presupuesto)
            .join(models.Proyecto)
            .where(models.Proyecto.nombre == proyecto)
            .order_by(models.Presupuesto.id)
        )
    )
    codigos = {v.id: v.codigo for v in versiones}
    descartadas = set(sesion.scalars(select(models.DescarteVersion.presupuesto_id)))
    registros = dict(
        sesion.execute(
            select(models.RegistroCambio.version_resultante_id, func.count())
            .where(models.RegistroCambio.version_resultante_id.in_(codigos))
            .group_by(models.RegistroCambio.version_resultante_id)
        ).all()
    )
    vigente = codigo_vigente(sesion, proyecto)
    filas = []
    for version in versiones:
        origen = sesion.get(models.VersionOrigen, version.id)
        filas.append(
            FilaVersion(
                codigo=version.codigo,
                fecha=version.fecha,
                motivo=origen.motivo if origen is not None else "",
                origen=codigos.get(origen.origen_id, "") if origen is not None else "",
                vigente=version.codigo == vigente,
                descartada=version.id in descartadas,
                cambios=registros.get(version.id, 0),
            )
        )
    return filas


@dataclass(frozen=True, slots=True)
class FilaRegistro:
    """Un `RegistroCambio` como lo muestra la pestana Trazabilidad."""

    objeto: str
    clave: str
    campo: str
    valor_anterior: str
    valor_nuevo: str
    fuente: str
    responsable: str
    fecha_hora: datetime


def registros_de_version(sesion: Session, proyecto: str, codigo: str) -> list[FilaRegistro]:
    """Los registros que produjeron la version, en el orden en que se guardaron."""
    return [
        FilaRegistro(
            r.objeto,
            r.clave,
            r.campo,
            r.valor_anterior,
            r.valor_nuevo,
            r.fuente,
            r.responsable,
            r.fecha_hora,
        )  # fmt: skip
        for r in registros_de_version_core(sesion, _modelo(sesion, proyecto, codigo))
    ]


def tabla_de_trazabilidad(sesion: Session, proyecto: str, codigo: str) -> TablaExportable:
    """La hoja Trazabilidad del Excel de la version (`core.budget.edicion.tabla_trazabilidad`)."""
    return tabla_trazabilidad(sesion, _modelo(sesion, proyecto, codigo))


# --- precios con su origen ----------------------------------------------------------------------

COLUMNAS_PRECIOS = (
    "Insumo",
    "Código",
    "Tipo",
    "Precio",
    "Lista",
    "Moneda",
    "Fecha del precio",
    "Tasa",
    "Fecha de la tasa",
    "Referencia",
    "Cotización",
    "Moneda original",
    "Precio original",
    "Fuente de la tasa",
    "Fuente",
    "Propio/heredado",
    "Erosión USD",
    "Erosión Bs",
    "Erosión %",
    "Erosión por índice",
    "Estado",
)


@dataclass(frozen=True, slots=True)
class FilaPrecio:
    """El origen del precio de un insumo (pestana Precios, RF-56 y RF-65): lista, referencia,
    fecha **del precio**, moneda y precio originales, tasa con su fecha y su fuente, fuente del
    precio, propio o heredado (lista de empresa) y, con fecha de evaluacion, la erosion en las dos
    monedas, su porcentaje (S1 §5.3) y la erosion por indice; `estado` marca el que no tiene
    fuente o fecha y suma el texto de R11 y R12 de la misma evaluacion."""

    codigo: str
    descripcion: str
    tipo: str
    precio: Decimal
    lista: str
    moneda: str
    fecha: date
    tasa: Decimal | None
    fecha_tasa: date | None
    referencia: str
    cotizacion: str
    alcance: str
    estado: str
    moneda_original: str = ""
    precio_original: Decimal | None = None
    fuente_tasa: str = ""
    fuente: str = ""
    propio: bool | None = None
    erosion_usd: Decimal | None = None
    erosion_bs: Decimal | None = None
    erosion_pct: Decimal | None = None
    erosion_indice: Decimal | None = None


def texto_propio(propio: bool | None) -> str:
    """«propio», «heredado» o vacio (la lista no es de empresa)."""
    return "" if propio is None else ("propio" if propio else "heredado")


def _erosion_de(auditado: PrecioAuditado | None, tasa_evaluacion: Decimal | None) -> Erosion | None:
    """La erosion del precio original con su T0 (declarada o la del BCV a su fecha) y T1 (S1 §5.3);
    `None` sin evaluacion o sin alguna de las dos tasas. Un original en USD da 0 (declarado)."""
    if auditado is None:
        return None
    t0 = auditado.tasa or auditado.tasa_a_su_fecha
    if auditado.moneda_original == "USD":
        return erosion(
            auditado.precio_original, "USD", t0 or Decimal(1), tasa_evaluacion or Decimal(1)
        )
    if t0 is None or tasa_evaluacion is None:
        return None
    return erosion(auditado.precio_original, "Bs", t0, tasa_evaluacion)


def _erosion_por_indice_de(
    sesion: Session, origen: OrigenPrecio, serie: str | None, fecha: date | None
) -> Decimal | None:
    """P·(I1/I0 − 1) en Bs con el indice del mes del precio y el del mes de evaluacion (columna
    aparte, no se suma); `None` sin serie, sin evaluacion, para un original en USD o sin indice."""
    if serie is None or fecha is None or origen.moneda_original != "Bs":
        return None
    desde = origen.fecha_precio or origen.fecha_vigencia
    inicial = valor_en(sesion, serie, date(desde.year, desde.month, 1))
    final = valor_en(sesion, serie, date(fecha.year, fecha.month, 1))
    if inicial is None or final is None or origen.precio_original is None:
        return None
    return erosion_por_indice(origen.precio_original, inicial.valor, final.valor)


def _fuentes_heredadas(sesion: Session, insumos: Iterable[int]) -> dict[int, set[str]]:
    """Por insumo, el `origen` de cada lista que tiene su precio sin `PrecioOrigen` propio: el
    texto que `core.catalog.origen.origenes_efectivos` le da como fuente y que las copias de esa
    lista arrastran a su propia fila. No es una fuente declarada para ese precio (D-17)."""
    heredadas: dict[int, set[str]] = {}
    filas = sesion.execute(
        select(models.PrecioInsumo.insumo_id, models.ListaPrecios.origen)
        .join(models.ListaPrecios, models.ListaPrecios.id == models.PrecioInsumo.lista_id)
        .outerjoin(models.PrecioOrigen, models.PrecioOrigen.precio_id == models.PrecioInsumo.id)
        .where(
            models.PrecioInsumo.insumo_id.in_(list(insumos)),
            models.PrecioOrigen.precio_id.is_(None),
        )
    )
    for insumo_id, origen in filas:
        heredadas.setdefault(insumo_id, set()).add(origen)
    return heredadas


def _estado_de_precio(o: OrigenPrecio, heredadas: Iterable[str] = ()) -> str:
    """«Sin referencia ni cotización» si el precio no trae Ref, ni cotización, ni una fuente
    declarada: la de su `PrecioOrigen` (la fila de una lista de empresa, un precio tecleado) que
    no sea el `origen` de una lista heredado (`_fuentes_heredadas`, D-17 de la prueba de punta a
    punta del 2026-11-13)."""
    avisos = []
    declarada = bool(o.fuente.strip()) and o.fuente not in set(heredadas)
    if not o.referencia and not o.cotizacion and not declarada:
        avisos.append("Sin referencia ni cotización: el precio no tiene fuente")
    if o.tasa is not None and o.fecha_tasa is None:
        avisos.append("La tasa de cambio no declara su fecha")
    return "; ".join(avisos) if avisos else TEXTO_OK


def precios_de_version(
    sesion: Session,
    proyecto: str,
    codigo: str,
    *,
    fecha_evaluacion: date | None = None,
    serie_indice: str | None = None,
    lado: str = LADO_POR_DEFECTO,
) -> list[FilaPrecio]:
    """El origen de cada precio que usa la version, ordenado por codigo de insumo (§9.6).

    Sin `fecha_evaluacion`, el origen (S1 §5.1) sin erosion y el Estado de siempre. Con ella (la
    pantalla pasa hoy), la erosion y el texto de R11 y R12 de **esa** evaluacion, en memoria
    (M §3.3): nada se escribe. Con `serie_indice`, ademas la erosion por indice."""
    modelo = _modelo(sesion, proyecto, codigo)
    lista = modelo.lista_precios
    por_insumo = {precio.insumo_id: precio for precio in lista.precios}
    auditados: dict[int, PrecioAuditado] = {}
    textos: dict[int, list[str]] = {}
    tasa_evaluacion: Decimal | None = None
    if fecha_evaluacion is not None:
        instantanea = instantanea_precios(
            sesion, modelo, lista_de_referencia(sesion), fecha_evaluacion, lado=lado
        )
        auditados = {a.insumo_id: a for a in instantanea.precios}
        textos = estado_por_insumo(instantanea)
        tasa_evaluacion = instantanea.tasa_evaluacion
    filas = []
    origenes = origen_de_precios(sesion, modelo)
    heredadas = _fuentes_heredadas(sesion, (o.insumo_id for o in origenes))
    for o in origenes:
        heredado = es_heredado(sesion, lista, por_insumo[o.insumo_id])
        perdida = _erosion_de(auditados.get(o.insumo_id), tasa_evaluacion)
        estado = _estado_de_precio(o, heredadas.get(o.insumo_id, ()))
        avisos = [aviso for aviso in (estado,) if aviso != TEXTO_OK]
        avisos += textos.get(o.insumo_id, [])
        filas.append(
            FilaPrecio(
                codigo=o.codigo,
                descripcion=o.descripcion,
                tipo=o.tipo,
                precio=o.precio,
                lista=o.lista,
                moneda=o.moneda,
                fecha=o.fecha_precio or o.fecha_vigencia,
                tasa=o.tasa,
                fecha_tasa=o.fecha_tasa,
                referencia=o.referencia,
                cotizacion=o.cotizacion,
                alcance=o.alcance,
                estado="; ".join(avisos) or TEXTO_OK,
                moneda_original=o.moneda_original,
                precio_original=o.precio_original,
                fuente_tasa=o.fuente_tasa,
                fuente=o.fuente,
                propio=None if heredado is None else not heredado,
                erosion_usd=None if perdida is None else perdida.usd,
                erosion_bs=None if perdida is None else perdida.bs,
                erosion_pct=None if perdida is None else perdida.porcentaje,
                erosion_indice=_erosion_por_indice_de(sesion, o, serie_indice, fecha_evaluacion),
            )
        )
    return filas


# --- Excel de la hoja ---------------------------------------------------------------------------

#: Titulo de la hoja de metrajes del Excel y de cada tabla del espacio (spec §9.5).
TITULOS_TABLAS_ESPACIO = {
    "origenes": "Esp origenes",
    "ambientes": "Esp ambientes",
    "fuentes": "Esp fuentes",
    "puntos": "Esp puntos",
    "tramos": "Esp vertices",
}


def tabla_de_precios(precios: Sequence[FilaPrecio]) -> TablaExportable:
    """La hoja Precios: una fila por insumo, con precios, tasas y erosiones como numeros (la
    erosion en porcentaje ya multiplicada por 100)."""
    return TablaExportable(
        "Precios",
        COLUMNAS_PRECIOS,
        tuple(
            (
                p.descripcion,
                p.codigo,
                p.tipo,
                p.precio,
                p.lista,
                p.moneda,
                p.fecha,
                p.tasa,
                p.fecha_tasa,
                p.referencia,
                p.cotizacion,
                p.moneda_original,
                p.precio_original,
                p.fuente_tasa,
                p.fuente,
                texto_propio(p.propio),
                p.erosion_usd,
                p.erosion_bs,
                None if p.erosion_pct is None else p.erosion_pct * 100,
                p.erosion_indice,
                p.estado,
            )  # fmt: skip
            for p in precios
        ),
    )


def tablas_de_espacio(
    espacio: Espacio, derivados: Sequence[ItemComputo], estado: Mapping[str, EstadoFila]
) -> list[TablaExportable]:
    """Las hojas del espacio que `core` no conoce: «Espacio y metrajes» (las cantidades que deriva
    la hoja, con su origen) y una hoja por tabla editable, con el Estado de cada fila."""
    cantidades = TablaExportable(
        "Espacio y metrajes",
        ("Partida", "Descripción", "Unidad", "Cantidad", "Origen"),
        tuple(
            (i.codigo_partida, i.descripcion, i.unidad, i.cantidad, i.origen_id) for i in derivados
        ),
    )
    filas = filas_desde_espacio(espacio)
    tablas = [cantidades]
    for tabla, columnas in COLUMNAS.items():
        con_estado = tabla in TABLAS_CON_ESTADO
        encabezado = (*columnas, "Estado") if con_estado else columnas
        tablas.append(
            TablaExportable(
                TITULOS_TABLAS_ESPACIO[tabla],
                encabezado,
                tuple(
                    (
                        *(fila[c] for c in columnas),
                        *(
                            (
                                estado.get(
                                    f"{TABLAS_CON_ESTADO[tabla]}:{fila['id']}", EstadoFila(None, "")
                                ).texto,
                            )
                            if con_estado
                            else ()
                        ),
                    )
                    for fila in filas[tabla]
                ),
            )
        )
    return tablas


def exportar_excel(
    ruta: Path,
    resultado: ResultadoHoja,
    borrador: Borrador,
    *,
    trazabilidad: TablaExportable | None = None,
    precios: Sequence[FilaPrecio] = (),
    control: Sequence[TablaExportable] = (),
) -> Path:
    """Escribe el libro de la hoja (spec §9.5) con lo que muestra `resultado`: una hoja por
    pestana, mas Trazabilidad y Auditoria, con formulas vivas. Solo se llama al pulsar Exportar.
    `control` son las hojas «Valuaciones», «Valor ganado» y «Decisiones» de S2 (`ui.control`).
    """
    extras = [
        *tablas_de_espacio(borrador.espacio, resultado.items, resultado.estado),
        tabla_de_precios(precios),
        *control,
    ]
    return exportar_hoja(
        resultado.elaboracion.presupuesto,
        resultado.elaboracion.informe,
        ruta,
        borrador.parametros,
        trazabilidad=trazabilidad,
        hojas_extra=extras,
    )


def excel_de_hoja_en_bytes(
    resultado: ResultadoHoja,
    borrador: Borrador,
    *,
    trazabilidad: TablaExportable | None = None,
    precios: Sequence[FilaPrecio] = (),
    control: Sequence[TablaExportable] = (),
) -> bytes:
    """El libro de `exportar_excel` como bytes, para `st.download_button`."""
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = exportar_excel(
            Path(carpeta) / "hoja.xlsx",
            resultado,
            borrador,
            trazabilidad=trazabilidad,
            precios=precios,
            control=control,
        )
        return ruta.read_bytes()


# --- importar un plano (RF-50, RF-51; integracion de SF5 con la hoja de SF3) ----------------------
#
# El plano crea filas en el BORRADOR con su origen y un informe de lo que no reconocio; nunca salta
# la hoja ni la auditoria (DA-SF-6): las filas se revisan como cualquier otra y las reglas de
# espacio las auditan. `ezdxf` e `ifcopenshell` son extras perezosos: se importan al leer.

#: Extension del archivo -> formato del plano.
FORMATOS_DE_PLANO: Mapping[str, str] = {".dxf": "dxf", ".ifc": "ifc"}

#: Unidades que acepta el lector de DXF cuando el dibujo no declara la suya.
UNIDADES_DE_PLANO: tuple[str, ...] = ("m", "cm", "mm", "dm", "in", "ft")

#: Altura maxima que se acepta al cargar (metros): una cifra mayor es casi seguro otra unidad.
ALTURA_MAXIMA_M = Decimal(250)

#: Como se llama cada tipo de linea del informe de importacion, para quien no conoce el sistema.
ROTULOS_DEL_INFORME: Mapping[TipoItem, str] = {
    TipoItem.IMPORTADO: "Importado",
    TipoItem.NO_RECONOCIDO: "No reconocido",
    TipoItem.APROXIMADO: "Aproximado",
    TipoItem.PENDIENTE: "Pendiente",
    TipoItem.DESAPARECIDO: "Ya no está en el plano",
    TipoItem.OMITIDO: "Omitido",
}
_FIJOS_DEL_INFORME = (
    TipoItem.IMPORTADO,
    TipoItem.NO_RECONOCIDO,
    TipoItem.APROXIMADO,
    TipoItem.PENDIENTE,
)
COLUMNAS_DEL_INFORME = ("Tipo", "En el plano", "Fila de la hoja", "Qué pasó")
_TEXTO_CIRCUITO_SUPUESTO = "supuestos declarados"
#: Las referencias internas entre parentesis, p. ej. `(SF5-1, SF5-2)`, no le dicen nada al usuario.
_REFERENCIA_INTERNA = re.compile(r"\s*\((?:SF\d+-\d+(?:,\s*)?)+\)")


def formato_de_plano(nombre: str) -> str:
    """`dxf` o `ifc`, por la extension (sin distinguir mayusculas); `HojaInvalida` si es otra."""
    formato = FORMATOS_DE_PLANO.get(Path(nombre or "").suffix.lower())
    if formato is None:
        raise HojaInvalida(
            f"El archivo «{nombre}» no es un plano que se pueda importar. "
            "Suba un plano en formato DXF o IFC."
        )
    return formato


def leer_plano(ruta: Path | str, *, unidades: str | None = None) -> ResultadoImportacion:
    """Lee un plano DXF o IFC del disco y devuelve la importacion con su informe.

    Nunca lanza por un archivo malo: devuelve un resultado `RECHAZADA` (con su mensaje) o
    `DETENIDA` (falta la unidad del dibujo: `pide_unidad`; se reanuda volviendo a leer con
    `unidades`). Lanza `HojaInvalida` si la extension no es DXF ni IFC o si falta instalar el
    lector.
    """
    ruta = Path(ruta)
    formato = formato_de_plano(ruta.name)
    try:
        if formato == "dxf":
            from adapters.espacio.planos.dxf import importar_dxf

            return importar_dxf(ruta, unidades=unidades)
        from adapters.espacio.planos.ifc import importar_ifc

        return importar_ifc(ruta)
    except ImportError as error:
        extra = "planos" if formato == "dxf" else "civil"
        raise HojaInvalida(
            f"Falta instalar el componente para leer planos {formato.upper()}. "
            f"Instale el extra «{extra}» con el comando «uv sync --extra {extra}» "
            "y vuelva a intentarlo."
        ) from error


def subir_plano(
    subida: Subida, directorio: Path | str, *, unidades: str | None = None
) -> tuple[Path, ResultadoImportacion]:
    """Guarda el archivo subido con `ui.subidas.guardar_subida` (nombre seguro, A-1) y lo lee.

    Un formato ajeno se rechaza ANTES de escribir nada. Devuelve la ruta guardada y la importacion.
    """
    formato_de_plano(subida.name or "")
    ruta = guardar_subida(directorio, subida)
    return ruta, leer_plano(ruta, unidades=unidades)


def resumen_del_informe(informe: Iterable[ItemInforme]) -> list[tuple[str, int]]:
    """Cuantas lineas del informe hay de cada tipo: importado, no reconocido, aproximado y
    pendiente siempre; los tipos propios de una reimportacion, solo si aparecen."""
    cuenta = dict.fromkeys(TipoItem, 0)
    for linea in informe:
        cuenta[linea.tipo] += 1
    return [
        (ROTULOS_DEL_INFORME[tipo], cuenta[tipo])
        for tipo in TipoItem
        if tipo in _FIJOS_DEL_INFORME or cuenta[tipo]
    ]


@dataclass(frozen=True, slots=True)
class ResumenDeFusion:
    """El informe de una fusion contado una sola vez (revision final).

    El informe de la fusion es el de la importacion MAS una linea «agregada» por cada fila que la
    fusion puso en el borrador; contarlo entero mostraba el doble (Importado 68 y no 33). Aqui:

    * `por_tipo`: lo que leyo el plano (importado, no reconocido, aproximado, pendiente) y, solo si
      aparecen, lo propio de una reimportacion (ya no esta en el plano, omitido);
    * `filas_por_tabla`: las filas que la fusion agrego o actualizo, por tabla;
    * `origenes`: los origenes de medida que trae el plano, aparte de las filas.
    """

    por_tipo: list[tuple[str, int]]
    filas_por_tabla: list[tuple[str, int]]
    origenes: int


_ROTULOS_DE_TABLA_DEL_INFORME = {
    "esp_ambientes": "Ambientes",
    "esp_fuentes": "Fuentes",
    "esp_puntos": "Puntos",
    "esp_circuitos": "Circuitos",
    "esp_origenes": "Orígenes",
}


def resumen_de_la_fusion(
    resultado: ResultadoImportacion, informe: Sequence[ItemInforme]
) -> ResumenDeFusion:
    """Cuenta el informe de la fusion de `resultado` sin repetir lo que ya dijo la importacion."""
    propias = (
        informe[len(resultado.informe) :]
        if tuple(informe[: len(resultado.informe)]) == tuple(resultado.informe)
        else informe
    )
    por_tipo = dict(resumen_del_informe(resultado.informe))
    for tipo in (TipoItem.DESAPARECIDO, TipoItem.OMITIDO):
        cuantas = sum(1 for i in propias if i.tipo is tipo)
        if cuantas:
            por_tipo[ROTULOS_DEL_INFORME[tipo]] = cuantas
    por_tabla: dict[str, int] = {}
    for item in propias:
        if item.tipo is TipoItem.IMPORTADO and item.tabla in _ROTULOS_DE_TABLA_DEL_INFORME:
            rotulo = _ROTULOS_DE_TABLA_DEL_INFORME[item.tabla]
            por_tabla[rotulo] = por_tabla.get(rotulo, 0) + 1
    orden = list(_ROTULOS_DE_TABLA_DEL_INFORME.values())
    return ResumenDeFusion(
        por_tipo=list(por_tipo.items()),
        filas_por_tabla=sorted(por_tabla.items(), key=lambda par: orden.index(par[0])),
        origenes=len(resultado.origenes),
    )


def resumen_de_importacion(
    resultado: ResultadoImportacion, informe: Sequence[ItemInforme] | None = None
) -> list[tuple[str, int]]:
    """El resumen del informe de la importacion o, si se pasa, del informe de la fusion."""
    return resumen_del_informe(resultado.informe if informe is None else informe)


def filas_del_informe(informe: Iterable[ItemInforme]) -> list[dict[str, str]]:
    """Las lineas del informe como filas de tabla, con rotulos en espanol."""
    return [
        {
            COLUMNAS_DEL_INFORME[0]: ROTULOS_DEL_INFORME[i.tipo],
            COLUMNAS_DEL_INFORME[1]: i.referencia,
            COLUMNAS_DEL_INFORME[2]: i.fila,
            COLUMNAS_DEL_INFORME[3]: _REFERENCIA_INTERNA.sub("", i.mensaje),
        }
        for i in informe
    ]


def alturas_pendientes(resultado: ResultadoImportacion) -> list[tuple[str, str]]:
    """Los ambientes cuya altura el plano no trae: `(id, nombre)`, en el orden del plano."""
    pendientes = {
        i.fila
        for i in resultado.informe
        if i.tipo is TipoItem.PENDIENTE and i.tabla == "esp_ambientes"
    }
    return [(a.id, a.nombre) for a in resultado.ambientes if a.id in pendientes]


def _altura(identificador: str, texto: str) -> Decimal:
    """Una altura en metros escrita por el usuario, con la regla única de las cifras tecleadas
    (`aplicacion.cifras.cifra_escrita`: coma decimal, punto de miles; «2.5» no se adivina)."""
    try:
        valor: Decimal | None = cifra_escrita(texto)
    except CifraInvalida:
        valor = None
    if valor is None or not Decimal(0) < valor <= ALTURA_MAXIMA_M:
        raise HojaInvalida(
            f"Altura de «{identificador}»: «{texto}» no es una altura válida. "
            f"Escriba un número de metros mayor que 0 y hasta {ALTURA_MAXIMA_M}, por ejemplo 2,50."
        )
    return valor


def cargar_alturas_desde_texto(
    resultado: ResultadoImportacion, textos: Mapping[str, str]
) -> ResultadoImportacion:
    """Carga las alturas escritas (metros); una celda en blanco deja ese ambiente pendiente.

    Si alguna es invalida lanza `HojaInvalida` y no carga ninguna (todo o nada)."""
    cargar = {
        identificador: _altura(identificador, texto)
        for identificador, texto in textos.items()
        if texto.strip()
    }
    return cargar_alturas(resultado, cargar)


def circuitos_supuestos(resultado: ResultadoImportacion) -> list[Circuito]:
    """Los circuitos que entraron con conductores y puntos maximos supuestos: por declarar."""
    ids = {
        i.fila
        for i in resultado.informe
        if i.tipo is TipoItem.APROXIMADO
        and i.tabla == "esp_circuitos"
        and _TEXTO_CIRCUITO_SUPUESTO in i.mensaje
    }
    return [c for c in resultado.circuitos if c.id in ids]


def _entero(identificador: str, rotulo: str, texto: str, minimo: int) -> int:
    try:
        valor: int | None = int(texto.strip())
    except ValueError:
        valor = None
    if valor is None or valor < minimo:
        raise HojaInvalida(
            f"Circuito «{identificador}»: {rotulo} debe ser un número entero de {minimo} o más "
            f"(se escribió «{texto}»)."
        )
    return valor


def declarar_circuitos_desde_texto(
    resultado: ResultadoImportacion, valores: Mapping[str, tuple[str, str, str, str]]
) -> ResultadoImportacion:
    """Declara circuitos: `{id: (fase, neutro, tierra, puntos maximos)}` como texto.

    Fija esos valores y retira la marca de supuesto del circuito. `HojaInvalida` si alguno no es
    un entero valido (y no declara ninguno)."""
    declarados: dict[str, tuple[tuple[int, int, int], int]] = {}
    for identificador, (fase, neutro, tierra, puntos) in valores.items():
        conductores = (
            _entero(identificador, "los conductores de fase", fase, 0),
            _entero(identificador, "los conductores de neutro", neutro, 0),
            _entero(identificador, "los conductores de tierra", tierra, 0),
        )
        maximo = _entero(identificador, "los puntos máximos", puntos, 1)
        declarados[identificador] = (conductores, maximo)
    return declarar_circuitos(resultado, declarados)


def fusionar_plano(
    borrador: Borrador, resultado: ResultadoImportacion
) -> tuple[Borrador, tuple[ItemInforme, ...]]:
    """Fusiona la importacion con el espacio del borrador: actualiza, agrega y marca lo que ya no
    esta en el plano. Devuelve el borrador nuevo (el original no cambia) y el informe de la fusion.

    Las filas entran al BORRADOR, no a una version: hay que revisarlas, y la auditoria las evalua
    como a cualquier otra (DA-SF-6). Una importacion detenida o rechazada no se fusiona
    (`HojaInvalida` con su motivo)."""
    if resultado.estado is not EstadoImportacion.IMPORTADA:
        motivo = resultado.mensaje or "el plano no se pudo importar"
        raise HojaInvalida(f"No se puede fusionar «{resultado.archivo}»: {motivo}")
    espacio, informe = fusionar(borrador.espacio, resultado)
    return replace(borrador, espacio=espacio), informe
