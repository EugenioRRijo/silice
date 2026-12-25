"""Lo que comparten los peldaños de la medición que envían a Gemini en la capa gratuita (peldaño 1,
la prueba de contrato, y peldaño 3, la corrida oficial). Se extrajo de `peldano_1.py` sin cambiar su
conducta (diseño del peldaño 3, archivo a).

- **La clave** (`guardar_clave`, `borrar_clave`, `almacen_del_equipo`, `clave_guardada`): con
  `ClaveDeIA` (`asistente/clave.py`: `keyring`, servicio `silice-ia`) bajo el identificador
  `tesis-gemini-gratis` (`grabaciones.GRATIS`). Nunca se imprime, ni entera ni en parte; `tapar`
  quita todo formato de clave de un texto antes de mostrarlo o escribirlo.
- **El error de Google tapado** (`CuerpoDelError`, `detalle_de_google`, `Envio`,
  `errores_de_google`): el cuerpo de un error HTTP dice qué parámetro rechazó. `TransporteHTTP` no
  lo copia a su error a propósito (podría repetir la clave); aquí se lee del `abrir` y se tapa todo
  formato de clave antes de escribirlo en `errores_de_google.jsonl`.
- **El cupo** (`enviadas_en_24_horas`, `cuando_reintentar`): lo cuenta el archivo de
  `ClienteUnoPorUno`; el aviso dice cuándo volver a correr la misma orden. El mismo archivo dice lo
  que tardó Google en cada respuesta (`latencias_de_google`).
- **Las fallas** (`fallas_rapidas`, `cortadas`): el mismo archivo dice cuándo ocurrió cada falla y
  cuáles habría cortado el producto. `es_del_equipo` separa la falla de Google de un equipo sin
  internet.
- **La carpeta de la corrida** (`carpeta_de_la_corrida`): fuera de todo repositorio, fuera de las
  carpetas `nubes` que se le den (OneDrive, en el peldaño 3: sube sus archivos a internet) y, si ya
  existe, vacía o con la marca del peldaño que la usa.
"""

from __future__ import annotations

import http.client
import io
import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import IO, Any, Final, cast

from asistente.clave import (
    ClaveDeIA,
    ClaveNoRegistrable,
    Secretos,
    almacen_del_sistema,
    es_bucle_local,
)
from asistente.cotizaciones.servicio import TOPES
from asistente.jsonl import anexar_linea, lineas_del_archivo
from asistente.proveedores.base import a_json
from asistente.proveedores.gemini import LIMITE_DIARIO, URL_BASE, ClienteUnoPorUno, Transporte
from asistente.proveedores.trabajos import ErrorDeTransporte, en_vuelo
from scripts.destinos import DentroDelRepositorio, destino_fuera_del_repo
from scripts.medicion_ia.corrida import CERROJO
from scripts.medicion_ia.grabaciones import GRATIS
from seguridad import formatos_de_clave, secretos

__all__ = [
    "ENVIOS",
    "ERRORES",
    "FALTA_KEYRING",
    "SEGUNDOS_ENTRE_ENVIOS",
    "AlmacenNoSeguro",
    "CarpetaNoPermitida",
    "CuerpoDelError",
    "Envio",
    "FaltaKeyring",
    "almacen_de_la_orden",
    "almacen_del_equipo",
    "borrar_clave",
    "carpeta_de_la_corrida",
    "carpetas_de_onedrive",
    "clave_guardada",
    "cuando_reintentar",
    "detalle_de_google",
    "enviadas_desde",
    "enviadas_en_24_horas",
    "envios_de_la_clave",
    "errores_de_google",
    "es_del_equipo",
    "fallas_rapidas",
    "guardar_clave",
    "hora",
    "latencias_de_google",
    "otra_corrida_abierta",
    "registro_de_envios",
    "tapar",
]

