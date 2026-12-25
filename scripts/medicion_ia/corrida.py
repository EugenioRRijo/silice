"""La maquinaria de la corrida con la API del modelo (diseño de la corrida, §4 a §7; T11 de A).

Esta es la capa de la **medición** (`scripts/`): la API y `aplicacion/` no la importan. El adaptador
y los clientes reales viven en `asistente/proveedores/` (T12); aquí solo hay lo que se prueba sin
red, con un cliente inyectado (`ClienteDeLotes`, y uno de mentira en las pruebas).

- `ProveedorGrabado` reproduce las respuestas ya grabadas, por clave y sin orden.
- `Corrida` es el conductor; `enviar`, `recoger` y `correr` toman el cerrojo al entrar.
  `preparar` es el ensayo en seco (cota y tope, sin red), que cuenta también los turnos que todavía
  no existen (`PorVenir`: los turnos 2 de B, §5); `enviar` toma
  el cerrojo, vuelve a comprobar el tope con él tomado, anota `por_crear`, crea el trabajo y anota
  `creado`; `recoger` guarda lo crudo antes de analizarlo y graba cada respuesta; `correr` es la
  reanudación: envía solo las claves sin respuesta y sin trabajo vivo.
- `gastado_en` es lo gastado, una función pura de la carpeta: el costo de las respuestas grabadas
  con la clave del proyecto con facturación, con la tarifa que cada una guarda, más la cota de los
  trabajos vivos de esa clave. Lo enviado con la clave gratuita no cuesta y no suma.
- **Los reintentos viven solo aquí**, y solo sobre lo que se puede repetir sin efecto (estado,
  descarga y lista): ante una falla pasajera (sin conexión, 429 o 5xx), como máximo 2 reintentos con
  una espera que crece (1 s, 2 s). Crear un trabajo no se reintenta: si se agota la espera, se lista
  por `display_name` antes de decidir. Un 400, 401 o 403 detiene la corrida de una vez.
- **Una falla del modelo es un resultado**; una falla técnica de una línea deja su clave pendiente
  y vuelve en la ronda siguiente, con un tope de 2 rondas por clave.
- **Con `una_falla_por_dia`** (la corrida oficial en la capa gratuita, F7 del peldaño 3, decisión
  (b) del 2026-12-18), cada `recogido` anota su hora y las claves que fallaron: la clave que
  falló no se repite hasta 24 horas después de su última falla. No hay tope de rondas: se repite
  cada día sin detener la corrida (decisión de Eugenio del 2026-12-24). Cuando solo quedan claves
  en esa espera, la corrida vuelve `FALLAS_POR_REPETIR`.
- **`cerradas`** dice qué claves no se repiten aunque su grabación sea una falla: las que el
  producto habría cortado por tiempo y las que se quedaron sin otro día para repetirse (las decide
  `peldano_3.py`). No quedan pendientes ni cuentan como falla del día.
"""

from __future__ import annotations

import json
import os
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from types import TracebackType
from typing import Final, Protocol, TypeVar

from asistente.proveedores.base import (
    Disponibilidad,
    ErrorDeProveedor,
    EsquemaHerramienta,
    Mensaje,
    Tarifa,
    Turno,
)
from asistente.proveedores.gemini import ProveedorGemini
from asistente.proveedores.trabajos import (
    ErrorDeTransporte,
    EstadoDeTrabajo,
    ResultadoDeLinea,
    TrabajoListado,
)
from scripts.medicion_ia.diario import Diario, Situacion, Trabajo, contenido_del_lote
from scripts.medicion_ia.grabaciones import (
    CLAVES_DE_GOOGLE,
    GRATIS,
    PAGADA,
    Grabacion,
    Peticion,
    anexar_grabacion,
    clave_de_peticion,
    leer_grabaciones,
    respuestas_por_clave,
)

__all__ = [
    "ClienteDeLotes",
    "CombinacionNoPermitida",
    "ConstructorDePeticion",
    "Corrida",
    "CorridaDetenida",
    "CorridaEnCurso",
    "ErrorDeTransporte",
    "EstadoDeCorrida",
    "EstadoDeTrabajo",
    "FallaDelServicio",
    "LectorDeRespuesta",
    "LotePreparado",
    "PeticionCortada",
    "PorVenir",
    "ProveedorGrabado",
    "ResultadoDeCorrida",
    "ResultadoDeLinea",
    "SinGrabacion",
    "TopeExcedido",
    "TrabajoListado",
    "fallas_con_hora",
    "gastado_en",
]

