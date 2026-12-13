"""Los clientes de mentira de la corrida (diseño de la corrida, §6; T11 de A). Ninguno abre la red.

Cumplen el `Protocol` `ClienteDeLotes` de `scripts/medicion_ia/corrida.py`:

- `ClienteDeLotesDeMentira` hace de la API por lotes de Google: guarda los trabajos que se le crean
  y deja que la prueba les cambie el estado (`avanzar`), les programe fallas (`programar`) o simule
  un corte (el trabajo se crea y la llamada falla igual: `crea_y_falla`).
- `ClienteUnoPorUnoDeMentira` hace del envío petición por petición de la capa gratuita: responde
  hasta un límite diario y se detiene sin error al alcanzarlo; el día siguiente, con la fecha que
  da `hoy`, vuelve a responder.

El archivo de resultados de mentira tiene una línea JSON por petición, `{"key", "response"}` o
`{"key", "error"}`; el formato real de Google lo analiza T12.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from asistente.proveedores.base import Uso
from scripts.medicion_ia.corrida import (
    ErrorDeTransporte,
    EstadoDeTrabajo,
    ResultadoDeLinea,
    TrabajoListado,
)
from scripts.medicion_ia.grabaciones import Peticion
from tests.fixtures.medicion_ia.peticiones import respuesta_de_lineas

Responder = Callable[[Peticion], dict[str, Any] | str]


def responder_vacio(_: Peticion) -> dict[str, Any]:
    """Una lectura sin líneas: la respuesta de un caso que no trae nada que proponer."""
    return respuesta_de_lineas([])


def _linea_de_resultado(peticion: Peticion, respuesta: dict[str, Any] | str) -> str:
    if isinstance(respuesta, str):  # un texto es una falla técnica de esa petición
        return json.dumps({"key": peticion.clave, "error": respuesta})
    return json.dumps({"key": peticion.clave, "response": respuesta})


def analizar_linea_de_mentira(linea: str) -> ResultadoDeLinea:
    datos = json.loads(linea)
    if "error" in datos:
        return ResultadoDeLinea(datos["key"], None, str(datos["error"]), Uso())
    uso = datos["response"].get("uso", {})
    return ResultadoDeLinea(
        datos["key"],
        datos["response"],
        None,
        Uso(entrada=uso.get("entrada", 0), salida=uso.get("salida", 0)),
    )


@dataclass
class _Trabajo:
    display_name: str
    peticiones: tuple[Peticion, ...]
    estado: EstadoDeTrabajo
    lineas: list[str] = field(default_factory=list)


class ClienteDeLotesDeMentira:
    """La API por lotes de Google, de mentira. Declara la tarifa de lotes."""

    tarifa = "gemini-4-hydrogen:lotes"
    uno_por_uno = False

    def __init__(
        self,
        responder: Responder = responder_vacio,
        *,
        estado_al_crear: EstadoDeTrabajo = EstadoDeTrabajo.CON_EXITO,
    ) -> None:
        self.responder = responder
        self.estado_al_crear = estado_al_crear
        self.trabajos: dict[str, _Trabajo] = {}
        self.llamadas: Counter[str] = Counter()
        self.creados: list[tuple[str, tuple[str, ...]]] = []  # (display_name, claves)
        self.esperas: list[float] = []
        self.al_crear: Callable[[str], None] | None = None
        self._programadas: defaultdict[str, list[Exception]] = defaultdict(list)
        self._crea_y_falla: list[Exception] = []

    # --- lo que prepara la prueba ---------------------------------------------------------------

    def programar(self, metodo: str, *errores: Exception) -> None:
        """Las próximas llamadas a `metodo` lanzan estos errores, en orden, antes de responder."""
        self._programadas[metodo].extend(errores)

    def crea_y_falla(self, error: Exception) -> None:
        """La próxima `crear` registra el trabajo en Google y, aun así, lanza `error` (un corte)."""
        self._crea_y_falla.append(error)

    def avanzar(self, nombre: str, estado: EstadoDeTrabajo) -> None:
        self.trabajos[nombre].estado = estado

    def avanzar_todos(self, estado: EstadoDeTrabajo) -> None:
        for trabajo in self.trabajos.values():
            trabajo.estado = estado

    # --- el Protocol ----------------------------------------------------------------------------

    def _llamar(self, metodo: str) -> None:
        self.llamadas[metodo] += 1
        if self._programadas[metodo]:
            raise self._programadas[metodo].pop(0)

    def crear(self, display_name: str, peticiones: Sequence[Peticion]) -> str:
        self._llamar("crear")
        if self.al_crear is not None:
            self.al_crear(display_name)
        nombre = f"batches/{len(self.trabajos) + 1}"
        trabajo = _Trabajo(display_name, tuple(peticiones), self.estado_al_crear)
        trabajo.lineas = [_linea_de_resultado(p, self.responder(p)) for p in peticiones]
        self.trabajos[nombre] = trabajo
        self.creados.append((display_name, tuple(p.clave for p in peticiones)))
        if self._crea_y_falla:
            raise self._crea_y_falla.pop(0)
        return nombre

    def estado(self, nombre: str) -> EstadoDeTrabajo:
        self._llamar("estado")
        return self.trabajos[nombre].estado

    def resultados(self, nombre: str) -> str:
        self._llamar("resultados")
        return "\n".join(self.trabajos[nombre].lineas) + "\n"

    def listar(self) -> Sequence[TrabajoListado]:
        self._llamar("listar")
        return [TrabajoListado(t.display_name, n, t.estado) for n, t in self.trabajos.items()]

    def analizar(self, linea: str) -> ResultadoDeLinea:
        return analizar_linea_de_mentira(linea)

    def esperar(self, segundos: float) -> None:
        self.esperas.append(segundos)


class ClienteUnoPorUnoDeMentira:
    """El envío uno por uno de la capa gratuita: declara la tarifa normal y un límite diario."""

    tarifa = "gemini-4-hydrogen"
    uno_por_uno = True

    def __init__(
        self,
        responder: Responder = responder_vacio,
        *,
        limite_diario: int = 20,
        hoy: Callable[[], date] = date.today,
    ) -> None:
        self.responder = responder
        self.limite_diario = limite_diario
        self.hoy = hoy
        self.trabajos: dict[str, _Trabajo] = {}
        self.enviadas_por_dia: Counter[date] = Counter()
        self.llamadas: Counter[str] = Counter()
        self.peticiones_recibidas: list[str] = []  # las claves de cada petición que respondió

    def crear(self, display_name: str, peticiones: Sequence[Peticion]) -> str:
        """Responde una por una hasta el límite del día y se detiene SIN error."""
        self.llamadas["crear"] += 1
        trabajo = _Trabajo(display_name, tuple(peticiones), EstadoDeTrabajo.CON_EXITO)
        for peticion in peticiones:
            if self.enviadas_por_dia[self.hoy()] >= self.limite_diario:
                break
            self.enviadas_por_dia[self.hoy()] += 1
            self.peticiones_recibidas.append(peticion.clave)
            trabajo.lineas.append(_linea_de_resultado(peticion, self.responder(peticion)))
        nombre = f"directo/{len(self.trabajos) + 1}"
        self.trabajos[nombre] = trabajo
        return nombre

    def estado(self, nombre: str) -> EstadoDeTrabajo:
        self.llamadas["estado"] += 1
        return self.trabajos[nombre].estado

    def resultados(self, nombre: str) -> str:
        self.llamadas["resultados"] += 1
        return "".join(linea + "\n" for linea in self.trabajos[nombre].lineas)

    def listar(self) -> Sequence[TrabajoListado]:
        self.llamadas["listar"] += 1
        return [TrabajoListado(t.display_name, n, t.estado) for n, t in self.trabajos.items()]

    def analizar(self, linea: str) -> ResultadoDeLinea:
        return analizar_linea_de_mentira(linea)


def error_de_transporte(codigo: int | None) -> ErrorDeTransporte:
    return ErrorDeTransporte(codigo, f"error de transporte {codigo}")