#: La capa gratuita da 5 por minuto (una cada 12 s); 13 s deja margen.
SEGUNDOS_ENTRE_ENVIOS: Final = 13.0
ERRORES: Final = "errores_de_google.jsonl"
ENVIOS: Final = "uno_por_uno.jsonl"
#: Lo que el producto espera cada petición a Gemini antes de cortarla: el plazo de `TransporteHTTP`
#: fuera de la corrida (RNF-32), en A y en cada turno de B.
CORTE_DEL_PRODUCTO: Final = TOPES.segundos
#: Donde `ClaveDeIA` dejaría la clave cifrada si el almacén del sistema fallara. Los peldaños no dan
#: contraseña de respaldo, así que nunca se escribe: si `keyring` falla, la clave no se guarda.
RESPALDO: Final = Path.home() / ".silice-medicion" / f"{GRATIS}.cifrada"
#: Las variables de Windows que nombran las carpetas de OneDrive del equipo.
VARIABLES_DE_ONEDRIVE: Final = ("OneDrive", "OneDriveCommercial", "OneDriveConsumer")
#: Los nombres de carpeta que sincronizan con una nube aunque ninguna variable los nombre (S6):
#: por como empiezan (les sigue la cuenta: «OneDrive - Empresa», «Dropbox (Personal)») y enteros.
_EMPIEZAN_COMO_UNA_NUBE: Final = ("onedrive", "dropbox")
_NOMBRES_DE_NUBE: Final = frozenset(
    {
        "my drive", "mi unidad", "shared drives", "unidades compartidas", "googledrive",
        "google drive", "iclouddrive", "icloud drive", "mega",
    }
)  # fmt: skip
FALTA_KEYRING: Final = (
    "Falta el componente que guarda la clave en Windows (keyring). Corra primero:\n"
    "    uv sync --all-extras\n"
    "y repita la orden."
)
_IP_DEL_EQUIPO: Final = "127.0.0.1"
_MAXIMO_DE_ERROR: Final = 64 * 1024
_MENSAJE_MAXIMO: Final = 600
_NOMBRE: Final = re.compile(r"[A-Za-z_]{1,40}")
_ESPERA: Final = re.compile(r"\d{1,6}(\.\d{1,9})?s")
#: El almacén de `keyring` que guarda en el Administrador de credenciales de Windows.
_BOVEDA_DE_WINDOWS: Final = "WinVaultKeyring"

Salida = Callable[[str], None]
Abrir = Callable[..., IO[bytes]]


class CarpetaNoPermitida(ValueError):  # noqa: N818 (nombre de dominio)
    """La carpeta de la corrida cae dentro de un repositorio, de OneDrive o es de otra cosa."""


class AlmacenNoSeguro(Exception):  # noqa: N818 (nombre de dominio)
    """En Windows, el almacén de claves no es el Administrador de credenciales: no se guarda."""


class FaltaKeyring(Exception):  # noqa: N818 (nombre de dominio)
    """Falta `keyring` (extra `ia`): el mensaje dice cómo instalarlo sin quitar los demás."""


# --- la clave -------------------------------------------------------------------------------------


def tapar(texto: str) -> str:
    """`texto` sin ningún formato de clave: ni entera ni en parte."""
    return formatos_de_clave.tapar(texto, lambda _formato, _valor: "[clave tapada]")


def _clave_de_ia(almacen: Any) -> ClaveDeIA:
    """La misma construcción que `asistente/instalacion.py`, con el identificador de la tesis.

    El `cast`: el módulo `seguridad.secretos` cumple `Secretos` al correr, pero mypy estricto lo
    rechaza porque los atributos de un `Protocol` son invariantes (`type[InvalidTag]` no es
    `type[Exception]`). El arreglo de fondo es declararlos de solo lectura en
    `asistente/clave.py`."""
    return ClaveDeIA(
        almacen=almacen,
        secretos=cast(Secretos, secretos),
        ruta_respaldo=RESPALDO,
        es_local=es_bucle_local,
    )


