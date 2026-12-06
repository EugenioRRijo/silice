"""Abrir una base de Sílice: `preparar_base` y la lista de casos (RF-96; spec S5 §6.4 y §6.6).

Un caso se abre **solo** con `preparar_base` (RV-5). Una base nueva nace en `head` por las
revisiones, en un archivo aparte de la misma carpeta que se publica de una vez al terminar
(`publicar_sin_pisar`): quien lee la ruta a la vez (la cartera recorre todas las carpetas) la ve
inexistente o entera, nunca a medio migrar, y dos peticiones a la vez la crean una sola vez (la
segunda espera el cerrojo y la encuentra al día). Una base anterior (sin `alembic_version`: la
0.5.0 o una de desarrollo creada con `create_all`) o con una revisión vieja se **respalda** (juego
con ficha, `operacion.respaldo`), se migra sobre una **copia de trabajo** y, solo si llega entera a
`head`, se devuelve a su archivo con la API de respaldo de `sqlite3`, que es transaccional: si algo
falla antes, el archivo original no se tocó (su SHA-256 es el de antes). Una base de una versión
más nueva, ilegible, bloqueada o no adoptable se rechaza con un mensaje que dice qué hacer, sin
modificarla.

Dos destinos (DA-S5-7): la base de cada caso y la de la instalación, cada una con su entorno en
`migraciones/<destino>/` y su `alembic_version`. Sin `alembic.ini`: la configuración se arma aquí.

Los casos viven en `<datos>/casos/` y se eligen de `listar_casos`; un nombre que llega del usuario
pasa por `resolver_caso` (`resolve` + `is_relative_to`): se rechazan rutas UNC, absolutas, con `..`
o con carpetas antes de tocar el disco. `SILICE_CASO` y `APU_BASE` son configuración de quien
arranca (el lanzador, las pruebas), no entrada del usuario: se preparan sin pasar por la lista.

Cada caso lleva su identidad dentro (`caso_identidad`, R7 y H11): `identidad_de` la lee y
`renovar_identidad` le da una nueva a todo archivo que entra a la carpeta como caso nuevo (subir o
adoptar); mover, renombrar o restaurar la conservan.
"""

from __future__ import annotations

import functools
import os
import re
import secrets
import shutil
import sqlite3
import threading
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath, PureWindowsPath

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import URL, Engine, create_engine
from sqlalchemy.pool import NullPool

import migraciones
from migraciones.comun import TABLA_VERSION, BaseNoAdoptable, ErrorDeBase
from operacion import config, respaldo
from operacion.respaldo import RespaldoFallido, Restauracion
from seguridad.membresia import caso_identidad
from seguridad.modelo import PATRON_IDENTIFICADOR_CASO, nuevo_identificador_caso

CARPETA_MIGRACIONES = Path(migraciones.__file__).resolve().parent

__all__ = ["BaseNoAdoptable", "ErrorDeBase", "RespaldoFallido", "Restauracion"]


class Destino(StrEnum):
    CASO = "caso"
    INSTALACION = "instalacion"


class MigracionFallida(ErrorDeBase):  # noqa: N818
    """Una revisión falló o dejó la base inconsistente; la base original no se modificó."""


def _configuracion(destino: Destino) -> Config:
    configuracion = Config()
    ubicacion = str(CARPETA_MIGRACIONES / destino.value).replace("%", "%%")
    configuracion.set_main_option("script_location", ubicacion)
    configuracion.set_main_option("path_separator", "os")
    configuracion.set_main_option("version_path_separator", "os")
    return configuracion


@functools.cache
def _guion(destino: Destino) -> ScriptDirectory:
    return ScriptDirectory.from_config(_configuracion(destino))


def revision_head(destino: Destino) -> str | None:
    """La última revisión del destino; `None` mientras no tenga ninguna (la instalación hoy)."""
    return _guion(destino).get_current_head()


def tablas_conocidas_del_caso() -> frozenset[str]:
    """Las tablas que este Sílice conoce en una carpeta de trabajo (las de sus `MetaData` más la de
    versión de Alembic). `aplicacion` la pide aquí y no importa `migraciones` (S5 §5.2)."""
    from migraciones.metadatos import METADATAS_CASO  # diferido: arrastra todos los modelos

    return frozenset(t for metadata in METADATAS_CASO for t in metadata.tables) | {TABLA_VERSION}


