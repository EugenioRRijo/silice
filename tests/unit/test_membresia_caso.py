"""Membresía por caso: quién entra en cada carpeta de trabajo (R7, H11; tarea 25 de D-1).

Spec `docs/especificaciones/2026-12-05-membresia-por-caso-design.md` §10, pruebas (a) a (l). Una
carpeta con miembros queda para ellos y para quien revisa o administra; una sin miembros sigue
abierta; la clave de API trabaja en el caso del proceso (decisión 3). Se llama a las rutas con
sesiones reales, como lo hará el front, y se mira lo que vería la persona.

Carpetas ficticias: `silice.db` (la de la empresa, la del proceso) y `norte.db`, copias de una
vivienda con un envío a aprobación (cada una con su identidad), y `sur.db` con la obra «Vialidad».
Cuentas: las de `tests.fixtures.membresia` (ana y beto arman, rita revisa, admin administra, mixta
arma y revisa, jefa arma y administra). Oráculos a mano: los mensajes, los nombres y el orden de
cada lista; los miembros se escriben y la identidad se lee con `sqlite3`, sin el código bajo
prueba.
"""

from __future__ import annotations

import ast
import logging
import secrets
import shutil
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

import pytest

from api import caso_web, dependencias
from api.main import app
from api.rutas import casos as rutas_casos
from aplicacion import aprobaciones, avisos_por_evento, hoja_borradores
from aplicacion.entrega_de_obra import fijar_entrega
from aplicacion.hoja import Borrador
from core.catalog import abrir_sesion, crear_esquema, crear_motor
from operacion import config
from operacion.base_datos import Destino, aplicar_revisiones, preparar_base
from seguridad import cuentas, membresia, sesiones
from seguridad.base import abrir_sesion as abrir_instalacion
from seguridad.base import crear_motor as motor_de_instalacion
from tests.fixtures.carpeta_aprobaciones import ANA, OBRA, sembrar_vivienda
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.instalacion import AHORA, CONTRASENA, administrador, persona
from tests.fixtures.membresia import (
    FORMA_IDENTIDAD,
    dar_miembro,
    dentro,
    id_de,
    identidad,
    identidad_mal_formada,
    miembros_guardados,
    plantilla_de_cuentas,
)
from tests.fixtures.sesion_web import NUEVA, cliente, protegida

RAIZ_DEL_REPO = Path(__file__).resolve().parents[2]
EMPRESA, NORTE, SUR = "silice.db", "norte.db", "sur.db"
ENVIADO = datetime(2026, 10, 20, 10, 30)


def sin_entrada(nombre: str) -> str:
    return (
        f"No puede trabajar en la carpeta de trabajo «{nombre}»: no es miembro o no se pudo "
        "comprobar. Elija otra o pida acceso al administrador."
    )


def no_esta(nombre: str) -> str:
    return (
        f"La carpeta de trabajo «{nombre}» no está en la carpeta de datos: elija una de la lista."
    )


SIN_ENVIO = "No se encontró ese envío."
MENSAJE_CARPETA = "La carpeta no está en la lista: elija una de las que ofrece la barra lateral."


def _con_identidad_propia(origen: Path, destino: Path) -> Path:
    """Una copia de `origen` con otra identidad: no son gemelas."""
    shutil.copyfile(origen, destino)
    with closing(sqlite3.connect(destino)) as conexion, conexion:
        conexion.execute("UPDATE caso_identidad SET identificador = ?", (secrets.token_hex(16),))
    return destino