def guardar_clave(leer: Callable[[str], str], almacen: Any, salida: Salida) -> int:
    clave = leer("Pegue la clave de Google y pulse Enter (no se verá nada al pegarla): ").strip()
    if not formatos_de_clave.es_clave_de_google(clave):
        salida(
            "Eso no tiene la forma de una clave de Google (empiezan por «AIza» o por «AQ.»). "
            "No se guardó nada: copie la clave otra vez desde Google AI Studio."
        )
        return 2
    try:
        _clave_de_ia(almacen).registrar(GRATIS, clave, ip_cliente=_IP_DEL_EQUIPO)
    except ClaveNoRegistrable:
        salida(
            "El Administrador de credenciales de Windows no respondió y la clave no se guardó. "
            "Avise a Claude."
        )
        return 2
    salida(f"Clave guardada en el Administrador de credenciales de Windows como «{GRATIS}».")
    return 0


def borrar_clave(almacen: Any, salida: Salida) -> int:
    _clave_de_ia(almacen).olvidar(GRATIS)
    salida(f"Clave «{GRATIS}» borrada del Administrador de credenciales de Windows.")
    return 0


def almacen_del_equipo(
    plataforma: str | None = None, *, traer: Callable[[], Any] = almacen_del_sistema
) -> Any:
    """El almacén de claves del sistema (`keyring`). En Windows exige que guarde en el
    Administrador de credenciales (`WinVaultKeyring`): otro (un archivo en claro de
    `keyrings.alt`, por ejemplo) da `AlmacenNoSeguro` y la clave no se guarda (P7)."""
    almacen = traer()
    if (plataforma or sys.platform) == "win32":
        nombre = type(almacen.get_keyring()).__name__
        if nombre != _BOVEDA_DE_WINDOWS:
            raise AlmacenNoSeguro(
                f"El almacén de claves de este equipo es «{nombre}», no el Administrador de "
                "credenciales de Windows: la clave no se guardó. Avise a Claude."
            )
    return almacen


def almacen_de_la_orden(guardar: bool, traer: Callable[[], Any]) -> Any:
    """El almacén de claves para una orden: para guardar la clave, solo el Administrador de
    credenciales en Windows (`almacen_del_equipo`); para leerla o borrarla, el del sistema.
    `FaltaKeyring` si no está instalado `keyring`."""
    try:
        return almacen_del_equipo(traer=traer) if guardar else traer()
    except ModuleNotFoundError as error:
        if error.name != "keyring":
            raise
        raise FaltaKeyring(FALTA_KEYRING) from None


def clave_guardada(almacen: Any) -> str | None:
    clave = _clave_de_ia(almacen)
    try:
        clave.activar(GRATIS)
    except ClaveNoRegistrable:
        return None
    return clave.vigente


# --- la carpeta -----------------------------------------------------------------------------------


def carpetas_de_onedrive(entorno: Mapping[str, str]) -> list[Path]:
    """Las carpetas de OneDrive del equipo, según sus variables de Windows (las vacías no)."""
    return [Path(entorno[v]) for v in VARIABLES_DE_ONEDRIVE if entorno.get(v)]


def _en_la_nube(destino: Path, nubes: Sequence[Path]) -> bool:
    """Si `destino` cae en una carpeta de `nubes` o en una que, por su nombre, sincroniza con una
    nube (S6)."""
    if any(destino.is_relative_to(Path(nube).resolve()) for nube in nubes):
        return True
    nombres = [parte.casefold() for parte in destino.parts]
    return any(n.startswith(_EMPIEZAN_COMO_UNA_NUBE) or n in _NOMBRES_DE_NUBE for n in nombres)


