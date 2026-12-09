"""Arranque y parada de Sílice (RF-98; spec S5 §5.4, §8.1 y §10.1).

`python -m operacion arrancar` prepara las bases, elige la dirección (siempre el bucle local salvo
la IP explícita de la red local), lanza **un solo proceso** hijo (Uvicorn, `api.main:app`, que sirve
la API y la interfaz de React en `/app/`, todo en un solo puerto), espera `GET /salud` y presenta
`/app/`: en la ventana propia de Sílice (`operacion.ventana`, WebView2) o, si el equipo no puede,
si `silice.toml` lo pide o con `--sin-ventana`, en el navegador. Cerrar la ventana de Sílice o la
consola detiene todo; `parar` lo hace desde otro proceso. Una segunda ejecución con Sílice en marcha
trae al frente la ventana que ya está (F5, decisión provisional 3 del 2026-11-06). Nunca importa
FastAPI: solo lo lanza.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from operacion import base_datos, config, primer_arranque, red, registro, ventana

LOOPBACK = "127.0.0.1"
BANDERAS_PYTHON = ("-E", "-s", "-B", "-X", "utf8")
PLAZO_SALUD_S = 60
DIRECCIONES_PROHIBIDAS = frozenset({"", "0.0.0.0", "::"})
RUTA_INTERFAZ = "/app/"
RUTA_SALUD = "/salud"
#: Sin código de instalación porque no se pudo emitir (deuda D-1, tarea 11, A3): sin él no se
#: crea el primer administrador, y antes el fallo solo quedaba en el registro.
AVISO_SIN_CODIGO = (
    "No se pudo preparar el código de instalación. Si todavía no hay un administrador, no podrá "
    "crearlo: revise el registro en {carpeta}."
)


def elegir_direccion(
    ajustes: config.Ajustes, ips_locales: Iterable[str]
) -> tuple[str, tuple[str, ...]]:
    """`127.0.0.1`, o la IP guardada si la red local está encendida y esa IP sigue existiendo."""
    if not ajustes.red_local or ajustes.direccion in DIRECCIONES_PROHIBIDAS:
        return LOOPBACK, ()
    if ajustes.direccion in set(ips_locales):
        return ajustes.direccion, ()
    return LOOPBACK, (
        f"La IP {ajustes.direccion} de la red local ya no existe en este equipo (la red cambió): "
        f"Sílice arranca solo en {LOOPBACK}. Vuelva a activar la red local para elegir otra IP.",
    )


def orden_uvicorn(python: Path, direccion: str, puerto: int) -> list[str]:
    return [
        str(python),
        *BANDERAS_PYTHON,
        "-m",
        "uvicorn",
        "api.main:app",
        "--host",
        direccion,
        "--port",
        str(puerto),
        "--no-access-log",
    ]


def variables_de_similitud(raiz: Path | None = None) -> dict[str, str]:
    """El módulo de similitud (si está instalado) trae su caché del modelo: sin red, nunca."""
    modelo = (raiz or config.RAIZ).parent / "modulos" / "similitud" / "hf"
    variables = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    if modelo.is_dir():
        variables["HF_HOME"] = str(modelo)
    return variables


def entorno_hijos(
    ajustes: config.Ajustes,
    direccion: str,
    entorno: Mapping[str, str] | None = None,
    *,
    base: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """El entorno de Uvicorn: ninguna escritura cae en la carpeta del programa y nada del entorno
    del usuario (`PYTHON*`, `VIRTUAL_ENV`) cambia su comportamiento. Tampoco hereda `WEBVIEW2_*`:
    el puerto de depuración de WebView2 es solo de la ventana en la prueba de humo (diseño §7.2)."""
    origen = os.environ if base is None else base
    env = {
        k: v
        for k, v in origen.items()
        if not k.upper().startswith(("PYTHON", "WEBVIEW2_")) and k.upper() != "VIRTUAL_ENV"
    }
    caso = config.ruta_caso_por_defecto(entorno)
    env.update(
        {
            "SILICE_DATOS": str(config.carpeta_datos(entorno)),
            "SILICE_INSTALACION": str(config.ruta_instalacion(entorno)),
            "SILICE_RESPALDOS": str(config.carpeta_respaldos(entorno)),
            "SILICE_USUARIO": str(config.carpeta_usuario(entorno)),
            "SILICE_CASO": str(caso),
            "APU_BASE": f"sqlite:///{caso.as_posix()}",
            "SILICE_DIRECCION": direccion,
            "SILICE_PRODUCTO": "1" if config.es_producto() else "0",
            **variables_de_similitud(),
        }
    )
    if config.es_producto():
        # SEG-1 (auditoria 2026-10-13): en el producto el acceso con cuentas siempre esta encendido.
        env["SILICE_ACCESO"] = "1"
    env.pop("SILICE_MODO_ENTREGA", None)
    if not ajustes.mostrar_investigacion:
        env["SILICE_MODO_ENTREGA"] = "1"
    return env


@dataclass(frozen=True, slots=True)
class EstadoServidor:
    pids: tuple[int, ...]
    direccion: str
    puerto: int
    inicio: str


def leer_estado(entorno: Mapping[str, str] | None = None) -> EstadoServidor | None:
    try:
        datos = json.loads(config.ruta_estado(entorno).read_text(encoding="utf-8"))
        return EstadoServidor(
            tuple(int(p) for p in datos["pids"]),
            str(datos["direccion"]),
            int(datos["puerto"]),
            str(datos["inicio"]),
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None


def escribir_estado(estado: EstadoServidor, entorno: Mapping[str, str] | None = None) -> None:
    ruta = config.ruta_estado(entorno)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(asdict(estado), indent=2), encoding="utf-8")


def borrar_estado(entorno: Mapping[str, str] | None = None) -> None:
    config.ruta_estado(entorno).unlink(missing_ok=True)


def _url(direccion: str, puerto: int) -> str:
    return f"http://{direccion}:{puerto}"


def _sonda(url: str) -> bool:
    """`GET /salud` de Sílice: 200 y `{"estado": "ok"}` (otro programa en ese puerto no pasa)."""
    try:
        with urllib.request.urlopen(url + RUTA_SALUD, timeout=2) as respuesta:  # noqa: S310
            if respuesta.status != 200:
                return False
            cuerpo = json.loads(respuesta.read(1024).decode("utf-8", errors="replace"))
            return isinstance(cuerpo, dict) and cuerpo.get("estado") == "ok"
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return False


def _puerto_libre(direccion: str, puerto: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as zocalo:
        try:
            zocalo.bind((direccion, puerto))
        except OSError:
            return False
    return True


def _lanzar(orden: list[str], entorno: dict[str, str], cwd: Path) -> subprocess.Popen[str]:
    return subprocess.Popen(  # noqa: S603
        orden,
        cwd=cwd,
        env=entorno,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _matar(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass


def hay_instancia(
    entorno: Mapping[str, str] | None = None, *, sonda: Callable[[str], bool] = _sonda
) -> bool:
    estado = leer_estado(entorno)
    return estado is not None and sonda(_url(estado.direccion, estado.puerto))


def _terminar(procesos: Iterable[Any]) -> None:
    for proceso in procesos:
        if proceso.poll() is None:
            proceso.terminate()
    for proceso in procesos:
        try:
            proceso.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proceso.kill()


def _abrir_con_el_sistema(ruta: Path) -> None:
    """Abre `ruta` con el programa de Windows para su tipo (el Bloc de notas para un `.txt`).
    Solo existe `os.startfile` en Windows; en otro sistema, o si falla, no hace nada: el código
    sigue en la consola y en el archivo. El programa abierto trabaja en la carpeta del archivo: si
    heredara la del lanzador (`{app}/codigo`), abierto impediría borrarla al desinstalar."""
    abrir = getattr(os, "startfile", None)
    if abrir is None:
        return
    try:
        abrir(str(ruta), cwd=str(ruta.parent))
    except OSError:
        pass


def _motivo_del_navegador(
    ajustes: config.Ajustes, sin_ventana: bool, motivo_sin_ventana: Callable[[], str | None]
) -> str | None:
    """`None`: se abre la ventana. Si no, por qué se abre el navegador; `""` (lo pidió la orden
    con `--sin-ventana`) no lleva aviso. El ajuste y la orden mandan sin mirar el equipo."""
    if sin_ventana:
        return ""
    if ajustes.abrir_en == "navegador":
        return "silice.toml pide el navegador ([interfaz] abrir_en)"
    return motivo_sin_ventana()


def _atender_instancia_viva(
    entorno: Mapping[str, str] | None,
    *,
    sonda: Callable[[str], bool],
    salida: Callable[[str], Any],
    abrir: Callable[[str], Any],
    sin_navegador: bool,
    sin_ventana: bool,
    traer_al_frente: Callable[[int], bool],
) -> bool:
    """`True`: ya había una Sílice respondiendo (se la presenta y no se arranca otra). Un registro
    viejo de una instancia que ya no existe se borra y devuelve `False`."""
    estado = leer_estado(entorno)
    if estado is None:
        return False
    url = _url(estado.direccion, estado.puerto)
    if not sonda(url):
        borrar_estado(entorno)
        return False
    salida(f"Sílice ya está en marcha: {url}{RUTA_INTERFAZ}")
    if not sin_navegador:
        # El primer PID es el lanzador vivo, dueño de su ventana (si la abrió).
        if not sin_ventana and estado.pids and traer_al_frente(estado.pids[0]):
            salida("Se trajo al frente la ventana de Sílice que ya estaba abierta.")
        else:
            abrir(url + RUTA_INTERFAZ)
    return True


def _avisos_del_entorno(
    ajustes: config.Ajustes, entorno: Mapping[str, str] | None, tuneles: Callable[[], list[str]]
) -> list[str]:
    avisos = list(ajustes.avisos)
    if red.es_ruta_unc(str(config.carpeta_datos(entorno))):
        avisos.append("La carpeta de datos está en una ruta de red (UNC): SQLite no es fiable ahí.")
    if encontrados := tuneles():
        avisos.append(
            f"Hay un túnel en ejecución ({', '.join(encontrados)}): anula el filtro de IP y la "
            "regla «solo desde este equipo». Ciérrelo o publique Sílice por su cuenta y riesgo."
        )
    return avisos


def _preparar_las_bases(
    entorno: Mapping[str, str] | None, logger: logging.Logger, salida: Callable[[str], Any]
) -> bool:
    try:
        base_datos.preparar_base(
            config.ruta_instalacion(entorno), base_datos.Destino.INSTALACION, entorno=entorno
        )
        base_datos.preparar_base(config.ruta_caso_por_defecto(entorno), entorno=entorno)
    except base_datos.ErrorDeBase as error:
        logger.error("no se pudieron preparar las bases: %s", error)
        salida(f"Sílice no arrancó: {error}")
        return False
    return True


def _presentar_el_codigo(
    entorno: Mapping[str, str] | None,
    avisos: list[str],
    logger: logging.Logger,
    salida: Callable[[str], Any],
    asegurar: Callable[[Mapping[str, str] | None], bool],
    abrir_archivo: Callable[[Path], Any],
) -> None:
    """Emite el código de instalación si hace falta y lo muestra (nunca al registro)."""
    emitido = fallo = False
    try:
        # sin cuentas, sin archivo o con un archivo rancio: emite el código (primer arranque)
        emitido = asegurar(entorno)
    except Exception as error:  # noqa: BLE001 - sin el código se sigue sirviendo el acceso normal
        fallo = True
        logger.error(
            "no se pudo asegurar el código de instalación: %s", type(error).__name__, exc_info=error
        )
    codigo = config.ruta_codigo_instalacion(entorno)
    texto = (primer_arranque.leer_codigo_del_archivo(codigo) or "").strip()
    if fallo and not texto:
        avisos.append(AVISO_SIN_CODIGO.format(carpeta=config.carpeta_registros(entorno)))
    if texto:
        registro.registrar_secreto(texto)  # a la consola, nunca al registro
        salida(f"Código de instalación (un solo uso, para crear el primer administrador): {texto}")
        salida(f"También está en el archivo {codigo}")
        if emitido and config.es_producto():
            abrir_archivo(codigo)  # el acceso directo del instalador deja esta ventana minimizada


def _avisos_de_depuracion(fuentes: Iterable[str], depuracion_permitida: bool) -> list[str]:
    consecuencia = (
        "la ventana de Sílice lo abrirá y cualquier programa de este equipo podría manejarla"
        if depuracion_permitida
        else "por seguridad la ventana de Sílice no se abre (cualquier programa de este "
        "equipo podría manejarla)"
    )
    return [
        f"{fuente[:1].upper()}{fuente[1:]} pide un puerto de depuración: {consecuencia}. "
        "Solo la prueba de humo debe ponerla; si no es esa prueba, quítela."
        for fuente in fuentes
    ]


def _lanzar_procesos(
    ordenes: list[tuple[str, list[str]]],
    env: dict[str, str],
    lanzar: Callable[..., Any],
    logger: logging.Logger,
) -> list[Any]:
    procesos = []
    for nombre, orden in ordenes:
        proceso = lanzar(orden, env, config.RAIZ)
        procesos.append(proceso)
        threading.Thread(
            target=registro.copiar_salida,
            args=(proceso.stdout, logger, logging.INFO, nombre),
            daemon=True,
        ).start()
    return procesos


def _presentar_la_interfaz(
    url_app: str,
    motivo: str | None,
    vivo: Callable[[], bool],
    entorno: Mapping[str, str] | None,
    logger: logging.Logger,
    salida: Callable[[str], Any],
    abrir: Callable[[str], Any],
    abrir_ventana: Callable[..., Any],
) -> bool:
    """Abre la ventana de Sílice (bloquea hasta cerrarla) o, si no puede, el navegador. `True`
    si se presentó en la ventana."""
    if motivo is None:
        salida("Para detener Sílice, cierre la ventana de Sílice (o esta consola).")
        try:
            abrir_ventana(  # bloquea hasta que se cierra
                url_app, vivo, perfil=config.carpeta_perfil_ventana(entorno)
            )
            return True
        except ventana.VentanaNoDisponible as error:
            motivo = str(error)
    if motivo:
        aviso = f"La ventana de Sílice no se abre: {motivo}. Sílice se abre en el navegador."
        logger.warning("%s", aviso)
        salida(f"AVISO: {aviso}")
    salida("Para detener Sílice, cierre esta ventana.")
    abrir(url_app)
    return False


def _ajustes_del_arranque(entorno: Mapping[str, str] | None) -> config.Ajustes:
    ruta_ajustes = config.ruta_ajustes(entorno)
    if not ruta_ajustes.exists():
        config.guardar_ajustes(ruta_ajustes, config.Ajustes())
    return config.cargar_ajustes(ruta_ajustes)


def _esperar_la_salud(
    url: str,
    procesos: list[Any],
    entorno: Mapping[str, str] | None,
    logger: logging.Logger,
    *,
    sonda: Callable[[str], bool],
    reloj: Callable[[], float],
    dormir: Callable[[float], None],
    salida: Callable[[str], Any],
) -> bool:
    """`True` si Uvicorn respondió en el plazo; si no (plazo vencido o un hijo murió) lo dice."""
    limite = reloj() + PLAZO_SALUD_S
    while not sonda(url):
        if reloj() >= limite or any(p.poll() is not None for p in procesos):
            logger.error("Uvicorn no respondió en %s s", PLAZO_SALUD_S)
            salida(
                f"Sílice no respondió en {PLAZO_SALUD_S} s. Mire el registro en "
                f"{config.carpeta_registros(entorno)}."
            )
            return False
        dormir(0.5)
    return True


def _presentar(
    url_app: str,
    ajustes: config.Ajustes,
    vivo: Callable[[], bool],
    entorno: Mapping[str, str] | None,
    logger: logging.Logger,
    salida: Callable[[str], Any],
    *,
    sin_navegador: bool,
    sin_ventana: bool,
    motivo_sin_ventana: Callable[[], str | None],
    hay_depuracion_sin_permiso: bool,
    abrir: Callable[[str], Any],
    abrir_ventana: Callable[..., Any],
) -> bool:
    """`True` si la interfaz se presentó en la ventana de Sílice (y ya se cerró)."""
    if sin_navegador:
        salida("Para detener Sílice, cierre esta ventana.")
        return False
    motivo = _motivo_del_navegador(ajustes, sin_ventana, motivo_sin_ventana)
    if motivo is None and hay_depuracion_sin_permiso:
        motivo = "algo pide a WebView2 un puerto de depuración (vea el aviso anterior)"
    return _presentar_la_interfaz(
        url_app, motivo, vivo, entorno, logger, salida, abrir, abrir_ventana
    )


def arrancar(
    entorno: Mapping[str, str] | None = None,
    *,
    sin_navegador: bool = False,
    lanzar: Callable[..., Any] = _lanzar,
    sonda: Callable[[str], bool] = _sonda,
    abrir: Callable[[str], Any] = webbrowser.open,
    ips: Callable[[], list[str]] = red.ips_del_equipo,
    tuneles: Callable[[], list[str]] = red.tuneles_en_ejecucion,
    puerto_libre: Callable[[str, int], bool] = _puerto_libre,
    dormir: Callable[[float], None] = time.sleep,
    reloj: Callable[[], float] = time.monotonic,
    salida: Callable[[str], Any] = print,
    asegurar: Callable[[Mapping[str, str] | None], bool] = (
        primer_arranque.asegurar_codigo_de_la_instalacion
    ),
    abrir_archivo: Callable[[Path], Any] = _abrir_con_el_sistema,
    sin_ventana: bool = False,
    motivo_sin_ventana: Callable[[], str | None] = ventana.motivo_sin_ventana,
    abrir_ventana: Callable[..., Any] = ventana.abrir,
    traer_al_frente: Callable[[int], bool] = ventana.traer_al_frente,
    fuentes_depuracion: Callable[[Mapping[str, str]], list[str]] = (
        ventana.fuentes_puerto_depuracion
    ),
) -> int:
    if _atender_instancia_viva(
        entorno,
        sonda=sonda,
        salida=salida,
        abrir=abrir,
        sin_navegador=sin_navegador,
        sin_ventana=sin_ventana,
        traer_al_frente=traer_al_frente,
    ):
        return 0
    ajustes = _ajustes_del_arranque(entorno)
    logger = registro.configurar(config.carpeta_registros(entorno), ajustes.nivel_registro)
    avisos = _avisos_del_entorno(ajustes, entorno, tuneles)
    if not _preparar_las_bases(entorno, logger, salida):
        return 1
    _presentar_el_codigo(entorno, avisos, logger, salida, asegurar, abrir_archivo)
    direccion, de_direccion = elegir_direccion(ajustes, ips())
    avisos.extend(de_direccion)
    # La variable y las políticas de WebView2 (HKLM y HKCU) que piden el puerto de depuración.
    # Sin el permiso explícito de la prueba de humo la ventana no se abre (decisión (e)).
    variables = os.environ if entorno is None else entorno
    fuentes = fuentes_depuracion(variables)
    depuracion_permitida = variables.get(ventana.VARIABLE_PERMITIR_DEPURACION) == "1"
    avisos.extend(_avisos_de_depuracion(fuentes, depuracion_permitida))
    for aviso in avisos:
        logger.warning("%s", aviso)
        salida(f"AVISO: {aviso}")
    if not puerto_libre(direccion, ajustes.puerto):
        salida(
            f"El puerto {ajustes.puerto} lo usa otro programa. Cierre ese programa "
            f"o cambie el puerto en {config.ruta_ajustes(entorno)}."
        )
        return 1
    env = entorno_hijos(ajustes, direccion, entorno)
    ordenes = [("uvicorn", orden_uvicorn(Path(sys.executable), direccion, ajustes.puerto))]
    procesos = _lanzar_procesos(ordenes, env, lanzar, logger)
    escribir_estado(
        EstadoServidor(
            (os.getpid(), *(p.pid for p in procesos)),
            direccion,
            ajustes.puerto,
            datetime.now().isoformat(timespec="seconds"),
        ),
        entorno,
    )
    url = _url(direccion, ajustes.puerto)
    try:
        if not _esperar_la_salud(
            url, procesos, entorno, logger, sonda=sonda, reloj=reloj, dormir=dormir, salida=salida
        ):
            return 1
        salida(f"Sílice está en marcha: {url}{RUTA_INTERFAZ}")

        def vivo() -> bool:
            return all(p.poll() is None for p in procesos)

        en_ventana = _presentar(
            url + RUTA_INTERFAZ,
            ajustes,
            vivo,
            entorno,
            logger,
            salida,
            sin_navegador=sin_navegador,
            sin_ventana=sin_ventana,
            motivo_sin_ventana=motivo_sin_ventana,
            hay_depuracion_sin_permiso=bool(fuentes) and not depuracion_permitida,
            abrir=abrir,
            abrir_ventana=abrir_ventana,
        )
        if en_ventana and vivo():
            salida("Se cerró la ventana de Sílice: Sílice se detuvo.")
            return 0
        while vivo():
            dormir(1)
        logger.error("un proceso de Sílice terminó solo")
        salida("Un proceso de Sílice terminó. Mire el registro y vuelva a abrir Sílice.")
    except KeyboardInterrupt:
        salida("Sílice se detuvo.")
    finally:
        _terminar(procesos)
        borrar_estado(entorno)
    return 0


def parar(
    entorno: Mapping[str, str] | None = None,
    *,
    sonda: Callable[[str], bool] = _sonda,
    matar: Callable[[int], Any] = _matar,
    dormir: Callable[[float], None] = time.sleep,
    salida: Callable[[str], Any] = print,
) -> int:
    """Detiene la instancia de `servidor.json`. Solo mata procesos si la instancia **responde**:
    un registro viejo, con PID que otro programa pudo reutilizar, no autoriza a matar nada."""
    estado = leer_estado(entorno)
    if estado is None:
        salida("Sílice no está en marcha.")
        return 0
    url = _url(estado.direccion, estado.puerto)
    if not sonda(url):
        borrar_estado(entorno)
        salida("Sílice no estaba en marcha (se limpió un registro viejo).")
        return 0
    propio = os.getpid()
    for pid in reversed(estado.pids):  # primero los hijos, el lanzador al final
        if pid != propio:
            matar(pid)
    for _ in range(20):
        if not sonda(url):
            break
        dormir(0.5)
    borrar_estado(entorno)
    salida("Sílice se detuvo.")
    return 0
