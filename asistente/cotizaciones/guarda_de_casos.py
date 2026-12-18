"""La guarda de D2 = «No» para los casos construidos (revisión de seguridad de T10, G1 a G3).

Con D2 = «No» la guarda no compara y luego envía lo del llamador: REHACE lo que se envía desde la
fuente de confianza (el `CasoConstruido`, con su huella, y la respuesta que Google ya dio) y
devuelve SOLO lo rehecho, que es lo que el adaptador de Gemini y `ClienteUnoPorUno` envían.

- `lectura_rehecha`: la lectura de A sobre `MensajeDeCaso` (que solo arma
  `preparar_envio_de_caso`), con las instrucciones y la herramienta del producto.
- `revision_rehecha`: la revisión de sentido de B sobre un `SentidoDeCaso`; la vista se rehace de
  los bytes del caso y el turno 2 sale de una respuesta recibida, normalizada, con los resultados
  que da el revisor.
- `respuestas_de_un_cliente`: las respuestas que el archivo de `ClienteUnoPorUno` prueba que
  recibió (cada una con su «enviando» antes).

Vive aparte de `asistente/proveedores/gemini.py` (que pasaba del tope de líneas) y recibe el lector
de la respuesta (`turno_de_llamadas`) como argumento, para no importar el adaptador. El producto no
la importa (la usa solo el adaptador).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from asistente.cotizaciones.casos_construidos import (
    CasoConstruido,
    SentidoDeCaso,
    es_mensaje_de_caso,
    es_sentido_de_caso,
    huella_comprobada,
)
from asistente.cotizaciones.huella import huella_de_caso
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, INSTRUCCIONES
from asistente.proveedores.base import EsquemaHerramienta, Mensaje, Turno, a_json
from asistente.sentido.contrato import PartidaVista
from asistente.sentido.preparacion import RevisionNegada, preparar_vista
from asistente.sentido.revisor import HERRAMIENTAS as HERRAMIENTAS_DE_SENTIDO
from asistente.sentido.revisor import INSTRUCCIONES as INSTRUCCIONES_DE_SENTIDO
from asistente.sentido.revisor import (
    fichas_de_entrada,
    historial_de_correccion,
    mensaje_de_la_vista,
)

__all__ = [
    "Autorizada",
    "crudo_normal",
    "lectura_rehecha",
    "respuestas_de_un_cliente",
    "revision_rehecha",
]


@dataclass(frozen=True, slots=True)
class Autorizada:
    """Lo que sale con D2 = «No», REHECHO desde la fuente de confianza (revisión de seguridad de
    T10, G2): el sistema y las herramientas son las constantes del producto y los mensajes son los
    del caso construido. `fichas` es la cota de entrada rehecha (B) o 0 (A: la de la petición)."""

    sistema: str
    mensajes: tuple[Mensaje, ...]
    herramientas: tuple[EsquemaHerramienta, ...]
    fichas: int = 0


def lectura_rehecha(
    sistema: str, mensajes: Sequence[Mensaje], herramientas: Sequence[EsquemaHerramienta]
) -> Autorizada | None:
    """La lectura de A sobre casos construidos (sus `MensajeDeCaso`, que solo arma
    `preparar_envio_de_caso`), con las instrucciones y la herramienta del producto; o `None`."""
    marcados = tuple(mensajes)
    if not marcados or not all(es_mensaje_de_caso(m) for m in marcados):
        return None
    if sistema != INSTRUCCIONES or tuple(herramientas) != (HERRAMIENTA_DE_LECTURA,):
        return None
    return Autorizada(INSTRUCCIONES, marcados, (HERRAMIENTA_DE_LECTURA,))


def crudo_normal(crudo: object) -> dict[str, Any] | None:
    """El turno del modelo como JSON plano (`json.loads(a_json(...))`): lo que se compara con lo
    recibido es exactamente lo que se reenvía (G2, A4: un `Mapping` de doble cara no pasa)."""
    try:
        normal = json.loads(a_json(crudo))
    except (TypeError, ValueError, RecursionError):
        return None
    return normal if isinstance(normal, dict) else None


def _caso_comprobado(caso: object) -> CasoConstruido | None:
    """El caso, si es un `CasoConstruido` de tipo exacto cuyos bytes dan la huella que `cargar`
    comprobó contra el banco sellado (`huella_comprobada`, G7); si no, `None`."""
    comprobada = huella_comprobada(caso)
    if (
        type(caso) is not CasoConstruido
        or comprobada is None
        or not isinstance(caso.datos, bytes)
        or huella_de_caso(caso.datos, comprobada[1]) != comprobada[0]
    ):
        return None
    return caso


def revision_rehecha(
    sentido: object,
    sistema: str,
    mensajes: Sequence[Mensaje],
    herramientas: Sequence[EsquemaHerramienta],
    recibida: Callable[[object], bool],
    leer: Callable[[Mapping[str, Any]], Turno],
) -> Autorizada | None:
    """La revisión de sentido de un caso construido (B, T10), REHECHA; o `None`.

    - El caso tiene que ser un `CasoConstruido` cuyos bytes den la huella que `cargar` comprobó
      contra el banco sellado (`huella_comprobada`, G7: no la que trae el objeto). La vista se
      rehace de esos bytes (`preparar_vista`, con los nombres y los topes del sentido): ni la
      vista ni el texto del `SentidoDeCaso` se usan (G1).
    - Los mensajes son `Mensaje` de tipo exacto. El turno 1 es la vista rehecha. El turno 2 lleva
      una respuesta que Google ya dio (`recibida`), normalizada, y los resultados que da el
      revisor (`historial_de_correccion`); lo que pide quien llama tiene que ser eso mismo. `leer`
      vuelve la respuesta un `Turno` (en Gemini, `turno_de_llamadas`).
    - Lo que sale es lo rehecho, con las instrucciones y las herramientas del producto, y su cota
      de entrada (`fichas_de_entrada`, que cuenta lo que se reenvía del turno del modelo, G4)."""
    if not es_sentido_de_caso(sentido) or not isinstance(sentido, SentidoDeCaso):
        return None
    caso = _caso_comprobado(sentido.caso)
    if caso is None or not isinstance(caso.datos, bytes):
        return None
    if sistema != INSTRUCCIONES_DE_SENTIDO or tuple(herramientas) != HERRAMIENTAS_DE_SENTIDO:
        return None
    if not mensajes or not all(type(m) is Mensaje for m in mensajes):
        return None
    vista = preparar_vista(caso.datos, caso.ruta.name, sentido.topes, sentido.nombres)
    if isinstance(vista, RevisionNegada):
        return None
    primero = Mensaje("usuario", texto=mensaje_de_la_vista(vista))
    if len(mensajes) == 1:
        if mensajes[0] != primero:
            return None
        return Autorizada(
            INSTRUCCIONES_DE_SENTIDO,
            (primero,),
            HERRAMIENTAS_DE_SENTIDO,
            fichas_de_entrada([primero]),
        )
    return _correccion_rehecha(sentido, vista, primero, mensajes, recibida, leer)


def _correccion_rehecha(
    sentido: SentidoDeCaso,
    vista: Sequence[PartidaVista],
    primero: Mensaje,
    mensajes: Sequence[Mensaje],
    recibida: Callable[[object], bool],
    leer: Callable[[Mapping[str, Any]], Turno],
) -> Autorizada | None:
    """El turno 2 de la revisión, REHECHO: la vista, una respuesta que Google ya dio (`recibida`),
    normalizada, y los resultados que da el revisor. Lo pedido tiene que ser eso mismo."""
    if len(mensajes) != 3 or mensajes[0] != primero:  # noqa: PLR2004 (vista, modelo, resultados)
        return None
    crudo = crudo_normal(mensajes[1].crudo)
    if crudo is None or not recibida(crudo):
        return None
    turno = leer(crudo)
    rehechos = (primero, *historial_de_correccion(vista, turno, sentido.topes))
    if tuple(mensajes) != rehechos:
        return None
    return Autorizada(
        INSTRUCCIONES_DE_SENTIDO,
        rehechos,
        HERRAMIENTAS_DE_SENTIDO,
        fichas_de_entrada(rehechos, turno),
    )


def respuestas_de_un_cliente(eventos: Sequence[Mapping[str, Any]]) -> set[str]:
    """Las respuestas (en `a_json`) que este cliente recibió de Google: una «respuesta» cuenta solo
    si antes, en el mismo archivo, este cliente anotó su trabajo («uno_por_uno/…») y el «enviando»
    de la misma clave en ese trabajo (revisión de seguridad de T10, G3). Solo evita que una línea
    suelta copiada por descuido abra el turno 2: quien escribe en la carpeta de la corrida puede
    forjar las tres líneas (G8; sin HMAC, anotado en la bitácora)."""
    trabajos: set[str] = set()
    enviadas: set[tuple[str, str]] = set()
    recibidas: set[str] = set()
    for evento in eventos:
        tipo, trabajo = evento.get("evento"), evento.get("trabajo")
        if tipo == "trabajo" and str(evento.get("nombre", "")).startswith("uno_por_uno/"):
            trabajos.add(str(evento["nombre"]))
        elif tipo == "enviando" and trabajo in trabajos:
            enviadas.add((str(trabajo), str(evento.get("clave"))))
        elif tipo == "respuesta" and (str(trabajo), str(evento.get("clave"))) in enviadas:
            recibidas.add(a_json(evento.get("respuesta")))
    return recibidas