@pytest.fixture(scope="module")
def _plantillas(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("plantillas_membresia")
    vivienda = carpeta / "vivienda.db"
    preparar_base(vivienda)
    motor = crear_motor(f"sqlite:///{vivienda.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            sembrar_vivienda(sesion, usuario=ANA)
            aprobaciones.enviar(sesion, OBRA, "VIV-001", nota="", usuario=ANA, ahora=ENVIADO)
    finally:
        motor.dispose()
    sur = carpeta / SUR
    preparar_base(sur)
    with closing(sqlite3.connect(sur)) as conexion, conexion:
        conexion.execute(
            "INSERT INTO proyecto (id, nombre, descripcion, dominio) VALUES (1, 'Vialidad', '', '')"
        )
    return {
        "instalacion": plantilla_de_cuentas(carpeta),
        EMPRESA: _con_identidad_propia(vivienda, carpeta / EMPRESA),
        NORTE: _con_identidad_propia(vivienda, carpeta / NORTE),
        SUR: sur,
    }


@pytest.fixture(autouse=True)
def _entorno(_plantillas: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    destino = config.ruta_instalacion()
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_plantillas["instalacion"], destino)
    carpeta = config.carpeta_casos()
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in (EMPRESA, NORTE, SUR):
        shutil.copyfile(_plantillas[nombre], carpeta / nombre)
    caso_web.olvidar_todo()
    yield carpeta
    caso_web.olvidar_todo()
    app.dependency_overrides.pop(rutas_casos.ejecutor_de_demostracion, None)
    dependencias.cerrar_motores()


def _caso(nombre: str) -> Path:
    return config.carpeta_casos() / nombre


def _elegir(cuenta, nombre: str):
    navegador, ficha = cuenta
    return navegador.post("/v1/casos/actual", json={"nombre": nombre}, headers=protegida(ficha))


def _abierta(cuenta, nombre: str) -> None:
    respuesta = _elegir(cuenta, nombre)
    assert respuesta.status_code == 200, respuesta.text


def _lista(cuenta) -> list[str]:
    respuesta = cuenta[0].get("/v1/casos")
    assert respuesta.status_code == 200, respuesta.text
    return [caso["nombre"] for caso in respuesta.json()["casos"]]


def _actual(cuenta) -> str:
    return cuenta[0].get("/v1/casos").json()["actual"]["nombre"]


def _trabajar(cuenta):
    """Una ruta que lee la carpeta de la petición (`SesionDep`)."""
    return cuenta[0].get("/v1/proyectos")


# --- (a) la que arma no entra en una ajena --------------------------------------------------------


def test_a_elegir_una_ajena_da_404_como_una_que_no_esta() -> None:
    dar_miembro(_caso(NORTE), "beto")
    ana = dentro(app, "ana")
    respuesta = _elegir(ana, NORTE)
    assert (respuesta.status_code, respuesta.json()) == (404, {"detalle": no_esta(NORTE)})
    assert _actual(ana) == EMPRESA
    beto = dentro(app, "beto")
    _abierta(beto, NORTE)
    assert _trabajar(beto).status_code == 200


@pytest.mark.parametrize(
    ("pedido", "en_el_mensaje"),
    [("NORTE.DB", "NORTE.DB"), ("Norte", "Norte.db"), ("NOEXISTE.DB", "NOEXISTE.DB")],
)
def test_a_el_404_nombra_la_carpeta_como_se_pidio(pedido: str, en_el_mensaje: str) -> None:
    """Spec §7.3 y §12.6: el 404 no dice si una carpeta ajena existe. Nombra lo que pidió la
    persona (con el `.db` de la regla de nombres), nunca lo que devuelve el disco: en Windows,
    `resolve` da las mayúsculas reales de un archivo que existe."""
    dar_miembro(_caso(NORTE), "beto")
    respuesta = _elegir(dentro(app, "ana"), pedido)
    assert (respuesta.status_code, respuesta.json()) == (404, {"detalle": no_esta(en_el_mensaje)})


def test_a_la_ajena_que_ya_tenia_abierta_da_403_en_la_peticion_siguiente() -> None:
    ana = dentro(app, "ana")
    _abierta(ana, NORTE)
    assert _trabajar(ana).status_code == 200
    dar_miembro(_caso(NORTE), "beto")
    respuesta = _trabajar(ana)
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": sin_entrada(NORTE)})


def test_a_volver_a_la_empresa_ajena_da_403_y_la_ficha_no_cambia() -> None:
    ana = dentro(app, "ana")
    _abierta(ana, SUR)
    dar_miembro(_caso(EMPRESA), "beto")
    navegador, ficha = ana
    respuesta = navegador.delete("/v1/casos/actual", headers=protegida(ficha))
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": sin_entrada(EMPRESA)})
    assert _actual(ana) == SUR
    assert _trabajar(ana).status_code == 200


# --- (b) la lista de quien arma -------------------------------------------------------------------


def test_b_quien_arma_lista_las_abiertas_y_las_suyas() -> None:
    dar_miembro(_caso(NORTE), "beto")
    dar_miembro(_caso(SUR), "ana", "rita")
    assert _lista(dentro(app, "ana")) == [EMPRESA, SUR]
    assert _lista(dentro(app, "beto")) == [NORTE, EMPRESA]


def test_b_las_gemelas_comparten_los_miembros_al_entrar() -> None:
    """Spec §8.3: una copia hecha a mano dentro de `casos/` tiene la misma identidad, así que
    comparte los miembros: el de norte entra también en la copia; quien no lo es, en ninguna."""
    gemela = "norte-copia.db"  # por nombre va antes que norte.db: «-» < «.»
    shutil.copyfile(_caso(NORTE), _caso(gemela))
    dar_miembro(_caso(NORTE), "beto")
    assert identidad(_caso(gemela)) == identidad(_caso(NORTE))
    assert _lista(dentro(app, "ana")) == [EMPRESA, SUR]
    beto = dentro(app, "beto")
    assert _lista(beto) == [gemela, NORTE, EMPRESA, SUR]
    _abierta(beto, gemela)
    assert _trabajar(beto).status_code == 200


VIEJA = "vieja.db"


def _sin_identidad(forma: str) -> None:
    """`vieja.db` sin identidad: de antes de `caso_0027` (sin la tabla) o con la tabla vacía."""
    vieja = _caso(VIEJA)
    if forma == "sin la tabla":
        aplicar_revisiones(vieja, Destino.CASO, "caso_0026_indices_fk")
    else:
        shutil.copyfile(_caso(SUR), vieja)
        with closing(sqlite3.connect(vieja)) as conexion, conexion:
            conexion.execute("DELETE FROM caso_identidad")
    assert identidad(vieja) is None


@pytest.mark.parametrize("forma", ["sin la tabla", "con la tabla vacía"])
def test_b_una_carpeta_sin_identidad_esta_abierta_para_quien_arma(forma: str) -> None:
    """Spec §4.1: un archivo sin identidad es un caso sin miembros, abierto como hoy."""
    _sin_identidad(forma)
    dar_miembro(_caso(NORTE), "beto")
    ana = dentro(app, "ana")
    assert _lista(ana) == [EMPRESA, SUR, VIEJA]
    _abierta(ana, VIEJA)
    assert _trabajar(ana).status_code == 200


# --- (c) los exentos y la clave -------------------------------------------------------------------


@pytest.mark.parametrize("login", ["rita", "admin", "mixta", "jefa"])
def test_c_los_exentos_listan_y_entran_en_todas(login: str) -> None:
    for nombre in (EMPRESA, NORTE, SUR):
        dar_miembro(_caso(nombre), "beto")
    cuenta = dentro(app, login)
    assert _lista(cuenta) == [NORTE, EMPRESA, SUR]
    for nombre in (NORTE, SUR):
        _abierta(cuenta, nombre)
        assert cuenta[0].get("/v1/casos/actual").status_code == 200


def test_c_la_cuenta_mixta_trabaja_con_todos_sus_roles_en_una_ajena() -> None:
    dar_miembro(_caso(NORTE), "beto")
    mixta = dentro(app, "mixta")
    _abierta(mixta, NORTE)
    assert _trabajar(mixta).status_code == 200


def test_c_la_clave_trabaja_en_el_caso_del_proceso_aunque_tenga_miembros() -> None:
    dar_miembro(_caso(EMPRESA), "beto")
    respuesta = cliente(app).get("/v1/proyectos", headers={CABECERA: crear_clave_de_prueba()})
    assert respuesta.status_code == 200, respuesta.text
    assert [p["nombre"] for p in respuesta.json()] == [OBRA]


# --- (d) nadie pierde acceso ----------------------------------------------------------------------


def _instalacion_de_antes() -> None:
    """`instalacion.db` en `ins_0017` (antes de la membresía) con cuentas de antes."""
    ruta = config.ruta_instalacion()
    ruta.unlink()
    aplicar_revisiones(ruta, Destino.INSTALACION, "ins_0017_clave_api_roles")
    motor = motor_de_instalacion(ruta)
    sesion = abrir_instalacion(motor)
    try:
        admin = administrador(sesion, ruta.parent)
        for login in ("ana", "rita"):
            roles = ("arma",) if login == "ana" else ("revisa",)
            usuario = persona(sesion, admin, login, roles)
            cuentas.cambiar_contrasena(sesion, usuario.id, CONTRASENA, NUEVA, AHORA)
        sesion.commit()
    finally:
        sesion.close()
        motor.dispose()


def test_d_tras_las_dos_migraciones_nadie_pierde_acceso() -> None:
    _instalacion_de_antes()
    casos = (EMPRESA, NORTE, SUR)
    for nombre in casos:
        _caso(nombre).unlink()
        aplicar_revisiones(_caso(nombre), Destino.CASO, "caso_0026_indices_fk")
    preparar_base(config.ruta_instalacion(), Destino.INSTALACION)
    for nombre in casos:
        preparar_base(_caso(nombre))
    assert miembros_guardados() == set()
    identidades = [identidad(_caso(nombre)) for nombre in casos]
    assert all(i is not None and FORMA_IDENTIDAD.fullmatch(i) for i in identidades)
    assert len(set(identidades)) == 3
    for login in ("admin", "ana", "rita"):
        assert _lista(dentro(app, login)) == [NORTE, EMPRESA, SUR], login


# --- (e) el cambio vale en la petición siguiente --------------------------------------------------


def test_e_agregar_a_otra_persona_vale_sin_volver_a_entrar() -> None:
    ana, admin = dentro(app, "ana"), dentro(app, "admin")
    _abierta(ana, NORTE)
    assert _trabajar(ana).status_code == 200
    navegador, ficha = admin
    agregada = navegador.put(
        f"/v1/casos/{NORTE}/miembros/{id_de('beto')}", headers=protegida(ficha)
    )
    assert agregada.status_code == 200, agregada.text
    respuesta = _trabajar(ana)
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": sin_entrada(NORTE)})
    assert _lista(ana) == [EMPRESA, SUR]


# --- (f) lo que lee varias carpetas ---------------------------------------------------------------


def _indice(caso: str, obra: str, version: str, enviado: str) -> None:
    """Una fila pendiente del índice de «Por aprobar», escrita a mano en la instalación."""
    with closing(sqlite3.connect(config.ruta_instalacion())) as conexion, conexion:
        conexion.execute(
            "INSERT INTO mp_indice_aprobacion (caso, envio_id, proyecto, obra, version, total, "
            "moneda, estado, enviado_por, enviado_el, dictamen_por, dictamen_el, nota, notas, "
            "armo) VALUES (?, 1, '1', ?, ?, '10.00', 'Bs', 'en_aprobacion', 'Ana <ana>', ?, "
            "NULL, NULL, '', '', 0)",
            (caso, obra, version, f"{enviado} 10:00:00.000000"),
        )


@pytest.fixture
def _por_aprobar() -> None:
    """norte (restringida a beto) tiene la fila más antigua; `borrada.db` ya no está en la lista."""
    dar_miembro(_caso(NORTE), "beto")
    _indice(NORTE, "Obra Norte", "N-001", "2026-10-01")
    _indice("borrada.db", "Obra Borrada", "B-001", "2026-10-05")
    _indice(SUR, "Obra Sur", "S-001", "2026-10-10")


def _carpetas_de(cuerpo: dict, clave: str) -> set[str | None]:
    return {fila["carpeta"] for fila in cuerpo[clave]}


#: Por ruta: la clave de la lista y las carpetas que ve cada cuenta, a mano. Las obras: la vivienda
#: en la empresa (`None`) y en norte, y «Vialidad» en sur. Los pendientes: solo el envío en
#: aprobación de cada vivienda; quien arma no lo ve en norte, que es ajena.
_LO_QUE_VE_CADA_UNA = (
    ("/v1/obras/todas", "obras", {None, SUR}, {None, NORTE, SUR}),
    ("/v1/obras/pendientes/todas", "pendientes", {None}, {None, NORTE}),
    ("/v1/obras/resumen/todas", "obras", {None, SUR}, {None, NORTE, SUR}),
)


@pytest.mark.parametrize(
    ("ruta", "clave", "de_ana", "de_rita"),
    _LO_QUE_VE_CADA_UNA,
    ids=[ruta for ruta, *_ in _LO_QUE_VE_CADA_UNA],
)
def test_f_las_obras_de_todas_omiten_las_ajenas_para_quien_arma(
    ruta: str, clave: str, de_ana: set[str | None], de_rita: set[str | None]
) -> None:
    dar_miembro(_caso(NORTE), "beto")
    for login, esperadas in (("ana", de_ana), ("rita", de_rita)):
        respuesta = dentro(app, login)[0].get(ruta)
        assert respuesta.status_code == 200, respuesta.text
        assert _carpetas_de(respuesta.json(), clave) == esperadas, login


@pytest.mark.usefixtures("_por_aprobar")
def test_f_por_aprobar_omite_las_ajenas_y_las_que_ya_no_estan_para_quien_arma() -> None:
    ana, rita = dentro(app, "ana"), dentro(app, "rita")
    de_ana = ana[0].get("/v1/aprobaciones/pendientes")
    assert de_ana.status_code == 200, de_ana.text
    assert [(f["caso"], f["version"]) for f in de_ana.json()] == [
        (SUR, "S-001"),
        (EMPRESA, "VIV-001"),
    ]
    de_rita = rita[0].get("/v1/aprobaciones/pendientes").json()
    assert [f["caso"] for f in de_rita] == [NORTE, "borrada.db", SUR, EMPRESA]


@pytest.mark.usefixtures("_por_aprobar")
def test_f_la_cifra_por_aprobar_y_la_mas_antigua_tambien() -> None:
    ana = dentro(app, "ana")[0].get("/v1/aprobaciones/resumen").json()
    rita = dentro(app, "rita")[0].get("/v1/aprobaciones/resumen").json()
    assert ana["actual"] == "2" and ana["detalle"].startswith("La más antigua: Obra Sur S-001, ")
    assert rita["actual"] == "4"
    assert rita["detalle"].startswith("La más antigua: Obra Norte N-001, ")


def test_f_con_una_ajena_abierta_mias_da_403() -> None:
    ana = dentro(app, "ana")
    _abierta(ana, NORTE)
    dar_miembro(_caso(NORTE), "beto")
    respuesta = ana[0].get("/v1/aprobaciones/mias")
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": sin_entrada(NORTE)})


# --- (g) la entrada y la obra recordada -----------------------------------------------------------


def _eleccion_guardada(login: str) -> tuple[str | None, str | None] | None:
    with closing(sqlite3.connect(config.ruta_instalacion())) as conexion:
        fila = conexion.execute(
            "SELECT caso, proyecto FROM mp_eleccion WHERE usuario_id = ?", (id_de(login),)
        ).fetchone()
    return None if fila is None else (fila[0], fila[1])


def _recordar_obra(cuenta, proyecto: str | None):
    navegador, ficha = cuenta
    return navegador.put(
        "/v1/sesion/proyecto", json={"proyecto": proyecto}, headers=protegida(ficha)
    )


def test_g_al_entrar_una_carpeta_recordada_ajena_no_se_abre_ni_se_olvida() -> None:
    ana = dentro(app, "ana")
    _abierta(ana, NORTE)
    assert _recordar_obra(ana, "1").status_code == 204
    dar_miembro(_caso(NORTE), "beto")
    respuesta = cliente(app).post("/v1/sesion", json={"login": "ana", "contrasena": NUEVA})
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["eleccion"]["caso"] is None
    assert respuesta.json()["eleccion"]["proyecto"] is None
    assert _eleccion_guardada("ana") == (NORTE, "1")


def test_g_con_la_empresa_ajena_no_se_busca_la_obra_recordada() -> None:
    ana = dentro(app, "ana")
    assert _recordar_obra(ana, "1").status_code == 204
    dar_miembro(_caso(EMPRESA), "beto")
    respuesta = cliente(app).post("/v1/sesion", json={"login": "ana", "contrasena": NUEVA})
    assert respuesta.json()["eleccion"]["proyecto"] is None
    assert _eleccion_guardada("ana") == (None, "1")


@pytest.mark.parametrize("ajena", ["abierta", "empresa"])
def test_g_recordar_una_obra_de_una_carpeta_ajena_da_403(ajena: str) -> None:
    ana = dentro(app, "ana")
    if ajena == "abierta":
        _abierta(ana, NORTE)
    nombre = NORTE if ajena == "abierta" else EMPRESA
    antes = _eleccion_guardada("ana")
    dar_miembro(_caso(nombre), "beto")
    for proyecto in ("1", "99"):  # una obra que existe y una que no
        respuesta = _recordar_obra(ana, proyecto)
        assert respuesta.status_code == 403, (proyecto, respuesta.text)
        assert respuesta.json() == {"detalle": sin_entrada(nombre)}
    assert _eleccion_guardada("ana") == antes


# --- (h) crear en otra y abrir un envío -----------------------------------------------------------


def _obras_en(nombre: str) -> list[str]:
    with closing(sqlite3.connect(_caso(nombre))) as conexion:
        return [f[0] for f in conexion.execute("SELECT nombre FROM proyecto ORDER BY id")]


def _crear_obra(cuenta, carpeta: str):
    navegador, ficha = cuenta
    return navegador.post(
        "/v1/proyectos",
        json={"nombre": "Obra nueva", "moneda": "Bs", "carpeta": carpeta},
        headers=protegida(ficha),
    )


def test_h_crear_una_obra_en_una_ajena_da_422_y_no_crea_nada() -> None:
    dar_miembro(_caso(NORTE), "beto")
    respuesta = _crear_obra(dentro(app, "ana"), NORTE)
    assert (respuesta.status_code, respuesta.json()) == (422, {"detalle": MENSAJE_CARPETA})
    assert _obras_en(NORTE) == [OBRA]


def test_h_crear_en_la_empresa_ajena_desde_otra_da_422_y_no_crea_nada() -> None:
    ana = dentro(app, "ana")
    _abierta(ana, SUR)
    dar_miembro(_caso(EMPRESA), "beto")
    respuesta = _crear_obra(ana, "empresa")
    assert (respuesta.status_code, respuesta.json()) == (422, {"detalle": MENSAJE_CARPETA})
    assert _obras_en(EMPRESA) == [OBRA]


def _abrir_envio(cuenta, caso: str):
    navegador, ficha = cuenta
    return navegador.post(
        "/v1/aprobaciones/abrir", json={"caso": caso, "envio_id": 1}, headers=protegida(ficha)
    )


@pytest.mark.parametrize("nombre", [NORTE, EMPRESA])
def test_h_abrir_un_envio_de_una_ajena_da_404_y_la_ficha_no_cambia(nombre: str) -> None:
    ana = dentro(app, "ana")
    _abierta(ana, SUR)
    dar_miembro(_caso(nombre), "beto")
    respuesta = _abrir_envio(ana, nombre)
    assert (respuesta.status_code, respuesta.json()) == (404, {"detalle": SIN_ENVIO})
    assert _actual(ana) == SUR
    rita = dentro(app, "rita")
    _abierta(rita, SUR)
    assert _abrir_envio(rita, nombre).status_code == 200


# --- (i) identidad ilegible -----------------------------------------------------------------------


def test_i_una_identidad_mal_formada_no_aparece_para_quien_arma() -> None:
    identidad_mal_formada(_caso(NORTE))
    assert _lista(dentro(app, "ana")) == [EMPRESA, SUR]
    assert _lista(dentro(app, "admin")) == [NORTE, EMPRESA, SUR]


# --- (j) los que no comprueban --------------------------------------------------------------------


_PAQUETES = ("api", "aplicacion", "operacion", "seguridad", "produccion", "asistente")


def _quienes_importan(nombre: str, paquetes: tuple[str, ...] = _PAQUETES) -> set[str]:
    """Los módulos que importan `nombre` o lo usan como atributo (`modulo.nombre`)."""
    hallados = set()
    for paquete in paquetes:
        for archivo in (RAIZ_DEL_REPO / paquete).rglob("*.py"):
            arbol = ast.parse(archivo.read_text(encoding="utf-8"))
            for nodo in ast.walk(arbol):
                usa = (
                    isinstance(nodo, ast.ImportFrom) and any(a.name == nombre for a in nodo.names)
                ) or (isinstance(nodo, ast.Attribute) and nodo.attr == nombre)
                if usa:
                    hallados.add(archivo.relative_to(RAIZ_DEL_REPO).as_posix())
    return hallados


def test_j_solo_tres_modulos_usan_la_url_sin_comprobar() -> None:
    assert _quienes_importan("url_sin_comprobar_membresia") == {
        "api/rutas/casos.py",
        "api/rutas/obras.py",
        "api/rutas/notificaciones.py",
    }


_COMPRUEBAN_POR_SU_CUENTA = {
    "api/rutas/aprobaciones.py",
    "api/rutas/casos.py",
    "api/rutas/miembros.py",
    "api/rutas/proyectos.py",
    "api/rutas/sesion.py",
}
#: Las otras formas de llegar a una carpeta sin `url_de_la_peticion`, que es la que comprueba la
#: membresía (M4): la carpeta que eligió la ficha, la del proceso y un motor armado con una ruta.
#: Quién las usa en `api/`, a mano. Las rutas de `_COMPRUEBAN_POR_SU_CUENTA` pasan por
#: `caso_web.puede_entrar` antes de abrir (spec §7.3); `obras.py` solo rotula la de la empresa;
#: `dependencias.py` las define (allí `url_sin_comprobar_membresia` lee la elegida).
_ATAJOS_A_UNA_CARPETA: dict[str, set[str]] = {
    "elegido": {"api/dependencias.py", "api/rutas/sesion.py"},
    "url_del_proceso": (_COMPRUEBAN_POR_SU_CUENTA - {"api/rutas/miembros.py"})
    | {"api/rutas/obras.py"},
    "url_de_ruta": _COMPRUEBAN_POR_SU_CUENTA,
    # `sesion.py` abre la carpeta solo con `sesion_de_la_carpeta` (N3 del lote 8, 2026-12-09)
    "obtener_motor": _COMPRUEBAN_POR_SU_CUENTA - {"api/rutas/proyectos.py", "api/rutas/sesion.py"},
    # 2026-12-09: abrir otra carpeta sin entrar a `core.catalog` (lote 8 de validación)
    "sesion_de_la_carpeta": {"api/rutas/aprobaciones.py", "api/rutas/sesion.py"},
    "sesion_de_escritura_de_la_carpeta": {"api/rutas/proyectos.py"},
}


@pytest.mark.parametrize("atajo", sorted(_ATAJOS_A_UNA_CARPETA))
def test_j_los_atajos_a_una_carpeta_solo_en_los_modulos_que_comprueban(atajo: str) -> None:
    """Una ruta nueva que llegue a una carpeta por un atajo, sin la membresía, rompe esta prueba:
    que compruebe con `caso_web.puede_entrar` (o pase por `url_de_la_peticion`) y se anote aquí."""
    assert _quienes_importan(atajo, ("api",)) == _ATAJOS_A_UNA_CARPETA[atajo]


#: El aviso que da norte a quien trabajó en su obra: la entrega ya pasó (`_entrega_vencida`).
ENTREGA_VENCIDA_EN_NORTE = (
    f"«{OBRA}» no está entregada y debía entregarse el 05/01/2026.",
    f"/obra/{NORTE}/1/resumen",
)


def _entrega_vencida(nombre: str) -> None:
    """Fija en `nombre` una entrega al cliente ya pasada de la obra que envió ana: al barrer esa
    carpeta, `GET /v1/notificaciones` le da a ana el aviso «debía entregarse»."""
    motor = crear_motor(f"sqlite:///{_caso(nombre).as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            fijar_entrega(
                sesion, OBRA, date(2026, 1, 5), responsable=ANA, ahora=datetime(2026, 1, 1, 9)
            )
            sesion.commit()
    finally:
        motor.dispose()


def _avisos(cuenta) -> list[tuple[str, str]]:
    respuesta = cuenta[0].get("/v1/notificaciones")
    assert respuesta.status_code == 200, respuesta.text
    return [(n["titulo"], n["enlace"]["ruta"]) for n in respuesta.json()["notificaciones"]]


def test_j_las_notificaciones_barren_la_carpeta_abierta_de_un_miembro() -> None:
    """El testigo de la siguiente: la carpeta sembrada sí da un aviso a quien puede entrar."""
    _entrega_vencida(NORTE)
    ana = dentro(app, "ana")
    _abierta(ana, NORTE)
    dar_miembro(_caso(NORTE), "beto", "ana")
    assert _avisos(ana) == [ENTREGA_VENCIDA_EN_NORTE]


def test_j_con_una_ajena_las_notificaciones_responden_sin_barrerla_y_la_carpeta_no(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Con la carpeta ajena abierta, `GET /v1/notificaciones` barre sin ella (spec §7.2): no la
    abre (nada que registrar) y no da sus avisos; `GET /v1/casos/actual`, que la lee, da 403."""
    _entrega_vencida(NORTE)
    ana = dentro(app, "ana")
    _abierta(ana, NORTE)
    dar_miembro(_caso(NORTE), "beto")
    with caplog.at_level(logging.WARNING, logger=avisos_por_evento.__name__):
        assert _avisos(ana) == []
    assert [r.getMessage() for r in caplog.records if r.name == avisos_por_evento.__name__] == []
    respuesta = ana[0].get("/v1/casos/actual")
    assert (respuesta.status_code, respuesta.json()) == (403, {"detalle": sin_entrada(NORTE)})
    assert ana[0].get("/v1/casos").status_code == 200


# --- (k) el costo ---------------------------------------------------------------------------------


@pytest.fixture
def _cuenta_lecturas(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Cuenta las validaciones de sesión, las lecturas de identidad y las consultas de miembros."""
    cuenta = {"sesion": 0, "identidad": 0, "miembros": 0}

    def contar(clave: str, original: Callable):
        def contada(*args, **kwargs):
            cuenta[clave] += 1
            return original(*args, **kwargs)

        return contada

    monkeypatch.setattr(sesiones, "validar", contar("sesion", sesiones.validar))
    monkeypatch.setattr(caso_web, "identidad_de", contar("identidad", caso_web.identidad_de))
    monkeypatch.setattr(membresia, "leer", contar("miembros", membresia.leer))
    return cuenta


def _leer_un_borrador(cuenta, cuantas: dict[str, int]) -> None:
    """`GET /v1/hoja/borradores/{id}` resuelve el caso dos veces (`SesionDep` y `_vivo`)."""
    navegador, ficha = cuenta
    _abierta(cuenta, NORTE)
    vivo = hoja_borradores.crear(
        sesiones.huella_de(ficha),
        dependencias.url_de_ruta(_caso(NORTE)),
        "1",
        "VIV-001",
        Borrador(fecha=date(2026, 10, 19)),
        None,
    )
    cuantas.update(sesion=0, identidad=0, miembros=0)
    respuesta = navegador.get(f"/v1/hoja/borradores/{vivo.id}")
    assert respuesta.status_code != 403, respuesta.text


def test_k_quien_solo_arma_paga_una_lectura_de_cada_cosa(_cuenta_lecturas) -> None:
    dar_miembro(_caso(NORTE), "ana")
    _leer_un_borrador(dentro(app, "ana"), _cuenta_lecturas)
    assert _cuenta_lecturas == {"sesion": 1, "identidad": 1, "miembros": 1}


def test_k_quien_esta_exento_no_lee_identidad_ni_miembros(_cuenta_lecturas) -> None:
    dar_miembro(_caso(NORTE), "beto")
    _leer_un_borrador(dentro(app, "mixta"), _cuenta_lecturas)
    assert _cuenta_lecturas == {"sesion": 1, "identidad": 0, "miembros": 0}


def test_k_la_clave_no_lee_identidad_ni_miembros(_cuenta_lecturas) -> None:
    clave = crear_clave_de_prueba()
    respuesta = cliente(app).get("/v1/proyectos", headers={CABECERA: clave})
    assert respuesta.status_code == 200, respuesta.text
    assert _cuenta_lecturas == {"sesion": 0, "identidad": 0, "miembros": 0}


# --- (l) la demostración con la siembra real, y la subida -----------------------------------------


def _siembra_con_la_forma_real(salida: Path) -> None:
    """Como `scripts/seed_demo.py`: solo el esquema del núcleo, sin revisión de Alembic."""
    motor = crear_motor(f"sqlite:///{salida.as_posix()}")
    try:
        crear_esquema(motor)
    finally:
        motor.dispose()


def test_l_la_demostracion_nace_con_su_identidad() -> None:
    app.dependency_overrides[rutas_casos.ejecutor_de_demostracion] = lambda: (
        _siembra_con_la_forma_real
    )
    ana = dentro(app, "ana")
    respuesta = ana[0].post("/v1/casos/demostracion", headers=protegida(ana[1]))
    assert respuesta.status_code == 201, respuesta.text
    demo = identidad(_caso("demostracion.db"))
    assert demo is not None and FORMA_IDENTIDAD.fullmatch(demo)
    _abierta(ana, "demostracion.db")
    assert identidad(_caso("demostracion.db")) == demo


def test_l_subir_una_carpeta_le_da_una_identidad_nueva() -> None:
    ana = dentro(app, "ana")
    navegador, ficha = ana
    contenido = _caso(SUR).read_bytes()
    respuesta = navegador.post(
        "/v1/casos/subida",
        files={"archivo": ("sur-de-vuelta.db", contenido, "application/octet-stream")},
        headers=protegida(ficha),
    )
    assert respuesta.status_code == 201, respuesta.text
    subida = identidad(_caso("sur-de-vuelta.db"))
    assert subida is not None and FORMA_IDENTIDAD.fullmatch(subida)
    assert subida != identidad(_caso(SUR))