#: El tope de la corrida de RNF-32: 20 USD para A y B juntas (ratificado por Eugenio el 2026-12-02).
TOPE_DE_LA_CORRIDA: Final = Decimal(20)
#: El tope PROPUESTO del peldaño 1 del plan B (RNF-32; Eugenio solo ratificó los 20 USD).
LLAMADAS_DEL_PELDANO_1: Final = 30
USD_DEL_PELDANO_1: Final = Decimal(1)
#: Segundos entre una consulta y otra del estado de un trabajo vivo.
INTERVALO_DE_CONSULTA: Final = 30.0
#: Consultas que `correr` hace antes de dejar un trabajo vivo para otra reanudación (3 horas).
CONSULTAS: Final = 360
REINTENTOS: Final = 2
#: Las rondas en que puede fallar una clave antes de detener la corrida; no rige con
#: `una_falla_por_dia`, que repite cada día.
RONDAS_POR_CLAVE: Final = 2
CERROJO: Final = "corrida.lock"
#: El día de 24 horas de `una_falla_por_dia` (F7 b del peldaño 3).
DIA: Final = 24 * 60 * 60.0
_FALLA_MAXIMA: Final = 200

T = TypeVar("T")

#: El constructor del cuerpo exacto de la petición: `peticion_gemini` en T12, uno de mentira en T11.
ConstructorDePeticion = Callable[
    [str, Sequence[Mensaje], Sequence[EsquemaHerramienta]], Mapping[str, object]
]
#: Lo que vuelve una respuesta cruda en un `Turno`: `turno_de_respuesta` en T12.
LectorDeRespuesta = Callable[[Mapping[str, object]], Turno]


# --- ProveedorGrabado ----------------------------------------------------------------------------


class SinGrabacion(ErrorDeProveedor):
    """No hay respuesta grabada para la clave de esta petición: queda pendiente."""

    def __init__(self, clave: str) -> None:
        super().__init__("otro", f"sin grabación para la clave {clave[:12]}…")
        self.clave = clave


class PeticionCortada(ErrorDeProveedor):
    """La petición que el producto habría cortado por tiempo (`cortadas` de `ProveedorGrabado`):
    se reproduce como el corte del transporte, después de lo que tardó Google."""

    def __init__(self, clave: str) -> None:
        super().__init__("otro", f"la petición {clave[:12]}… pasó del plazo del producto")
        self.clave = clave


class FallaDelServicio(ErrorDeProveedor):
    """La petición que Google nunca contestó, con una falla rápida cada vez (`sin_servicio` de
    `ProveedorGrabado`): se reproduce como el error de Google que habría visto el producto."""

    def __init__(self, clave: str) -> None:
        super().__init__("otro", f"Google nunca contestó la petición {clave[:12]}…")
        self.clave = clave


