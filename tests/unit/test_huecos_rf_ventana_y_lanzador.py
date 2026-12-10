"""Huecos de la ronda 3 en `operacion/lanzador.py` y `operacion/ventana.py`: RF-181 (consola
minimizada con el código a la vista y ningún proceso huérfano) y RF-184 (la ventana tiene la misma
CSP que el navegador).

Lo que la prueba humana V5 sigue verificando (y aquí no se prueba, porque necesita Windows con
ventana y el Administrador de tareas): que cerrar la consola de verdad detiene Sílice y que no queda
ningún `python.exe` después. Lo que sí se prueba: (1) el acceso directo del instalador deja la
consola minimizada; (2) la consola imprime el código y el archivo donde está, antes de decir que
Sílice está en marcha; (3) con procesos hijos REALES (un Python que duerme), cerrar la ventana o
Ctrl+C los termina todos y borra el estado; (4) la ventana abre la misma URL que el navegador y el
servidor manda la misma CSP a un WebView2 que a un navegador cualquiera.
"""

from __future__ import annotations

import logging
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api import interfaz
from api.main import app
from operacion import config, lanzador, registro, ventana
from tests.fixtures.claves_api import ANFITRION, CABECERA, IP_LOCAL, crear_clave_de_prueba

RAIZ = Path(__file__).resolve().parents[2]
ISS = RAIZ / "instalador" / "silice.iss"
PARAMETROS = "-E -s -B -X utf8 -m operacion"  # las banderas de aislamiento de los accesos


def _iconos_del_iss() -> list[str]:
    """Las líneas de la sección [Icons] de `silice.iss`, con los atajos `#define` sustituidos como
    los ve Inno Setup (la compilación real la hace la CI)."""
    texto = ISS.read_text(encoding="utf-8-sig")
    atajos = dict(re.findall(r'^#define (\w+) "(.*)"$', texto, re.M))
    for nombre, valor in atajos.items():
        texto = texto.replace("{#" + nombre + "}", valor.replace('""', '"'))
    iconos: list[str] = []
    en_iconos = False
    for linea in texto.splitlines():
        if re.match(r"^\[[A-Za-z]+\]$", linea.strip()):
            en_iconos = linea.strip() == "[Icons]"
        elif en_iconos and linea.strip() and not linea.strip().startswith((";", "#")):
            iconos.append(linea.strip())
    return iconos


URL_DE_LA_INTERFAZ = "http://127.0.0.1:8501/app/"
CODIGO = "ABCD-EFGH-IJKL-MNOP-QRST"


@pytest.fixture(autouse=True)
def _registro_cerrado() -> Iterator[None]:
    yield
    registro.olvidar_secretos()
    logger = logging.getLogger(registro.NOMBRE_LOGGER)
    for manejador in list(logger.handlers):
        logger.removeHandler(manejador)
        manejador.close()


@pytest.fixture(autouse=True)
def _sin_migraciones(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lanzador.base_datos, "preparar_base", lambda ruta, *a, **k: None)


@pytest.fixture
def entorno(tmp_path: Path) -> dict[str, str]:
    return {config.VARIABLE_DATOS: str(tmp_path / "datos"), config.VARIABLE_USUARIO: str(tmp_path)}


