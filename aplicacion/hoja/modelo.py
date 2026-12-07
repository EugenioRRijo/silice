"""Lo que comparten los módulos de la Hoja: el borrador, el resultado, el Estado de una fila y
la regla de las celdas de cifra.

**El borrador (`Borrador`).** Reúne lo que la hoja edita sin persistir: el espacio, la copia de las
composiciones de la versión (DA-SF-7), los parámetros, el plan y las cantidades escritas a mano
(DA-SF-5). Lo que teclea la persona en una celda de cifra se lee con `cifra_de_celda` (la regla de
`aplicacion.cifras`) y lo que la vista pone en esas celdas se escribe con `texto_editable`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from adapters.espacio import Espacio
from aplicacion.cifras import CifraInvalida, cifra_escrita, texto_de_cifra
from aplicacion.composicion import ComposicionInvalida
from core.budget import PuntoEquilibrio, ResultadoElaboracion
from core.budget.presupuesto import MONEDA_POR_DEFECTO
from core.contracts import ComposicionAPU, ItemComputo, ParametrosCosto, Severidad

if TYPE_CHECKING:
    from core.budget import PeriodoPlan
    from core.contracts.verificacion import ReglaVerificacion


#: Estado de una fila que ningun hallazgo toca.
TEXTO_OK = "OK"


#: Prefijo del `origen_id` de una partida propuesta por el asistente de IA (`ia:<sesion>:<id>`,
#: S4 §5.4): el asistente lo escribe y el Estado de la fila lo muestra como «Propuesta de IA».
PREFIJO_ORIGEN_IA = "ia:"


#: Estado de una fila cuyos items citan partidas sin APU en el catalogo (no es error de medida).
TEXTO_PENDIENTE = "PENDIENTE: sin APU en el catálogo"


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


# --- cifras como texto -------------------------------------------------------------------------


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


def texto_numero(valor: Decimal) -> str:
    """Un decimal como lo teclea una persona: sin ceros de relleno ni notacion cientifica."""
    return _numero(valor)
