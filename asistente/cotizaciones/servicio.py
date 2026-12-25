"""El servicio de lectura de una cotización (capacidad A, §3.3, §3.4 y §3.11; RF-226, RF-231 y
RNF-32).

`leer_cotizacion` hace, en orden:

1. **Al recibir** (§3.11, 422): el documento tiene como mucho 10 MB, 5 páginas de PDF y 20.000
   caracteres de texto. Antes, el tope mensual (D3, 503): con lo gastado en el mes
   (`asistente/gasto.py`, que el llamador calcula) en el tope o por encima, no se lee.
2. **La preparación del envío** (§3.10, RNF-33): `preparar_envio` sanea, niega un secreto, reemplaza
   los nombres conocidos y aplica D2. El texto que devuelve es el que ve el modelo, y **es el que se
   valida** (diferido de T6): las citas del modelo se comparan con él, no con el original. Si queda
   vacío (un texto de blancos o de invisibles, o un PDF con la capa de texto en blanco), no se
   envía. Si al reemplazar los nombres pasa de 20.000 caracteres, se niega aquí, porque el
   validador lo rechazaría después de pagar.
3. **La cota de costo** (§3.11; diseño de la corrida, §5): `tarifa.cota(fichas_de_entrada_cota(…),
   4.096)`. Si pasa de 0,10 USD, no se envía (422). Cada adjunto cuenta lo que declara el
   proveedor (`FichasPorAdjunto`, F9): por imagen, o por página de un PDF más su texto nativo, que
   se leen en el equipo con las defensas del lector de PDF. Un PDF que no se puede contar no tiene
   cota y no se envía. Sin cuenta declarada, sus bytes en base64.
4. **La sesión** `ia_*` con `capacidad="cotizaciones"` (RF-231), `proyecto=""` y
   `version_partida=""`. Se abre antes de llamar al proveedor: una lectura que falla antes de
   responder también la deja (`docs/ERS.md`, RF-231).
5. **Un solo turno**, sin reintento. El texto de la cotización va entre los delimitadores de datos
   de `privacidad.delimitar`, la defensa declarada contra la orden inyectada (riesgo R1, §3.6); las
   citas se validan contra el texto de dentro. El tope de tiempo (90 s) lo aplica el adaptador, que
   lanza `ErrorDeProveedor`; aquí el reloj dice si la falla fue ese tope (`tope_de_tiempo`). Un
   turno que vuelve pasado el tope se registra (se pagó) y no propone nada.
6. **La validación** (`validar_lectura`, T5). Un `Rechazo` de toda la lectura la cierra como
   `esquema_invalido`, con una sola fila en `ia_llamadas`. Si no, cada línea deja su fila
   (`resultado` = `propuesta` o `rechazo`, `motivo` = la causa y `respuesta` = el id de la
   propuesta o el detalle del rechazo), y cada ilegible la suya (`resultado = "ilegible"`). Cada
   línea válida es una propuesta **pendiente** de tipo `observacion_precio`.

Con la sesión abierta, cualquier excepción que no sea `ErrorDeProveedor` (del adaptador, del
validador o al registrar) cierra la sesión como `error_de_proveedor` y sigue su camino; lo ya
escrito, como el costo del turno, queda.

Antes de la sesión, todo lo que se niega devuelve `LecturaNegada` y no deja registro ni llama a
nadie. El resultado nunca lleva el costo (§3.12): queda en el registro.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import StrEnum
from functools import partial
from pathlib import Path
from string import Template
from typing import Final, Literal

from sqlalchemy import text
from sqlalchemy.engine import Connection

from adapters.hoja_empresa.guardia import ArchivoRechazado
from adapters.hoja_empresa.pdf import capa_de_texto
from asistente.cotizaciones.envio import (
    EnvioNegado,
    MotivoDeNoEnvio,
    NombresConocidos,
    preparar_envio,
)
from asistente.cotizaciones.esquema import (
    CARACTERES_DEL_DOCUMENTO,
    LINEAS_DE_LA_LECTURA,
    Ilegible,
    LineaDeCotizacion,
    esquema_de_la_herramienta,
)
from asistente.cotizaciones.validacion import (
    HERRAMIENTA,
    LecturaValidada,
    LineaAceptada,
    LineaRechazada,
    validar_lectura,
)
from asistente.orquestador import MotivoFin
from asistente.privacidad import DELIMITADOR_FIN, DELIMITADOR_INICIO, delimitar
from asistente.propuestas import EstadoPropuesta, TipoPropuesta
from asistente.proveedores.base import (
    Adjunto,
    AdjuntoSinCota,
    ErrorDeProveedor,
    EsquemaHerramienta,
    FinTurno,
    LlamadaHerramienta,
    Mensaje,
    ProveedorIA,
    Tarifa,
    Turno,
    a_json,
    fichas_de_entrada_cota,
    fichas_en_base64,
    fichas_por_adjunto,
)
from asistente.registro import CapacidadIA, RegistroIA
from asistente.validacion import Rechazo

__all__ = [
    "HERRAMIENTA_DE_LECTURA",
    "INSTRUCCIONES",
    "TOPES",
    "Documento",
    "EstadoLectura",
    "Formato",
    "LecturaNegada",
    "MotivoDeNegativa",
    "PedidoDeLectura",
    "Preparador",
    "PropuestaDeObservacion",
    "ResultadoLectura",
    "TopesDeLectura",
    "armar_pedido",
    "estado_de",
    "fin_de",
    "leer_cotizacion",
    "negativa",
    "nombres_conocidos",
    "nombres_de_la_instalacion",
    "tope_mensual_alcanzado",
]

#: Las instrucciones al modelo, en su archivo propio y versionado (§3.13); su huella va al pedido.
RUTA_INSTRUCCIONES: Final = Path(__file__).with_name("instrucciones.txt")
INSTRUCCIONES: Final = Template(RUTA_INSTRUCCIONES.read_text(encoding="utf-8")).substitute(
    inicio=DELIMITADOR_INICIO, fin=DELIMITADOR_FIN
)
HERRAMIENTA_DE_LECTURA: Final = EsquemaHerramienta(
    HERRAMIENTA,
    "Devuelve las lineas de la cotizacion: insumo, precio, moneda y la cita literal de cada una.",
    esquema_de_la_herramienta(),
)
#: Lo que se muestra del nombre de una herramienta ajena (`ia_llamadas.herramienta` es String(40)).
_NOMBRE_MAXIMO: Final = 40


class Formato(StrEnum):
    TEXTO = "texto"
    PDF = "pdf"
    PNG = "png"
    JPEG = "jpeg"


TipoDeAdjunto = Literal["application/pdf", "image/png", "image/jpeg"]
_TIPO_DEL_ADJUNTO: Final[Mapping[Formato, TipoDeAdjunto]] = {
    Formato.PDF: "application/pdf",
    Formato.PNG: "image/png",
    Formato.JPEG: "image/jpeg",
}


@dataclass(frozen=True, slots=True)
class Documento:
    """Lo que la persona envió: el texto pegado o el archivo.

    `texto` es el texto propio: el pegado, o la capa de texto de un PDF (la extrae la ruta, T9);
    `None` para una imagen o un PDF sin capa, y entonces viaja el archivo como adjunto. `paginas`
    es solo de un PDF.
    """

    formato: Formato
    datos: bytes
    texto: str | None = None
    paginas: int = 0

    def __post_init__(self) -> None:
        if self.formato is Formato.TEXTO and self.texto is None:
            raise ValueError("un documento de texto trae su texto")
        if self.formato in (Formato.PNG, Formato.JPEG) and (self.texto is not None or self.paginas):
            raise ValueError("una imagen no tiene capa de texto ni páginas")
        if self.paginas < 0:
            raise ValueError("las páginas no pueden ser negativas")

    @classmethod
    def de_texto(cls, texto: str) -> Documento:
        return cls(Formato.TEXTO, texto.encode("utf-8"), texto)


@dataclass(frozen=True, slots=True)
class TopesDeLectura:
    """Los topes de la §3.11, aceptados por Eugenio el 2026-12-02 (P2 y P3; RNF-32). Las 60
    líneas son el `max_length` del esquema (`LecturaDeCotizacion.lineas`): aquí solo se informan
    (la disponibilidad de la API, T9)."""

    fichas_de_salida: int = 4_096
    segundos: int = 90
    costo: Decimal = Decimal("0.10")
    mensual: Decimal = Decimal(5)
    bytes: int = 10 * 1024 * 1024
    paginas: int = 5
    caracteres: int = CARACTERES_DEL_DOCUMENTO
    lineas: int = LINEAS_DE_LA_LECTURA

    def registrados(self) -> dict[str, object]:
        """Los que se anotan en `ia_sesiones.topes`."""
        return {
            "turnos": 1,
            "fichas_de_salida": self.fichas_de_salida,
            "segundos": self.segundos,
            "costo": str(self.costo),
            "mensual": str(self.mensual),
        }


TOPES: Final = TopesDeLectura()


class MotivoDeNegativa(StrEnum):
    """Por qué no se lee, antes de abrir la sesión (§3.11). `tope_mensual` es 503; el resto, 422.
    Los motivos de la preparación del envío son los de `MotivoDeNoEnvio`."""

    TOPE_MENSUAL = "tope_mensual"
    DOCUMENTO_GRANDE = "documento_grande"
    DEMASIADAS_PAGINAS = "demasiadas_paginas"
    DEMASIADOS_CARACTERES = "demasiados_caracteres"
    DOCUMENTO_VACIO = "documento_vacio"
    COSTO_ESTIMADO = "costo_estimado"


_NEGATIVAS: Final = {
    MotivoDeNegativa.TOPE_MENSUAL: (
        "Se alcanzó el tope mensual de gasto en lectura automática de la instalación; "
        "teclee la observación."
    ),
    MotivoDeNegativa.DOCUMENTO_GRANDE: "El archivo pasa de 10 MB; teclee la observación.",
    MotivoDeNegativa.DEMASIADAS_PAGINAS: "El PDF pasa de 5 páginas; teclee la observación.",
    MotivoDeNegativa.DEMASIADOS_CARACTERES: (
        "La cotización pasa de 20.000 caracteres; teclee la observación."
    ),
    MotivoDeNegativa.DOCUMENTO_VACIO: "La cotización está vacía.",
    MotivoDeNegativa.COSTO_ESTIMADO: (
        "La cotización es demasiado larga para la lectura automática; tecléela."
    ),
}


@dataclass(frozen=True, slots=True)
class LecturaNegada:
    motivo: MotivoDeNegativa | MotivoDeNoEnvio
    mensaje: str


class EstadoLectura(StrEnum):
    COMPLETA = "completa"
    INCOMPLETA = "incompleta"
    FALLIDA = "fallida"
    #: Una sesión sin motivo de fin, vista desde el registro (`consulta.py`); `leer_cotizacion`
    #: nunca la devuelve.
    EN_CURSO = "en_curso"


#: Los motivos de fin de una lectura, su estado (§3.3) y su mensaje para la persona.
_FINES: Final[Mapping[MotivoFin, tuple[EstadoLectura, str]]] = {
    MotivoFin.FIN_DEL_MODELO: (EstadoLectura.COMPLETA, "Lectura terminada."),
    MotivoFin.LIMITE_DE_SALIDA: (
        EstadoLectura.INCOMPLETA,
        "La respuesta se cortó por su largo; teclee las líneas que falten.",
    ),
    MotivoFin.ESQUEMA_INVALIDO: (
        EstadoLectura.INCOMPLETA,
        "La respuesta no cumplió el formato; teclee la cotización.",
    ),
    MotivoFin.REHUSADO: (
        EstadoLectura.FALLIDA,
        "La lectura automática rechazó el pedido; teclee la cotización.",
    ),
    MotivoFin.ERROR_DE_PROVEEDOR: (
        EstadoLectura.FALLIDA,
        "La lectura automática no respondió; teclee la cotización.",
    ),
    MotivoFin.TOPE_DE_TIEMPO: (
        EstadoLectura.FALLIDA,
        "La lectura pasó del tope de tiempo; teclee la cotización.",
    ),
}


def estado_de(motivo: MotivoFin) -> EstadoLectura | None:
    """El estado de una lectura que terminó por `motivo`; `None` si no es un motivo de lectura."""
    fin = _FINES.get(motivo)
    return None if fin is None else fin[0]


def fin_de(motivo: MotivoFin) -> tuple[EstadoLectura, str] | None:
    """El estado y el mensaje para la persona de una lectura que terminó por `motivo` (los mismos
    que da `leer_cotizacion`); `None` si no es un motivo de lectura."""
    return _FINES.get(motivo)


@dataclass(frozen=True, slots=True)
class PropuestaDeObservacion:
    """Una línea validada: una observación de precio pendiente (RF-226), con su cita."""

    id: str
    linea: LineaDeCotizacion
    estado: EstadoPropuesta = EstadoPropuesta.PENDIENTE


@dataclass(frozen=True, slots=True)
class ResultadoLectura:
    sesion: int
    estado: EstadoLectura
    motivo: MotivoFin
    mensaje: str
    propuestas: tuple[PropuestaDeObservacion, ...] = ()
    rechazos: tuple[LineaRechazada, ...] = ()
    ilegibles: tuple[Ilegible, ...] = ()
    #: El rechazo de toda la lectura, si terminó como `esquema_invalido`.
    rechazo_de_la_lectura: Rechazo | None = None
    segundos: float = 0.0
    #: La categoría del error del proveedor (`sin_conexion`, `clave_invalida`, `otro`), para la API.
    categoria: str = ""


def _nombres(conexion: Connection, consulta: str) -> tuple[str, ...]:
    vistos = {fila[0] for fila in conexion.execute(text(consulta)) if fila[0]}
    return tuple(sorted(vistos, key=str.casefold))


def nombres_de_la_instalacion(instalacion: Connection) -> NombresConocidos:
    """Los nombres de `instalacion.db` que no salen del equipo: la empresa propia y los usuarios.
    La revisión de sentido (capacidad B, H17) no tiene caso: usa solo estos."""
    return NombresConocidos(
        empresa=_nombres(instalacion, "SELECT nombre FROM empresa_propia"),
        usuarios=_nombres(instalacion, "SELECT nombre FROM usuario"),
    )


def nombres_conocidos(caso: Connection, instalacion: Connection) -> NombresConocidos:
    """Los nombres que no salen del equipo (§3.10): la empresa propia y los usuarios de la
    instalación, y las obras del caso. Cada grupo, sin repetir y en orden alfabético."""
    return replace(
        nombres_de_la_instalacion(instalacion), obras=_nombres(caso, "SELECT nombre FROM proyecto")
    )


def negativa(motivo: MotivoDeNegativa) -> LecturaNegada:
    """La negativa de `motivo` con su mensaje para la persona."""
    return LecturaNegada(motivo, _NEGATIVAS[motivo])


def tope_mensual_alcanzado(gastado: Decimal, topes: TopesDeLectura = TOPES) -> bool:
    """RNF-32: el tope mensual se cumple al llegar (lo gastado en el tope o por encima)."""
    return gastado >= topes.mensual


def _documento_admitido(documento: Documento, topes: TopesDeLectura) -> LecturaNegada | None:
    """Los topes del documento al recibir (§3.11). Los exige `armar_pedido`, así valen también en
    la corrida, que arma el pedido sin `leer_cotizacion` (B2 de la revisión de seguridad de F9)."""
    if len(documento.datos) > topes.bytes:
        return negativa(MotivoDeNegativa.DOCUMENTO_GRANDE)
    if documento.formato is Formato.PDF and documento.paginas > topes.paginas:
        return negativa(MotivoDeNegativa.DEMASIADAS_PAGINAS)
    if documento.texto is not None and len(documento.texto) > topes.caracteres:
        return negativa(MotivoDeNegativa.DEMASIADOS_CARACTERES)
    return None


def _adjuntos(documento: Documento) -> tuple[Adjunto, ...]:
    """Con texto propio viaja el texto; sin él, el archivo (imagen o PDF sin capa)."""
    if documento.texto is not None:
        return ()
    return (Adjunto(_TIPO_DEL_ADJUNTO[documento.formato], documento.datos),)


def _pedido(documento: Documento, enviado: str, pedida_por: str | None) -> str:
    """`ia_sesiones.pedido` (§3.4): formato, huella, caracteres y el texto que se envió; de una
    imagen o un PDF sin capa, solo la huella. Con `pedida_por` (el usuario que la pidió, H2 de la
    revisión de T9) lo anota también; sin él (la medición) el pedido es el de siempre."""
    propio = documento.texto is not None
    pedido: dict[str, object] = {
        "formato": documento.formato.value,
        "sha256": hashlib.sha256(documento.datos).hexdigest(),
        "caracteres": len(enviado) if propio else 0,
        "texto": enviado if propio else None,
        "instrucciones": hashlib.sha256(INSTRUCCIONES.encode("utf-8")).hexdigest(),
    }
    if pedida_por is not None:
        pedido["pedida_por"] = pedida_por
    return a_json(pedido)


class _Lectura:
    """Lo que escribe una lectura en su sesión ya abierta."""

    def __init__(self, registro: RegistroIA, sesion: int, segundos: float) -> None:
        self.registro = registro
        self.sesion = sesion
        self.segundos = segundos

    def cerrar(
        self,
        motivo: MotivoFin,
        *,
        propuestas: tuple[PropuestaDeObservacion, ...] = (),
        rechazos: tuple[LineaRechazada, ...] = (),
        ilegibles: tuple[Ilegible, ...] = (),
        rechazo_de_la_lectura: Rechazo | None = None,
        categoria: str = "",
    ) -> ResultadoLectura:
        self.registro.cerrar(self.sesion, motivo.value)
        estado, mensaje = _FINES[motivo]
        return ResultadoLectura(
            self.sesion,
            estado,
            motivo,
            mensaje,
            propuestas,
            rechazos,
            ilegibles,
            rechazo_de_la_lectura,
            self.segundos,
            categoria,
        )

    def turno(self, turno: Turno, tarifa: Tarifa, modelo: str) -> None:
        uso = turno.uso
        self.registro.turno(
            self.sesion,
            1,
            modelo=turno.modelo_que_respondio or modelo,
            fin=turno.fin.value,
            uso={
                "entrada": uso.entrada,
                "salida": uso.salida,
                "cache_lectura": uso.cache_lectura,
                "cache_escritura": uso.cache_escritura,
            },
            costo=tarifa.costo(uso),
            texto=turno.texto,
        )

    def rechazo_de_la_lectura(
        self, llamadas: tuple[LlamadaHerramienta, ...], rechazo: Rechazo
    ) -> ResultadoLectura:
        """Una sola fila: la llamada tal como llegó si fue una; si no, cuántas y cuáles."""
        if len(llamadas) == 1:
            nombre, argumentos = llamadas[0].nombre[:_NOMBRE_MAXIMO], dict(llamadas[0].argumentos)
        else:
            nombre = HERRAMIENTA
            argumentos = {"llamadas": [c.nombre[:_NOMBRE_MAXIMO] for c in llamadas[:3]]}
        self.registro.llamada(
            self.sesion, 1, nombre, argumentos, "rechazo", rechazo.causa.value, rechazo.motivo
        )
        return self.cerrar(MotivoFin.ESQUEMA_INVALIDO, rechazo_de_la_lectura=rechazo)

    def lineas(self, lectura: LecturaValidada) -> ResultadoLectura:
        propuestas: list[PropuestaDeObservacion] = []
        rechazos: list[LineaRechazada] = []
        for linea in lectura.lineas:
            if isinstance(linea, LineaAceptada):
                propuesta = PropuestaDeObservacion(f"P{len(propuestas) + 1}", linea.linea)
                propuestas.append(propuesta)
                self._propuesta(linea, propuesta)
            else:
                rechazos.append(linea)
                rechazo = linea.rechazo
                self.registro.llamada(
                    self.sesion,
                    1,
                    HERRAMIENTA,
                    linea.original,
                    "rechazo",
                    rechazo.causa.value,
                    rechazo.motivo,
                )
        for ilegible in lectura.ilegibles:
            self.registro.llamada(
                self.sesion, 1, HERRAMIENTA, ilegible.model_dump(), "ilegible", ""
            )
        return self.cerrar(
            MotivoFin.FIN_DEL_MODELO,
            propuestas=tuple(propuestas),
            rechazos=tuple(rechazos),
            ilegibles=lectura.ilegibles,
        )

    def _propuesta(self, linea: LineaAceptada, propuesta: PropuestaDeObservacion) -> None:
        self.registro.llamada(
            self.sesion, 1, HERRAMIENTA, linea.original, "propuesta", "", propuesta.id
        )
        self.registro.propuesta(
            self.sesion,
            propuesta.id,
            TipoPropuesta.OBSERVACION_PRECIO.value,
            propuesta.estado.value,
            linea.linea.cita.model_dump(),
            [],
            [linea.linea.model_dump(exclude={"cita"})],
        )


#: La preparación del envío: `preparar_envio` en el producto. La medición con casos construidos
#: pasa otra (`casos_construidos.preparar_envio_de_caso`); el producto no la conoce.
Preparador = Callable[
    [str, tuple[Adjunto, ...], ProveedorIA, NombresConocidos], Mensaje | EnvioNegado
]


@dataclass(frozen=True, slots=True)
class PedidoDeLectura:
    """Lo que se envía en una lectura: el mensaje (con el texto entre los delimitadores de datos),
    el texto que ve el modelo y la cota de fichas de entrada (`fichas_de_entrada_cota`)."""

    mensaje: Mensaje
    enviado: str
    fichas: int


def _por_adjunto(proveedor: ProveedorIA, topes: TopesDeLectura) -> Callable[[Adjunto], int]:
    """Cómo cuenta la cota cada adjunto (F9): con la cuenta que declara el proveedor, leyendo en el
    equipo las páginas y el texto nativo de un PDF; sin cuenta declarada, sus bytes en base64."""
    cuenta = fichas_por_adjunto(proveedor)
    if cuenta is None:
        return fichas_en_base64

    def leer_pdf(datos: bytes) -> tuple[int, str]:
        try:
            texto, paginas = capa_de_texto(datos, "cotización", paginas_maximas=topes.paginas)
        except ArchivoRechazado:
            raise AdjuntoSinCota("el PDF no se puede leer") from None
        if texto is None:
            raise AdjuntoSinCota(f"el PDF pasa de {topes.paginas} páginas")
        return paginas, texto

    return partial(cuenta.fichas, leer_pdf=leer_pdf)


def armar_pedido(
    documento: Documento,
    proveedor: ProveedorIA,
    *,
    tarifa: Tarifa,
    nombres: NombresConocidos,
    topes: TopesDeLectura = TOPES,
    preparar: Preparador = preparar_envio,
) -> PedidoDeLectura | LecturaNegada:
    """Los pasos 2 y 3 del módulo: la preparación del envío y la cota de costo. Pura, sin red.

    La usan `leer_cotizacion` y el ensayo en seco de la medición (`preparar_lote`), así el pedido
    que se prueba es el que se enviaría."""
    admitido = _documento_admitido(documento, topes)
    if admitido is not None:
        return admitido
    preparado = preparar(documento.texto or "", _adjuntos(documento), proveedor, nombres)
    if isinstance(preparado, EnvioNegado):
        return LecturaNegada(preparado.motivo, preparado.mensaje)
    enviado = preparado.texto
    if documento.texto is not None and not enviado.strip():
        # H1: se mira lo que se enviaría, ya saneado («​​​» o un PDF en blanco no se pagan).
        return negativa(MotivoDeNegativa.DOCUMENTO_VACIO)
    if len(enviado) > topes.caracteres:
        return negativa(MotivoDeNegativa.DEMASIADOS_CARACTERES)
    # `replace` conserva el tipo del mensaje: si la preparación lo marcó (caso construido), la marca
    # llega al proveedor.
    mensaje = replace(preparado, texto=delimitar(enviado) if enviado else "")
    try:
        fichas = fichas_de_entrada_cota(
            INSTRUCCIONES,
            (mensaje,),
            (HERRAMIENTA_DE_LECTURA,),
            por_adjunto=_por_adjunto(proveedor, topes),
        )
    except AdjuntoSinCota:
        return negativa(MotivoDeNegativa.COSTO_ESTIMADO)
    if tarifa.cota(fichas, topes.fichas_de_salida) > topes.costo:
        return negativa(MotivoDeNegativa.COSTO_ESTIMADO)
    return PedidoDeLectura(mensaje, enviado, fichas)


def leer_cotizacion(
    documento: Documento,
    proveedor: ProveedorIA,
    *,
    registro: RegistroIA,
    tarifa: Tarifa,
    nombres: NombresConocidos,
    gastado_en_el_mes: Decimal,
    topes: TopesDeLectura = TOPES,
    reloj: Callable[[], float] = time.monotonic,
    preparar: Preparador = preparar_envio,
    pedida_por: str | None = None,
) -> ResultadoLectura | LecturaNegada:
    """Lee `documento` con `proveedor` en UN turno y deja su sesión `ia_*` (ver el módulo).

    `pedida_por` es el usuario que la pidió (`Nombre <login>`): va en el `pedido` de la sesión.

    `gastado_en_el_mes` es `gasto_del_mes` de la instalación (`asistente/gasto.py`). `reloj` se
    llama dos veces, antes y después del turno. `preparar` es la preparación del envío: el producto
    no la pasa (usa `preparar_envio`, con D2); solo la medición con casos construidos."""
    if tope_mensual_alcanzado(gastado_en_el_mes, topes):  # antes que nada (D3, 503)
        return negativa(MotivoDeNegativa.TOPE_MENSUAL)
    pedido = armar_pedido(
        documento, proveedor, tarifa=tarifa, nombres=nombres, topes=topes, preparar=preparar
    )
    if isinstance(pedido, LecturaNegada):
        return pedido
    mensaje, enviado = pedido.mensaje, pedido.enviado

    sesion = registro.iniciar(
        capacidad=CapacidadIA.COTIZACIONES,
        proyecto="",
        version_partida="",
        proveedor=proveedor.nombre,
        modelo=proveedor.modelo,
        pedido=_pedido(documento, enviado, pedida_por),
        topes=topes.registrados(),
    )
    try:
        return _leer_en_la_sesion(
            documento, proveedor, mensaje, enviado, registro, sesion, tarifa, topes, reloj
        )
    except Exception:
        # H5: cualquier otra falla (del adaptador, del validador o al registrar) no deja la sesión
        # abierta. Lo ya escrito, como el costo del turno, queda; la excepción sigue su camino.
        registro.cerrar(sesion, MotivoFin.ERROR_DE_PROVEEDOR.value)
        raise


def _leer_en_la_sesion(
    documento: Documento,
    proveedor: ProveedorIA,
    mensaje: Mensaje,
    enviado: str,
    registro: RegistroIA,
    sesion: int,
    tarifa: Tarifa,
    topes: TopesDeLectura,
    reloj: Callable[[], float],
) -> ResultadoLectura:
    """El turno, su registro y la validación, con la sesión ya abierta."""
    inicio = reloj()
    try:
        turno = proveedor.turno(INSTRUCCIONES, (mensaje,), (HERRAMIENTA_DE_LECTURA,))
    except ErrorDeProveedor as error:
        lectura = _Lectura(registro, sesion, reloj() - inicio)
        motivo = (
            MotivoFin.TOPE_DE_TIEMPO
            if lectura.segundos >= topes.segundos
            else MotivoFin.ERROR_DE_PROVEEDOR
        )
        return lectura.cerrar(motivo, categoria=error.categoria)
    lectura = _Lectura(registro, sesion, reloj() - inicio)
    lectura.turno(turno, tarifa, proveedor.modelo)
    if lectura.segundos >= topes.segundos:
        return lectura.cerrar(MotivoFin.TOPE_DE_TIEMPO)
    if turno.fin is FinTurno.RECHAZO:
        return lectura.cerrar(MotivoFin.REHUSADO)
    if turno.fin is FinTurno.LIMITE:
        return lectura.cerrar(MotivoFin.LIMITE_DE_SALIDA)
    propio = enviado if documento.texto is not None else None
    validada = validar_lectura(propio, turno.llamadas)
    if isinstance(validada, Rechazo):
        return lectura.rechazo_de_la_lectura(turno.llamadas, validada)
    return lectura.lineas(validada)