def revisiones_conocidas(destino: Destino) -> frozenset[str]:
    return frozenset(script.revision for script in _guion(destino).walk_revisions())


def revisiones_en_orden(destino: Destino) -> list[str]:
    """De la base a `head`."""
    return list(reversed([script.revision for script in _guion(destino).walk_revisions()]))


def motor_de_migracion(ruta: Path) -> Engine:
    """Motor SIN `PRAGMA foreign_keys`: el modo batch de Alembic recrea tablas y, con las claves
    activas, borrar la tabla vieja dispararía las foráneas. Se comprueban al terminar."""
    return create_engine(URL.create("sqlite", database=str(ruta)))


def aplicar_revisiones(ruta: Path, destino: Destino, objetivo: str = "head") -> None:
    """`upgrade` hasta `objetivo` y, después, `foreign_key_check` e `integrity_check`."""
    motor = motor_de_migracion(ruta)
    try:
        with motor.begin() as conexion:
            configuracion = _configuracion(destino)
            configuracion.attributes["connection"] = conexion
            command.upgrade(configuracion, objetivo)
        with motor.connect() as conexion:
            rotas = conexion.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            integridad = [str(f[0]) for f in conexion.exec_driver_sql("PRAGMA integrity_check")]
    finally:
        motor.dispose()
    if rotas:
        raise MigracionFallida(
            f"Tras migrar {ruta.name} quedaron {len(rotas)} filas con claves foráneas rotas."
        )
    if integridad != ["ok"]:
        raise MigracionFallida(
            f"Tras migrar {ruta.name}, integrity_check: {'; '.join(integridad[:5])}."
        )


def deshacer_revisiones(ruta: Path, destino: Destino, objetivo: str = "base") -> None:
    """`downgrade` (DA-S5-6): existe y se prueba en la CI; nunca se ofrece al usuario."""
    motor = motor_de_migracion(ruta)
    try:
        with motor.begin() as conexion:
            configuracion = _configuracion(destino)
            configuracion.attributes["connection"] = conexion
            command.downgrade(configuracion, objetivo)
    finally:
        motor.dispose()


SUFIJO_TRABAJO = ".migrando"
#: El archivo donde nace una base nueva: `<nombre>.<azar>.naciendo`, en su misma carpeta (el
#: renombrado es atómico solo dentro de un volumen) y sin `.db` al final, así que `listar_casos` no
#: lo ve. Lo que deja SQLite a su lado lleva el mismo nombre más `-journal`, `-wal` o `-shm`.
SUFIJO_NACIMIENTO = ".naciendo"
AUXILIARES_SQLITE = ("-journal", "-wal", "-shm")
EXTENSION = ".db"
LARGO_MAXIMO_NOMBRE = 80
CABECERA_SQLITE = b"SQLite format 3\x00"
MENSAJE_MAS_NUEVA = (
    "Esta base ({nombre}) es de una versión más nueva de Sílice (revisión {revision}). Instale esa "
    "versión o restaure el respaldo previo; no se modificó."
)
_RESERVADOS_WINDOWS = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{n}" for n in range(1, 10)),
        *(f"LPT{n}" for n in range(1, 10)),
        # los superíndices, que Windows también reserva (diseño de la bienvenida §16 9.2)
        *(f"{prefijo}{n}" for prefijo in ("COM", "LPT") for n in "¹²³"),
    }
)
_NO_PERMITIDO = re.compile(r"[^\w\- .]")  # `\w` es Unicode: conserva tildes y ñ


class RutaDeCasoRechazada(ErrorDeBase):  # noqa: N818
    """El nombre o la ruta de un caso sale de la carpeta de casos; se rechaza sin tocar el disco."""


class CasoYaExiste(RutaDeCasoRechazada):
    """Ya hay un caso con ese nombre (sin distinguir mayúsculas): la API responde 409, no 422."""


class BaseIlegible(ErrorDeBase):  # noqa: N818
    """El archivo no es una base SQLite legible (o es una carpeta)."""


class BaseBloqueada(ErrorDeBase):  # noqa: N818
    """Otro proceso tiene la base bloqueada o la cambió durante la migración; no se modificó."""