class ProveedorGrabado:
    """Reproduce las respuestas de la corrida: cumple `ProveedorIA` como el guionado, pero busca por
    la CLAVE de la petición y no por el orden (`ProveedorGuionado` reproduce en orden y no mira la
    petición, así que no sirve para k corridas por caso ni para respuestas sin orden).

    Una instancia es UNA repetición `r`. La clave sale del mismo constructor que usa quien envía.
    Si la clave no está (o solo tiene una falla técnica), se anota en `pendientes`, que es la
    entrada de la ronda siguiente, y se lanza `SinGrabacion`, un `ErrorDeProveedor`: el servicio de
    lectura la cierra como falla del proveedor y la medición la cuenta como no leída.

    `reloj` es el reloj de la reproducción: en cada respuesta grabada avanza lo que tardó Google en
    darla (`latencias`, por clave; sin latencia, nada). Dado como `reloj` al servicio de lectura o
    al revisor, sus topes de tiempo se miden con lo que tardó Google y no con lo que tarda la
    reproducción (decisión de Eugenio del 2026-12-23: en la corrida oficial el transporte espera
    hasta 300 s, y la medición aplica los 90 s de RNF-32 y los 120 s de RNF-34).

    `cortadas` son las claves que el producto habría cortado (P1 de la revisión de plazo-300): su
    turno avanza el reloj lo que tardó Google y termina en `PeticionCortada`, sin quedar pendiente,
    tenga o no respuesta grabada. Cada una se anota en `vistas_cortadas`.

    `sin_servicio` son las claves que Google nunca contestó y que ya no se repiten (decisión de
    Eugenio del 2026-12-24): su turno avanza lo que tardó la última falla y termina en
    `FallaDelServicio`, sin quedar pendiente. Cada una se anota en `vistas_sin_servicio`.
    """

    nombre = "grabado"
    envia_fuera_del_equipo = True  # reproduce a Gemini: pasa por la misma tabla de D2 que él
    admite_adjuntos = True
    fichas_por_adjunto: Final = ProveedorGemini.fichas_por_adjunto  # y su cota cuenta igual (F9)

    def __init__(
        self,
        respuestas: Mapping[str, Grabacion],
        *,
        constructor: ConstructorDePeticion,
        lector: LectorDeRespuesta,
        r: int,
        modelo: str = "grabado",
        latencias: Mapping[str, float] | None = None,
        cortadas: Collection[str] = (),
        sin_servicio: Collection[str] = (),
    ) -> None:
        self.modelo = modelo
        self.pendientes: list[str] = []
        self.vistas_cortadas: list[str] = []
        self.vistas_sin_servicio: list[str] = []
        self._cortadas = frozenset(cortadas)
        self._sin_servicio = frozenset(sin_servicio)
        self._respuestas = respuestas
        self._constructor = constructor
        self._lector = lector
        self._r = r
        self._latencias: Mapping[str, float] = latencias or {}
        self._ahora = 0.0

    def reloj(self) -> float:
        """Los segundos que tardó Google en todo lo reproducido hasta ahora."""
        return self._ahora

    def disponible(self) -> Disponibilidad:
        return Disponibilidad(True)

    def turno(
        self,
        sistema: str,
        mensajes: Sequence[Mensaje],
        herramientas: Sequence[EsquemaHerramienta],
    ) -> Turno:
        clave = clave_de_peticion(self._constructor(sistema, mensajes, herramientas), self._r)
        if clave in self._cortadas:
            self._ahora += self._latencias.get(clave, 0.0)
            self.vistas_cortadas.append(clave)
            raise PeticionCortada(clave)
        if clave in self._sin_servicio:
            self._ahora += self._latencias.get(clave, 0.0)
            self.vistas_sin_servicio.append(clave)
            raise FallaDelServicio(clave)
        grabada = self._respuestas.get(clave)
        if grabada is None or grabada.respuesta_cruda is None:
            if clave not in self.pendientes:
                self.pendientes.append(clave)
            raise SinGrabacion(clave)
        self._ahora += self._latencias.get(clave, 0.0)
        return self._lector(grabada.respuesta_cruda)


# --- el cliente del trabajo ----------------------------------------------------------------------
# `EstadoDeTrabajo`, `TrabajoListado`, `ResultadoDeLinea` y `ErrorDeTransporte` viven en
# `asistente/proveedores/trabajos.py` desde T12: los comparte el cliente real de Gemini.


_VIVOS: Final = frozenset({EstadoDeTrabajo.PENDIENTE, EstadoDeTrabajo.EN_CURSO})


class ClienteDeLotes(Protocol):
    """El cliente de un trabajo: por lotes de Google, o uno por uno en la capa gratuita.

    Los dos cumplen el mismo `Protocol`; el conductor no distingue más que por `uno_por_uno` (un
    envío uno por uno que se detiene en el límite diario deja sus claves sin respuesta). `tarifa`
    es el identificador de la tarifa que declara: la normal o la de lotes (§5)."""

    tarifa: str
    uno_por_uno: bool

    def crear(self, display_name: str, peticiones: Sequence[Peticion]) -> str: ...
    def estado(self, nombre: str) -> EstadoDeTrabajo: ...
    def resultados(self, nombre: str) -> str: ...
    def listar(self) -> Sequence[TrabajoListado]: ...
    def analizar(self, linea: str) -> ResultadoDeLinea: ...


# --- lo que la corrida dice --------------------------------------------------------------------


class CorridaDetenida(Exception):  # noqa: N818 (nombre de dominio)
    """La corrida se detuvo y queda lista para reanudar cuando se corrija la causa."""


class CorridaEnCurso(CorridaDetenida):
    """Hay un cerrojo de otra corrida en la carpeta: dos procesos leerían el mismo gasto."""


class TopeExcedido(Exception):  # noqa: N818 (nombre de dominio)
    """Lo gastado más la cota pasa un tope: no se envía."""


class CombinacionNoPermitida(ValueError):  # noqa: N818 (nombre de dominio)
    """El cliente y la clave de Google no van juntos (§7): se rechaza antes de enviar."""