def carpeta_de_la_corrida(
    carpeta: Path,
    marca: str,
    raiz_repo: Path,
    *,
    nubes: Sequence[Path] | None = None,
    ejemplo: str = r"C:\SiliceCorridas\peldano-3",
) -> Path:
    """`carpeta` resuelta si cae fuera de todo repositorio (`destino_fuera_del_repo`: también
    fuera del checkout principal, la carpeta TESIS) y, si ya existe, está vacía o es una corrida
    del mismo peldaño (tiene `marca`). Una carpeta con archivos de otra cosa no se toca (P1).
    Con `nubes` (el peldaño 3), además fuera de esas carpetas y de toda carpeta con nombre de nube
    (OneDrive, Google Drive, Dropbox…), y `ejemplo` es la carpeta que se propone; sin él (el
    peldaño 1), la nube no se mira."""
    try:
        destino = destino_fuera_del_repo(Path(carpeta), raiz_repo)
    except DentroDelRepositorio as error:
        raise CarpetaNoPermitida(str(error)) from None
    if nubes is not None and _en_la_nube(destino, nubes):
        raise CarpetaNoPermitida(
            f"«{destino}» está dentro de OneDrive u otra nube, que sube sus archivos a internet. "
            f"Elija una carpeta fuera de la nube, por ejemplo {ejemplo}."
        )
    if destino.exists():
        if not destino.is_dir():
            raise CarpetaNoPermitida(f"«{destino}» es un archivo. Elija otra carpeta.")
        if not (destino / marca).is_file() and any(destino.iterdir()):
            raise CarpetaNoPermitida(
                f"«{destino}» ya tiene archivos que no son de esta prueba y no se tocan. Elija "
                "otra carpeta, nueva o vacía."
            )
    return destino


def otra_corrida_abierta(destino: Path) -> str:
    """Lo que se hace con otra corrida abierta en la carpeta: lo mismo que dicen las guías."""
    return (
        f"Hay otra corrida abierta en esta carpeta ({CERROJO}); no se envió nada. Cierre las "
        "otras ventanas de PowerShell. Si no hay ninguna corriendo, borre el archivo "
        f"«{destino / CERROJO}» y repita la orden."
    )


# --- el envío -------------------------------------------------------------------------------------


class CuerpoDelError:
    """El `abrir` de `TransporteHTTP` que se queda con el cuerpo de un error HTTP de Google (sin
    tocar lo que el transporte hace con él): lo lee una vez y lo devuelve en un error nuevo."""

    def __init__(self, abrir: Abrir) -> None:
        self._abrir = abrir
        self.ultimo = b""

    def __call__(self, pedido: urllib.request.Request, *, timeout: float) -> IO[bytes]:
        self.ultimo = b""
        try:
            return self._abrir(pedido, timeout=timeout)
        except urllib.error.HTTPError as error:
            try:
                self.ultimo = error.read(_MAXIMO_DE_ERROR)
            except Exception:  # noqa: BLE001 (un cuerpo ilegible solo deja el error sin detalle)
                self.ultimo = b""
            finally:
                error.close()  # P8: la respuesta original no queda abierta
            copia = urllib.error.HTTPError(
                pedido.full_url, error.code, "error de Google", error.headers,
                io.BytesIO(self.ultimo),
            )  # fmt: skip
        raise copia  # fuera del `except`: el error original no queda encadenado


def detalle_de_google(cuerpo: bytes) -> dict[str, object]:
    """Lo que dice el cuerpo de un error de Google, tapado y con tope: su nombre, su mensaje, las
    cuotas que se pasaron y cuánto esperar."""
    try:
        error = json.loads(cuerpo).get("error", {})
    except Exception:  # noqa: BLE001 (un cuerpo que no es JSON no trae detalle)
        return {}
    if not isinstance(error, dict):
        return {}
    detalle: dict[str, object] = {}
    estado = error.get("status")
    if isinstance(estado, str) and _NOMBRE.fullmatch(estado):
        detalle["estado"] = estado
    mensaje = error.get("message")
    if isinstance(mensaje, str):
        detalle["mensaje"] = tapar(mensaje)[:_MENSAJE_MAXIMO]
    cuotas = _de_los_detalles(error.get("details"), detalle)
    if cuotas:
        detalle["cuotas"] = cuotas[:5]
    return detalle


