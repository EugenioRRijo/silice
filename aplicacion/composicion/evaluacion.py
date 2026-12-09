"""El desglose en vivo con sus advertencias, sin escribir nada (`evaluar_composicion`, RB-2 y
RB-5): el rendimiento (RF-27 y ayuda 3), los precios (ayuda 2) y el contraste AACE (ayuda 4).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from types import ModuleType
from typing import TYPE_CHECKING, Literal

from aplicacion.composicion.ayudas import (
    _importar_anomalia,
    _importar_prediccion,
    advertencia_precio_atipico,
    contrastar_precio_con_reglas,
    veredicto_ml_rendimiento,
)
from aplicacion.composicion.mensajes import MENSAJE_FORMULARIO_VACIO, MENSAJE_PARTIDA_NUEVA
from aplicacion.composicion.tablas import (
    ComposicionInvalida,
    composicion_desde_tablas,
    desglose,
    formulario_vacio,
    rendimiento_desde_texto,
)
from core.catalog import (
    Catalogo,
    CatalogoIncompleto,
    DispersionRendimiento,
    advertencia_rendimiento,
    cambios_precio,
    dispersion_rendimientos,
)
from core.contracts.apu import ComposicionAPU, ResultadoAPU
from core.contracts.dominio import Dominio

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


#: Las clases de `Advertencia` (las que ofrece la respuesta de la API, `api.rutas.composicion`).
TipoAdvertencia = Literal[
    "rendimiento", "rendimiento_ml", "precio_atipico", "contraste_aace", "partida_nueva"
]
#: Los tres estados de una `Evaluacion`.
EstadoEvaluacion = Literal["vacio", "incompleto", "valido"]


@dataclass(frozen=True, slots=True)
class Advertencia:
    """Un aviso que no bloquea (RB-5): `tipo` es `rendimiento` (RF-27, pide justificación),
    `rendimiento_ml` (ayuda 3), `precio_atipico` (ayuda 2), `contraste_aace` (ayuda 4) o
    `partida_nueva` (UC-07 3a)."""

    tipo: TipoAdvertencia
    texto: str


@dataclass(frozen=True, slots=True)
class ContrasteEvaluado:
    """La ayuda 4 tal como la muestra la página: técnica, registros del dominio, PU estimado y
    si el construido cae dentro de la clase 3 de AACE (sin hallazgo)."""

    tecnica: str
    registros: int
    pu_estimado: Decimal
    dentro_de_rango: bool


@dataclass(frozen=True, slots=True)
class Evaluacion:
    """El desglose en vivo (UC-10, paso 6): `vacio`, `incompleto` (con el aviso de la conversión)
    o `valido` (con el `ResultadoAPU`), más las advertencias que correspondan."""

    estado: EstadoEvaluacion
    aviso: str | None = None
    resultado: ResultadoAPU | None = None
    advertencias: tuple[Advertencia, ...] = ()
    contraste: ContrasteEvaluado | None = None

    @property
    def requiere_justificacion(self) -> bool:
        """UC-06 4a: solo la advertencia de rango (RF-27) se acepta con un motivo."""
        return any(advertencia.tipo == "rendimiento" for advertencia in self.advertencias)


def _historial_de_rendimiento(
    sesion: Session, codigo: str
) -> tuple[DispersionRendimiento | None, list[Decimal]]:
    """La dispersión y los valores observados de la partida; sin partida (UC-10), nada."""
    if not codigo.strip():
        return None, []
    try:
        dispersion = dispersion_rendimientos(sesion, codigo)
        observados = [r.valor for r in Catalogo(sesion).rendimientos(codigo)]
    except KeyError:
        return None, []
    return dispersion, observados


def _advertencias_de_rendimiento(
    sesion: Session,
    codigo: str,
    rendimiento: str,
    cargar_anomalia: Callable[[], ModuleType],
) -> list[Advertencia]:
    """RF-27 y ayuda 3, como `_advertir_si_corresponde` de la página: aunque la composición esté
    incompleta, mientras el rendimiento sea un decimal válido."""
    if not rendimiento.strip():
        return []
    try:
        valor = rendimiento_desde_texto(rendimiento)
    except ComposicionInvalida:
        return []
    dispersion, observados = _historial_de_rendimiento(sesion, codigo)
    advertencias: list[Advertencia] = []
    por_rango = advertencia_rendimiento(dispersion, valor)
    if por_rango:
        advertencias.append(Advertencia("rendimiento", por_rango))
    veredicto = veredicto_ml_rendimiento(observados, valor, cargar_anomalia)
    if veredicto is not None and veredicto.atipico:
        advertencias.append(
            Advertencia(
                "rendimiento_ml",
                # Ayuda 3 de Sílice (spec §3.7): el bosque de aislamiento de `ml.anomaly`.
                "El detector de valores atípicos también marca este rendimiento como atípico "
                f"frente al histórico de la partida (puntaje {veredicto.puntaje:.3f}); no impide "
                "guardar.",
            )
        )
    return advertencias


def _advertencias_de_precios(
    sesion: Session, composicion: ComposicionAPU, cargar_anomalia: Callable[[], ModuleType]
) -> list[Advertencia]:
    """Ayuda 2 sobre cada línea válida, contra el histórico de su insumo (`cambios_precio`)."""
    precios = [(linea.descripcion, linea.precio) for linea in composicion.materiales]
    precios += [(linea.descripcion, linea.precio) for linea in composicion.equipos]
    precios += [(linea.descripcion, linea.sueldo) for linea in composicion.mano_obra]
    advertencias: list[Advertencia] = []
    for descripcion, precio in precios:
        cambios = cambios_precio(sesion, insumo=descripcion)
        historico = {str(cambio.id): cambio.variacion for cambio in cambios}
        anterior = cambios[-1].precio_nuevo if cambios else None
        if advertencia_precio_atipico(historico, anterior, precio, cargar_anomalia):
            advertencias.append(
                Advertencia(
                    "precio_atipico",
                    # Ayuda 2 de Sílice (spec §3.7).
                    f"El precio de «{descripcion}» ({precio}) resulta atípico frente al "
                    "histórico de ese insumo; revíselo, aunque esto no impide guardar.",
                )
            )
    return advertencias


def _contraste(
    sesion: Session,
    codigo: str,
    dominio: Dominio,
    composicion: ComposicionAPU,
    cargar_prediccion: Callable[[], ModuleType],
) -> tuple[list[Advertencia], ContrasteEvaluado | None]:
    """Ayuda 4, como `_contraste_aace` de la página: sin PU anterior (partida nueva) se avisa que
    el contraste no es posible; sin lista vigente o si la ayuda falla, nada."""
    catalogo = Catalogo(sesion)
    try:
        pu_anterior = desglose(catalogo.composicion(codigo)).precio_unitario
    except KeyError:
        return [Advertencia("partida_nueva", MENSAJE_PARTIDA_NUEVA)], None
    except CatalogoIncompleto:
        return [], None
    variaciones = [cambio.variacion for cambio in cambios_precio(sesion)]
    registros = len(catalogo.partidas(dominio))
    pu_construido = desglose(composicion).precio_unitario
    contraste = contrastar_precio_con_reglas(
        codigo, pu_construido, pu_anterior, variaciones, registros, cargar_prediccion
    )
    if contraste is None:
        return [], None
    evaluado = ContrasteEvaluado(
        tecnica=contraste.tecnica,
        registros=registros,
        pu_estimado=contraste.pu_estimado,
        dentro_de_rango=contraste.hallazgo is None,
    )
    if contraste.hallazgo is None:
        return [], evaluado
    return [Advertencia("contraste_aace", contraste.hallazgo.descripcion)], evaluado


def evaluar_composicion(
    sesion: Session,
    codigo: str,
    descripcion: str,
    unidad: str,
    dominio: Dominio,
    rendimiento: str,
    filas_materiales: Sequence[Mapping[str, str]],
    filas_equipos: Sequence[Mapping[str, str]],
    filas_mano_obra: Sequence[Mapping[str, str]],
    *,
    cargar_anomalia: Callable[[], ModuleType] | None = None,
    cargar_prediccion: Callable[[], ModuleType] | None = None,
) -> Evaluacion:
    """El desglose en vivo con sus advertencias, sin escribir nada (RB-2, RB-5).

    Una tabla a medias es el estado normal mientras se teclea: `incompleto` con el mensaje de
    `ComposicionInvalida`, nunca una excepción. Las advertencias de rendimiento se calculan antes
    (no dependen de que la composición sea válida); las de precios y el contraste, solo sobre una
    composición válida. Ninguna bloquea el guardado. Los `cargar_*` son la costura de las ayudas
    de `ml` (por defecto, los `_importar_*` de este módulo, resueltos al llamar).
    """
    anomalia = cargar_anomalia or _importar_anomalia
    prediccion = cargar_prediccion or _importar_prediccion
    advertencias = _advertencias_de_rendimiento(sesion, codigo, rendimiento, anomalia)
    try:
        composicion = composicion_desde_tablas(
            codigo,
            descripcion,
            unidad,
            rendimiento,
            filas_materiales,
            filas_equipos,
            filas_mano_obra,
        )
    except ComposicionInvalida as error:
        if formulario_vacio(codigo, descripcion, filas_materiales, filas_equipos, filas_mano_obra):
            return Evaluacion("vacio", MENSAJE_FORMULARIO_VACIO, advertencias=tuple(advertencias))
        return Evaluacion("incompleto", str(error), advertencias=tuple(advertencias))

    advertencias += _advertencias_de_precios(sesion, composicion, anomalia)
    del_contraste, contraste = _contraste(sesion, codigo, dominio, composicion, prediccion)
    return Evaluacion(
        "valido",
        resultado=desglose(composicion),
        advertencias=(*advertencias, *del_contraste),
        contraste=contraste,
    )