def _hijo_real(orden, _entorno, _cwd) -> subprocess.Popen[str]:
    """Un proceso de verdad que no termina solo (hace de Uvicorn).

    Su pausa es el código del hijo, no una espera de la prueba: lo que se prueba es que cerrar la
    ventana o Ctrl+C lo termina, y eso exige un proceso real vivo. Declarado en
    `tests/unit/test_guardia_sin_sleep.py`."""
    return subprocess.Popen(  # noqa: S603 - la orden es la de la prueba
        [sys.executable, "-c", "import time; time.sleep(120)"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _interrumpir(_segundos: float) -> None:
    raise KeyboardInterrupt


class Arranque:
    """`lanzador.arrancar` con todo lo de fuera sustituido salvo los procesos hijos."""

    def __init__(
        self,
        entorno: dict[str, str],
        lanzar: Callable = _hijo_real,
        dormir: Callable[[float], None] = lambda _s: None,
    ) -> None:
        self.entorno = entorno
        self.lanzar = lanzar
        self.dormir = dormir
        self.hijos: list[subprocess.Popen[str]] = []
        self.salida: list[str] = []
        self.ventanas: list[str] = []
        self.navegador: list[str] = []
        self.estado_con_la_ventana_abierta: lanzador.EstadoServidor | None = None
        self.vivos_al_volver: list[int] | None = None

    def _lanzar(self, orden, entorno, cwd):
        hijo = self.lanzar(orden, entorno, cwd)
        self.hijos.append(hijo)
        return hijo

    def correr(self, al_abrir_la_ventana: Callable[[], None] = lambda: None, **extra) -> int:
        def abrir_ventana(url: str, _vivo, *, perfil: Path) -> None:
            self.ventanas.append(url)
            self.estado_con_la_ventana_abierta = lanzador.leer_estado(self.entorno)
            al_abrir_la_ventana()

        try:
            return lanzador.arrancar(
                self.entorno,
                lanzar=self._lanzar,
                sonda=lambda _url: True,
                abrir=self.navegador.append,
                ips=lambda: ["127.0.0.1"],
                tuneles=lambda: [],
                puerto_libre=lambda _d, _p: True,
                dormir=self.dormir,
                reloj=iter(range(0, 1000)).__next__,
                salida=self.salida.append,
                asegurar=extra.pop("asegurar", lambda _e: False),
                abrir_archivo=lambda _ruta: None,
                motivo_sin_ventana=extra.pop("motivo_sin_ventana", lambda: None),
                abrir_ventana=abrir_ventana,
                traer_al_frente=lambda _pid: False,
                fuentes_depuracion=lambda _env: [],
                **extra,
            )
        finally:
            # Lo que `arrancar` dejó vivo al volver, antes de la limpieza de esta prueba.
            self.vivos_al_volver = [h.pid for h in self.hijos if h.poll() is None]
            for hijo in self.hijos:  # que una prueba que falla no deje procesos de verdad
                if hijo.poll() is None:
                    hijo.kill()
                    hijo.wait(timeout=10)
                if hijo.stdout is not None:
                    hijo.stdout.close()


# --- RF-181: consola minimizada ------------------------------------------------------------------


def test_el_acceso_que_arranca_y_el_que_detiene_dejan_la_consola_minimizada() -> None:
    iconos = _iconos_del_iss()
    [arrancar] = [i for i in iconos if i.startswith('Name: "{autoprograms}\\Sílice";')]
    [detener] = [i for i in iconos if i.startswith('Name: "{autoprograms}\\Detener Sílice";')]
    assert f'Parameters: "{PARAMETROS} arrancar"' in arrancar and "runminimized" in arrancar
    assert f'Parameters: "{PARAMETROS} parar"' in detener and "runminimized" in detener


def test_la_consola_dice_el_codigo_y_su_archivo_antes_de_decir_que_silice_esta_en_marcha(
    entorno: dict[str, str],
) -> None:
    ruta = config.ruta_codigo_instalacion(entorno)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(CODIGO + "\n", encoding="utf-8")
    prueba = Arranque(entorno)
    assert prueba.correr() == 0
    esperadas = [
        f"Código de instalación (un solo uso, para crear el primer administrador): {CODIGO}",
        f"También está en el archivo {ruta}",
        f"Sílice está en marcha: {URL_DE_LA_INTERFAZ}",
        "Para detener Sílice, cierre la ventana de Sílice (o esta consola).",
    ]
    posiciones = [prueba.salida.index(linea) for linea in esperadas]
    assert posiciones == sorted(posiciones)


# --- RF-181: ningún proceso huérfano (procesos reales) -------------------------------------------


def test_al_cerrar_la_ventana_el_proceso_hijo_real_termina_y_el_estado_se_borra(
    entorno: dict[str, str],
) -> None:
    prueba = Arranque(entorno)
    assert prueba.correr() == 0
    (hijo,) = prueba.hijos
    assert prueba.vivos_al_volver == []  # ninguno vivo al volver: no queda huérfano
    # El estado dijo, con la ventana abierta, el pid del lanzador y el del hijo real.
    assert prueba.estado_con_la_ventana_abierta is not None
    assert prueba.estado_con_la_ventana_abierta.pids[1:] == (hijo.pid,)
    assert lanzador.leer_estado(entorno) is None
    assert "Se cerró la ventana de Sílice: Sílice se detuvo." in prueba.salida


def test_con_ctrl_c_el_proceso_hijo_real_tambien_termina(entorno: dict[str, str]) -> None:
    def interrumpir() -> None:
        raise KeyboardInterrupt

    prueba = Arranque(entorno)
    assert prueba.correr(interrumpir) == 0
    assert len(prueba.hijos) == 1 and prueba.vivos_al_volver == []
    assert lanzador.leer_estado(entorno) is None
    assert prueba.salida[-1] == "Sílice se detuvo."


def test_sin_ventana_el_ctrl_c_de_la_consola_termina_el_hijo_real(entorno: dict[str, str]) -> None:
    """Con la interfaz en el navegador el arranque espera en la consola a que Sílice termine:
    el Ctrl+C (o cerrar la consola) lo detiene y no deja el proceso vivo."""

    prueba = Arranque(entorno, dormir=_interrumpir)
    assert prueba.correr(sin_ventana=True, motivo_sin_ventana=lambda: "sin ventana") == 0
    assert len(prueba.hijos) == 1 and prueba.vivos_al_volver == []
    assert prueba.navegador == [URL_DE_LA_INTERFAZ]
    assert lanzador.leer_estado(entorno) is None


# --- RF-184: misma página, mismo origen y misma CSP en la ventana y en el navegador --------------

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)
USER_AGENT_WEBVIEW2 = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0"
)
USER_AGENT_FIREFOX = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0"
)