def _de_los_detalles(partes: object, detalle: dict[str, object]) -> list[str]:
    """Recorre los `details` del error: anota en `detalle` cuánto esperar y devuelve las cuotas
    que se pasaron, tapadas y con tope."""
    cuotas: list[str] = []
    for parte in partes if isinstance(partes, list) else []:
        if not isinstance(parte, dict):
            continue
        espera = parte.get("retryDelay")
        if isinstance(espera, str) and _ESPERA.fullmatch(espera):
            detalle["reintentar_en"] = espera
        violaciones = parte.get("violations")
        for violacion in violaciones if isinstance(violaciones, list) else []:
            cuota = violacion.get("quotaId") if isinstance(violacion, dict) else None
            if isinstance(cuota, str):
                cuotas.append(tapar(cuota)[:100])
    return cuotas


class Envio:
    """El transporte de los peldaños: anota cada error de Google (tapado) en
    `errores_de_google.jsonl` antes de dejarlo seguir, con la clave de la petición que falló. La
    espera entre envíos no va aquí sino en `ClienteUnoPorUno` (`separacion`), antes de anotar el
    envío (P3)."""

    def __init__(
        self,
        transporte: Transporte,
        cuerpos: CuerpoDelError,
        errores: Path,
        reloj: Callable[[], float],
    ) -> None:
        self._transporte = transporte
        self._cuerpos = cuerpos
        self._errores = errores
        self._reloj = reloj

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        cuando = self._reloj()
        try:
            return self._transporte(modelo, cuerpo)
        except ErrorDeTransporte as error:
            registro = {
                "clave": self._en_vuelo(),
                "cuando": cuando,
                "codigo": error.codigo,
                "aviso": tapar(str(error))[:_MENSAJE_MAXIMO],
                **detalle_de_google(self._cuerpos.ultimo),
            }
            anexar_linea(self._errores, a_json(registro))
            raise

    def _en_vuelo(self) -> str | None:
        """La clave de la petición que está en vuelo: la del último `enviando` de la carpeta, que
        `ClienteUnoPorUno` anota antes de llamar. Del cuerpo no sale: las tres corridas de un caso
        envían el mismo."""
        salieron = [e for e in _envios(self._errores.parent) if e["evento"] == "enviando"]
        return str(salieron[-1]["clave"]) if salieron else None


def errores_de_google(carpeta: Path) -> list[dict[str, Any]]:
    """Los errores de Google anotados (tapados) en la carpeta de la corrida."""
    return [json.loads(texto) for _, texto in lineas_del_archivo(carpeta / ERRORES)]


#: Los eventos del archivo de envíos que miden a Google con su hora de llegada: la respuesta, la
#: falla (P1) y el 429 (`cupo`, nota de la revisión de #261). El 400 o 403 (`rechazo`, N1) cierra
#: la petición pero no la mide: es un problema de configuración, que detiene la corrida, y al
#: reanudar se reenvía sin contar como tope.
_CON_HORA_DE_LLEGADA: Final = ("respuesta", "falla", "cupo")


def reenviadas_tras_quedar_en_vuelo(carpeta: Path) -> list[str]:
    """Las claves que salieron (`enviando`) y volvieron a salir sin que la vez anterior quedara
    cerrada por una respuesta, una falla, un 429 o un rechazo (B1 de la revisión de #261: un
    Ctrl+C, una ventana cerrada o un corte de luz a mitad de la espera). No se sabe cuánto habría
    tardado Google en esa vez: la medición lo declara como límite."""
    return list(en_vuelo(_envios(carpeta)).reenviadas)