class BaseMasNueva(ErrorDeBase):  # noqa: N818
    """La base tiene una revisión que este código no conoce (bajó de versión, §6.4 3d)."""


@dataclass(frozen=True, slots=True)
class EstadoBase:
    """Lo que se lee de una base sin escribir nada."""

    existe: bool
    tablas: frozenset[str] = frozenset()
    revision: str | None = None

    @property
    def sin_datos(self) -> bool:
        return not (self.tablas - {respaldo.TABLA_VERSION})


@dataclass(frozen=True, slots=True)
class ResultadoPreparacion:
    ruta: Path
    destino: Destino
    revision_origen: str | None  # `None`: base sin `alembic_version` (adoptada) o nueva
    revision_destino: str | None  # `head` del destino; `None` mientras no tenga revisiones
    juego: Path | None  # el juego de respaldo previo, si hubo que migrar una base con datos
    nueva: bool  # la base no existía o no tenía tablas


def _es_bloqueo(error: sqlite3.Error) -> bool:
    texto = str(error).lower()
    return "locked" in texto or "busy" in texto


def _leer_solo_lectura[T](ruta: Path, leer: Callable[[sqlite3.Connection], T]) -> T:
    """`leer` sobre una conexión de solo lectura a `ruta`, que existe: nunca crea ni escribe. Una
    carpeta o un error de SQLite salen como `BaseIlegible` o `BaseBloqueada`."""
    if ruta.is_dir():
        raise BaseIlegible(f"{ruta} es una carpeta, no una base de Sílice.")
    try:
        with closing(respaldo.abrir_solo_lectura(ruta)) as conexion:
            return leer(conexion)
    except sqlite3.OperationalError as error:
        if _es_bloqueo(error):
            raise BaseBloqueada(
                f"La base {ruta.name} está bloqueada por otro programa ({error}). Ciérrelo y "
                "vuelva a intentarlo; no se modificó."
            ) from error
        raise BaseIlegible(
            f"{ruta.name} no es una base de Sílice legible ({error}). Restaure un respaldo o elija "
            "otro caso."
        ) from error
    except sqlite3.DatabaseError as error:
        raise BaseIlegible(
            f"{ruta.name} no es una base de Sílice legible ({error}). Restaure un respaldo o elija "
            "otro caso."
        ) from error


def _tablas_y_revision(conexion: sqlite3.Connection) -> tuple[frozenset[str], str | None]:
    return frozenset(respaldo.tablas_de(conexion)), respaldo.revision_de(conexion)


def leer_estado(ruta: Path) -> EstadoBase:
    """Existencia, tablas y revisión, con una conexión de solo lectura: nunca crea ni escribe."""
    ruta = Path(ruta)
    if not ruta.exists():
        return EstadoBase(existe=False)
    tablas, revision = _leer_solo_lectura(ruta, _tablas_y_revision)
    return EstadoBase(existe=True, tablas=tablas, revision=revision)


# --- la identidad de un caso (R7, H11; spec de membresía §5) --------------------------------------


def _filas_de_identidad(conexion: sqlite3.Connection) -> list[tuple[object, object]]:
    """Hasta dos filas `(id, identificador)` de la identidad (bastan para ver si sobra una);
    ninguna si la tabla no existe."""
    if caso_identidad.name not in respaldo.tablas_de(conexion):
        return []
    consulta = f"SELECT id, identificador FROM {caso_identidad.name} LIMIT 2"
    return conexion.execute(consulta).fetchall()


def identidad_de(ruta: Path) -> str | None:
    """La identidad del caso `ruta` (la fila `id` = 1 de `caso_identidad`), en solo lectura como
    `leer_estado` y sin caché: restaurar un respaldo puede cambiar el archivo detrás de una ruta.
    `None` si el archivo no existe, no tiene la tabla o la tabla está vacía: un caso sin identidad
    no tiene miembros y está abierto. `BaseIlegible` (falla cerrada, R7, H11) si hay más de una
    fila, si la única no es la `id` = 1 o si su valor no tiene la forma: un archivo así solo sale
    a mano, sin los `CHECK`, y no debe quedar abierto como si no tuviera identidad."""
    ruta = Path(ruta)
    if not ruta.exists():
        return None
    filas = _leer_solo_lectura(ruta, _filas_de_identidad)
    if not filas:
        return None
    if len(filas) > 1:
        raise BaseIlegible(
            f"{ruta.name} tiene más de una identidad de caso. Restaure un respaldo o elija otro "
            "caso."
        )
    [(uno, valor)] = filas
    if uno != 1 or not isinstance(valor, str) or not PATRON_IDENTIFICADOR_CASO.fullmatch(valor):
        raise BaseIlegible(
            f"{ruta.name} tiene una identidad de caso mal formada. Restaure un respaldo o elija "
            "otro caso."
        )
    return valor


