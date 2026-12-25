"""La medición de la capacidad B con la corrida (especificación de B, T9; diseño de la corrida, §4 a
§6). Reutiliza la maquinaria de A (`corrida.py`: la clave, la grabación, el diario, el cerrojo, la
reanudación y lo gastado); aquí solo está lo propio de B.

- **Solo casos construidos** (D2 = «No»): cada libro es un `CasoConstruido`, que solo se carga de
  las carpetas de las fixtures o de un `BancoSellado`. Se salta solo la disponibilidad (D2 y el
  permiso de la empresa), como A salta solo D2.
- **La misma vista que el producto** (H13): `preparar_sentido_de_caso`, que arma la vista con
  `preparar_vista` (la lectura y la `vista_saneada` del servicio de B). Lo que se mide es lo que se
  entrega.
- **Cada petición va atada a su caso** (T10): es una `PeticionDeSentido` con el `SentidoDeCaso` de
  su libro, para que `ClienteUnoPorUno` rehaga el cuerpo entero con D2 = «No».
- **Las dos rondas** (§6): `ronda_de_sentido` reproduce cada revisión (libro y repetición r) con el
  `RevisorIA` del producto sobre el `ProveedorGrabado`. Lo que el revisor pide y no está grabado es
  la ronda siguiente: en la primera, los turnos 1; en la segunda, solo los turnos 2 que pidió el
  revisor porque hubo rechazos; con todo grabado, nada. El conductor no arma el turno 2: lo arma
  el revisor.
- **La cota** (§5): cada petición lleva las fichas de `fichas_de_entrada` del revisor (la misma
  regla de su tope por revisión) y el tope de salida por turno. Por cada turno 1 por enviar, la
  ronda suma los turnos que todavía no existen (`PorVenir`): una entrada de a lo sumo la del turno
  1, más el tope de salida del turno 1, más el texto máximo de los rechazos. `correr_ronda` prepara
  con ellos y no corre nada si lo gastado más la cota pasa el tope de la corrida (RNF-32).
- **El costo por libro** (RF-242): el registro `ia_*` de la reproducción vive en una base en
  memoria, y el informe es `costo_por_libro` del servicio, el mismo del producto.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from sqlalchemy import create_engine

from asistente.cotizaciones.casos_construidos import (
    CasoConstruido,
    PeticionDeSentido,
    SentidoDeCaso,
    preparar_sentido_de_caso,
)
from asistente.cotizaciones.envio import NombresConocidos
from asistente.proveedores.base import (
    Disponibilidad,
    EsquemaHerramienta,
    Mensaje,
    Tarifa,
    Turno,
)
from asistente.registro import RegistroIA, crear_esquema_ia
from asistente.sentido.contrato import Aviso
from asistente.sentido.revisor import (
    TEXTO_DE_RESULTADOS,
    ResultadoRevision,
    RevisorIA,
    TopesDeRevision,
    fichas_de_entrada,
)
from asistente.sentido.servicio import (
    CostoDelLibro,
    RevisionNegada,
    costo_por_libro,
    proyecto_del_libro,
)
from scripts.medicion_ia.corrida import (
    ConstructorDePeticion,
    Corrida,
    LectorDeRespuesta,
    LotePreparado,
    PorVenir,
    ProveedorGrabado,
    ResultadoDeCorrida,
    SinGrabacion,
)
from scripts.medicion_ia.grabaciones import Grabacion

__all__ = ["TEXTO_DE_RECHAZOS", "RondaDeSentido", "correr_ronda", "ronda_de_sentido"]

#: El texto máximo de los resultados que vuelven al modelo en el turno 2, en bytes: la cota de
#: verdad del revisor (`TEXTO_DE_RESULTADOS`: `LLAMADAS_POR_TURNO` resultados, cada uno en su peor
#: caso; revisión de seguridad H20). Reemplaza el supuesto de 10.000 del diseño de la corrida, §8,
#: que un turno [repetido, rechazo, rechazo] pasaba (87.250 bytes).
TEXTO_DE_RECHAZOS: Final = TEXTO_DE_RESULTADOS


class _ProveedorDeLaRonda:
    """El `ProveedorGrabado` de UNA repetición r que, además, anota cada petición que el revisor
    hace (con su turno), para saber de quién es cada clave y enviar las que faltan.

    El turno de una petición es 1 más los mensajes del asistente que lleva. El revisor pide los
    turnos de una revisión seguidos, así que el anterior de un turno 2 es el último que devolvió."""

    def __init__(
        self,
        grabado: ProveedorGrabado,
        constructor: ConstructorDePeticion,
        *,
        r: int,
        tope_salida: int,
    ) -> None:
        self.nombre = grabado.nombre
        self.modelo = grabado.modelo
        self.envia_fuera_del_equipo = grabado.envia_fuera_del_equipo
        self.admite_adjuntos = grabado.admite_adjuntos
        self.pedidas: list[tuple[PeticionDeSentido, int]] = []
        self.faltan: list[PeticionDeSentido] = []
        #: El caso que se revisa ahora: cada petición va atada a él.
        self.sentido: SentidoDeCaso | None = None
        self._grabado = grabado
        self._constructor = constructor
        self._r = r
        self._tope_salida = tope_salida
        self._anterior: Turno | None = None

    def disponible(self) -> Disponibilidad:
        return self._grabado.disponible()

    def turno(
        self,
        sistema: str,
        mensajes: Sequence[Mensaje],
        herramientas: Sequence[EsquemaHerramienta],
    ) -> Turno:
        numero = 1 + sum(1 for m in mensajes if m.rol == "asistente")
        anterior = self._anterior if numero > 1 else None
        if self.sentido is None:
            raise RuntimeError("la ronda revisa un caso a la vez: falta su sentido")
        peticion = PeticionDeSentido.de(
            self._constructor(sistema, mensajes, herramientas),
            self._r,
            sentido=self.sentido,
            mensajes=mensajes,
            fichas=fichas_de_entrada(mensajes, anterior),
            tope_salida=self._tope_salida,
        )
        self.pedidas.append((peticion, numero))
        try:
            self._anterior = self._grabado.turno(sistema, mensajes, herramientas)
        except SinGrabacion:
            self.faltan.append(peticion)
            raise
        return self._anterior


@dataclass(frozen=True)
class RondaDeSentido:
    """Lo que dice una reproducción de todas las revisiones con lo ya grabado.

    - `peticiones`: lo que falta por enviar (la ronda siguiente); vacía, la medición está completa.
    - `por_venir`: la cota de los turnos que todavía no existen (uno por cada turno de corrección
      posible de cada turno 1 por enviar).
    - `de_quien`: cada clave pedida, con su libro, su repetición r y su turno.
    - `revisiones`: el resultado de cada (libro, r), o por qué no se revisó.
    - `costos`: el informe de costo por libro (RF-242) de lo ya grabado.
    - `pasaron_un_tope`: las revisiones (libro, r) que pasaron un tope de tiempo del producto,
      medido con lo que tardó Google: un turno que el producto habría cortado (P1 y P3 de la
      revisión de plazo-300) o los `topes.segundos` por revisión de RNF-34, aunque la revisión
      termine bien (M1 de la revisión de #261).
    - `sin_servicio`: las revisiones (libro, r) con un turno que Google no contestó y que ya no se
      repite (decisión de Eugenio del 2026-12-24). No están en `pasaron_un_tope`: terminaron por el
      error de Google, aunque sumen más de `topes.segundos`.
    - `pedidas`: toda petición que las revisiones hicieron hasta ahora, con respuesta o sin ella."""

    peticiones: tuple[PeticionDeSentido, ...]
    por_venir: tuple[PorVenir, ...]
    de_quien: Mapping[str, tuple[str, int, int]]
    revisiones: Mapping[tuple[str, int], ResultadoRevision | RevisionNegada]
    costos: Mapping[str, CostoDelLibro]
    pasaron_un_tope: frozenset[tuple[str, int]] = frozenset()
    sin_servicio: frozenset[tuple[str, int]] = frozenset()
    pedidas: tuple[PeticionDeSentido, ...] = ()

    @property
    def completa(self) -> bool:
        return not self.peticiones

    def avisos(self, r: int) -> dict[str, list[Aviso]]:
        """Los avisos aceptados de cada libro en la repetición `r` (la entrada de `medir`)."""
        return {
            libro: [a.aviso for a in resultado.avisos]
            if isinstance(resultado, ResultadoRevision)
            else []
            for (libro, de_r), resultado in self.revisiones.items()
            if de_r == r
        }


def _sentidos(
    libros: Mapping[str, CasoConstruido], topes: TopesDeRevision, nombres: NombresConocidos
) -> dict[str, SentidoDeCaso | RevisionNegada]:
    """El sentido de cada libro (o por qué no se revisa); `TypeError` si uno no es un caso
    construido, antes de enviar nada."""
    return {
        libro: preparar_sentido_de_caso(caso, nombres=nombres, topes=topes)
        for libro, caso in libros.items()
    }


def ronda_de_sentido(  # noqa: PLR0913 (lo que inyecta la corrida)
    libros: Mapping[str, CasoConstruido],
    respuestas: Mapping[str, Grabacion],
    *,
    constructor: ConstructorDePeticion,
    lector: LectorDeRespuesta,
    tarifa: Tarifa,
    k: int,
    nombres: NombresConocidos | None = None,
    topes: TopesDeRevision = TopesDeRevision(),  # noqa: B008 (inmutable)
    latencias: Mapping[str, float] | None = None,
    cortadas: Collection[str] = (),
    sin_servicio: Collection[str] = (),
) -> RondaDeSentido:
    """Reproduce las `k` revisiones de cada libro con las `respuestas` grabadas (por clave) y dice
    qué falta. Sin red: es el ensayo en seco de la ronda y, completa, la medición.

    `latencias` es lo que tardó Google en cada respuesta (por clave): el revisor mide su tope de
    tiempo (`topes.segundos`, RNF-34) con ellas, así que un turno 1 con rechazos que llegó al tope
    no pide el turno de corrección, como en el producto (decisión del 2026-12-23). `cortadas` son
    los turnos que el producto habría cortado a los 90 s (decisión del orquestador del 2026-12-24):
    terminan la revisión como el corte del transporte, sin sus avisos y sin turno de corrección.
    `sin_servicio` son los turnos que Google no contestó y que ya no se repiten: terminan la
    revisión como un error de Google en el producto."""
    sentidos = _sentidos(libros, topes, nombres or NombresConocidos())
    de_libro = {proyecto_del_libro(caso.datos): libro for libro, caso in libros.items()}
    faltan: list[PeticionDeSentido] = []
    pedidas: list[PeticionDeSentido] = []
    por_venir: list[PorVenir] = []
    de_quien: dict[str, tuple[str, int, int]] = {}
    revisiones: dict[tuple[str, int], ResultadoRevision | RevisionNegada] = {}
    pasaron_un_tope: set[tuple[str, int]] = set()
    sin_contestar: set[tuple[str, int]] = set()
    motor = create_engine("sqlite://")
    crear_esquema_ia(motor)
    try:
        with motor.connect() as conexion:
            registro = RegistroIA(conexion, confirmar=True)
            for r in range(1, k + 1):
                grabado = ProveedorGrabado(
                    respuestas, constructor=constructor, lector=lector, r=r, latencias=latencias,
                    cortadas=cortadas, sin_servicio=sin_servicio,
                )  # fmt: skip
                proveedor = _ProveedorDeLaRonda(grabado, constructor, r=r, tope_salida=topes.salida)
                for libro, sentido in sentidos.items():
                    if isinstance(sentido, RevisionNegada):
                        revisiones[(libro, r)] = sentido
                        continue
                    proveedor.sentido = sentido
                    antes, cortes = len(proveedor.pedidas), len(grabado.vistas_cortadas)
                    fallas = len(grabado.vistas_sin_servicio)
                    inicio = grabado.reloj()
                    revisor = RevisorIA(
                        proveedor,
                        tarifa,
                        registro=registro,
                        proyecto=proyecto_del_libro(libros[libro].datos),
                        topes=topes,
                        reloj=grabado.reloj,
                    )
                    revisiones[(libro, r)] = revisor.revisar_con_detalle(sentido.vista)
                    cortada = len(grabado.vistas_cortadas) > cortes
                    if len(grabado.vistas_sin_servicio) > fallas:
                        sin_contestar.add((libro, r))
                    elif cortada or grabado.reloj() - inicio >= topes.segundos:
                        pasaron_un_tope.add((libro, r))
                    for peticion, turno in proveedor.pedidas[antes:]:
                        de_quien[peticion.clave] = (libro, r, turno)
                for peticion in proveedor.faltan:
                    if de_quien[peticion.clave][2] == 1:
                        por_venir += _turnos_por_venir(peticion, topes)
                faltan += proveedor.faltan
                pedidas += [peticion for peticion, _ in proveedor.pedidas]
            costos = {de_libro[p]: c for p, c in costo_por_libro(conexion).items()}
    finally:
        motor.dispose()
    return RondaDeSentido(
        tuple(faltan), tuple(por_venir), de_quien, revisiones, costos, frozenset(pasaron_un_tope),
        frozenset(sin_contestar), tuple(pedidas),
    )  # fmt: skip


def _turnos_por_venir(turno_1: PeticionDeSentido, topes: TopesDeRevision) -> list[PorVenir]:
    """Los turnos de corrección de un turno 1 que todavía no se envió (§5): cada uno lleva lo de
    antes, su salida y los rechazos."""
    return [
        PorVenir(turno_1.fichas + j * (topes.salida + TEXTO_DE_RECHAZOS), topes.salida)
        for j in range(1, topes.turnos)
    ]


def correr_ronda(
    corrida: Corrida, ronda: RondaDeSentido
) -> tuple[LotePreparado, ResultadoDeCorrida]:
    """Prepara la ronda con su cota completa (con los turnos por venir) y la corre. Si lo gastado
    más esa cota pasa el tope de la corrida, `preparar` lanza `TopeExcedido` y no se envía nada."""
    lote = corrida.preparar(ronda.peticiones, por_venir=ronda.por_venir)
    return lote, corrida.correr(ronda.peticiones)