def _envios(carpeta: Path) -> list[dict[str, Any]]:
    """Los eventos del archivo de envíos de la carpeta, en orden."""
    return [json.loads(texto) for _, texto in lineas_del_archivo(carpeta / ENVIOS)]


def latencias_de_google(carpeta: Path) -> dict[str, float]:
    """Lo que tardó Google en cada petición de la carpeta, por clave: `recibida - enviada` del
    evento `respuesta` del archivo de envíos (F10) y, desde P1 de la revisión de plazo-300, también
    de la `falla` (un corte del transporte o un error de Google) y del 429 (`cupo`). Gana el
    último evento de una clave: una falla técnica repetida que respondió se mide por su
    respuesta. Con ellas la
    medición aplica los topes de tiempo del producto (decisión de Eugenio del 2026-12-23: el
    transporte espera 300 s)."""
    latencias: dict[str, float] = {}
    for evento in _envios(carpeta):
        if evento["evento"] in _CON_HORA_DE_LLEGADA and "recibida" in evento:
            latencias[str(evento["clave"])] = float(evento["recibida"]) - float(evento["enviada"])
    return latencias


def fallas_rapidas(carpeta: Path) -> dict[str, tuple[float, ...]]:
    """Las horas en que llegó cada falla técnica de Google de menos de `CORTE_DEL_PRODUCTO`
    segundos, por clave: las que se repiten (decisión de Eugenio del 2026-12-24). La hora es la de
    la falla y no la de su recogida, que puede ser otro día si hubo un corte."""
    fallas: dict[str, tuple[float, ...]] = {}
    for evento in _envios(carpeta):
        if evento["evento"] != "falla" or "recibida" not in evento:
            continue
        recibida = float(evento["recibida"])
        if recibida - float(evento["enviada"]) < CORTE_DEL_PRODUCTO:
            clave = str(evento["clave"])
            fallas[clave] = (*fallas.get(clave, ()), recibida)
    return fallas


def enviadas_desde(carpeta: Path, instante: float) -> int:
    """Cuántas peticiones salieron de esta carpeta en `instante` o después."""
    return sum(
        e["evento"] == "enviando" and float(e["enviada"]) >= instante for e in _envios(carpeta)
    )


def cortadas(latencias: Mapping[str, float]) -> frozenset[str]:
    """Las peticiones que el producto habría cortado: las que tardaron `CORTE_DEL_PRODUCTO`
    segundos o más (decisión del orquestador del 2026-12-24). Cuentan como `fallida` por
    `tope_de_tiempo` y no se repiten, aunque su grabación sea una falla."""
    return frozenset(
        clave for clave, segundos in latencias.items() if segundos >= CORTE_DEL_PRODUCTO
    )


# --- el internet del equipo -----------------------------------------------------------------------

_SEGUNDOS_DE_LA_COMPROBACION: Final = 10


def es_del_equipo(abrir: Abrir) -> Callable[[ErrorDeTransporte, float], bool]:
    """Con qué separa la corrida la falla de Google de un equipo sin internet (M2 de la revisión de
    `3af5d54a..c26fbef1`). Es del equipo la falla rápida que no trajo ningún código HTTP si, además,
    la dirección de Google no contesta. Un código lo dio Google; y la que tardó 90 s o más cuenta
    como fallida, como en el producto, sin preguntar por qué."""

    def decidir(error: ErrorDeTransporte, segundos: float) -> bool:
        return (
            error.codigo is None and segundos < CORTE_DEL_PRODUCTO and not _google_contesta(abrir)
        )

    return decidir


def _google_contesta(abrir: Abrir) -> bool:
    """Si la dirección de Google contesta algo, aunque sea un error HTTP. No lleva la clave ni nada
    de la petición, y no gasta cupo."""
    try:
        abrir(urllib.request.Request(URL_BASE), timeout=_SEGUNDOS_DE_LA_COMPROBACION).close()
    except urllib.error.HTTPError as error:
        error.close()
    except (OSError, ValueError, http.client.HTTPException):
        return False
    return True