class EstadoDeCorrida(StrEnum):
    COMPLETA = "completa"
    #: Un trabajo sigue vivo en Google: se reanuda más tarde.
    EN_ESPERA = "en_espera"
    #: El límite diario de la capa gratuita: se reanuda mañana. No es un error.
    EN_PAUSA = "en_pausa"
    #: Con `una_falla_por_dia`: solo quedan claves que fallaron hace menos de 24 horas. El cupo no
    #: se agotó, así que se puede seguir con otro plan de la misma carpeta.
    FALLAS_POR_REPETIR = "fallas_por_repetir"


@dataclass(frozen=True, slots=True)
class ResultadoDeCorrida:
    estado: EstadoDeCorrida
    pendientes: int
    trabajos_creados: int


def _usd(monto: Decimal) -> str:
    return f"{monto.normalize():f}"


@dataclass(frozen=True, slots=True)
class PorVenir:
    """Un turno que todavía no existe y que la cota ya cuenta (§5): el turno 2 de B depende de la
    respuesta del turno 1, así que no tiene cuerpo ni clave; solo su cota de fichas y su tope."""

    fichas: int
    tope_salida: int


@dataclass(frozen=True, slots=True)
class LotePreparado:
    """El ensayo en seco: lo que se enviaría, sin red. `resumen` no imprime contenido."""

    peticiones: int
    por_enviar: int
    cota: Decimal
    gastado: Decimal
    tope: Decimal
    huella: str
    #: Si la cota cuenta para el tope: la de la clave gratuita no se puede cobrar.
    cuenta_para_el_tope: bool
    #: Los turnos que todavía no existen y ya están en la cota (los turnos 2 de B).
    por_venir: int = 0

    def resumen(self) -> str:
        venir = f" y {self.por_venir} turnos por venir" if self.por_venir else ""
        return (
            f"{self.peticiones} peticiones, {self.por_enviar} por enviar{venir}; "
            f"huella {self.huella}; "
            f"cota {_usd(self.cota)} USD; gastado {_usd(self.gastado)} USD; "
            f"tope {_usd(self.tope)} USD"
        )


# --- lo gastado ----------------------------------------------------------------------------------


def gastado_en(carpeta: Path, tarifas: Mapping[str, Tarifa]) -> Decimal:
    """Lo gastado en la carpeta de la corrida (§7): una función pura, sin estado guardado.

    Es el costo de las respuestas grabadas con la clave del proyecto con facturación, cada una con
    la tarifa que guarda, más la cota de los trabajos vivos de esa clave. Una tarifa que no se
    conoce es un error (`KeyError`), no un cero."""
    grabado = sum(
        (
            g.costo(tarifas[g.tarifa])
            for g in leer_grabaciones(carpeta / "grabaciones.jsonl")
            if g.clave_de_google == PAGADA
        ),
        Decimal(0),
    )
    vivo = sum(
        (
            t.cota
            for t in Diario(carpeta / "diario.jsonl").trabajos().values()
            if t.vivo and t.clave_de_google == PAGADA
        ),
        Decimal(0),
    )
    return grabado + vivo


# --- el conductor --------------------------------------------------------------------------------