def renovar_identidad(ruta: Path) -> str:
    """Da al caso `ruta`, ya en `head`, una identidad nueva y la devuelve: «un archivo que entra a
    `casos/` como caso nuevo recibe una identidad nueva». En una transacción borra toda fila de
    `caso_identidad` e inserta `(1, <nueva>)`, así que deja una sola aunque el archivo traiga otras
    (uno subido que ya declara `head` no se migra ni se revisa). Sin la tabla, o ante cualquier
    error de SQLite, `MigracionFallida`."""
    nueva = nuevo_identificador_caso()
    tabla = caso_identidad.name
    try:
        with closing(sqlite3.connect(ruta)) as conexion, conexion:
            conexion.execute(f"DELETE FROM {tabla}")
            conexion.execute(f"INSERT INTO {tabla} (id, identificador) VALUES (1, ?)", (nueva,))
    except sqlite3.Error as error:
        raise MigracionFallida(
            f"No se pudo dar una identidad nueva a {ruta.name}: {error}."
        ) from error
    return nueva


def _heads() -> dict[str, str | None]:
    return {destino.value: revision_head(destino) for destino in Destino}


def _clasificar(ruta: Path, destino: Destino) -> tuple[str, EstadoBase]:
    """«al_dia», «nueva» o «pendiente»; `BaseMasNueva` si la revisión es desconocida y
    `BaseNoAdoptable` si trae una revisión pero ninguna tabla de datos: no es nueva (Alembic
    seguiría desde esa revisión y la dejaría a medias) ni está al día."""
    estado = leer_estado(ruta)
    if (
        estado.revision is not None
        and estado.sin_datos
        and estado.revision in revisiones_conocidas(destino)
    ):
        raise BaseNoAdoptable([f"trae la revisión {estado.revision} pero está sin tablas de datos"])
    if estado.existe and respaldo.TABLA_VERSION in estado.tablas:
        if estado.revision == revision_head(destino):
            return "al_dia", estado
    if estado.revision is not None and estado.revision not in revisiones_conocidas(destino):
        raise BaseMasNueva(MENSAJE_MAS_NUEVA.format(nombre=ruta.name, revision=estado.revision))
    if not estado.existe or estado.sin_datos:
        return "nueva", estado
    return "pendiente", estado


#: Una base nueva se crea de a una por proceso: quien llega segundo espera y vuelve a mirar.
_naciendo = threading.Lock()


def _todo_en_el_archivo(ruta: Path) -> None:
    """Pasa la base cerrada `ruta` al diario DELETE: todo lo escrito queda en el archivo principal
    (ni `-wal` ni `-shm` que pierda un renombrado). Los motores de Sílice vuelven a WAL al
    conectarse."""
    with closing(sqlite3.connect(ruta)) as conexion:
        conexion.execute("PRAGMA journal_mode = DELETE").fetchall()


def publicar_sin_pisar(origen: Path, destino: Path) -> None:
    """Lleva la base `origen` (cerrada) a `destino` de una vez, sin pisar nada: `FileExistsError`
    si `destino` ya existe, y entonces `origen` queda donde estaba. Antes deja todo en el archivo
    principal (`_todo_en_el_archivo`). En Windows `os.rename` falla si el destino existe; en POSIX
    pisaría, así que se enlaza (falla igual) y se quita el origen."""
    _todo_en_el_archivo(origen)
    if os.name == "nt":
        os.rename(origen, destino)
        return
    try:
        os.link(origen, destino)
    except FileExistsError:
        raise
    except OSError:  # un volumen sin enlaces duros (FAT, algunas unidades de red)
        if destino.exists():
            raise FileExistsError(destino) from None
        os.rename(origen, destino)
        return
    origen.unlink()


