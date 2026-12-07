"""Fixtures compartidas de la suite.

Los datos viven en tests/fixtures/apu_linea_base.py (única copia, principio DRY).

Tres guardias de sesión: la base real intacta, las variables de Sílice del entorno fuera y la
guardia de red única (maestro §6.3, RV-17): ninguna prueba se conecta fuera de 127.0.0.1 y ::1.
"""

import os
import socket
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pytest

from aplicacion import escritor_xlsx
from aplicacion.entorno import ALIAS_ANTERIORES, VARIABLE_CASO, VARIABLE_MODO_ENTREGA
from seguridad import limites
from tests.fixtures import apu_linea_base as linea_base
from tests.fixtures.trozos import VARIABLE_TROZO, leer_trozo

#: La suite corre sin red: Hugging Face lee esta variable al importarse y la guardia de red
#: bloquearia cualquier descarga. El modelo se baja antes, una vez, con
#: `scripts/descargar_modelo.py`.
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

#: Destinos a los que una prueba puede conectarse (maestro §6.3, RV-17): el bucle local.
DESTINOS_PERMITIDOS = frozenset({"127.0.0.1", "::1", "localhost"})

#: Cada conexion bloqueada en la sesion, como `repr` de su direccion. Si una prueba se traga el
#: error, la sesion falla igual al cerrar (`veredicto_de_la_guardia`).
INTENTOS_BLOQUEADOS: list[str] = []


class ConexionSalienteBloqueada(OSError):  # noqa: N818 (nombre fijado por el plan 0.6.0, A3)
    """Una prueba intento conectarse fuera del equipo. Es `OSError`, como la red ausente real."""


def destino_permitido(familia: int, direccion: object) -> bool:
    """True si el destino es el bucle local; las familias que no son IP no salen del equipo."""
    if familia not in (socket.AF_INET, socket.AF_INET6):
        return True
    anfitrion = direccion[0] if isinstance(direccion, tuple) and direccion else direccion
    return str(anfitrion).split("%", 1)[0] in DESTINOS_PERMITIDOS


def veredicto_de_la_guardia(intentos: Sequence[str]) -> str | None:
    """El mensaje de fallo de la sesion si hubo intentos bloqueados; `None` si no hubo ninguno."""
    if not intentos:
        return None
    return (
        f"guardia de red: la suite intento {len(intentos)} conexion(es) fuera del equipo: "
        + ", ".join(intentos[:5])
    )


def _vigilar(original: Callable) -> Callable:
    def conectar(sock: socket.socket, direccion: object):
        if not destino_permitido(sock.family, direccion):
            INTENTOS_BLOQUEADOS.append(repr(direccion))
            raise ConexionSalienteBloqueada(
                f"guardia de red (tests/conftest.py): conexion bloqueada hacia {direccion!r}; "
                "la suite solo admite 127.0.0.1 y ::1 (RV-17)"
            )
        return original(sock, direccion)

    return conectar


#: `pytester` corre sesiones de pytest aparte: con él, `tests/unit/test_salvaguarda.py` observa la
#: salvaguarda en rojo sin tocar la base real.
pytest_plugins = ["pytester"]

#: La base de trabajo del repositorio. Ninguna prueba puede crearla, borrarla ni escribir en ella:
#: el sprint del prototipo dejó `UI-01-TUB` dentro por una prueba de interfaz mal desviada
#: (hallazgo 5 de su bitácora de cierre), y una convención escrita en docstrings no lo impidió.
RUTA_BASE_REAL = Path(__file__).resolve().parents[1] / "data" / "apu.db"

#: La base de la instalacion de desarrollo (S5-1, maestro §4.2): ninguna prueba la crea ni la toca.
RUTA_INSTALACION_REAL = RUTA_BASE_REAL.parent / "instalacion.db"


def huella(ruta: Path) -> tuple[bool, int | None, int | None]:
    """Existencia, `mtime` en nanosegundos y tamaño del archivo.

    El tamaño cubre la escritura que no mueve el `mtime` (una marca restaurada o un sistema de
    archivos de baja resolución).
    """
    if not ruta.exists():
        return (False, None, None)
    estado = ruta.stat()
    return (True, estado.st_mtime_ns, estado.st_size)


def vigilar_base(ruta: Path) -> Iterator[None]:
    """Cuerpo de la salvaguarda: falla si la huella de `ruta` cambió entre la apertura y el cierre.

    Separado de la fixture para que `tests/unit/test_salvaguarda.py` lo ejercite sobre una ruta
    temporal.
    """
    antes = huella(ruta)
    yield
    despues = huella(ruta)
    if despues != antes:
        pytest.fail(
            f"la suite modifico {ruta} (antes {antes}, despues {despues}): alguna prueba "
            "no desvio su base a tmp_path",
            pytrace=False,
        )


@pytest.fixture(scope="session", autouse=True)
def _escritor_de_libros() -> None:
    """AUD-E6: el nucleo describe el libro y este escritor lo guarda; la API lo registra al
    importarse, pero las pruebas del nucleo exportan sin ella."""
    escritor_xlsx.registrar()


@pytest.fixture(scope="session", autouse=True)
def _base_real_intacta():
    """Falla la sesión entera si alguna prueba creó, borró o modificó `data/apu.db`."""
    yield from vigilar_base(RUTA_BASE_REAL)


