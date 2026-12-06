"""Límite de solicitudes por equipo y por ruta, sin freno global (R6, H10; tarea 21 del plan D-1).

Hasta aquí el freno de los fallos de acceso era uno solo para todo el proceso: veinte fallos desde
cualquier equipo hacían esperar a todos, y las rutas que escriben no tenían límite. La regla nueva
cuenta por el par (equipo, ruta): el equipo es la IP del par TCP (IPv6 agrupado por su `/64`) y la
ruta, la plantilla de la ruta (con sus `{parametros}`, para que cambiar el identificador no abra un
cupo nuevo).

Oráculos a mano: la espera, que es lo que falta para que salga de la ventana el suceso que sobra
(calculada a mano con relojes inyectados: es lo que promete `Retry-After`), los mensajes literales y
los 401 de las rutas sin sesión.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from api.main import app
from seguridad import limites
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    ORIGEN,
    cliente,
    con_cuenta,
    copiar_instalacion,
    entrar,
    plantilla_con_cuentas,
    protegida,
)

EQUIPO_A = "192.168.1.10"
EQUIPO_B = "192.168.1.11"
AHORA = datetime(2026, 12, 17, 9, 0, 0)
MENSAJE_FRENO = (
    "Demasiados intentos fallidos en este equipo. Espere unos segundos y vuelva a probar."
)
MENSAJE_ESCRITURAS = (
    "Demasiadas solicitudes desde este equipo. Espere unos segundos y vuelva a probar."
)
LEIDAS = "/v1/notificaciones/leidas"
PREFERENCIAS = "/v1/notificaciones/preferencias"


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("limites"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> None:
    copiar_instalacion(_plantilla)


def _tope_de_escrituras(monkeypatch: pytest.MonkeyPatch, tope: int) -> None:
    monkeypatch.setattr(limites, "ESCRITURAS", limites.Limite(tope, timedelta(minutes=1)))


# --- (a) los fallos de un equipo no frenan a otro -------------------------------------------


def test_veinte_fallos_de_acceso_del_equipo_a_no_hacen_esperar_al_equipo_b() -> None:
    equipo_a = cliente(app, EQUIPO_A)
    inicio = time.monotonic()
    for numero in range(20):
        assert entrar(equipo_a, f"nadie{numero}", "no es la clave").status_code == 401
    frenado = entrar(equipo_a, "ana")
    transcurrido = time.monotonic() - inicio
    assert frenado.status_code == 429  # el equipo que falló sí espera
    # lo que falta para que el primer fallo salga de la ventana de 10 minutos, no 1 s
    assert 600 - transcurrido <= int(frenado.headers["retry-after"]) <= 600
    assert frenado.json() == {"detalle": MENSAJE_FRENO}
    assert entrar(cliente(app, EQUIPO_B), "ana").status_code == 200


# --- (b) las rutas que escriben tienen tope -------------------------------------------------


def test_pasado_el_tope_una_ruta_que_escribe_responde_429_con_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _tope_de_escrituras(monkeypatch, 3)
    navegador = cliente(app)
    inicio = time.monotonic()
    for _ in range(3):
        assert navegador.post(LEIDAS, json={}).status_code == 401  # sin sesión, pero cuenta
    frenada = navegador.post(LEIDAS, json={})
    transcurrido = time.monotonic() - inicio
    assert frenada.status_code == 429
    # lo que falta para que la primera salga de la ventana de 1 minuto, no 1 s
    assert 60 - transcurrido <= int(frenada.headers["retry-after"]) <= 60
    assert frenada.json() == {"detalle": MENSAJE_ESCRITURAS}


def test_leer_no_consume_el_tope_de_escrituras(monkeypatch: pytest.MonkeyPatch) -> None:
    _tope_de_escrituras(monkeypatch, 1)
    navegador = cliente(app)
    for _ in range(3):
        assert navegador.get("/v1/notificaciones").status_code == 401
    assert navegador.post(LEIDAS, json={}).status_code == 401


# --- (c) cada ruta y cada equipo con su propio tope -----------------------------------------


def test_el_tope_de_una_ruta_no_consume_el_de_otra(monkeypatch: pytest.MonkeyPatch) -> None:
    _tope_de_escrituras(monkeypatch, 2)
    navegador = cliente(app)
    for _ in range(2):
        navegador.post(LEIDAS, json={})
    assert navegador.post(LEIDAS, json={}).status_code == 429
    assert navegador.put(PREFERENCIAS, json={}).status_code == 401
    assert cliente(app, EQUIPO_B).post(LEIDAS, json={}).status_code == 401  # otro equipo


def test_cambiar_el_identificador_de_la_ruta_no_abre_otro_tope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _tope_de_escrituras(monkeypatch, 2)
    navegador = cliente(app)
    navegador.post("/presupuestos/P-1/descartar", json={})
    navegador.post("/presupuestos/P-2/descartar", json={})
    assert navegador.post("/presupuestos/P-3/descartar", json={}).status_code == 429


# --- quien llama sin credencial no gasta el cupo de quien la trae ------------------------------


def test_las_solicitudes_sin_credencial_no_gastan_el_cupo_de_quien_entra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """En el escritorio todo llega desde 127.0.0.1: un proceso local o una página ajena que haga
    POST a ciegas (sin la cookie `SameSite=Strict` ni la clave) no deja en 429 a la persona."""
    navegador, ficha = con_cuenta(app, "ana")
    _tope_de_escrituras(monkeypatch, 3)
    ajeno = cliente(app)  # el mismo equipo, sin cookie ni clave
    for _ in range(3):
        assert ajeno.post(LEIDAS, json={}).status_code == 401
    assert ajeno.post(LEIDAS, json={}).status_code == 429
    con_sesion = navegador.post(LEIDAS, json={"todas": True}, headers=protegida(ficha))
    assert con_sesion.status_code == 200, con_sesion.text
    integracion = cliente(app).post(
        LEIDAS, json={"todas": True}, headers={CABECERA: crear_clave_de_prueba()}
    )
    assert integracion.status_code == 403  # pasó el límite; las notificaciones son de una cuenta


@pytest.mark.parametrize("origen", ["https://ajena.example", "null"])
def test_una_pagina_ajena_no_deja_en_429_la_entrada_de_la_persona(origen: str) -> None:
    """Las rutas de entrada se usan antes de tener credencial. Una página de otro sitio abierta en
    el navegador hace POST a ciegas a `/v1/sesion` (sin CORS: cuerpo `text/plain` y su `Origin`, o
    `null` si es opaca); el límite corre antes que el rechazo del `Origin` ajeno, así que cada uno
    toma un lugar. Esa página se frena en su propio cupo, no en el de la persona, que entra con el
    `Origin` propio que manda el front."""
    pagina = cliente(app)
    ajena = {"Origin": origen, "Content-Type": "text/plain"}
    for _ in range(limites.TOPE_ESCRITURAS):
        assert pagina.post("/v1/sesion", content="x", headers=ajena).status_code != 429
    assert pagina.post("/v1/sesion", content="x", headers=ajena).status_code == 429
    persona = entrar(cliente(app), "ana", headers={"Origin": ORIGEN})
    assert persona.status_code == 200, persona.text


# --- la regla, sin HTTP -----------------------------------------------------------------------


def test_tras_esperar_lo_pedido_el_siguiente_cabe_y_antes_no() -> None:
    """Lo que promete `Retry-After`: con el tope lleno, la espera es lo que falta para que el suceso
    más antiguo salga de la ventana; un instante antes todavía no cabe."""
    limite = limites.Limite(3, timedelta(minutes=1))
    for segundos in (0, 10, 20):
        assert limite.tomar(EQUIPO_A, "r", AHORA + timedelta(seconds=segundos)) == 0.0
    rechazado = AHORA + timedelta(seconds=30)
    espera = limite.tomar(EQUIPO_A, "r", rechazado)
    assert espera == 30.0  # el de las 9:00:00 sale de la ventana a las 9:01:00
    cabe = rechazado + timedelta(seconds=espera)
    assert limite.tomar(EQUIPO_A, "r", cabe - timedelta(microseconds=1)) > 0.0
    assert limite.tomar(EQUIPO_A, "r", cabe) == 0.0


def test_lo_rechazado_no_suma_y_la_espera_baja_con_el_reloj() -> None:
    limite = limites.Limite(2, timedelta(hours=1))
    assert [limite.tomar(EQUIPO_A, "r", AHORA) for _ in range(4)] == [0.0, 0.0, 3600.0, 3600.0]
    assert limite.tomar(EQUIPO_A, "r", AHORA + timedelta(minutes=45)) == 900.0
    # lo rechazado no suma: a la hora exacta de los dos primeros vuelve a caber
    assert limite.tomar(EQUIPO_A, "r", AHORA + timedelta(hours=1)) == 0.0


def test_con_mas_sucesos_que_el_tope_espera_a_que_salgan_los_que_sobran() -> None:
    """`registrar` suma siempre (dos fallos a la vez pueden pasar la puerta juntos): con tope 2 y
    cuatro fallos (9:00, 9:01, 9:02 y 9:03), cabe otro cuando sale el de las 9:02."""
    limite = limites.Limite(2, timedelta(minutes=10))
    for minuto in range(4):
        limite.registrar(EQUIPO_A, "/v1/sesion", AHORA + timedelta(minutes=minuto))
    momento = AHORA + timedelta(minutes=5)
    assert limite.espera(EQUIPO_A, "/v1/sesion", momento) == 420.0  # de las 9:05 a las 9:12
    cabe = AHORA + timedelta(minutes=12)
    assert limite.espera(EQUIPO_A, "/v1/sesion", cabe - timedelta(microseconds=1)) > 0.0
    assert limite.espera(EQUIPO_A, "/v1/sesion", cabe) == 0.0
    assert limite.espera(EQUIPO_B, "/v1/sesion", momento) == 0.0
    assert limite.espera(EQUIPO_A, "/v1/otra", momento) == 0.0


def test_las_claves_vencidas_se_purgan_al_llegar_una_nueva() -> None:
    limite = limites.Limite(1, timedelta(minutes=1))
    for numero in range(limites.MAXIMO_CLAVES_EN_MEMORIA):
        limite.registrar(EQUIPO_A, f"/r{numero}", AHORA)
    limite.registrar(EQUIPO_A, "/nueva", AHORA + timedelta(minutes=1))
    assert len(limite) == 1  # todas las vencidas salen, no solo la más vieja


def test_con_todas_las_claves_activas_la_memoria_no_pasa_del_tope() -> None:
    limite = limites.Limite(1, timedelta(hours=1))
    for numero in range(limites.MAXIMO_CLAVES_EN_MEMORIA):
        limite.registrar(EQUIPO_A, f"/r{numero}", AHORA)
    # con su cuenta llena, a /r0 le falta la hora entera; y vuelve a ser la más reciente
    assert limite.espera(EQUIPO_A, "/r0", AHORA) == 3600.0
    for numero in range(3):
        limite.registrar(EQUIPO_B, f"/r{numero}", AHORA)
    assert len(limite) == limites.MAXIMO_CLAVES_EN_MEMORIA
    # salen las de actividad más antigua (/r1, /r2 y /r3 del equipo A); /r0 sigue con su cuenta
    assert limite.espera(EQUIPO_A, "/r0", AHORA) == 3600.0
    assert limite.espera(EQUIPO_A, "/r4", AHORA) == 3600.0
    assert limite.espera(EQUIPO_A, "/r1", AHORA) == 0.0  # olvidada: vuelve a empezar


@pytest.mark.parametrize(
    "ip,equipo",
    [
        ("192.168.1.10", "192.168.1.10"),
        ("::ffff:192.168.1.10", "192.168.1.10"),
        ("2001:db8:abcd:1:ffff:1234::9", "2001:db8:abcd:1::/64"),
        ("fe80::1%eth0", "fe80::/64"),
        ("  testclient ", "testclient"),
        ("", ""),
    ],
)
def test_el_equipo_es_la_ip_y_en_ipv6_su_prefijo_64(ip: str, equipo: str) -> None:
    assert limites.clave_de_equipo(ip) == equipo