class Corrida:
    """El conductor de UNA carpeta de corrida, con su cliente y la clave de Google con que envía.

    Se usa como contexto: al salir suelta el cerrojo que tomó. Si el proceso muere, el cerrojo queda
    puesto y se quita a mano, después de comprobar en el diario que no hay trabajos vivos."""

    def __init__(
        self,
        carpeta: Path,
        cliente: ClienteDeLotes,
        *,
        clave_de_google: str,
        tarifas: Mapping[str, Tarifa],
        tope: Decimal = TOPE_DE_LA_CORRIDA,
        peldano_1_del_plan_b: bool = False,
        esperar: Callable[[float], None] = time.sleep,
        reloj: Callable[[], float] = time.time,
        una_falla_por_dia: bool = False,
        cerradas: Callable[[], Collection[str]] = frozenset,
    ) -> None:
        _combinacion_permitida(cliente, clave_de_google, peldano_1_del_plan_b)
        self.carpeta = carpeta
        self.cliente = cliente
        self.clave_de_google = clave_de_google
        self.tarifas = tarifas
        self.tope = tope
        self.peldano_1 = peldano_1_del_plan_b
        self._esperar = esperar
        self._reloj = reloj
        self.una_falla_por_dia = una_falla_por_dia
        self._cerradas = cerradas
        self.diario = Diario(carpeta / "diario.jsonl")
        self._grabaciones = carpeta / "grabaciones.jsonl"
        self._cerrojo = False
        self._se_detuvo_el_limite = False

    def __enter__(self) -> Corrida:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        error: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        self.cerrar()

    def cerrar(self) -> None:
        """Suelta el cerrojo, si es de esta corrida."""
        if self._cerrojo:
            (self.carpeta / CERROJO).unlink(missing_ok=True)
            self._cerrojo = False

    def gastado(self) -> Decimal:
        return gastado_en(self.carpeta, self.tarifas)

    # --- el ensayo en seco ---

    def preparar(
        self, peticiones: Iterable[Peticion], *, por_venir: Sequence[PorVenir] = ()
    ) -> LotePreparado:
        """`preparar_lote`: la cota de lo que falta por enviar y de los turnos `por_venir`, sin red;
        se niega si lo gastado más la cota pasa el tope de la corrida."""
        plan = _sin_repetir(peticiones)
        pendientes = self._pendientes({p.clave: p for p in plan})
        cota = self._cota([*pendientes, *por_venir])
        gastado = self.gastado()
        self._comprobar_tope(gastado, cota)
        return LotePreparado(
            len(plan),
            len(pendientes),
            cota,
            gastado,
            self.tope,
            contenido_del_lote(p.clave for p in plan),
            self.clave_de_google == PAGADA,
            len(por_venir),
        )

    # --- enviar ---

    def enviar(self, peticiones: Iterable[Peticion]) -> str:
        """`enviar_lote`: toma el cerrojo, recalcula el tope con él tomado, anota `por_crear`, crea
        el trabajo y anota `creado`. Devuelve su `display_name`."""
        lote = _sin_repetir(peticiones)
        if not lote:
            raise ValueError("no hay peticiones que enviar")
        self._tomar_cerrojo()
        cota = self._cota(lote)
        self._comprobar_tope(self.gastado(), cota)
        if self.peldano_1:
            self._comprobar_peldano_1(len(lote), cota)
        huella = contenido_del_lote(p.clave for p in lote)
        display = f"{huella}-{self.diario.intento_de(huella)}"
        self.diario.anotar(
            "por_crear",
            display_name=display,
            claves=[p.clave for p in lote],
            cota=_usd(cota),
            tarifa=self.cliente.tarifa,
            clave_de_google=self.clave_de_google,
            peldano_1=self.peldano_1,
        )
        self._crear(display, lote)
        return display

    def _crear(self, display: str, lote: Sequence[Peticion]) -> None:
        """Crear no se reintenta a ciegas: si falla, se lista por `display_name` y se decide."""
        try:
            nombre = self.cliente.crear(display, lote)
        except ErrorDeTransporte as error:
            if not error.pasajera:
                raise _detener("crear el trabajo", error) from error
            encontrado = self._buscar(display)
            if encontrado is None:
                raise CorridaDetenida(
                    f"No se pudo crear el trabajo {display[:12]}…: {error}. "
                    "Reanudar lo vuelve a buscar por su nombre antes de crear otro."
                ) from error
            nombre = encontrado
        self.diario.anotar("creado", display_name=display, nombre=nombre)

    def _buscar(self, display: str) -> str | None:
        """El nombre que dio Google al trabajo con ese `display_name`, o `None` si no existe."""
        listado = self._reintentar(self.cliente.listar, "listar los trabajos")
        return next((t.nombre for t in listado if t.display_name == display), None)

    # --- recoger ---

    def recoger(self, peticiones: Iterable[Peticion]) -> int:
        """Recoge los trabajos creados que ya terminaron; devuelve las grabaciones nuevas. Toma el
        cerrojo al entrar: dos conductores no escriben las mismas grabaciones."""
        self._tomar_cerrojo()
        plan = {p.clave: p for p in peticiones}
        nuevas = 0
        for trabajo in self.diario.trabajos().values():
            if trabajo.situacion is Situacion.CREADO:
                nuevas += self._recoger_trabajo(trabajo, plan)
        return nuevas

    def _recoger_trabajo(self, trabajo: Trabajo, plan: Mapping[str, Peticion]) -> int:
        nombre = trabajo.nombre or ""
        estado = self._reintentar(lambda: self.cliente.estado(nombre), "consultar el trabajo")
        if estado in _VIVOS:
            return 0
        if estado is not EstadoDeTrabajo.CON_EXITO:
            self.diario.anotar("descartado", display_name=trabajo.display_name, estado=estado.value)
            return 0
        texto = self._reintentar(
            lambda: self.cliente.resultados(nombre), "descargar los resultados"
        )
        crudo = self.carpeta / "resultados" / f"{trabajo.display_name}.crudo"
        recogida_a_medias = crudo.is_file()  # un corte entre grabar y anotar «recogido»
        crudo.parent.mkdir(parents=True, exist_ok=True)
        crudo.write_bytes(texto.encode("utf-8"))  # lo crudo se guarda ANTES de analizarlo
        resultados = [self.cliente.analizar(x) for x in texto.splitlines() if x.strip()]
        for resultado in resultados:
            if resultado.clave not in plan:
                raise CorridaDetenida(
                    f"clave desconocida en los resultados: {resultado.clave[:12]}…"
                )
        nuevas = sum(
            self._grabar(resultado, plan[resultado.clave], omitir_repetida=recogida_a_medias)
            for resultado in resultados
        )
        if self.cliente.uno_por_uno and len(resultados) < len(trabajo.claves):
            self._se_detuvo_el_limite = True
        self.diario.anotar(
            "recogido",
            display_name=trabajo.display_name,
            lineas=len(resultados),
            **self._hora_y_fallas(resultados),
        )
        return nuevas

    def _hora_y_fallas(self, resultados: Sequence[ResultadoDeLinea]) -> dict[str, object]:
        """Con `una_falla_por_dia`, cuándo se recogió y qué claves fallaron (F7 b)."""
        if not self.una_falla_por_dia:
            return {}
        cerradas = self._cerradas()
        fallas = [
            r.clave for r in resultados if r.falla_tecnica is not None and r.clave not in cerradas
        ]
        return {"cuando": self._reloj(), "fallas": fallas}

    def _grabar(
        self, resultado: ResultadoDeLinea, peticion: Peticion, *, omitir_repetida: bool
    ) -> int:
        falla = resultado.falla_tecnica
        grabacion = Grabacion(
            resultado.clave,
            peticion.r,
            resultado.uso,
            self.cliente.tarifa,
            self.clave_de_google,
            respuesta_cruda=None if falla is not None else resultado.respuesta_cruda,
            falla_tecnica=None if falla is None else (falla[:_FALLA_MAXIMA] or "falla sin texto"),
        )
        return int(anexar_grabacion(self._grabaciones, grabacion, omitir_repetida=omitir_repetida))

    # --- reanudar ---

    def correr(
        self,
        peticiones: Iterable[Peticion],
        *,
        consultas: int = CONSULTAS,
        conocidas: Iterable[Peticion] = (),
    ) -> ResultadoDeCorrida:
        """Lleva `peticiones` hasta tener respuesta de cada una, sin pagar dos veces.

        En cada vuelta: reconcilia los trabajos vivos del diario (los recoge o los descarta), espera
        los que siguen vivos y envía solo las claves sin respuesta y sin trabajo vivo. Termina
        `COMPLETA`; `EN_ESPERA` si un trabajo sigue vivo tras `consultas` consultas; `EN_PAUSA` si
        una ronda no trajo nada (el límite diario de la capa gratuita). Se detiene con
        `CorridaDetenida` ante un error de clave o si una clave falla 2 rondas; con
        `una_falla_por_dia` no hay tope de rondas y termina `FALLAS_POR_REPETIR` si solo quedan
        claves que fallaron hace menos de 24 horas. Toma el cerrojo al entrar, antes de leer el
        diario o de consultar a Google.

        `conocidas` son peticiones de otro plan que comparte la carpeta (las de B mientras corre
        A, S3 del peldaño 3): solo sirven para reconciliar un trabajo suyo que un corte dejó vivo;
        no se envían ni cuentan para el resultado."""
        self._tomar_cerrojo()
        plan = {p.clave: p for p in _sin_repetir(peticiones)}
        reconocibles = {**{p.clave: p for p in conocidas}, **plan}
        creados = 0
        restantes = consultas
        lineas_antes_de_enviar: int | None = None
        self._se_detuvo_el_limite = False
        while True:
            while True:
                self._reconciliar(reconocibles)
                if not self.diario.vivos():
                    break
                if restantes == 0:
                    return self._resultado(EstadoDeCorrida.EN_ESPERA, plan, creados)
                self._esperar(INTERVALO_DE_CONSULTA)
                restantes -= 1
            pendientes = self._pendientes(plan)
            if not pendientes:
                return self._resultado(EstadoDeCorrida.COMPLETA, plan, creados)
            if not self.una_falla_por_dia:
                self._comprobar_rondas(pendientes)
            listas = self._sin_falla_reciente(pendientes)
            if not listas:
                return self._resultado(EstadoDeCorrida.FALLAS_POR_REPETIR, plan, creados)
            lineas = len(leer_grabaciones(self._grabaciones))
            if self._se_detuvo_el_limite or lineas_antes_de_enviar == lineas:
                return self._resultado(EstadoDeCorrida.EN_PAUSA, plan, creados)
            lineas_antes_de_enviar = lineas
            self.enviar(listas)
            creados += 1

    def _reconciliar(self, plan: Mapping[str, Peticion]) -> None:
        """Pone al día cada trabajo del diario con lo que dice Google (tabla de §4)."""
        for trabajo in list(self.diario.trabajos().values()):
            if trabajo.situacion is Situacion.POR_CREAR:
                self._terminar_de_crear(trabajo, plan)
        for trabajo in list(self.diario.trabajos().values()):
            if trabajo.situacion is Situacion.CREADO:
                self._recoger_trabajo(trabajo, plan)

    def _terminar_de_crear(self, trabajo: Trabajo, plan: Mapping[str, Peticion]) -> None:
        """Un corte entre `por_crear` y `creado`: se lista por `display_name` y solo si no existe
        se crea (con el mismo nombre)."""
        nombre = self._buscar(trabajo.display_name)
        if nombre is not None:
            self.diario.anotar("creado", display_name=trabajo.display_name, nombre=nombre)
            return
        faltan = [c for c in trabajo.claves if c not in plan]
        if faltan:
            raise CorridaDetenida(f"clave desconocida en el diario: {faltan[0][:12]}…")
        self._tomar_cerrojo()
        self._crear(trabajo.display_name, [plan[c] for c in trabajo.claves])

    def _resultado(
        self, estado: EstadoDeCorrida, plan: Mapping[str, Peticion], creados: int
    ) -> ResultadoDeCorrida:
        sin_respuesta = len(plan.keys() - self._respondidas().keys())
        return ResultadoDeCorrida(estado, sin_respuesta, creados)

    # --- las cuentas ---

    def _respondidas(self) -> dict[str, Grabacion]:
        return respuestas_por_clave(leer_grabaciones(self._grabaciones))

    def _pendientes(self, plan: Mapping[str, Peticion]) -> list[Peticion]:
        """Las claves sin respuesta grabada, sin trabajo vivo y sin cerrar (`cerradas`): lo que
        enviaría una reanudación."""
        hechas = {*self._respondidas(), *self._cerradas()}
        en_vuelo = {c for t in self.diario.vivos() for c in t.claves}
        return [p for c, p in plan.items() if c not in hechas and c not in en_vuelo]

    def _sin_falla_reciente(self, pendientes: Sequence[Peticion]) -> list[Peticion]:
        """Con `una_falla_por_dia`, las pendientes sin una falla en las últimas 24 horas: la que
        falló se repite al día siguiente (F7 b). Sin él, todas."""
        if not self.una_falla_por_dia:
            return list(pendientes)
        ahora = self._reloj()
        horas = fallas_con_hora(self.diario)
        return [p for p in pendientes if all(ahora - h >= DIA for h in horas.get(p.clave, ()))]

    def _comprobar_rondas(self, pendientes: Sequence[Peticion]) -> None:
        """Una falla grabada es una ronda en que falló su clave."""
        fallas = Counter(
            g.clave for g in leer_grabaciones(self._grabaciones) if g.falla_tecnica is not None
        )
        for p in pendientes:
            if fallas[p.clave] >= RONDAS_POR_CLAVE:
                raise CorridaDetenida(
                    f"La clave {p.clave[:12]}… falló técnicamente en {RONDAS_POR_CLAVE} rondas; "
                    "la corrida se detiene (revise la causa antes de reanudar)."
                )

    def _cota(self, peticiones: Iterable[Peticion | PorVenir]) -> Decimal:
        """La suma de las cotas de las peticiones con la tarifa que declara el cliente (§5)."""
        tarifa = self.tarifas[self.cliente.tarifa]
        return sum((tarifa.cota(p.fichas, p.tope_salida) for p in peticiones), Decimal(0))

    # --- los topes ---

    def _comprobar_tope(self, gastado: Decimal, cota: Decimal) -> None:
        if self.clave_de_google != PAGADA:
            return  # la capa gratuita no se puede cobrar: su cota no cuenta
        if gastado + cota > self.tope:
            raise TopeExcedido(
                f"Lo gastado ({_usd(gastado)} USD) más la cota ({_usd(cota)} USD) pasa el tope "
                f"de la corrida, {_usd(self.tope)} USD."
            )

    def _comprobar_peldano_1(self, nuevas: int, cota: Decimal) -> None:
        """El tope propio del peldaño 1 del plan B: 30 llamadas y 1 USD (propuesto, RNF-32)."""
        enviadas = sum(len(t.claves) for t in self.diario.trabajos().values() if t.peldano_1)
        if enviadas + nuevas > LLAMADAS_DEL_PELDANO_1:
            raise TopeExcedido(
                f"El peldaño 1 del plan B llegaría a la llamada {enviadas + nuevas}; el tope es de "
                f"{LLAMADAS_DEL_PELDANO_1}."
            )
        if self.gastado() + cota > USD_DEL_PELDANO_1:
            raise TopeExcedido(
                f"El peldaño 1 del plan B pasaría de {_usd(USD_DEL_PELDANO_1)} USD "
                f"(gastado {_usd(self.gastado())} USD, cota {_usd(cota)} USD)."
            )

    # --- el cerrojo y los reintentos ---

    def _tomar_cerrojo(self) -> None:
        """`corrida.lock`, de creación exclusiva: A y B no corren al mismo tiempo (§7)."""
        if self._cerrojo:
            return
        self.carpeta.mkdir(parents=True, exist_ok=True)
        try:
            with (self.carpeta / CERROJO).open("x", encoding="utf-8") as archivo:
                archivo.write(json.dumps({"pid": os.getpid()}))
        except FileExistsError:
            raise CorridaEnCurso(
                f"Hay otra corrida en {self.carpeta} ({CERROJO}). Si ningún proceso corre, "
                "compruebe en el diario que no haya trabajos vivos y quite el cerrojo a mano."
            ) from None
        self._cerrojo = True

    def _reintentar(self, llamar: Callable[[], T], que: str) -> T:
        """Solo sobre lo que se repite sin efecto: máximo 2 reintentos, esperando 1 s y 2 s."""
        for intento in range(REINTENTOS + 1):
            try:
                return llamar()
            except ErrorDeTransporte as error:
                if not error.pasajera:
                    raise _detener(que, error) from error
                if intento == REINTENTOS:
                    raise CorridaDetenida(
                        f"No se pudo {que} tras {REINTENTOS} reintentos: {error}. "
                        "Reanudar sigue donde quedó."
                    ) from error
                self._esperar(float(2**intento))
        raise AssertionError("inalcanzable")  # pragma: no cover


