"""`/v1/casos/{caso}/miembros`: el administrador decide quién entra en cada carpeta (R7, H11).

Spec `docs/especificaciones/2026-12-05-membresia-por-caso-design.md` §8 y §10 («Las cuatro rutas»).
Se llama a las rutas con sesiones reales, como lo hará el front. Oráculos a mano: los textos de los
mensajes, el `detalle` de cada evento y el orden; la identidad de cada carpeta y las filas de la
instalación se leen con `sqlite3` (`tests.fixtures.membresia`), sin el código bajo prueba. Carpetas
y cuentas ficticias.
"""

from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import caso_web, dependencias
from api.main import app
from operacion import config
from operacion.base_datos import Destino, aplicar_revisiones, preparar_base
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.membresia import (
    FORMA_IDENTIDAD,
    dar_miembro,
    dentro,
    eventos_de,
    id_de,
    identidad,
    identidad_mal_formada,
    miembros_guardados,
    plantilla_de_cuentas,
)
from tests.fixtures.sesion_web import MENSAJE_PERMISO, cliente, copiar_instalacion, protegida

NORTE, SUR, EMPRESA = "norte.db", "sur.db", "silice.db"
VIEJA = "vieja.db"  # un caso de antes de la identidad (caso_0026)
RAIZ = "/v1/casos"
TIPOS = ("miembro agregado", "miembro quitado", "carpeta abierta")
MENSAJE_NO_ESTA = (
    "La carpeta de trabajo «{nombre}» no está en la carpeta de datos: elija una de la lista."
)
MENSAJE_BASE = "No se pudo leer o guardar en la carpeta de trabajo. Intente de nuevo."
MENSAJE_SIN_SESION_DE_CUENTA = (
    "Las cuentas se administran con la sesión de un administrador, no con la clave de API."
)
MENSAJE_CSRF = "Falta la comprobación anti-CSRF de la sesión o no coincide."
MENSAJE_SIN_SESION = "Sesión ausente o vencida: entre de nuevo con su cuenta."
PRIMERO = "; primer miembro: la carpeta queda solo para sus miembros"


def ultimo(caso: str) -> str:
    return (
        f"Si quita a la última persona, «{caso}» queda abierta a todas las cuentas que arman. Si "
        "es lo que quiere, ábrala a todos; si no, agregue antes a otra persona."
    )


def gemelas(caso: str, otras: str) -> str:
    return (
        f"«{caso}» comparte su identidad con {otras}. Saque una de ellas de la carpeta de casos y "
        "súbala con «Subir carpeta»: tendrá una identidad propia."
    )


