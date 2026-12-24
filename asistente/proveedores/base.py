"""Interfaz comun de proveedor de IA y tipos neutrales (S4 §5.3). Solo biblioteca estandar.

El historial es SOLO de agregar (append-only): cada `Mensaje` del asistente guarda en `crudo` los
bloques del modelo tal como llegaron, y el adaptador los devuelve sin editarlos (con los modelos
vigentes los bloques de razonamiento estan atados al modelo y a la conversacion). Un proveedor por
sesion (RS4-5): cambiar de proveedor abre otra sesion.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType
from typing import Final, Literal, Protocol


class FinTurno(StrEnum):
    FIN = "fin"
    HERRAMIENTAS = "herramientas"
    LIMITE = "limite"  # respuesta cortada por el limite de salida (9j)
    RECHAZO = "rechazo"  # el proveedor rechazo el pedido (9e)


@dataclass(frozen=True, slots=True)
class Uso:
    entrada: int = 0
    salida: int = 0
    cache_lectura: int = 0
    cache_escritura: int = 0


@dataclass(frozen=True, slots=True)
class Tarifa:
    """USD por millon de fichas. El modelo local cuesta cero (se registra tiempo y equipo)."""

    entrada: Decimal
    salida: Decimal
    cache_lectura: Decimal = Decimal(0)
    cache_escritura: Decimal = Decimal(0)

    def costo(self, uso: Uso) -> Decimal:
        total = (
            uso.entrada * self.entrada
            + uso.salida * self.salida
            + uso.cache_lectura * self.cache_lectura
            + uso.cache_escritura * self.cache_escritura
        )
        return total / Decimal(1_000_000)

    def cota(self, fichas_entrada: int, tope_salida: int) -> Decimal:
        """El costo maximo de una peticion, ANTES de enviarla (diseno de la corrida, §5): cada
        ficha de entrada a lo mas caro entre la entrada y la escritura de cache (un bloque con
        `cache_control` se cobra como escritura), y la salida hasta su tope."""
        if fichas_entrada < 0 or tope_salida < 0:
            raise ValueError("la cota no admite fichas negativas")
        por_entrada = max(self.entrada, self.cache_escritura)
        return (fichas_entrada * por_entrada + tope_salida * self.salida) / Decimal(1_000_000)


def a_json(datos: object) -> str:
    """El JSON unico del asistente: claves ordenadas, sin espacios y sin escapar las tildes."""
    return json.dumps(datos, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class LlamadaHerramienta:
    id: str
    nombre: str
    argumentos: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ResultadoHerramienta:
    llamada_id: str
    contenido: str
    es_error: bool = False


@dataclass(frozen=True, slots=True)
class Adjunto:
    tipo: Literal["application/pdf", "image/png", "image/jpeg"]
    datos: bytes


#: Los bytes iniciales de cada tipo de adjunto admitido: la UNICA tabla de firmas (la usa tambien
#: `asistente.cotizaciones.entrada` para reconocer el archivo subido).
FIRMAS: Final[Mapping[str, bytes]] = MappingProxyType(
    {"application/pdf": b"%PDF-", "image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}
)

#: Las paginas y el texto nativo de un PDF; lanza `AdjuntoSinCota` si no se pueden leer.
LectorDePdf = Callable[[bytes], tuple[int, str]]


class AdjuntoSinCota(ValueError):  # noqa: N818
    """No se puede acotar lo que cobra el proveedor por un adjunto (un PDF ilegible o muy largo)."""


@dataclass(frozen=True, slots=True)
class FichasPorAdjunto:
    """Lo que cobra un proveedor por adjunto segun su documentacion publicada, no por sus bytes
    (F9): `imagen` fichas por imagen y `pagina_pdf` por pagina de un PDF, mas su texto nativo. El
    texto nativo se cuenta por sus bytes UTF-8, la misma regla de `fichas_de_entrada_cota`."""

    imagen: int
    pagina_pdf: int

    def __post_init__(self) -> None:
        if self.imagen <= 0 or self.pagina_pdf <= 0:
            raise ValueError("la cuenta por adjunto es positiva")

    def fichas(self, adjunto: Adjunto, leer_pdf: LectorDePdf) -> int:
        """Una lista cerrada (B1 de la revision de seguridad): `image/png` e `image/jpeg` son
        imagenes y `application/pdf` es PDF, y los bytes empiezan con la firma de su tipo
        (`FIRMAS`); otro tipo, otra firma o un PDF sin paginas no tienen cota."""
        tipo: str = adjunto.tipo  # viene de fuera (la extension de un caso): no se le cree
        firma = FIRMAS.get(tipo)
        if firma is None or not adjunto.datos.startswith(firma):
            raise AdjuntoSinCota(f"el adjunto no es un {tipo!r} admitido")
        if tipo != "application/pdf":
            return self.imagen
        paginas, texto = leer_pdf(adjunto.datos)
        if paginas < 1:
            raise AdjuntoSinCota("un PDF sin paginas no tiene cota")
        return paginas * self.pagina_pdf + len(texto.encode("utf-8"))


def fichas_en_base64(adjunto: Adjunto) -> int:
    """La cuenta de un proveedor que no declara la suya: los bytes del adjunto en base64."""
    return len(base64.b64encode(adjunto.datos))


def fichas_por_adjunto(proveedor: object) -> FichasPorAdjunto | None:
    """La cuenta que declara el proveedor en su atributo `fichas_por_adjunto`; `None` si no la
    declara (Claude y Ollama no admiten adjuntos: la cota los cuenta en base64, como antes)."""
    cuenta = getattr(proveedor, "fichas_por_adjunto", None)
    return cuenta if isinstance(cuenta, FichasPorAdjunto) else None


@dataclass(frozen=True, slots=True)
class Mensaje:
    rol: Literal["usuario", "asistente"]
    texto: str = ""
    llamadas: tuple[LlamadaHerramienta, ...] = ()
    resultados: tuple[ResultadoHerramienta, ...] = ()
    crudo: object | None = None
    adjuntos: tuple[Adjunto, ...] = ()


@dataclass(frozen=True, slots=True)
class Turno:
    texto: str
    llamadas: tuple[LlamadaHerramienta, ...]
    fin: FinTurno
    uso: Uso = field(default_factory=Uso)
    modelo_que_respondio: str = ""
    crudo: object | None = None
    motivo: str = ""  # categoria del rechazo, si el proveedor la da


@dataclass(frozen=True, slots=True)
class Disponibilidad:
    disponible: bool
    motivo: str = ""


#: El motivo de «no disponible» cuando falta el extra `ia` (anthropic, ollama o keyring).
FALTA_EL_COMPONENTE = "Falta el componente del asistente: uv sync --extra ia"


@dataclass(frozen=True, slots=True)
class EsquemaHerramienta:
    nombre: str
    descripcion: str
    esquema: Mapping[str, object]


class ErrorDeProveedor(Exception):  # noqa: N818
    """Falla del proveedor con una categoria que la interfaz sabe explicar (9a, 9b)."""

    def __init__(self, categoria: Literal["sin_conexion", "clave_invalida", "otro"], mensaje: str):
        super().__init__(mensaje)
        self.categoria = categoria


class ProveedorIA(Protocol):
    nombre: str
    modelo: str
    envia_fuera_del_equipo: bool
    admite_adjuntos: bool

    def disponible(self) -> Disponibilidad: ...

    def turno(
        self,
        sistema: str,
        mensajes: Sequence[Mensaje],
        herramientas: Sequence[EsquemaHerramienta],
    ) -> Turno: ...


def _mensaje_plano(mensaje: Mensaje) -> dict[str, object]:
    return {
        "rol": mensaje.rol,
        "texto": mensaje.texto,
        "llamadas": [
            {"id": c.id, "nombre": c.nombre, "argumentos": dict(c.argumentos)}
            for c in mensaje.llamadas
        ],
        "resultados": [
            {"llamada_id": r.llamada_id, "contenido": r.contenido, "es_error": r.es_error}
            for r in mensaje.resultados
        ],
    }


def fichas_de_entrada_cota(
    sistema: str,
    mensajes: Sequence[Mensaje],
    herramientas: Sequence[EsquemaHerramienta],
    esquema_salida: Mapping[str, object] | None = None,
    *,
    por_adjunto: Callable[[Adjunto], int] = fichas_en_base64,
) -> int:
    """Una cota de las fichas de entrada, sin red y neutral (diseno de la corrida, §5): los bytes
    UTF-8 de `a_json` de todo lo que se envia (ninguna ficha ocupa menos de un byte), mas lo que
    cuenta `por_adjunto` por cada adjunto: la cuenta que publica el proveedor (`FichasPorAdjunto`,
    F9) o, sin ella, sus bytes en base64. `crudo` no cuenta aqui: quien lo reenvia y usa la cota lo
    suma aparte (la revision de sentido, `asistente.sentido.revisor.fichas_de_entrada`; G4 de T10).
    """
    enviado = {
        "sistema": sistema,
        "mensajes": [_mensaje_plano(m) for m in mensajes],
        "herramientas": [
            {"nombre": h.nombre, "descripcion": h.descripcion, "esquema": dict(h.esquema)}
            for h in herramientas
        ],
        "esquema_salida": None if esquema_salida is None else dict(esquema_salida),
    }
    adjuntos = sum(por_adjunto(a) for m in mensajes for a in m.adjuntos)
    return len(a_json(enviado).encode("utf-8")) + adjuntos
