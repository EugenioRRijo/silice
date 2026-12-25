"""El conductor de la corrida (capacidad A, T11; diseño de la corrida, §4 a §7 y §9). Sin red: el
cliente es de mentira (`tests/fixtures/medicion_ia/clientes.py`) y las carpetas son de `tmp_path`.

Los oráculos son cuentas escritas a mano en cada prueba. Las tarifas de prueba son las del diseño
(§2): normal 1,50 y 7,50 USD por millón, y por lotes la mitad, 0,75 y 3,75.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from asistente.proveedores.base import Tarifa, Uso
from scripts.medicion_ia.corrida import (
    CombinacionNoPermitida,
    Corrida,
    CorridaDetenida,
    CorridaEnCurso,
    EstadoDeCorrida,
    EstadoDeTrabajo,
    TopeExcedido,
    gastado_en,
)
from scripts.medicion_ia.grabaciones import (
    GRATIS,
    PAGADA,
    Grabacion,
    Peticion,
    anexar_grabacion,
    leer_grabaciones,
)
from tests.fixtures.medicion_ia.clientes import (
    ClienteDeLotesDeMentira,
    ClienteUnoPorUnoDeMentira,
    error_de_transporte,
)
from tests.fixtures.medicion_ia.peticiones import respuesta_de_lineas

NORMAL = "gemini-helium"
LOTES = "gemini-helium:lotes"
TARIFAS = {
    NORMAL: Tarifa(Decimal("1.5"), Decimal("7.5")),
    LOTES: Tarifa(Decimal("0.75"), Decimal("3.75")),
}
DIA = date(2026, 12, 14)


def _peticiones(n: int, *, r: int = 1, desde: int = 0, fichas: int = 1000, tope: int = 100):
    return [
        Peticion.de({"caso": i}, r, fichas=fichas, tope_salida=tope)
        for i in range(desde, desde + n)
    ]


def _corrida(tmp_path: Path, cliente, **extra) -> Corrida:
    extra.setdefault("clave_de_google", PAGADA)
    extra.setdefault("tarifas", TARIFAS)
    extra.setdefault("esperar", lambda segundos: None)
    return Corrida(tmp_path / "corrida", cliente, **extra)


def _diario(tmp_path: Path) -> list[dict]:
    ruta = tmp_path / "corrida" / "diario.jsonl"
    if not ruta.is_file():
        return []
    return [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines()]


def _grabaciones(tmp_path: Path) -> list[Grabacion]:
    return leer_grabaciones(tmp_path / "corrida" / "grabaciones.jsonl")


def _display_name(peticiones, intento: int) -> str:
    """El SHA-256 del contenido del lote (sus claves ordenadas, una por línea) y el intento."""
    contenido = "\n".join(sorted(p.clave for p in peticiones))
    return f"{hashlib.sha256(contenido.encode()).hexdigest()}-{intento}"


# --- la cota y el tope: preparar_lote es el ensayo en seco ---------------------------------------


def test_la_cota_de_la_corrida_es_la_del_diseno_a_mano(tmp_path: Path):
    # 180 peticiones con 12.000 fichas de entrada y 4.096 de salida, en tarifa de lotes:
    # una: (12.000·0,75 + 4.096·3,75) / 10⁶ = (9.000 + 15.360) / 10⁶ = 0,02436 USD
    # 180 · 0,02436 = 4,3848 USD (el «unos 4,38 USD» de A, diseño de la corrida §8)
    cliente = ClienteDeLotesDeMentira()
    lote = _corrida(tmp_path, cliente).preparar(_peticiones(180, fichas=12_000, tope=4_096))
    assert lote.cota == Decimal("4.3848")
    assert (lote.peticiones, lote.por_enviar, lote.gastado) == (180, 180, Decimal(0))
    assert cliente.llamadas == {}  # el ensayo en seco no toca la red


def test_preparar_se_niega_por_encima_del_tope_y_deja_pasar_el_tope_justo(tmp_path: Path):
    peticiones = _peticiones(180, fichas=12_000, tope=4_096)
    cliente = ClienteDeLotesDeMentira()
    _corrida(tmp_path, cliente, tope=Decimal("4.3848")).preparar(peticiones)  # la cota es el tope
    with pytest.raises(TopeExcedido, match="4.3848"):
        _corrida(tmp_path, cliente, tope=Decimal("4.3847")).preparar(peticiones)  # un poco menos


def test_sin_decirlo_el_tope_de_la_corrida_es_de_20_usd_para_a_y_b_juntas(tmp_path: Path):
    """RNF-32 (Eugenio, 2026-12-02: «apruebo ese tope de 20»). Con una tarifa de 1 USD por millón
    de fichas, de entrada y de salida, una petición de 19.999.000 de entrada y 1.000 de salida
    cuesta (19.999.000 + 1.000) / 10⁶ = 20 USD: pasa; con una ficha más son 20,000001 y se niega.
    No se pasa `tope`: lo que se prueba es el de fábrica."""
    uno = Tarifa(Decimal(1), Decimal(1))
    cliente = ClienteDeLotesDeMentira()
    corrida = _corrida(tmp_path, cliente, tarifas={NORMAL: uno, LOTES: uno})
    assert corrida.preparar(_peticiones(1, fichas=19_999_000, tope=1_000)).cota == Decimal(20)
    with pytest.raises(TopeExcedido, match="20"):
        corrida.preparar(_peticiones(1, fichas=19_999_001, tope=1_000))
    assert cliente.llamadas == {}


def test_lo_gastado_cuenta_para_el_tope_antes_de_preparar(tmp_path: Path):
    # Gastado: 1.333.334 fichas de entrada a 0,75 por millón = 1.000.000,5 / 10⁶ = 1,0000005 USD,
    # de una grabación con la clave del proyecto con facturación; más la cota de la petición.
    anexar_grabacion(
        tmp_path / "corrida" / "grabaciones.jsonl",
        Grabacion("2" * 64, 1, Uso(1_333_334, 0), LOTES, PAGADA, respuesta_cruda={}),
    )
    peticiones = _peticiones(1, fichas=12_000, tope=4_096)
    with pytest.raises(TopeExcedido):
        _corrida(tmp_path, ClienteDeLotesDeMentira(), tope=Decimal("1.0204")).preparar(peticiones)
    # 1,0000005 + 0,02436 = 1,0243605: con tope 1,0243605 pasa.
    _corrida(tmp_path, ClienteDeLotesDeMentira(), tope=Decimal("1.0243605")).preparar(peticiones)


def test_preparar_solo_cuenta_lo_que_falta_por_enviar(tmp_path: Path):
    # 10 peticiones de cota 0,02436; 4 ya tienen grabación (con la clave gratuita, no cuestan):
    # faltan 6 → 6 · 0,02436 = 0,14616.
    peticiones = _peticiones(10, fichas=12_000, tope=4_096)
    for p in peticiones[:4]:
        anexar_grabacion(
            tmp_path / "corrida" / "grabaciones.jsonl",
            Grabacion(p.clave, p.r, Uso(), NORMAL, GRATIS, respuesta_cruda={}),
        )
    lote = _corrida(tmp_path, ClienteDeLotesDeMentira()).preparar(peticiones)
    assert (lote.peticiones, lote.por_enviar, lote.cota) == (10, 6, Decimal("0.14616"))


def test_preparar_no_cuenta_dos_veces_lo_que_ya_viaja_en_un_trabajo_vivo(tmp_path: Path):
    # 5 peticiones de cota 0,02436; 3 viajan en un trabajo vivo: faltan 2 → 0,04872 más la cota viva
    # (0,07308) en lo gastado.
    peticiones = _peticiones(5, fichas=12_000, tope=4_096)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.EN_CURSO)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones[:3])
        lote = corrida.preparar(peticiones)
    assert (lote.por_enviar, lote.cota, lote.gastado) == (2, Decimal("0.04872"), Decimal("0.07308"))


def test_el_resumen_del_ensayo_imprime_conteos_huella_y_cota_nunca_el_contenido(tmp_path: Path):
    secreto = "COTIZACION-RESERVADA-DEL-BANCO-SELLADO"
    peticiones = [
        Peticion.de({"texto": f"{secreto}-{i}"}, 1, fichas=1000, tope_salida=100) for i in range(3)
    ]
    lote = _corrida(tmp_path, ClienteDeLotesDeMentira()).preparar(peticiones)
    resumen = lote.resumen()
    assert secreto not in resumen
    assert "3 peticiones" in resumen
    assert lote.huella in resumen
    assert str(lote.cota) in resumen
    assert (
        lote.huella
        == hashlib.sha256("\n".join(sorted(p.clave for p in peticiones)).encode()).hexdigest()
    )


# --- enviar: el diario, el cerrojo y el tope con el cerrojo tomado -------------------------------


def test_enviar_anota_por_crear_antes_de_crear_y_creado_despues(tmp_path: Path):
    cliente = ClienteDeLotesDeMentira()
    vistos: list[list[str]] = []
    cliente.al_crear = lambda _: vistos.append([e["evento"] for e in _diario(tmp_path)])
    peticiones = _peticiones(3)

    with _corrida(tmp_path, cliente) as corrida:
        nombre = corrida.enviar(peticiones)

    assert vistos == [["por_crear"]]  # al crear, el diario ya decía por_crear
    por_crear, creado = _diario(tmp_path)
    assert nombre == _display_name(peticiones, 1)
    assert por_crear["display_name"] == nombre
    assert sorted(por_crear["claves"]) == sorted(p.clave for p in peticiones)
    assert por_crear["tarifa"] == LOTES
    assert por_crear["clave_de_google"] == PAGADA
    # 3 · (1.000·0,75 + 100·3,75) / 10⁶ = 3 · 1.125 / 10⁶ = 0,003375
    assert Decimal(por_crear["cota"]) == Decimal("0.003375")
    assert (creado["evento"], creado["display_name"], creado["nombre"]) == (
        "creado",
        nombre,
        "batches/1",
    )


def test_el_nombre_del_trabajo_no_depende_del_orden_de_las_peticiones(tmp_path: Path):
    peticiones = _peticiones(3)
    with _corrida(tmp_path, ClienteDeLotesDeMentira()) as corrida:
        assert corrida.enviar(list(reversed(peticiones))) == _display_name(peticiones, 1)


def test_con_el_cerrojo_de_otra_corrida_enviar_se_niega_y_no_crea_nada(tmp_path: Path):
    carpeta = tmp_path / "corrida"
    carpeta.mkdir()
    (carpeta / "corrida.lock").write_text("otra corrida", encoding="utf-8")
    cliente = ClienteDeLotesDeMentira()

    with pytest.raises(CorridaEnCurso), _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(_peticiones(2))

    assert cliente.llamadas == {}
    assert _diario(tmp_path) == []
    assert (carpeta / "corrida.lock").read_text(encoding="utf-8") == "otra corrida"  # no es suyo


def test_con_el_cerrojo_de_otro_conductor_recoger_se_niega_y_no_toca_a_google(tmp_path: Path):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.CON_EXITO)
    with _corrida(tmp_path, cliente) as primera:
        primera.enviar(peticiones)  # un trabajo creado y sin recoger
    carpeta = tmp_path / "corrida"
    (carpeta / "corrida.lock").write_text("otro conductor", encoding="utf-8")
    consultas_antes = dict(cliente.llamadas)

    with pytest.raises(CorridaEnCurso), _corrida(tmp_path, cliente) as corrida:
        corrida.recoger(peticiones)

    assert dict(cliente.llamadas) == consultas_antes  # ni estado ni resultados
    assert _grabaciones(tmp_path) == []
    assert (carpeta / "corrida.lock").read_text(encoding="utf-8") == "otro conductor"


def test_con_el_cerrojo_de_otro_conductor_correr_se_niega_antes_de_consultar_a_google(
    tmp_path: Path,
):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.CON_EXITO)
    with _corrida(tmp_path, cliente) as primera:
        primera.enviar(peticiones)  # un trabajo vivo en el diario: correr lo consultaría
    (tmp_path / "corrida" / "corrida.lock").write_text("otro conductor", encoding="utf-8")
    consultas_antes = dict(cliente.llamadas)

    with pytest.raises(CorridaEnCurso), _corrida(tmp_path, cliente) as corrida:
        corrida.correr(peticiones)

    assert dict(cliente.llamadas) == consultas_antes
    assert _grabaciones(tmp_path) == []


def test_recoger_y_correr_toman_el_cerrojo_al_entrar_y_se_sueltan_al_salir(tmp_path: Path):
    lock = tmp_path / "corrida" / "corrida.lock"
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        corrida.recoger(_peticiones(1))  # no hay nada que recoger, pero ya es el conductor
        assert lock.exists()
    assert not lock.exists()
    with _corrida(tmp_path, cliente) as otra:
        otra.correr(_peticiones(1))
        assert lock.exists()
    assert not lock.exists()


def test_el_cerrojo_se_toma_al_enviar_y_se_suelta_al_terminar_la_corrida(tmp_path: Path):
    lock = tmp_path / "corrida" / "corrida.lock"
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        assert not lock.exists()
        corrida.enviar(_peticiones(1))
        assert lock.exists()
        corrida.enviar(_peticiones(1, desde=1))  # la misma corrida lo conserva, no se estorba
        assert lock.exists()
    assert not lock.exists()
    with _corrida(tmp_path, cliente) as otra:  # y la siguiente puede tomarlo
        otra.enviar(_peticiones(1, desde=2))


def test_dos_preparaciones_que_juntas_pasan_el_tope_el_segundo_enviar_se_niega(tmp_path: Path):
    # Cada lote cuesta 1.000.000 · 0,75 / 10⁶ = 0,75 USD de cota (1 millón de fichas de entrada).
    # Con tope 1: cada preparación pasa sola, pero juntas son 1,50.
    primero = _peticiones(1, fichas=1_000_000, tope=0)
    segundo = _peticiones(1, desde=1, fichas=1_000_000, tope=0)
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente, tope=Decimal(1)) as corrida:
        corrida.preparar(primero)
        corrida.preparar(segundo)  # las dos preparaciones se hicieron con la cuenta vieja
        corrida.enviar(primero)
        with pytest.raises(TopeExcedido):
            corrida.enviar(segundo)
    assert [d for d, _ in cliente.creados] == [_display_name(primero, 1)]
    assert [e["evento"] for e in _diario(tmp_path)] == ["por_crear", "creado"]


def test_un_trabajo_vivo_cuenta_con_su_cota_y_uno_recogido_con_su_costo_real(tmp_path: Path):
    peticiones = _peticiones(1, fichas=1_000_000, tope=0)  # cota 0,75
    cliente = ClienteDeLotesDeMentira(
        lambda _: respuesta_de_lineas([], entrada=100_000, salida=0)  # costo real: 0,075
    )
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
        assert corrida.gastado() == Decimal("0.75")  # vivo: su cota
        corrida.recoger(peticiones)
        assert corrida.gastado() == Decimal("0.075")  # recogido: 100.000 · 0,75 / 10⁶


# --- las combinaciones de cliente y clave permitidas (§7) ----------------------------------------


@pytest.mark.parametrize(
    ("cliente", "clave", "peldano_1", "permitida"),
    [
        (ClienteUnoPorUnoDeMentira, GRATIS, False, True),  # peldaño 1 y corrida oficial gratis
        (ClienteUnoPorUnoDeMentira, PAGADA, False, False),  # pagar uno por uno: no
        (ClienteUnoPorUnoDeMentira, PAGADA, True, True),  # solo el peldaño 1 del plan B
        (ClienteUnoPorUnoDeMentira, GRATIS, True, True),
        (ClienteDeLotesDeMentira, PAGADA, False, True),
        (ClienteDeLotesDeMentira, PAGADA, True, True),
        (ClienteDeLotesDeMentira, GRATIS, False, False),  # lotes con la clave gratuita: no
        (ClienteDeLotesDeMentira, GRATIS, True, False),
    ],
)
def test_el_conductor_rechaza_las_combinaciones_de_cliente_y_clave_no_permitidas(
    tmp_path: Path, cliente, clave: str, peldano_1: bool, permitida: bool
):
    if permitida:
        _corrida(tmp_path, cliente(), clave_de_google=clave, peldano_1_del_plan_b=peldano_1)
    else:
        with pytest.raises(CombinacionNoPermitida):
            _corrida(tmp_path, cliente(), clave_de_google=clave, peldano_1_del_plan_b=peldano_1)


def test_una_clave_de_google_desconocida_se_rechaza(tmp_path: Path):
    with pytest.raises(CombinacionNoPermitida):
        _corrida(tmp_path, ClienteDeLotesDeMentira(), clave_de_google="otra-clave")


# --- el tope propio del peldaño 1 del plan B (30 llamadas y 1 USD) -------------------------------


def _peldano_1(tmp_path: Path, cliente=None, **extra) -> Corrida:
    return _corrida(
        tmp_path,
        cliente or ClienteUnoPorUnoDeMentira(),
        clave_de_google=PAGADA,
        peldano_1_del_plan_b=True,
        **extra,
    )


def test_el_peldano_1_pagado_se_niega_en_la_llamada_31(tmp_path: Path):
    # Cada petición cuesta de cota (100·1,5 + 0·7,5) / 10⁶ = 0,00015: el dinero no es el límite.
    treinta = _peticiones(30, fichas=100, tope=0)
    with _peldano_1(tmp_path) as corrida:
        corrida.enviar(treinta)  # 30 llamadas: pasa
        with pytest.raises(TopeExcedido, match="31"):
            corrida.enviar(_peticiones(1, desde=30, fichas=100, tope=0))  # la llamada 31


def test_el_peldano_1_pagado_se_niega_en_la_que_haria_pasar_1_usd(tmp_path: Path):
    # Cota de cada petición: (50.000·1,5 + 25.000·7,5) / 10⁶ = (75.000 + 187.500) / 10⁶ = 0,2625.
    # Tres: 0,7875 pasa; la cuarta daría 1,05 > 1 y se niega. El tope de la corrida (20) no estorba.
    with _peldano_1(tmp_path) as corrida:
        corrida.enviar(_peticiones(3, fichas=50_000, tope=25_000))
        with pytest.raises(TopeExcedido, match="1 USD"):
            corrida.enviar(_peticiones(1, desde=3, fichas=50_000, tope=25_000))


def test_sin_el_peldano_1_el_tope_propio_no_aplica(tmp_path: Path):
    with _corrida(tmp_path, ClienteDeLotesDeMentira()) as corrida:
        corrida.enviar(_peticiones(31, fichas=100, tope=0))  # 31 llamadas por lotes: sin tope de 30


# --- reanudar: no se paga dos veces --------------------------------------------------------------


def test_reanudar_con_todo_grabado_no_envia_nada(tmp_path: Path):
    peticiones = _peticiones(4)
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        assert corrida.correr(peticiones).estado is EstadoDeCorrida.COMPLETA
    assert len(cliente.creados) == 1

    with _corrida(tmp_path, cliente) as otra:
        resultado = otra.correr(peticiones)

    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert len(cliente.creados) == 1  # no se creó nada nuevo
    assert resultado.trabajos_creados == 0


def test_reanudar_con_la_mitad_grabada_envia_solo_la_otra_mitad(tmp_path: Path):
    peticiones = _peticiones(6)
    for p in peticiones[:3]:
        anexar_grabacion(
            tmp_path / "corrida" / "grabaciones.jsonl",
            Grabacion(p.clave, p.r, Uso(), LOTES, PAGADA, respuesta_cruda={}),
        )
    cliente = ClienteDeLotesDeMentira()

    with _corrida(tmp_path, cliente) as corrida:
        assert corrida.correr(peticiones).estado is EstadoDeCorrida.COMPLETA

    assert cliente.creados == [
        (_display_name(peticiones[3:], 1), tuple(sorted(p.clave for p in peticiones[3:])))
    ]
    assert len(_grabaciones(tmp_path)) == 6


def test_un_corte_entre_enviar_y_recoger_reanudar_recoge_el_trabajo_vivo_sin_crear_otro(
    tmp_path: Path,
):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.EN_CURSO)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
    # El proceso murió aquí. Google termina el trabajo mientras tanto.
    cliente.avanzar_todos(EstadoDeTrabajo.CON_EXITO)

    with _corrida(tmp_path, cliente) as nueva:
        resultado = nueva.correr(peticiones)

    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert len(cliente.creados) == 1
    assert len(_grabaciones(tmp_path)) == 3
    assert [e["evento"] for e in _diario(tmp_path)] == ["por_crear", "creado", "recogido"]


def test_un_corte_antes_de_anotar_creado_se_lista_por_display_name_y_no_se_crea_otro(
    tmp_path: Path,
):
    # El trabajo se creó en Google pero el proceso murió antes de anotar «creado».
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira()
    cliente.crea_y_falla(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt), _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
    assert [e["evento"] for e in _diario(tmp_path)] == ["por_crear"]

    with _corrida(tmp_path, cliente) as nueva:
        assert nueva.correr(peticiones).estado is EstadoDeCorrida.COMPLETA

    assert len(cliente.creados) == 1  # ni el reenvío ni la reanudación crearon uno segundo
    assert cliente.llamadas["listar"] >= 1
    assert [e["evento"] for e in _diario(tmp_path)] == ["por_crear", "creado", "recogido"]


def test_si_el_corte_no_llego_a_crear_nada_la_reanudacion_lo_crea_con_el_mismo_nombre(
    tmp_path: Path,
):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira()
    cliente.programar("crear", KeyboardInterrupt())  # murió antes de que Google lo registrara
    with pytest.raises(KeyboardInterrupt), _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)

    with _corrida(tmp_path, cliente) as nueva:
        assert nueva.correr(peticiones).estado is EstadoDeCorrida.COMPLETA

    assert [d for d, _ in cliente.creados] == [_display_name(peticiones, 1)]


def test_si_se_agota_la_espera_al_crear_se_lista_y_no_se_crea_otro(tmp_path: Path):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira()
    cliente.crea_y_falla(error_de_transporte(None))  # la espera se agotó, pero el trabajo existe
    with _corrida(tmp_path, cliente) as corrida:
        nombre = corrida.enviar(peticiones)

    assert nombre == _display_name(peticiones, 1)
    assert len(cliente.creados) == 1
    assert cliente.llamadas["crear"] == 1  # crear no se reintenta a ciegas
    assert cliente.llamadas["listar"] == 1
    assert [e["evento"] for e in _diario(tmp_path)] == ["por_crear", "creado"]
    assert _diario(tmp_path)[1]["nombre"] == "batches/1"


def test_si_al_listar_no_esta_el_trabajo_la_corrida_se_detiene_sin_crear_otro(tmp_path: Path):
    cliente = ClienteDeLotesDeMentira()
    cliente.programar("crear", error_de_transporte(503))  # falló antes de registrarlo
    with pytest.raises(CorridaDetenida), _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(_peticiones(2))
    assert cliente.llamadas["crear"] == 1
    assert cliente.creados == []
    assert [e["evento"] for e in _diario(tmp_path)] == ["por_crear"]


# --- los estados de un trabajo al reanudar (tabla de §4) -----------------------------------------


@pytest.mark.parametrize("estado", [EstadoDeTrabajo.PENDIENTE, EstadoDeTrabajo.EN_CURSO])
def test_un_trabajo_pendiente_o_en_curso_se_espera_y_sus_claves_no_se_reenvian(
    tmp_path: Path, estado: EstadoDeTrabajo
):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=estado)
    with _corrida(tmp_path, cliente, esperar=cliente.esperar) as corrida:
        resultado = corrida.correr(peticiones, consultas=3)

    assert resultado.estado is EstadoDeCorrida.EN_ESPERA
    assert len(cliente.creados) == 1
    assert _grabaciones(tmp_path) == []
    assert cliente.esperas == [30.0, 30.0, 30.0]  # se espera entre una consulta y otra


def test_un_trabajo_en_curso_que_termina_mientras_se_espera_se_recoge(tmp_path: Path):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.EN_CURSO)
    with _corrida(
        tmp_path, cliente, esperar=lambda _: cliente.avanzar_todos(EstadoDeTrabajo.CON_EXITO)
    ) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert len(cliente.creados) == 1
    assert len(_grabaciones(tmp_path)) == 3


def test_un_trabajo_con_exito_sin_recoger_se_recoge_y_sus_claves_no_se_reenvian(tmp_path: Path):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
    with _corrida(tmp_path, cliente) as nueva:
        assert nueva.correr(peticiones).estado is EstadoDeCorrida.COMPLETA
    assert len(cliente.creados) == 1
    assert {g.clave for g in _grabaciones(tmp_path)} == {p.clave for p in peticiones}


@pytest.mark.parametrize(
    "estado", [EstadoDeTrabajo.FALLIDO, EstadoDeTrabajo.CANCELADO, EstadoDeTrabajo.VENCIDO]
)
def test_un_trabajo_fallido_cancelado_o_vencido_reenvia_sus_claves_con_el_intento_siguiente(
    tmp_path: Path, estado: EstadoDeTrabajo
):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira(estado_al_crear=estado)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
    cliente.estado_al_crear = EstadoDeTrabajo.CON_EXITO  # el trabajo nuevo sí sale bien

    with _corrida(tmp_path, cliente) as nueva:
        assert nueva.correr(peticiones).estado is EstadoDeCorrida.COMPLETA

    assert [d for d, _ in cliente.creados] == [
        _display_name(peticiones, 1),
        _display_name(peticiones, 2),  # el reenvío lleva el intento siguiente
    ]
    eventos = [(e["evento"], e["display_name"]) for e in _diario(tmp_path)]
    assert ("descartado", _display_name(peticiones, 1)) in eventos
    assert len(_grabaciones(tmp_path)) == 3


def test_un_reenvio_parcial_manda_solo_las_claves_sin_respuesta(tmp_path: Path):
    peticiones = _peticiones(4)
    anexar_grabacion(
        tmp_path / "corrida" / "grabaciones.jsonl",
        Grabacion(peticiones[0].clave, 1, Uso(), LOTES, PAGADA, respuesta_cruda={}),
    )
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.FALLIDO)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones[1:])
    cliente.estado_al_crear = EstadoDeTrabajo.CON_EXITO
    with _corrida(tmp_path, cliente) as nueva:
        nueva.correr(peticiones)
    assert [claves for _, claves in cliente.creados][-1] == tuple(
        sorted(p.clave for p in peticiones[1:])
    )


# --- recoger: lo crudo se guarda antes de analizarlo ---------------------------------------------


def _analizador_roto(linea: str):
    raise RuntimeError("analizador roto")


def test_el_archivo_de_resultados_se_guarda_crudo_antes_de_analizarlo(tmp_path: Path):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        nombre = corrida.enviar(peticiones)
        crudo = cliente.resultados("batches/1")
        cliente.analizar = _analizador_roto  # type: ignore[method-assign]
        with pytest.raises(RuntimeError, match="analizador roto"):
            corrida.recoger(peticiones)

    guardado = (tmp_path / "corrida" / "resultados" / f"{nombre}.crudo").read_text(encoding="utf-8")
    assert guardado == crudo
    assert "recogido" not in [e["evento"] for e in _diario(tmp_path)]


def test_recoger_dos_veces_no_duplica_las_grabaciones(tmp_path: Path):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
        corrida.recoger(peticiones)
        # Se pierde la anotación de «recogido» (un corte justo ahí) y se vuelve a recoger.
        ruta = tmp_path / "corrida" / "diario.jsonl"
        lineas = ruta.read_text(encoding="utf-8").splitlines()
        ruta.write_text("\n".join(lineas[:-1]) + "\n", encoding="utf-8")
        corrida.recoger(peticiones)
    assert len(_grabaciones(tmp_path)) == 3


def test_cada_grabacion_lleva_la_tarifa_y_la_clave_de_quien_la_envio(tmp_path: Path):
    peticiones = _peticiones(2, r=2)
    with _corrida(tmp_path, ClienteDeLotesDeMentira()) as corrida:
        corrida.correr(peticiones)
    for grabacion in _grabaciones(tmp_path):
        assert (grabacion.tarifa, grabacion.clave_de_google, grabacion.r) == (LOTES, PAGADA, 2)
        assert grabacion.uso == Uso(900, 700, 0, 0)  # el uso de la respuesta de mentira


def test_una_respuesta_fuera_del_esquema_se_graba_como_resultado_y_la_corrida_sigue(
    tmp_path: Path,
):
    peticiones = _peticiones(3)
    cliente = ClienteDeLotesDeMentira(
        lambda p: (
            {"texto": "esto no es lo que se pidió", "llamadas": [], "fin": "fin"}
            if p.clave == peticiones[1].clave
            else respuesta_de_lineas([])
        )
    )
    with _corrida(tmp_path, cliente) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.COMPLETA
    rara = next(g for g in _grabaciones(tmp_path) if g.clave == peticiones[1].clave)
    assert rara.respuesta_cruda == {
        "texto": "esto no es lo que se pidió",
        "llamadas": [],
        "fin": "fin",
    }
    assert len(cliente.creados) == 1  # no se volvió a pedir


def test_una_clave_desconocida_en_los_resultados_detiene_la_corrida(tmp_path: Path):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira()
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
        with pytest.raises(CorridaDetenida, match="desconocida"):
            corrida.recoger(peticiones[:1])  # el plan no incluye una de las claves del trabajo


# --- fallas técnicas: la clave vuelve en la ronda siguiente, con tope de 2 rondas ----------------


def test_una_falla_tecnica_deja_la_clave_pendiente_y_vuelve_en_la_ronda_siguiente(tmp_path: Path):
    peticiones = _peticiones(3)
    intentos = {"n": 0}

    def responder(p: Peticion):
        if p.clave == peticiones[1].clave:
            intentos["n"] += 1
            if intentos["n"] == 1:
                return "503: modelo sobrecargado"  # una falla técnica de esa petición
        return respuesta_de_lineas([])

    cliente = ClienteDeLotesDeMentira(responder)
    with _corrida(tmp_path, cliente) as corrida:
        resultado = corrida.correr(peticiones)

    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert [claves for _, claves in cliente.creados] == [
        tuple(sorted(p.clave for p in peticiones)),
        (peticiones[1].clave,),  # solo esa clave en la ronda 2
    ]
    falla = next(g for g in _grabaciones(tmp_path) if g.falla_tecnica)
    assert falla.falla_tecnica == "503: modelo sobrecargado"
    assert falla.uso == Uso()


def test_con_dos_rondas_fallidas_de_una_clave_la_corrida_se_detiene_y_lo_informa(tmp_path: Path):
    peticiones = _peticiones(2)
    cliente = ClienteDeLotesDeMentira(
        lambda p: "429: cuota" if p.clave == peticiones[0].clave else respuesta_de_lineas([])
    )
    with pytest.raises(CorridaDetenida, match="2 rondas"), _corrida(tmp_path, cliente) as corrida:
        corrida.correr(peticiones)
    assert len(cliente.creados) == 2  # la ronda 1 y la ronda 2; no hubo una tercera


# --- los reintentos estrechos del conductor ------------------------------------------------------


@pytest.mark.parametrize("codigo", [None, 429, 500, 503])
def test_ante_una_falla_pasajera_se_reintenta_como_maximo_2_veces_con_espera_creciente(
    tmp_path: Path, codigo: int | None
):
    cliente = ClienteDeLotesDeMentira(estado_al_crear=EstadoDeTrabajo.CON_EXITO)
    peticiones = _peticiones(1)
    with _corrida(tmp_path, cliente, esperar=cliente.esperar) as corrida:
        corrida.enviar(peticiones)
        cliente.llamadas.clear()
        cliente.esperas.clear()
        cliente.programar("estado", error_de_transporte(codigo), error_de_transporte(codigo))
        corrida.recoger(peticiones)

    assert cliente.llamadas["estado"] == 3  # la llamada y 2 reintentos
    assert cliente.esperas == [1.0, 2.0]  # 2⁰ y 2¹ segundos: crece


def test_con_tres_fallas_pasajeras_seguidas_la_corrida_se_detiene_lista_para_reanudar(
    tmp_path: Path,
):
    cliente = ClienteDeLotesDeMentira()
    peticiones = _peticiones(1)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
        cliente.llamadas.clear()
        cliente.programar("estado", *[error_de_transporte(503)] * 3)
        with pytest.raises(CorridaDetenida):
            corrida.recoger(peticiones)
    assert cliente.llamadas["estado"] == 3
    # El trabajo sigue vivo en el diario: reanudar lo recoge.
    with _corrida(tmp_path, cliente) as nueva:
        assert nueva.correr(peticiones).estado is EstadoDeCorrida.COMPLETA
    assert len(cliente.creados) == 1


@pytest.mark.parametrize("codigo", [400, 401, 403])
def test_ante_un_error_de_clave_o_de_transporte_no_se_reintenta_y_se_detiene(
    tmp_path: Path, codigo: int
):
    cliente = ClienteDeLotesDeMentira()
    peticiones = _peticiones(1)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(peticiones)
        cliente.llamadas.clear()
        cliente.programar("estado", error_de_transporte(codigo))
        with pytest.raises(CorridaDetenida, match=str(codigo)):
            corrida.recoger(peticiones)
    assert cliente.llamadas["estado"] == 1  # ninguna repetición


def test_crear_un_trabajo_con_un_error_de_clave_no_se_reintenta_ni_se_lista(tmp_path: Path):
    cliente = ClienteDeLotesDeMentira()
    cliente.programar("crear", error_de_transporte(401))
    with pytest.raises(CorridaDetenida, match="401"), _corrida(tmp_path, cliente) as corrida:
        corrida.enviar(_peticiones(1))
    assert cliente.llamadas["crear"] == 1
    assert cliente.llamadas["listar"] == 0


# --- el camino principal sin facturación: uno por uno, repartido en días -------------------------


def test_uno_por_uno_se_detiene_sin_error_en_el_limite_diario_y_sigue_al_dia_siguiente(
    tmp_path: Path,
):
    peticiones = _peticiones(25)
    hoy = {"dia": DIA}
    cliente = ClienteUnoPorUnoDeMentira(limite_diario=20, hoy=lambda: hoy["dia"])

    with _corrida(tmp_path, cliente, clave_de_google=GRATIS) as corrida:
        primero = corrida.correr(peticiones)
    assert primero.estado is EstadoDeCorrida.EN_PAUSA  # sin error: el límite del día
    assert (primero.pendientes, len(_grabaciones(tmp_path))) == (5, 20)
    assert cliente.enviadas_por_dia[DIA] == 20

    hoy["dia"] = DIA + timedelta(days=1)
    with _corrida(tmp_path, cliente, clave_de_google=GRATIS) as corrida:
        segundo = corrida.correr(peticiones)
    assert segundo.estado is EstadoDeCorrida.COMPLETA
    assert len(_grabaciones(tmp_path)) == 25
    # El día 2 envió SOLO las 5 pendientes, y ninguna se pidió dos veces.
    assert cliente.enviadas_por_dia[DIA + timedelta(days=1)] == 5
    assert len(set(cliente.peticiones_recibidas)) == 25 == len(cliente.peticiones_recibidas)


def test_un_trabajo_que_dejo_a_medias_un_corte_no_hace_de_limite_del_dia(tmp_path: Path):
    """Trae menos líneas de las pedidas, igual que el que llega al límite. Lo que falla después, ya
    con cupo, se repite en la misma orden."""
    primera, segunda = _peticiones(2)
    fallas = ["503: modelo sobrecargado"]
    cliente = ClienteUnoPorUnoDeMentira(
        lambda p: fallas.pop() if p is segunda and fallas else respuesta_de_lineas([]),
        limite_diario=1,
        hoy=lambda: DIA,
    )
    with _corrida(tmp_path, cliente, clave_de_google=GRATIS) as corrida:
        corrida.enviar([primera, segunda])  # contesta la primera, y nadie recoge su respuesta

    cliente.limite_diario = 20
    with _corrida(tmp_path, cliente, clave_de_google=GRATIS) as corrida:
        assert corrida.correr([primera, segunda]).estado is EstadoDeCorrida.COMPLETA
    assert cliente.peticiones_recibidas == [primera.clave, segunda.clave, segunda.clave]


def test_lo_que_se_envia_con_la_clave_gratuita_se_graba_a_la_tarifa_normal_y_no_gasta(
    tmp_path: Path,
):
    peticiones = _peticiones(3)
    with _corrida(
        tmp_path, ClienteUnoPorUnoDeMentira(), clave_de_google=GRATIS, tope=Decimal(0)
    ) as corrida:
        corrida.correr(peticiones)  # con tope 0, solo pasa porque la clave gratuita no suma
        gastado = corrida.gastado()
    assert {(g.tarifa, g.clave_de_google) for g in _grabaciones(tmp_path)} == {(NORMAL, GRATIS)}
    assert gastado == Decimal(0)


# --- lo gastado es una función pura de las carpetas ----------------------------------------------


def test_lo_gastado_suma_cada_grabacion_con_su_tarifa_y_los_trabajos_vivos_con_su_cota(
    tmp_path: Path,
):
    carpeta = tmp_path / "corrida"
    grabaciones = carpeta / "grabaciones.jsonl"
    # 1) lotes, tarifa de lotes: 1.000·0,75 + 500·3,75 = 750 + 1.875 = 2.625 → 0,002625
    anexar_grabacion(
        grabaciones, Grabacion("1" * 64, 1, Uso(1000, 500), LOTES, PAGADA, respuesta_cruda={})
    )
    # 2) clave pagada, tarifa normal (peldaño 1 del plan B): 2.000·1,5 + 100·7,5 = 3.750 → 0,00375
    anexar_grabacion(
        grabaciones, Grabacion("2" * 64, 1, Uso(2000, 100), NORMAL, PAGADA, respuesta_cruda={})
    )
    # 3) clave gratuita: no cuesta, aunque el uso sea enorme
    anexar_grabacion(
        grabaciones, Grabacion("3" * 64, 1, Uso(10**9, 10**9), NORMAL, GRATIS, respuesta_cruda={})
    )
    # 4) una falla técnica con la clave pagada: uso cero, cuesta cero
    anexar_grabacion(grabaciones, Grabacion("4" * 64, 1, Uso(), LOTES, PAGADA, falla_tecnica="503"))
    diario = carpeta / "diario.jsonl"
    eventos = [
        {"evento": "por_crear", "display_name": "vivo-pagado-1", "claves": [], "cota": "0.05",
         "tarifa": LOTES, "clave_de_google": PAGADA, "peldano_1": False},
        {"evento": "por_crear", "display_name": "vivo-gratis-1", "claves": [], "cota": "9",
         "tarifa": NORMAL, "clave_de_google": GRATIS, "peldano_1": False},
        {"evento": "por_crear", "display_name": "recogido-1", "claves": [], "cota": "7",
         "tarifa": LOTES, "clave_de_google": PAGADA, "peldano_1": False},
        {"evento": "recogido", "display_name": "recogido-1"},
        {"evento": "por_crear", "display_name": "descartado-1", "claves": [], "cota": "6",
         "tarifa": LOTES, "clave_de_google": PAGADA, "peldano_1": False},
        {"evento": "descartado", "display_name": "descartado-1", "estado": "fallido"},
    ]  # fmt: skip
    diario.write_text("".join(json.dumps(e) + "\n" for e in eventos), encoding="utf-8")

    # 0,002625 + 0,00375 + 0 + 0 + 0,05 (el vivo pagado) = 0,056375
    assert gastado_en(carpeta, TARIFAS) == Decimal("0.056375")


def test_una_carpeta_vacia_no_ha_gastado_nada(tmp_path: Path):
    assert gastado_en(tmp_path / "no-existe", TARIFAS) == Decimal(0)


def test_la_tarifa_de_una_grabacion_que_no_se_conoce_es_un_error_y_no_un_cero(tmp_path: Path):
    carpeta = tmp_path / "corrida"
    anexar_grabacion(
        carpeta / "grabaciones.jsonl",
        Grabacion("1" * 64, 1, Uso(1, 1), "tarifa-que-no-existe", PAGADA, respuesta_cruda={}),
    )
    with pytest.raises(KeyError, match="tarifa-que-no-existe"):
        gastado_en(carpeta, TARIFAS)


def test_con_la_clave_pagada_el_mismo_lote_si_cuenta_para_el_tope(tmp_path: Path):
    # La contraparte del anterior: tope 0 y cota positiva, con la clave con facturación.
    with pytest.raises(TopeExcedido):
        _corrida(tmp_path, ClienteDeLotesDeMentira(), tope=Decimal(0)).preparar(_peticiones(3))