@pytest.fixture(autouse=True)
def _sin_variables_de_silice_del_entorno(monkeypatch):
    """Una `SILICE_*` (o un `ARENIA_*` viejo) exportada en la terminal no debe desviar la suite."""
    nombres = (VARIABLE_CASO, VARIABLE_MODO_ENTREGA, "ARENIA_CASO", "ARENIA_MODO_ENTREGA")
    for nombre in (*nombres, *ALIAS_ANTERIORES, *ALIAS_ANTERIORES.values()):
        monkeypatch.delenv(nombre, raising=False)


@pytest.fixture(scope="session", autouse=True)
def _instalacion_real_intacta():
    """Falla la sesión si alguna prueba creó o modificó `data/instalacion.db`."""
    yield from vigilar_base(RUTA_INSTALACION_REAL)


@pytest.fixture(autouse=True)
def _datos_de_silice_temporales(monkeypatch, tmp_path_factory):
    """Toda prueba trabaja con carpetas temporales: nada llega a `data/casos/`, `data/respaldos/`,
    `data/instalacion.db`, `data/config/`, `data/registros/` ni `data/estado/` (spec S5 §12)."""
    carpeta = tmp_path_factory.mktemp("silice_datos")
    monkeypatch.setenv("SILICE_DATOS", str(carpeta))
    monkeypatch.setenv("SILICE_USUARIO", str(carpeta))
    monkeypatch.delenv("SILICE_INSTALACION", raising=False)
    monkeypatch.delenv("SILICE_RESPALDOS", raising=False)


#: El `usuario` que el embudo recibe en las pruebas que no lo declaran (RF-83).
USUARIO_DE_PRUEBA = "Prueba <prueba>"

#: Estado de la fixture de abajo: las pruebas marcadas `sin_usuario_por_omision` lo apagan.
_USUARIO_POR_OMISION = {"activo": True}


@pytest.fixture(scope="session", autouse=True)
def _usuario_de_prueba_en_el_embudo() -> Iterator[None]:
    """S3-2 (RF-83): confirmar una versión exige `usuario`. Las pruebas que no son del sellado
    guardan sin declarar uno y el embudo recibe el de prueba. De sesión, y no por prueba, porque
    las fixtures de módulo y de sesión que siembran bases también guardan versiones. La prueba de
    arquitectura vigila que ningún llamador FUERA de `tests/` dependa de este valor."""
    from core.budget import persistencia

    original = persistencia.marcar_por_sellar

    def con_usuario(session, version, usuario, anexos_de=None):
        por_omision = USUARIO_DE_PRUEBA if _USUARIO_POR_OMISION["activo"] else None
        return original(session, version, usuario or por_omision, anexos_de)

    with pytest.MonkeyPatch.context() as parche:
        parche.setattr(persistencia, "marcar_por_sellar", con_usuario)
        yield


@pytest.fixture(autouse=True)
def _acceso_apagado_y_usuario_por_prueba(request, monkeypatch) -> Iterator[None]:
    """S3-1: la interfaz no pide entrar (`SILICE_ACCESO=0`; las pruebas de S3 lo encienden).
    S3-2: `@pytest.mark.sin_usuario_por_omision` apaga el usuario de prueba del embudo."""
    monkeypatch.setenv("SILICE_ACCESO", "0")
    _USUARIO_POR_OMISION["activo"] = (
        request.node.get_closest_marker("sin_usuario_por_omision") is None
    )
    yield
    _USUARIO_POR_OMISION["activo"] = True


@pytest.fixture(autouse=True)
def _limites_vacios() -> Iterator[None]:
    """Los límites por equipo y por ruta (`seguridad.limites`) son del proceso: ninguna prueba
    hereda los fallos ni las escrituras de otra."""
    limites.reiniciar()
    yield
    limites.reiniciar()


@pytest.fixture(scope="session")
def parametros_linea_base():
    return linea_base.PARAMETROS_LINEA_BASE


@pytest.fixture(scope="session")
def apus_linea_base():
    return linea_base.APUS_LINEA_BASE


@pytest.fixture(scope="session")
def presupuesto_auditado():
    return linea_base.PRESUPUESTO_AUDITADO


@pytest.fixture(scope="session")
def curva_auditada():
    return linea_base.CURVA_AUDITADA


@pytest.fixture(scope="session", autouse=True)
def _guardia_de_red() -> Iterator[None]:
    """Guardia de red unica (RV-17): toda la sesion solo conecta con el bucle local."""
    with pytest.MonkeyPatch.context() as parche:
        parche.setattr(socket.socket, "connect", _vigilar(socket.socket.connect))
        parche.setattr(socket.socket, "connect_ex", _vigilar(socket.socket.connect_ex))
        yield
    mensaje = veredicto_de_la_guardia(INTENTOS_BLOQUEADOS)
    if mensaje is not None:
        pytest.fail(mensaje, pytrace=False)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Con `SILICE_TROZO=k/N` (la CI reparte Windows en 4 máquinas) quedan solo las pruebas de ese
    trozo; las demás salen deseleccionadas, no omitidas (`tests/fixtures/trozos.py`)."""
    trozo = leer_trozo(os.environ.get(VARIABLE_TROZO))
    if trozo is None:
        return
    fuera = [item for item in items if not trozo.incluye(item.nodeid)]
    if fuera:
        config.hook.pytest_deselected(items=fuera)
        items[:] = [item for item in items if trozo.incluye(item.nodeid)]