@pytest.fixture(scope="module")
def _plantillas(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("plantillas_miembros")
    plantillas = {"instalacion": plantilla_de_cuentas(carpeta)}
    for nombre in (NORTE, SUR, EMPRESA):
        plantillas[nombre] = carpeta / nombre
        preparar_base(plantillas[nombre])
    plantillas[VIEJA] = carpeta / VIEJA
    aplicar_revisiones(plantillas[VIEJA], Destino.CASO, "caso_0026_indices_fk")
    return plantillas


@pytest.fixture(autouse=True)
def _entorno(_plantillas: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    copiar_instalacion(_plantillas["instalacion"])
    carpeta = config.carpeta_casos()
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in (NORTE, SUR, EMPRESA):
        (carpeta / nombre).write_bytes(_plantillas[nombre].read_bytes())
    caso_web.olvidar_todo()
    yield carpeta
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


@pytest.fixture
def admin() -> tuple[TestClient, str]:
    return dentro(app, "admin")


def _caso(nombre: str) -> Path:
    return config.carpeta_casos() / nombre


def _consultar(cuenta, caso: str = NORTE):
    navegador, _ = cuenta
    return navegador.get(f"{RAIZ}/{caso}/miembros")


def _agregar(cuenta, login: str, caso: str = NORTE):
    navegador, ficha = cuenta
    return navegador.put(f"{RAIZ}/{caso}/miembros/{id_de(login)}", headers=protegida(ficha))


def _quitar(cuenta, login: str, caso: str = NORTE):
    navegador, ficha = cuenta
    return navegador.delete(f"{RAIZ}/{caso}/miembros/{id_de(login)}", headers=protegida(ficha))


def _abrir(cuenta, caso: str = NORTE):
    navegador, ficha = cuenta
    return navegador.delete(f"{RAIZ}/{caso}/miembros", headers=protegida(ficha))


def _miembro(login: str, nombre: str, *, activa: bool = True) -> dict:
    return {"id": id_de(login), "login": login, "nombre": nombre, "activa": activa}


def _estado(caso: str, *miembros: dict, gemelas: tuple[str, ...] = ()) -> dict:
    return {
        "caso": caso,
        "restringida": bool(miembros),
        "miembros": list(miembros),
        "gemelas": list(gemelas),
    }


# --- el estado ------------------------------------------------------------------------------------


def test_una_carpeta_sin_miembros_esta_abierta(admin) -> None:
    respuesta = _consultar(admin)
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == _estado(NORTE)
    assert respuesta.headers["cache-control"] == "no-store"


def test_los_miembros_salen_por_login_y_una_cuenta_desactivada_sigue_contando(admin) -> None:
    dar_miembro(_caso(NORTE), "rita", "beto", "ana")
    navegador, ficha = admin
    baja = navegador.post(f"/v1/cuentas/{id_de('beto')}/desactivar", headers=protegida(ficha))
    assert baja.status_code == 200, baja.text
    assert _consultar(admin).json() == _estado(
        NORTE,
        _miembro("ana", "Ana"),
        _miembro("beto", "Beto", activa=False),
        _miembro("rita", "Rita"),
    )


# --- agregar --------------------------------------------------------------------------------------


def test_agregar_dos_veces_deja_un_miembro_y_un_evento(admin) -> None:
    primera, segunda = _agregar(admin, "ana"), _agregar(admin, "ana")
    esperado = _estado(NORTE, _miembro("ana", "Ana"))
    assert (primera.status_code, primera.json()) == (200, esperado)
    assert (segunda.status_code, segunda.json()) == (200, esperado)
    assert primera.headers["cache-control"] == "no-store"
    norte = identidad(_caso(NORTE))
    assert miembros_guardados() == {(norte, "ana")}
    assert eventos_de(*TIPOS) == [
        ("miembro agregado", "ana", id_de("ana"), f"{NORTE} [{norte}]; por admin{PRIMERO}")
    ]


def test_el_segundo_miembro_no_es_el_primero(admin) -> None:
    _agregar(admin, "ana")
    respuesta = _agregar(admin, "beto")
    assert respuesta.json() == _estado(NORTE, _miembro("ana", "Ana"), _miembro("beto", "Beto"))
    norte = identidad(_caso(NORTE))
    assert eventos_de(*TIPOS)[-1] == (
        "miembro agregado",
        "beto",
        id_de("beto"),
        f"{NORTE} [{norte}]; por admin",
    )


def test_agregar_solo_a_una_exenta_es_valido(admin) -> None:
    respuesta = _agregar(admin, "rita")
    assert (respuesta.status_code, respuesta.json()) == (
        200,
        _estado(NORTE, _miembro("rita", "Rita")),
    )


def test_agregar_una_cuenta_que_no_existe_da_404_sin_cambios(admin) -> None:
    navegador, ficha = admin
    respuesta = navegador.put(f"{RAIZ}/{NORTE}/miembros/999", headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (
        404,
        {"detalle": "no hay una cuenta con id 999"},
    )
    assert respuesta.headers["cache-control"] == "no-store"
    assert miembros_guardados() == set() and eventos_de(*TIPOS) == []


def test_agregar_a_una_carpeta_sin_identidad_la_prepara(admin, _plantillas) -> None:
    """Un caso de antes de `caso_0027`: el `PUT` lo prepara (migra) y le da identidad."""
    shutil.copyfile(_plantillas[VIEJA], _caso(VIEJA))
    assert identidad(_caso(VIEJA)) is None
    respuesta = _agregar(admin, "ana", VIEJA)
    assert (respuesta.status_code, respuesta.json()) == (
        200,
        _estado(VIEJA, _miembro("ana", "Ana")),
    )
    vieja = identidad(_caso(VIEJA))
    assert vieja is not None and FORMA_IDENTIDAD.fullmatch(vieja)
    assert miembros_guardados() == {(vieja, "ana")}


# --- quitar ---------------------------------------------------------------------------------------


def test_quitar_a_quien_no_es_miembro_da_200_sin_evento(admin) -> None:
    dar_miembro(_caso(NORTE), "ana")
    respuesta = _quitar(admin, "beto")
    assert (respuesta.status_code, respuesta.json()) == (
        200,
        _estado(NORTE, _miembro("ana", "Ana")),
    )
    assert eventos_de(*TIPOS) == []


def test_quitar_una_cuenta_que_no_existe_no_es_404(admin) -> None:
    navegador, ficha = admin
    respuesta = navegador.delete(f"{RAIZ}/{NORTE}/miembros/999", headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (200, _estado(NORTE))


def test_quitar_a_un_miembro_deja_su_evento(admin) -> None:
    dar_miembro(_caso(NORTE), "ana", "beto")
    respuesta = _quitar(admin, "ana")
    assert (respuesta.status_code, respuesta.json()) == (
        200,
        _estado(NORTE, _miembro("beto", "Beto")),
    )
    norte = identidad(_caso(NORTE))
    assert eventos_de(*TIPOS) == [
        ("miembro quitado", "ana", id_de("ana"), f"{NORTE} [{norte}]; por admin")
    ]


def test_quitar_al_ultimo_da_409_sin_cambios(admin) -> None:
    dar_miembro(_caso(NORTE), "ana")
    respuesta = _quitar(admin, "ana")
    assert (respuesta.status_code, respuesta.json()) == (409, {"detalle": ultimo(NORTE)})
    assert respuesta.headers["cache-control"] == "no-store"
    assert miembros_guardados() == {(identidad(_caso(NORTE)), "ana")}
    assert eventos_de(*TIPOS) == []


# --- abrir ----------------------------------------------------------------------------------------


def test_abrir_quita_a_todos_con_un_evento_y_es_idempotente(admin) -> None:
    dar_miembro(_caso(NORTE), "beto", "ana")
    dar_miembro(_caso(SUR), "ana")
    primera, segunda = _abrir(admin), _abrir(admin)
    assert (primera.status_code, primera.json()) == (200, _estado(NORTE))
    assert (segunda.status_code, segunda.json()) == (200, _estado(NORTE))
    norte = identidad(_caso(NORTE))
    assert eventos_de(*TIPOS) == [
        ("carpeta abierta", "", None, f"{NORTE} [{norte}]: quitó a ana, beto; por admin")
    ]
    assert miembros_guardados() == {(identidad(_caso(SUR)), "ana")}  # las demás, intactas


# --- acceso ---------------------------------------------------------------------------------------

#: Las cuatro rutas, por método y lo que sigue a `/miembros`.
_METODOS = (("GET", ""), ("PUT", "/1"), ("DELETE", "/1"), ("DELETE", ""))
_IDS = ["consultar", "agregar", "quitar", "abrir"]


def _ruta(caso: str, cola: str) -> str:
    return f"{RAIZ}/{caso}/miembros{cola}"


_LAS_CUATRO = tuple((metodo, _ruta(NORTE, cola)) for metodo, cola in _METODOS)


@pytest.mark.parametrize(("metodo", "ruta"), _LAS_CUATRO)
def test_sin_sesion_401(metodo: str, ruta: str) -> None:
    respuesta = cliente(app).request(metodo, ruta, headers={"Origin": "http://127.0.0.1:8000"})
    assert (respuesta.status_code, respuesta.json()) == (401, {"detalle": MENSAJE_SIN_SESION})


@pytest.mark.parametrize("login", ["ana", "rita", "mixta"])
@pytest.mark.parametrize(("metodo", "ruta"), _LAS_CUATRO)
def test_sin_administrar_cuentas_403(login: str, metodo: str, ruta: str) -> None:
    navegador, ficha = dentro(app, login)
    respuesta = navegador.request(metodo, ruta, headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": MENSAJE_PERMISO})
    assert miembros_guardados() == set()


@pytest.mark.parametrize(("metodo", "ruta"), _LAS_CUATRO)
def test_la_clave_de_api_aunque_administre_da_403(metodo: str, ruta: str) -> None:
    respuesta = cliente(app).request(metodo, ruta, headers={CABECERA: crear_clave_de_prueba()})
    assert (respuesta.status_code, respuesta.json()) == (
        403,
        {"detalle": MENSAJE_SIN_SESION_DE_CUENTA},
    )


@pytest.mark.parametrize(("metodo", "ruta"), _LAS_CUATRO[1:])
def test_las_que_escriben_exigen_csrf(admin, metodo: str, ruta: str) -> None:
    navegador, _ = admin
    respuesta = navegador.request(metodo, ruta, headers={"Origin": "http://127.0.0.1:8000"})
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": MENSAJE_CSRF})
    assert miembros_guardados() == set()


# --- la carpeta y la cuenta pedidas ---------------------------------------------------------------


@pytest.mark.parametrize(("metodo", "cola"), _METODOS, ids=_IDS)
def test_una_carpeta_que_no_esta_da_404(admin, metodo: str, cola: str) -> None:
    navegador, ficha = admin
    respuesta = navegador.request(metodo, _ruta("otra.db", cola), headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (
        404,
        {"detalle": MENSAJE_NO_ESTA.format(nombre="otra.db")},
    )
    assert respuesta.headers["cache-control"] == "no-store"
    assert miembros_guardados() == set() and eventos_de(*TIPOS) == []


#: `%5C`: la barra invertida llega tal cual (un `..` suelto lo resuelve el cliente antes). Los
#: mensajes, a mano: los de `POST /v1/casos/actual`, con las palabras de la interfaz.
_NOMBRES_QUE_NO_SON_DE_CARPETA = (
    ("..%5Cotra.db", r"«..\otra.db» sale de la carpeta de datos (..)."),
    ("a:b.db", "«a:b.db» es una ruta absoluta: elija una carpeta de trabajo de la lista."),
    ("CON.db", "«CON.db» es un nombre reservado de Windows: elija otro."),
)


@pytest.mark.parametrize(
    ("nombre", "mensaje"),
    _NOMBRES_QUE_NO_SON_DE_CARPETA,
    ids=[nombre for nombre, _ in _NOMBRES_QUE_NO_SON_DE_CARPETA],
)
@pytest.mark.parametrize(("metodo", "cola"), _METODOS, ids=_IDS)
def test_un_nombre_que_no_es_de_carpeta_da_422(
    admin, metodo: str, cola: str, nombre: str, mensaje: str
) -> None:
    navegador, ficha = admin
    respuesta = navegador.request(metodo, _ruta(nombre, cola), headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (422, {"detalle": mensaje})
    assert miembros_guardados() == set() and eventos_de(*TIPOS) == []


MENSAJE_DATOS = "Los datos enviados no son válidos."


@pytest.mark.parametrize("usuario_id", ["0", "-3", "x"])
@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_un_usuario_id_que_no_es_positivo_da_422(admin, metodo: str, usuario_id: str) -> None:
    navegador, ficha = admin
    respuesta = navegador.request(
        metodo, f"{RAIZ}/{NORTE}/miembros/{usuario_id}", headers=protegida(ficha)
    )
    assert (respuesta.status_code, respuesta.json()) == (422, {"detalle": MENSAJE_DATOS})
    assert miembros_guardados() == set() and eventos_de(*TIPOS) == []


#: El mayor `id` que cabe en un entero de SQLite (64 bits con signo), escrito a mano.
MAYOR_ID = 9_223_372_036_854_775_807


@pytest.mark.parametrize("usuario_id", [str(MAYOR_ID + 1), "1" + "0" * 30])
@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_un_usuario_id_que_no_cabe_en_sqlite_da_el_422_de_siempre(
    admin, metodo: str, usuario_id: str
) -> None:
    """Pasado el tope, el mismo 422 que con 0, no el de «un importe mal formado»."""
    navegador, ficha = admin
    respuesta = navegador.request(
        metodo, f"{RAIZ}/{NORTE}/miembros/{usuario_id}", headers=protegida(ficha)
    )
    assert (respuesta.status_code, respuesta.json()) == (422, {"detalle": MENSAJE_DATOS})
    assert miembros_guardados() == set() and eventos_de(*TIPOS) == []


def test_el_mayor_usuario_id_se_acepta_y_no_es_una_cuenta(admin) -> None:
    """En el tope, la ruta lo acepta: es una cuenta que no existe (404)."""
    navegador, ficha = admin
    respuesta = navegador.put(f"{RAIZ}/{NORTE}/miembros/{MAYOR_ID}", headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (
        404,
        {"detalle": f"no hay una cuenta con id {MAYOR_ID}"},
    )


def test_agregar_a_una_carpeta_que_sigue_sin_identidad_da_503_sin_cambios(admin) -> None:
    """§8.2: el `PUT` prepara la carpeta, pero una que ya está en `head` con la tabla vacía (o
    cuyo archivo cambió por debajo con el motor en caché) sigue sin identidad: no se dan miembros
    a una carpeta sin identidad."""
    with closing(sqlite3.connect(_caso(NORTE))) as conexion, conexion:
        conexion.execute("DELETE FROM caso_identidad")
    respuesta = _agregar(admin, "ana")
    assert (respuesta.status_code, respuesta.json()) == (503, {"detalle": MENSAJE_BASE})
    assert miembros_guardados() == set() and eventos_de(*TIPOS) == []
    assert identidad(_caso(NORTE)) is None


def test_quien_arma_y_administra_administra_una_carpeta_de_la_que_no_es_miembro() -> None:
    """jefa (arma y administrador) está exenta: ve y administra norte, restringida a beto."""
    dar_miembro(_caso(NORTE), "beto")
    respuesta = _agregar(dentro(app, "jefa"), "ana")
    assert (respuesta.status_code, respuesta.json()) == (
        200,
        _estado(NORTE, _miembro("ana", "Ana"), _miembro("beto", "Beto")),
    )
    norte = identidad(_caso(NORTE))
    assert eventos_de(*TIPOS) == [
        ("miembro agregado", "ana", id_de("ana"), f"{NORTE} [{norte}]; por jefa")
    ]


# --- gemelas --------------------------------------------------------------------------------------


@pytest.fixture
def _con_gemela() -> Path:
    """Una copia hecha a mano de norte dentro de `casos/`, con ana ya miembro de las dos."""
    dar_miembro(_caso(NORTE), "ana", "beto")
    copia = _caso("norte-copia.db")
    shutil.copyfile(_caso(NORTE), copia)
    return copia


@pytest.mark.usefixtures("_con_gemela")
def test_las_gemelas_se_muestran(admin) -> None:
    assert _consultar(admin).json() == _estado(
        NORTE, _miembro("ana", "Ana"), _miembro("beto", "Beto"), gemelas=("norte-copia.db",)
    )
    assert _consultar(admin, "norte-copia.db").json()["gemelas"] == [NORTE]


@pytest.mark.usefixtures("_con_gemela")
def test_con_gemelas_no_se_agrega_ni_se_abre(admin) -> None:
    for respuesta in (_agregar(admin, "rita"), _abrir(admin)):
        assert (respuesta.status_code, respuesta.json()) == (
            409,
            {"detalle": gemelas(NORTE, "norte-copia.db")},
        )
    assert len(miembros_guardados()) == 2 and eventos_de(*TIPOS) == []


@pytest.mark.usefixtures("_con_gemela")
def test_con_gemelas_quitar_a_un_miembro_lo_quita_de_las_dos(admin) -> None:
    """Quitar no busca gemelas (§8.3): su respuesta trae `gemelas` vacía; el `GET`, las reales."""
    respuesta = _quitar(admin, "beto")
    assert (respuesta.status_code, respuesta.json()) == (
        200,
        _estado(NORTE, _miembro("ana", "Ana")),
    )
    assert _consultar(admin).json()["gemelas"] == ["norte-copia.db"]
    copia = _consultar(admin, "norte-copia.db").json()
    assert copia["miembros"] == [_miembro("ana", "Ana")]


@pytest.mark.usefixtures("_con_gemela")
def test_con_gemelas_el_409_va_antes_que_el_404_de_la_cuenta(admin) -> None:
    """§8.2: en `PUT`, 409 por gemelas antes que 404 de una cuenta que no existe."""
    navegador, ficha = admin
    respuesta = navegador.put(f"{RAIZ}/{NORTE}/miembros/999", headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (
        409,
        {"detalle": gemelas(NORTE, "norte-copia.db")},
    )
    assert len(miembros_guardados()) == 2 and eventos_de(*TIPOS) == []


def test_las_gemelas_se_nombran_unidas_por_coma(admin) -> None:
    for copia in ("b-copia.db", "a-copia.db"):
        shutil.copyfile(_caso(NORTE), _caso(copia))
    respuesta = _agregar(admin, "ana")
    assert respuesta.json() == {"detalle": gemelas(NORTE, "a-copia.db, b-copia.db")}


# --- identidades que no se pueden leer (falla cerrada) --------------------------------------------


def test_una_identidad_mal_formada_da_503(admin) -> None:
    identidad_mal_formada(_caso(NORTE))
    for respuesta in (_consultar(admin), _agregar(admin, "ana"), _quitar(admin, "ana")):
        assert (respuesta.status_code, respuesta.json()) == (503, {"detalle": MENSAJE_BASE})
    assert "NO-ES" not in _consultar(admin).text
    assert miembros_guardados() == set()


def test_otra_carpeta_ilegible_al_buscar_gemelas_da_503(admin) -> None:
    identidad_mal_formada(_caso(SUR))
    for respuesta in (_consultar(admin), _agregar(admin, "ana"), _abrir(admin)):
        assert (respuesta.status_code, respuesta.json()) == (503, {"detalle": MENSAJE_BASE})
    assert miembros_guardados() == set()