def _detener(que: str, error: ErrorDeTransporte) -> CorridaDetenida:
    return CorridaDetenida(
        f"Error {error.codigo} al {que}: {error}. No se arregla esperando; corrija la causa "
        "(la clave o la petición) y reanude."
    )


def fallas_con_hora(diario: Diario) -> dict[str, list[float]]:
    """Las horas en que se recogió una falla técnica de cada clave (los `recogido` que las anotan,
    con `una_falla_por_dia`)."""
    horas: dict[str, list[float]] = {}
    for evento in diario.eventos():
        cuando, fallas = evento.get("cuando"), evento.get("fallas")
        if evento["evento"] != "recogido" or not isinstance(cuando, int | float):
            continue
        for clave in fallas if isinstance(fallas, list) else []:
            horas.setdefault(str(clave), []).append(float(cuando))
    return horas


def _sin_repetir(peticiones: Iterable[Peticion]) -> list[Peticion]:
    """Las peticiones sin repetir clave y en orden de clave: el orden no cambia nada."""
    return sorted({p.clave: p for p in peticiones}.values(), key=lambda p: p.clave)


def _combinacion_permitida(cliente: ClienteDeLotes, clave: str, peldano_1: bool) -> None:
    """Las combinaciones de la §7; cualquier otra se rechaza antes de enviar."""
    if clave not in CLAVES_DE_GOOGLE:
        raise CombinacionNoPermitida(f"clave de Google desconocida: {clave!r}")
    if cliente.uno_por_uno:
        permitida = clave == GRATIS or (clave == PAGADA and peldano_1)
        explicacion = (
            "el envío uno por uno va con la clave gratuita "
            "(o con la pagada solo en el peldaño 1 del plan B)"
        )
    else:
        permitida = clave == PAGADA
        explicacion = "el cliente de lotes va solo con la clave del proyecto con facturación"
    if not permitida:
        raise CombinacionNoPermitida(f"{explicacion}; no con {clave}")