def _quitar_con_auxiliares(ruta: Path) -> None:
    for resto in (ruta, *(ruta.with_name(ruta.name + s) for s in AUXILIARES_SQLITE)):
        try:
            resto.unlink(missing_ok=True)
        except OSError:
            pass  # Windows: aún abierto; lo nombra `SUFIJO_NACIMIENTO` y no se lista


def _crear(ruta: Path, destino: Destino) -> None:
    """Migra a `head` un archivo nuevo junto a `ruta` y lo publica en `ruta` al terminar. Si
    `ruta` existe (vacía o sin tablas: `_clasificar` ya lo dijo, con el cerrojo tomado) se
    reemplaza; si otro proceso la publicó entre tanto, gana el primero y la nuestra se descarta.
    Un fallo no deja nada: ni `ruta` ni el archivo de trabajo."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    trabajo = ruta.with_name(f"{ruta.name}.{secrets.token_hex(8)}{SUFIJO_NACIMIENTO}")
    try:
        aplicar_revisiones(trabajo, destino)  # dispone su motor: el archivo queda cerrado
        if ruta.exists():
            _todo_en_el_archivo(trabajo)
            os.replace(trabajo, ruta)  # vacía o sin tablas: no hay nada que perder
        else:
            try:
                publicar_sin_pisar(trabajo, ruta)
            except FileExistsError:
                pass  # otro proceso la creó a la vez: el primero gana
    except ErrorDeBase:
        raise
    except Exception as error:  # una revisión puede lanzar cualquier cosa
        raise MigracionFallida(f"No se pudo crear {ruta.name}: {error}.") from error
    finally:
        _quitar_con_auxiliares(trabajo)


def _clasificar_y_crear(ruta: Path, destino: Destino) -> tuple[str, EstadoBase]:
    """`_clasificar`; si la base es nueva, la crea con el cerrojo tomado tras volver a mirar
    (otra petición pudo crearla mientras esperaba) y devuelve «creada»."""
    clase, estado = _clasificar(ruta, destino)
    if clase != "nueva":
        return clase, estado
    with _naciendo:
        clase, estado = _clasificar(ruta, destino)
        if clase != "nueva":
            return clase, estado
        _crear(ruta, destino)
        return "creada", estado


def _devolver(
    bases: Sequence[tuple[Path, Destino]],
    trabajos: Mapping[Path, Path],
    huellas: Mapping[Path, str],
    juego: Path,
) -> None:
    """Devuelve cada copia migrada a su archivo; si una no se puede, repone las ya devueltas."""
    devueltas: list[tuple[Path, Destino]] = []
    for ruta, destino in bases:
        try:
            if respaldo.huella(ruta) != huellas[ruta]:
                raise BaseBloqueada(
                    f"La base {ruta.name} cambió mientras se migraba (¿otra ventana de Sílice la "
                    "usa?). No se modificó: vuelva a abrirla."
                )
            respaldo.copiar_sqlite(trabajos[ruta], ruta)
        except (BaseBloqueada, OSError, sqlite3.Error) as error:
            for ya, su_destino in devueltas:
                respaldo.copiar_sqlite(respaldo.ruta_en_juego(juego, ya, su_destino.value), ya)
            if isinstance(error, BaseBloqueada):
                raise
            raise BaseBloqueada(
                f"No se pudo escribir {ruta.name} ({error}): otro programa la tiene abierta. No se "
                f"modificó; el respaldo previo está en {juego}."
            ) from error
        devueltas.append((ruta, destino))


def _migrar(
    bases: Sequence[tuple[Path, Destino]],
    entorno: Mapping[str, str] | None,
    motivo: str = respaldo.MOTIVO_MIGRACION,
) -> Path:
    """Un juego para todas; cada una se migra en su copia de trabajo y se devuelve solo si todas
    llegaron a `head`. Un fallo antes de devolver deja los originales intactos (RF-96 c)."""
    huellas = {ruta: respaldo.huella(ruta) for ruta, _ in bases}
    ruta_instalacion = next(
        (ruta for ruta, destino in bases if destino is Destino.INSTALACION),
        config.ruta_instalacion(entorno),
    )
    juego = respaldo.respaldar(
        [ruta for ruta, destino in bases if destino is Destino.CASO],
        motivo,
        ruta_instalacion=ruta_instalacion,
        carpeta_respaldos=config.carpeta_respaldos(entorno),
        heads=_heads(),
    )
    trabajos: dict[Path, Path] = {}
    try:
        for ruta, destino in bases:
            trabajo = ruta.with_name(ruta.name + SUFIJO_TRABAJO)
            trabajo.unlink(missing_ok=True)
            shutil.copyfile(respaldo.ruta_en_juego(juego, ruta, destino.value), trabajo)
            trabajos[ruta] = trabajo
            try:
                aplicar_revisiones(trabajo, destino)
            except ErrorDeBase:
                raise
            except Exception as error:  # una revisión puede lanzar cualquier cosa
                raise MigracionFallida(
                    f"La migración de {ruta.name} falló ({type(error).__name__}: {error}). La base "
                    f"no se modificó; el respaldo previo está en {juego}."
                ) from error
        _devolver(bases, trabajos, huellas, juego)
    finally:
        for trabajo in trabajos.values():
            trabajo.unlink(missing_ok=True)
    conservar = (
        respaldo.CONSERVAR_SUBIDAS
        if motivo == respaldo.MOTIVO_SUBIDA
        else respaldo.CONSERVAR_MIGRACIONES
    )
    respaldo.podar_juegos(config.carpeta_respaldos(entorno), conservar, motivo=motivo)
    return juego


def preparar_base(
    ruta: Path,
    destino: Destino = Destino.CASO,
    *,
    entorno: Mapping[str, str] | None = None,
    motivo: str = respaldo.MOTIVO_MIGRACION,
) -> ResultadoPreparacion:
    """El único camino para abrir una base (RV-5): al día, la deja; nueva, la crea en `head`;
    anterior, la respalda y la migra (spec S5 §6.4). Idempotente. `motivo` rotula el juego de
    respaldo (las subidas usan `MOTIVO_SUBIDA` para no desplazar al de la migración real)."""
    ruta = Path(ruta)
    clase, estado = _clasificar_y_crear(ruta, destino)
    head = revision_head(destino)
    if clase == "al_dia":
        return ResultadoPreparacion(ruta, destino, estado.revision, head, None, False)
    if clase == "creada":
        return ResultadoPreparacion(ruta, destino, None, head, None, True)
    juego = _migrar([(ruta, destino)], entorno, motivo)
    return ResultadoPreparacion(ruta, destino, estado.revision, head, juego, False)


def migrar_todo(entorno: Mapping[str, str] | None = None) -> list[ResultadoPreparacion]:
    """La instalación y todos los casos de la carpeta a `head`, con un solo juego (spec S5 §5.4)."""
    candidatos = [(config.ruta_instalacion(entorno), Destino.INSTALACION)]
    candidatos += [(caso, Destino.CASO) for caso in listar_casos(entorno=entorno)]
    resultados: list[ResultadoPreparacion] = []
    pendientes: list[tuple[Path, Destino, str | None]] = []
    for ruta, destino in candidatos:
        clase, estado = _clasificar_y_crear(ruta, destino)
        head = revision_head(destino)
        if clase == "al_dia":
            resultados.append(
                ResultadoPreparacion(ruta, destino, estado.revision, head, None, False)
            )
        elif clase == "creada":
            resultados.append(ResultadoPreparacion(ruta, destino, None, head, None, True))
        else:
            pendientes.append((ruta, destino, estado.revision))
    if pendientes:
        juego = _migrar([(ruta, destino) for ruta, destino, _ in pendientes], entorno)
        resultados += [
            ResultadoPreparacion(ruta, destino, origen, revision_head(destino), juego, False)
            for ruta, destino, origen in pendientes
        ]
    return resultados


def respaldar_todo(entorno: Mapping[str, str] | None = None) -> Path:
    """Juego manual de la instalación y de todos los casos (no se poda nunca)."""
    return respaldo.respaldar(
        listar_casos(entorno=entorno),
        respaldo.MOTIVO_MANUAL,
        ruta_instalacion=config.ruta_instalacion(entorno),
        carpeta_respaldos=config.carpeta_respaldos(entorno),
        heads=_heads(),
    )


def restaurar_juego(
    juego: Path, *, solo_caso: str | None = None, entorno: Mapping[str, str] | None = None
) -> Restauracion:
    return respaldo.restaurar(
        Path(juego),
        ruta_instalacion=config.ruta_instalacion(entorno),
        carpeta_casos=config.carpeta_casos(entorno),
        carpeta_datos=config.carpeta_datos(entorno),
        carpeta_respaldos=config.carpeta_respaldos(entorno),
        heads=_heads(),
        conocidas={destino.value: revisiones_conocidas(destino) for destino in Destino},
        solo_caso=solo_caso,
    )


def motor_solo_lectura(ruta: Path) -> Engine:
    """Motor que no puede escribir (URI `mode=ro`): leer el estado no emite DDL ni crea nada."""
    uri = respaldo.uri_solo_lectura(Path(ruta))
    return create_engine(
        "sqlite://",
        creator=lambda: sqlite3.connect(uri, uri=True, check_same_thread=False),
        poolclass=NullPool,
    )


# --- casos en la carpeta de datos (spec S5 §6.6) --------------------------------------------------


def _carpeta(carpeta: Path | None, entorno: Mapping[str, str] | None) -> Path:
    return config.carpeta_casos(entorno) if carpeta is None else Path(carpeta)


def _es_reservado(nombre: str) -> bool:
    return PureWindowsPath(nombre).name.split(".")[0].strip().upper() in _RESERVADOS_WINDOWS


def _validar_forma(texto: str) -> None:
    """Rechaza UNC, absolutas, `..`, carpetas, `:` (unidad o flujo alterno de NTFS) y nombres
    reservados de Windows, sin resolver nada en el disco."""
    if not texto:
        raise RutaDeCasoRechazada("Elija un caso: el nombre no puede quedar vacío.")
    if texto.startswith(("\\\\", "//")):
        raise RutaDeCasoRechazada(f"«{texto}» es una ruta de red (UNC): elija un caso de la lista.")
    ventanas, posix = PureWindowsPath(texto), PurePosixPath(texto)
    if ventanas.drive or ventanas.root or posix.is_absolute():
        raise RutaDeCasoRechazada(f"«{texto}» es una ruta absoluta: elija un caso de la lista.")
    if ".." in ventanas.parts or ".." in posix.parts:
        raise RutaDeCasoRechazada(f"«{texto}» sale de la carpeta de casos (..).")
    if len(ventanas.parts) != 1 or len(posix.parts) != 1:
        raise RutaDeCasoRechazada(f"«{texto}» lleva carpetas: escriba solo el nombre del caso.")
    if ":" in texto:
        raise RutaDeCasoRechazada(f"«{texto}» no puede llevar «:».")
    if _es_reservado(texto):
        raise RutaDeCasoRechazada(f"«{texto}» es un nombre reservado de Windows: elija otro.")


def listar_casos(
    carpeta: Path | None = None, *, entorno: Mapping[str, str] | None = None
) -> list[Path]:
    """Los `.db` de la carpeta de casos, por nombre; vacía (y sin crearla) si no existe."""
    carpeta = _carpeta(carpeta, entorno)
    if not carpeta.is_dir():
        return []
    return sorted(
        (ruta for ruta in carpeta.iterdir() if ruta.is_file() and ruta.suffix.lower() == EXTENSION),
        key=lambda ruta: ruta.name.casefold(),
    )


def nombre_pedido(nombre: str) -> str:
    """El nombre de archivo del caso `nombre` tal como lo pidió la persona: sin espacios a los
    lados y con `.db` si no lo trae. No toca el disco: en Windows, `resolve` daría las mayúsculas
    reales de un archivo que existe, y un mensaje con ellas diría que existe (R7, H11)."""
    texto = nombre.strip()
    return texto if texto.lower().endswith(EXTENSION) else texto + EXTENSION


def resolver_caso(
    nombre: str, carpeta: Path | None = None, *, entorno: Mapping[str, str] | None = None
) -> Path:
    """La ruta del caso `nombre` dentro de la carpeta de casos (`resolve` + `is_relative_to`).
    `RutaDeCasoRechazada` antes de tocar el disco si sale de ella."""
    _validar_forma(nombre.strip())
    base = _carpeta(carpeta, entorno).resolve()
    ruta = (base / nombre_pedido(nombre)).resolve()
    if not ruta.is_relative_to(base) or ruta.parent != base:
        raise RutaDeCasoRechazada(f"«{nombre.strip()}» queda fuera de la carpeta de casos.")
    return ruta


def sanear_nombre(nombre: str) -> str:
    """Nombre de archivo seguro para un caso nuevo o subido: solo la última parte, sin caracteres
    raros (conserva tildes y ñ), con `.db`. `RutaDeCasoRechazada` si queda vacío o reservado."""
    ultimo = unicodedata.normalize("NFC", PureWindowsPath(nombre.replace("/", "\\")).name)
    if ultimo.lower().endswith(EXTENSION):
        ultimo = ultimo[: -len(EXTENSION)]
    limpio = _NO_PERMITIDO.sub("_", ultimo).strip(" .")[:LARGO_MAXIMO_NOMBRE].strip(" .")
    if not limpio or _es_reservado(limpio):
        raise RutaDeCasoRechazada(
            f"«{nombre}» no sirve como nombre de caso: use letras, números, espacios, guiones "
            "o puntos."
        )
    return limpio + EXTENSION


def crear_caso(
    nombre: str, carpeta: Path | None = None, *, entorno: Mapping[str, str] | None = None
) -> ResultadoPreparacion:
    _validar_forma(nombre.strip())
    ruta = resolver_caso(sanear_nombre(nombre), carpeta, entorno=entorno)
    if ruta.exists():
        raise CasoYaExiste(
            f"Ya existe el caso {ruta.name}: ábralo de la lista o elija otro nombre."
        )
    return preparar_base(ruta, entorno=entorno)


def subir_caso(
    nombre_original: str,
    contenido: bytes,
    carpeta: Path | None = None,
    *,
    entorno: Mapping[str, str] | None = None,
) -> ResultadoPreparacion:
    """Copia un `.db` subido a la carpeta de casos con nombre saneado, lo prepara y le da una
    identidad nueva, aunque traiga otra (`renovar_identidad`); si algo de eso falla, no queda en la
    carpeta. Como la subida de `aplicacion/casos.py`, su respaldo previo lleva `MOTIVO_SUBIDA` y no
    desplaza al de la migración real."""
    ruta = resolver_caso(sanear_nombre(nombre_original), carpeta, entorno=entorno)
    if ruta.exists():
        raise CasoYaExiste(
            f"Ya hay un caso llamado {ruta.name}: cambie el nombre del archivo antes de subirlo."
        )
    if not contenido.startswith(CABECERA_SQLITE):
        raise BaseIlegible(f"«{nombre_original}» no es una base de Sílice (SQLite): no se guardó.")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    try:
        resultado = preparar_base(ruta, entorno=entorno, motivo=respaldo.MOTIVO_SUBIDA)
        renovar_identidad(ruta)
    except ErrorDeBase:
        ruta.unlink(missing_ok=True)
        raise
    return resultado


def adoptar_base(
    origen: Path, nombre: str | None = None, *, entorno: Mapping[str, str] | None = None
) -> ResultadoPreparacion:
    """Adopta una base que vive fuera de la carpeta de casos (la `data/apu.db` de la 0.5.0, la de
    `SILICE_CASO` o la de `APU_BASE`): la COPIA con la API de respaldo a `<datos>/casos/` y prepara
    la copia, que recibe una identidad nueva: el original conserva la suya y nunca se modifica
    (huella igual)."""
    origen = Path(origen)
    if not leer_estado(origen).existe:
        raise BaseIlegible(f"No existe {origen}.")
    ruta = resolver_caso(sanear_nombre(nombre or origen.name), entorno=entorno)
    if ruta.exists():
        raise RutaDeCasoRechazada(f"Ya existe el caso {ruta.name}: adopte con otro --nombre.")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        respaldo.copiar_sqlite(origen, ruta)
    except sqlite3.Error as error:
        ruta.unlink(missing_ok=True)
        raise BaseIlegible(f"No se pudo copiar {origen}: {error}.") from error
    try:
        resultado = preparar_base(ruta, entorno=entorno)
        renovar_identidad(ruta)
    except ErrorDeBase:
        ruta.unlink(missing_ok=True)
        raise
    return resultado
