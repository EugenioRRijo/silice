"""`ExtractorIA`: la IA de la capacidad A, medida con el mismo servicio y el mismo validador del
producto (especificación de A, §3.13; RF-232; T11).

`ExtractorIA` cumple `scripts.medicion_ia.Extractor`. Para cada cotización:

1. carga el archivo como un `CasoConstruido` (solo de las carpetas de casos construidos o del
   `BancoSellado` que fija la corrida, con su huella del manifiesto sellado) y arma su documento
   como el producto; el que el producto no admite no se envía y cuenta como no leído;
2. llama a `leer_cotizacion`, **el servicio del producto**, con la preparación del envío de los
   casos (`preparar_envio_de_caso`: salta solo la tabla de D2). El validador que mide es, entonces,
   el mismo `validar_lectura` del producto;
3. devuelve `Extraccion(lineas)` con los 10 campos de la verdad y su `fragmento`, las cifras con
   coma decimal. Una línea que rechaza el validador **no va en `lineas`**: cuenta como omitida
   (protocolo §3.5). Sus rechazos, las fichas, el costo y los segundos se guardan por cotización en
   `detalles`, sacados del registro `ia_*` de una base temporal fuera del repositorio.

La lectura de la respuesta la hace el `proveedor` que se le da: `ProveedorGrabado` para medir sin
costo lo ya grabado, o cualquier otro `ProveedorIA` en las pruebas.

`peticiones_del_banco` arma, con la misma preparación del servicio, las peticiones de todo el banco
(la entrada de `preparar_lote`), una por cotización y repetición r.

**El campo `tasa_declarada`.** La verdad lo escribe «BCV», la cifra o `null`; el esquema del modelo
solo admite una cifra, y deja «a BCV del día» en `condiciones`. Una línea sin cifra cuyas
condiciones nombran el BCV se mide como «BCV», que es lo que dice la verdad.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Final

from sqlalchemy import create_engine, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import NullPool

from asistente.cotizaciones.casos_construidos import (
    BancoSellado,
    CasoConstruido,
    CasoInvalido,
    PeticionDeCaso,
    preparar_envio_de_caso,
)
from asistente.cotizaciones.entrada import ArchivoNoAdmitido
from asistente.cotizaciones.envio import NombresConocidos
from asistente.cotizaciones.servicio import (
    HERRAMIENTA_DE_LECTURA,
    INSTRUCCIONES,
    TOPES,
    LecturaNegada,
    PropuestaDeObservacion,
    ResultadoLectura,
    armar_pedido,
    leer_cotizacion,
)
from asistente.cotizaciones.servicio import Formato as FormatoDelDocumento
from asistente.proveedores.base import ProveedorIA, Tarifa, Turno
from asistente.registro import RegistroIA, crear_esquema_ia, ia_turnos
from scripts.medicion_ia import BancoInvalido, Extraccion, Formato
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD
from scripts.medicion_ia.corrida import ConstructorDePeticion, ProveedorGrabado

__all__ = [
    "DetalleDeLectura",
    "ExtractorIA",
    "PeticionesDelBanco",
    "Rechazada",
    "peticiones_del_banco",
]

_BCV: Final = re.compile(r"\bbcv\b", re.IGNORECASE)

#: El formato de la medición que le toca a cada formato del documento que lee el producto.
_FORMATO_DE: Final[Mapping[FormatoDelDocumento, Formato]] = {
    FormatoDelDocumento.TEXTO: Formato.TEXTO,
    FormatoDelDocumento.PDF: Formato.PDF,
    FormatoDelDocumento.PNG: Formato.IMAGEN,
    FormatoDelDocumento.JPEG: Formato.IMAGEN,
}


def _exigir_formato(caso: CasoConstruido, formato: Formato) -> None:
    """`BancoInvalido` si el archivo del caso no es del `formato` que dice el índice: es un error de
    quien armó el banco. Negarlo sin más lo contaría como una cotización que la IA no supo leer, y
    nunca se enviaría."""
    real = _FORMATO_DE[caso.formato()]
    if real is not formato:
        raise BancoInvalido(
            f"«{caso.ruta.name}»: el índice dice «{formato}» y el archivo es de formato «{real}»"
        )


@dataclass(frozen=True, slots=True)
class Rechazada:
    """Una línea que rechazó el validador: su causa del catálogo cerrado y su motivo."""

    causa: str
    motivo: str


@dataclass(frozen=True, slots=True)
class DetalleDeLectura:
    """Lo que el registro `ia_*` y el resultado cuentan de UNA cotización."""

    leida: bool
    #: `completa`, `incompleta`, `fallida`, o `negada` si no se envió.
    estado: str
    #: El motivo de fin de la lectura (`MotivoFin`: `fin_del_modelo`, `tope_de_tiempo`…); vacío si
    #: no se envió.
    motivo: str = ""
    rechazos: tuple[Rechazada, ...] = ()
    ilegibles: int = 0
    fichas_entrada: int = 0
    fichas_salida: int = 0
    costo: Decimal = Decimal(0)
    segundos: float = 0.0
    #: La clave de su petición no tiene respuesta grabada: queda pendiente para la ronda siguiente.
    pendiente: bool = False
    #: Google no la contestó y ya no se repite: `fallida` por falla de su servicio.
    sin_servicio: bool = False


def _tasa_para_la_verdad(propuesta: PropuestaDeObservacion) -> str | None:
    linea = propuesta.linea
    if linea.tasa_declarada is not None:
        return linea.tasa_declarada
    return "BCV" if linea.condiciones and _BCV.search(linea.condiciones) else None


def _linea(propuesta: PropuestaDeObservacion) -> dict[str, object]:
    """Los diez campos de la verdad, en su orden, y el fragmento citado."""
    linea = propuesta.linea
    campos = {
        "insumo": linea.insumo,
        "unidad": linea.unidad,
        "precio": linea.precio,
        "moneda": linea.moneda,
        "tasa_declarada": _tasa_para_la_verdad(propuesta),
        "fecha": linea.fecha,
        "validez_dias": linea.validez_dias,
        "proveedor": linea.proveedor,
        "iva_incluido": linea.iva_incluido,
        "flete_aparte": linea.flete_aparte,
    }
    return {**{c: campos[c] for c in CAMPOS_VERDAD}, "fragmento": linea.cita.fragmento}


class ExtractorIA:
    """La IA de A como `Extractor`. Un extractor es UNA repetición r (su `proveedor` lo es)."""

    nombre = "ia"
    formatos = frozenset(Formato)

    def __init__(
        self,
        proveedor: ProveedorIA,
        *,
        tarifa: Tarifa,
        carpeta_de_trabajo: Path | None = None,
        banco: BancoSellado | None = None,
        nombres: NombresConocidos | None = None,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self._proveedor = proveedor
        self._tarifa = tarifa
        self._banco = banco
        self._nombres = nombres or NombresConocidos()
        self._reloj = reloj
        self._temporal = carpeta_de_trabajo is None
        self._carpeta = (
            Path(tempfile.mkdtemp(prefix="medicion_ia_"))
            if carpeta_de_trabajo is None
            else carpeta_de_trabajo
        )
        self._carpeta.mkdir(parents=True, exist_ok=True)
        #: La base temporal con el registro `ia_*` de las lecturas; fuera del repositorio.
        self.ruta_del_registro = self._carpeta / "registro_ia.db"
        self._motor: Engine | None = None
        self.detalles: dict[str, DetalleDeLectura] = {}

    # --- la base temporal ---

    def _base(self) -> Engine:
        """La base `ia_*` temporal: cada lectura abre y cierra su propia conexión."""
        if self._motor is None:
            self._motor = create_engine(
                f"sqlite:///{self.ruta_del_registro.as_posix()}", poolclass=NullPool
            )
            crear_esquema_ia(self._motor)
        return self._motor

    def cerrar(self) -> None:
        """Suelta la base temporal (el archivo queda en la carpeta de trabajo)."""
        if self._motor is not None:
            self._motor.dispose()
            self._motor = None

    def __enter__(self) -> ExtractorIA:
        return self

    def __exit__(self, *_: object) -> None:
        self.cerrar()
        if self._temporal:
            shutil.rmtree(self._carpeta, ignore_errors=True)

    # --- el contrato Extractor ---

    def extraer(self, ruta: Path, formato: Formato) -> Extraccion:
        caso = CasoConstruido.cargar(ruta, banco=self._banco)
        try:
            _exigir_formato(caso, formato)
            documento = caso.documento()
        except (ArchivoNoAdmitido, CasoInvalido) as error:
            return self._no_leida(ruta, "negada", str(error))
        antes = self._anotadas("pendientes")
        fallas = self._anotadas("vistas_sin_servicio")
        with self._base().connect() as conexion:
            resultado = leer_cotizacion(
                documento,
                self._proveedor,
                registro=RegistroIA(conexion, confirmar=True),
                tarifa=self._tarifa,
                nombres=self._nombres,
                gastado_en_el_mes=Decimal(0),
                reloj=self._reloj,
                preparar=lambda _t, _a, proveedor, nombres: preparar_envio_de_caso(
                    caso, proveedor, nombres
                ),
            )
            consumo = (
                None
                if isinstance(resultado, LecturaNegada)
                else self._consumo(conexion, resultado.sesion)
            )
        pendiente = self._anotadas("pendientes") > antes
        sin_servicio = self._anotadas("vistas_sin_servicio") > fallas
        if isinstance(resultado, LecturaNegada) or consumo is None:
            return self._no_leida(ruta, "negada", getattr(resultado, "mensaje", ""))
        return self._extraccion(
            ruta, resultado, consumo, pendiente=pendiente, sin_servicio=sin_servicio
        )

    def _anotadas(self, lista: str) -> int:
        """Cuántas claves anotó el `ProveedorGrabado` en esa lista (0 con otro proveedor)."""
        return len(getattr(self._proveedor, lista, ()))

    def _no_leida(self, ruta: Path, estado: str, motivo: str) -> Extraccion:
        self.detalles[ruta.name] = DetalleDeLectura(leida=False, estado=estado)
        return Extraccion([], leida=False, motivo=motivo)

    def _extraccion(
        self,
        ruta: Path,
        resultado: ResultadoLectura,
        consumo: tuple[int, int, Decimal],
        *,
        pendiente: bool,
        sin_servicio: bool,
    ) -> Extraccion:
        fichas_entrada, fichas_salida, costo = consumo
        leida = resultado.estado.value == "completa"
        self.detalles[ruta.name] = DetalleDeLectura(
            leida=leida,
            estado=resultado.estado.value,
            motivo=resultado.motivo.value,
            rechazos=tuple(
                Rechazada(r.rechazo.causa.value, r.rechazo.motivo) for r in resultado.rechazos
            ),
            ilegibles=len(resultado.ilegibles),
            fichas_entrada=fichas_entrada,
            fichas_salida=fichas_salida,
            costo=costo,
            segundos=resultado.segundos,
            pendiente=pendiente,
            sin_servicio=sin_servicio,
        )
        if not leida:
            motivo = "sin respuesta grabada para su clave" if pendiente else resultado.mensaje
            return Extraccion([], leida=False, motivo=motivo)
        return Extraccion([_linea(p) for p in resultado.propuestas])

    @staticmethod
    def _consumo(conexion: Connection, sesion: int) -> tuple[int, int, Decimal]:
        """Las fichas y el costo de la sesión, del registro `ia_*` (ADR 14)."""
        filas = conexion.execute(
            select(ia_turnos.c.entrada, ia_turnos.c.salida, ia_turnos.c.costo).where(
                ia_turnos.c.sesion_id == sesion
            )
        ).all()
        return (
            sum(f.entrada for f in filas),
            sum(f.salida for f in filas),
            sum((Decimal(f.costo) for f in filas), Decimal(0)),
        )


# --- las peticiones de todo el banco -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PeticionesDelBanco:
    """La entrada de `preparar_lote`: las peticiones, qué clave es de qué cotización y repetición,
    y las cotizaciones que el producto no lee (no admite el archivo o el servicio lo niega), con su
    motivo."""

    peticiones: tuple[PeticionDeCaso, ...]
    clave_de: Mapping[tuple[str, int], str]
    negadas: tuple[tuple[str, str], ...]


def _sin_lector(_: Mapping[str, object]) -> Turno:
    raise AssertionError("armar las peticiones no lee respuestas")


def peticiones_del_banco(
    casos: Sequence[tuple[str, Path, Formato]],
    *,
    constructor: ConstructorDePeticion,
    tarifa: Tarifa,
    k: int,
    banco: BancoSellado | None = None,
    nombres: NombresConocidos | None = None,
) -> PeticionesDelBanco:
    """Las `k` peticiones de cada caso `(id, ruta, formato)`: lo mismo que enviaría el servicio.

    Pura y sin red: es el ensayo en seco de la corrida. El pedido sale de `armar_pedido`, el paso
    del servicio que prepara el envío y cuenta la cota de fichas; el cuerpo, del `constructor`
    (en T12, `peticion_gemini`)."""
    nombres = nombres or NombresConocidos()
    peticiones: list[PeticionDeCaso] = []
    clave_de: dict[tuple[str, int], str] = {}
    negadas: list[tuple[str, str]] = []
    for id_, ruta, formato in casos:
        caso = CasoConstruido.cargar(ruta, banco=banco)
        _exigir_formato(caso, formato)
        try:
            documento = caso.documento()
        except ArchivoNoAdmitido as error:
            negadas.append((id_, str(error)))
            continue
        for r in range(1, k + 1):
            envio = ProveedorGrabado({}, constructor=constructor, lector=_sin_lector, r=r)
            pedido = armar_pedido(
                documento,
                envio,
                tarifa=tarifa,
                nombres=nombres,
                preparar=lambda _t, _a, proveedor, ns, caso=caso: preparar_envio_de_caso(
                    caso, proveedor, ns
                ),
            )
            if isinstance(pedido, LecturaNegada):
                negadas.append((id_, pedido.mensaje))
                break
            cuerpo = constructor(INSTRUCCIONES, (pedido.mensaje,), (HERRAMIENTA_DE_LECTURA,))
            # Una petición sellada (H2): con D2 = «No», ClienteUnoPorUno rehace el cuerpo con
            # estos mensajes y solo envía si es el mismo.
            peticion = PeticionDeCaso.de(
                cuerpo,
                r,
                mensajes=(pedido.mensaje,),
                fichas=pedido.fichas,
                tope_salida=TOPES.fichas_de_salida,
            )
            peticiones.append(peticion)
            clave_de[(id_, r)] = peticion.clave
    return PeticionesDelBanco(tuple(peticiones), clave_de, tuple(negadas))