def test_la_ventana_y_el_navegador_abren_la_misma_url(entorno: dict[str, str]) -> None:
    con_ventana = Arranque(entorno)
    assert con_ventana.correr() == 0
    en_navegador = Arranque(entorno, dormir=_interrumpir)  # sin ventana espera hasta el Ctrl+C
    assert en_navegador.correr(sin_ventana=True, motivo_sin_ventana=lambda: "sin ventana") == 0
    assert con_ventana.ventanas == [URL_DE_LA_INTERFAZ]
    assert en_navegador.navegador == [URL_DE_LA_INTERFAZ]


class _Evento:
    def __init__(self) -> None:
        self.puesto = False
        self.manejadores: list = []

    def set(self) -> None:
        self.puesto = True

    def is_set(self) -> bool:
        return self.puesto

    def wait(self, timeout: float | None = None) -> bool:
        return self.puesto

    def __iadd__(self, manejador):
        self.manejadores.append(manejador)
        return self


class _Motor:
    """pywebview de mentira con la forma justa que usa `ventana.abrir`: una ventana que carga y
    se cierra enseguida. Anota con qué se creó y con qué se arrancó."""

    def __init__(self) -> None:
        self.settings: dict = {}
        self.creadas: list[tuple[str, str | None, dict]] = []
        self.arranques: list[dict] = []
        self.ventana = SimpleNamespace(
            events=SimpleNamespace(
                initialized=_Evento(), shown=_Evento(), loaded=_Evento(), closed=_Evento()
            ),
            load_html=lambda *_a: None,
            destroy=lambda: None,
        )

    def create_window(self, title, url=None, **opciones):
        self.creadas.append((title, url, opciones))
        return self.ventana

    def start(self, func=None, *args, **opciones) -> None:
        self.arranques.append(opciones)
        eventos = self.ventana.events
        for manejador in eventos.initialized.manejadores:
            manejador("edgechromium")
        eventos.shown.set()
        eventos.loaded.set()
        eventos.closed.set()
        if func is not None:
            func()


def test_la_ventana_carga_la_url_del_servidor_y_no_pone_html_propio(tmp_path: Path) -> None:
    motor = _Motor()
    ventana.abrir(
        URL_DE_LA_INTERFAZ,
        lambda: True,
        motor=motor,
        perfil=tmp_path / "perfil",
        icono=Path(__file__),
        fijar_identificador=lambda _identificador: None,
    )
    ((_titulo, url, opciones),) = motor.creadas
    assert url == URL_DE_LA_INTERFAZ
    assert "html" not in opciones and "http_server" not in opciones
    assert motor.arranques[0]["http_server"] is False  # sin servidor propio de pywebview


@pytest.fixture
def dist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    carpeta = tmp_path / "dist"
    carpeta.mkdir()
    (carpeta / "index.html").write_text("<!doctype html><title>Sílice</title>", encoding="utf-8")
    monkeypatch.setattr(interfaz, "DIST", carpeta)
    return carpeta


@pytest.mark.parametrize("agente", [USER_AGENT_WEBVIEW2, USER_AGENT_FIREFOX, None])
def test_el_servidor_manda_la_misma_csp_a_webview2_que_a_cualquier_navegador(
    dist: Path, agente: str | None
) -> None:
    cliente = TestClient(
        app,
        base_url=ANFITRION,
        client=IP_LOCAL,
        headers={CABECERA: crear_clave_de_prueba()},
    )
    cabeceras = {} if agente is None else {"User-Agent": agente}
    respuesta = cliente.get("/app/", headers=cabeceras)
    assert respuesta.status_code == 200
    assert respuesta.headers["content-security-policy"] == CSP