# --- el cupo --------------------------------------------------------------------------------------


def hora(instante: float) -> str:
    """El instante como lo lee una persona: «23/01/2027 a las 09:41» (hora del equipo)."""
    return datetime.fromtimestamp(instante).strftime("%d/%m/%Y a las %H:%M")


def cuando_reintentar(
    errores: Sequence[Mapping[str, Any]],
    enviadas: int,
    *,
    maximo_por_vez: int | None = None,
    proxima: float | None = None,
) -> str:
    """Cuándo volver a correr la misma orden: lo que pidió Google con su último 429, o, si no,
    el límite diario (con la hora `proxima` en que vuelve a caber una petición, si se sabe) o el
    máximo por vez."""
    ultimo_429 = next((e for e in reversed(errores) if e.get("codigo") == 429), None)
    if ultimo_429 is not None:
        return _lo_que_pidio_google(ultimo_429)
    if enviadas >= LIMITE_DIARIO:
        cuando = "mañana" if proxima is None else f"desde el {hora(proxima)}"
        return (
            f"En las últimas 24 horas ya salieron {enviadas} peticiones, el límite diario de la "
            f"capa gratuita. Vuelva a correr la misma orden {cuando}."
        )
    if maximo_por_vez is not None:
        return (
            f"Esta vez ya salieron {maximo_por_vez} peticiones, el máximo por vez. Vuelva a "
            "correr la misma orden dentro de 2 minutos."
        )
    return "Vuelva a correr la misma orden dentro de 2 minutos."


def _lo_que_pidio_google(ultimo_429: Mapping[str, Any]) -> str:
    cuotas = " ".join(str(c) for c in ultimo_429.get("cuotas", []))
    if "PerDay" in cuotas:
        return (
            "Google dice que se acabó el cupo del día. Vuelva a correr la misma orden mañana, "
            "después de las 4:00 a. m. (hora de Venezuela)."
        )
    espera = ultimo_429.get("reintentar_en")
    pidio = f" (pidió esperar {espera})" if espera else ""
    return (
        f"Google pidió esperar un minuto{pidio}. Vuelva a correr la misma orden dentro de "
        "2 minutos."
    )


def registro_de_envios(entorno: Mapping[str, str]) -> Path:
    """El registro de las carpetas que enviaron con la clave gratuita (S4): en la carpeta local de
    Windows (`%LOCALAPPDATA%`, fuera de OneDrive), o junto al respaldo de la clave si no hay."""
    local = entorno.get("LOCALAPPDATA")
    base = Path(local) if local else RESPALDO.parent.parent
    return base / "silice-medicion" / f"envios-{GRATIS}.txt"


def envios_de_la_clave(registro: Path, propio: Path, *, anotar: bool = True) -> list[Path]:
    """Los archivos de envíos de las demás carpetas que enviaron con la misma clave: el cupo es de
    la clave, no de la carpeta (S4). Con `anotar`, anota antes en `registro` el `propio` (si no
    estaba)."""
    propio = Path(propio).resolve()
    anotados = [Path(t) for _, t in lineas_del_archivo(registro)]
    if anotar and propio not in anotados:
        registro.parent.mkdir(parents=True, exist_ok=True)
        anexar_linea(registro, str(propio))
    return [a for a in anotados if a != propio]


def enviadas_en_24_horas(archivo: Path, reloj: Callable[[], float]) -> int:
    """Las peticiones que salieron en las últimas 24 horas desde esta carpeta (las cuenta el
    archivo de `ClienteUnoPorUno`)."""
    return ClienteUnoPorUno(_sin_envio, archivo=archivo, reloj=reloj).enviadas_en_24_horas()


def _sin_envio(_modelo: str, _cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
    raise AssertionError("contar lo enviado no envía")
