"""T9 de la capacidad B: la medición con la corrida (especificación de B, §7; diseño de la corrida,
§4 a §6). Sin red: el cliente es de mentira (`tests/fixtures/medicion_ia/clientes.py`), el cuerpo y
el lector son los de mentira de T11 de A, y los libros son casos construidos del banco de
desarrollo (`construir_banco`), escritos en `tmp_path` y abiertos con un `BancoSellado`.

El guion de las respuestas (una por libro, turno y repetición r, con k = 2):
- LIB-01, turno 1: sus avisos de la clave y uno con una celda inventada, sin terminar: el
  `RevisorIA` rechaza ese aviso y pide el turno 2. Uso: 1.000 de entrada y 200 de salida.
- LIB-01, turno 2: termina. Uso: 1.500 y 300.
- LIB-02, turno 1: sus avisos de la clave y termina; no hay turno 2. Uso: 1.000 y 200.

Los oráculos son cuentas a mano con la `Tarifa` de prueba (2 USD por millón de fichas de entrada y
10 de salida), el tope de salida del turno (16.384) y el texto máximo de los rechazos del diseño de
la corrida, §8 (10.000):
- costo del turno 1 = (1.000 × 2 + 200 × 10) / 10⁶ = 0,004; del turno 2 = (1.500 × 2 + 300 × 10)
  / 10⁶ = 0,006. LIB-01: 2 × (0,004 + 0,006) = 0,020; LIB-02: 2 × 0,004 = 0,008; en total, 0,028;
- cota de un turno 1 de f fichas = (f × 2 + 16.384 × 10) / 10⁶; la de su turno 2, que todavía no
  existe = ((f + 16.384 + 10.000) × 2 + 16.384 × 10) / 10⁶.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from adapters.hoja_empresa.lector import leer_libro
from asistente.cotizaciones.casos_construidos import CasoConstruido
from asistente.cotizaciones.envio import NombresConocidos
from asistente.orquestador import MotivoFin
from asistente.proveedores.base import Mensaje, Tarifa, fichas_de_entrada_cota
from asistente.sentido.revisor import HERRAMIENTAS, INSTRUCCIONES, mensaje_de_la_vista
from asistente.sentido.servicio import CostoDelLibro
from asistente.sentido.vista import vista_de_libro, vista_saneada
from scripts.medicion_ia.banco_sentido import Banco, construir_banco
from scripts.medicion_ia.corrida import Corrida, EstadoDeCorrida, TopeExcedido, gastado_en
from scripts.medicion_ia.grabaciones import PAGADA, Peticion, leer_grabaciones, respuestas_por_clave
from scripts.medicion_ia.sentido_ia import (
    TEXTO_DE_RECHAZOS,
    RondaDeSentido,
    correr_ronda,
    ronda_de_sentido,
)
from scripts.medir_sentido import medir
from tests.fixtures.medicion_ia.bancos import sellado
from tests.fixtures.medicion_ia.clientes import ClienteDeLotesDeMentira
from tests.fixtures.medicion_ia.peticiones import cuerpo_de_mentira, lector_de_mentira

LOTES = "gemini-helium:lotes"
TARIFA = Tarifa(entrada=Decimal(2), salida=Decimal(10))
TARIFAS = {LOTES: TARIFA}
SALIDA = 16_384
RECHAZOS = TEXTO_DE_RECHAZOS  # la cota de verdad del revisor (H20)
K = 2
MILLON = Decimal(1_000_000)


# --- el banco: casos construidos en un banco sellado ---------------------------------------------


@pytest.fixture(scope="module")
def banco(tmp_path_factory: pytest.TempPathFactory) -> tuple[Banco, dict[str, CasoConstruido]]:
    construido = construir_banco(libros=2, por_tipo=1)
    carpeta = tmp_path_factory.mktemp("banco_b")
    casos: dict[str, str] = {}
    for libro in construido.libros:
        (carpeta / f"{libro.id}.xlsx").write_bytes(libro.datos)
        casos[f"{libro.id}.xlsx"] = hashlib.sha256(libro.datos).hexdigest()
    abierto = sellado(carpeta, casos)
    libros = {
        lib.id: CasoConstruido.cargar(carpeta / f"{lib.id}.xlsx", banco=abierto)
        for lib in construido.libros
    }
    return construido, libros


# --- el guion de las respuestas ------------------------------------------------------------------


def _respuesta(llamadas: list[dict[str, Any]], entrada: int, salida: int) -> dict[str, Any]:
    return {
        "texto": "",
        "llamadas": llamadas,
        "fin": "herramientas",
        "uso": {"entrada": entrada, "salida": salida},
        "modelo": "modelo-de-mentira",
    }


def _avisos_de_la_clave(construido: Banco, libro: str) -> list[dict[str, Any]]:
    return [
        {
            "id": f"c{i}",
            "nombre": "avisar_sentido",
            "argumentos": {
                "fila": e.fila,
                "tipo": e.tipo.value,
                "evidencia": "error de sentido sembrado en esta partida",
                "celdas": list(e.celdas),
            },
        }
        for i, e in enumerate((e for e in construido.clave if e.libro == libro), start=1)
    ]


TERMINAR = {"id": "fin", "nombre": "terminar_revision", "argumentos": {}}
INVENTADO = {
    "id": "malo",
    "nombre": "avisar_sentido",
    "argumentos": {
        "fila": 5,
        "tipo": "unidad_incorrecta",
        "evidencia": "la unidad no es la del oficio",
        "celdas": ["PRESUPUESTO!Z999"],
    },
}


class Guion:
    """Responde según de quién es cada clave (`de_quien` de las rondas que ya se armaron)."""

    def __init__(self, construido: Banco) -> None:
        self.construido = construido
        self.de_quien: dict[str, tuple[str, int, int]] = {}

    def __call__(self, peticion: Peticion) -> dict[str, Any]:
        libro, _, turno = self.de_quien[peticion.clave]
        if turno == 2:
            return _respuesta([TERMINAR], 1500, 300)
        avisos = _avisos_de_la_clave(self.construido, libro)
        if libro == "LIB-01":
            return _respuesta([*avisos, INVENTADO], 1000, 200)
        return _respuesta([*avisos, TERMINAR], 1000, 200)


def _ronda(libros: Mapping[str, CasoConstruido], carpeta: Path, guion: Guion, **extra: Any):
    respuestas = respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))
    ronda = ronda_de_sentido(
        libros,
        respuestas,
        constructor=cuerpo_de_mentira,
        lector=lector_de_mentira,
        tarifa=TARIFA,
        k=K,
        **extra,
    )
    guion.de_quien.update(ronda.de_quien)
    return ronda


def _corrida(carpeta: Path, cliente: ClienteDeLotesDeMentira, **extra: Any) -> Corrida:
    extra.setdefault("tope", Decimal(20))
    return Corrida(
        carpeta, cliente, clave_de_google=PAGADA, tarifas=TARIFAS, esperar=lambda _: None, **extra
    )


def _cota_a_mano(fichas: list[int]) -> tuple[Decimal, Decimal]:
    """(la cota de los turnos 1, la de sus turnos 2 por venir)."""
    turnos_1 = sum((Decimal(f * 2 + SALIDA * 10) for f in fichas), Decimal(0)) / MILLON
    turnos_2 = (
        sum((Decimal((f + SALIDA + RECHAZOS) * 2 + SALIDA * 10) for f in fichas), Decimal(0))
        / MILLON
    )
    return turnos_1, turnos_2


def _texto(peticion: Peticion) -> str:
    mensajes = peticion.cuerpo["mensajes"]
    assert isinstance(mensajes, list)
    return str(mensajes[0]["texto"])


# --- la ronda 1 ----------------------------------------------------------------------------------


def test_la_ronda_1_pide_un_turno_1_por_libro_y_repeticion_con_la_vista_saneada(banco, tmp_path):
    construido, libros = banco
    caso = libros["LIB-01"]
    leido = leer_libro(caso.datos, caso.ruta.name)
    primera = vista_de_libro(leido)[0]
    nombre = primera.componentes[0].descripcion.split(" (")[0]  # «Ayudante», p. ej.
    nombres = NombresConocidos(empresa=(nombre,))

    ronda = _ronda(libros, tmp_path / "corrida", Guion(construido), nombres=nombres)

    assert sorted(ronda.de_quien.values()) == [
        ("LIB-01", 1, 1), ("LIB-01", 2, 1), ("LIB-02", 1, 1), ("LIB-02", 2, 1),
    ]  # fmt: skip
    assert {p.clave for p in ronda.peticiones} == set(ronda.de_quien)
    del_libro = [p for p in ronda.peticiones if ronda.de_quien[p.clave][0] == "LIB-01"]
    saneado = mensaje_de_la_vista(vista_saneada(leido, nombres))
    assert saneado != mensaje_de_la_vista(vista_de_libro(leido))  # H13: no es la vista cruda
    assert all(_texto(p) == saneado for p in del_libro)
    assert not ronda.completa


def test_solo_se_miden_casos_construidos(banco, tmp_path):
    construido, _ = banco
    crudos = {lib.id: lib for lib in construido.libros}  # los bytes, sin pasar por un banco
    with pytest.raises(TypeError, match="casos construidos"):
        _ronda(crudos, tmp_path / "corrida", Guion(construido))  # type: ignore[arg-type]


# --- la cota -------------------------------------------------------------------------------------


def test_la_cota_impresa_incluye_los_turnos_2_y_es_la_calculada_a_mano(banco, tmp_path):
    construido, libros = banco
    carpeta = tmp_path / "corrida"
    ronda = _ronda(libros, carpeta, Guion(construido))
    for p in ronda.peticiones:  # la única cuenta de fichas, con la vista que se envía
        mensajes = [Mensaje("usuario", texto=_texto(p))]
        assert p.fichas == fichas_de_entrada_cota(INSTRUCCIONES, mensajes, HERRAMIENTAS)
        assert p.tope_salida == SALIDA
    turnos_1, turnos_2 = _cota_a_mano([p.fichas for p in ronda.peticiones])

    with _corrida(carpeta, ClienteDeLotesDeMentira()) as corrida:
        lote = corrida.preparar(ronda.peticiones, por_venir=ronda.por_venir)

    assert len(ronda.por_venir) == 4  # un turno 2 por venir por cada turno 1 por enviar
    assert lote.cota == turnos_1 + turnos_2
    resumen = lote.resumen()
    assert "4 peticiones, 4 por enviar y 4 turnos por venir" in resumen
    assert f"cota {(turnos_1 + turnos_2).normalize():f} USD" in resumen


def test_si_con_los_turnos_2_la_cota_pasa_el_tope_no_se_corre(banco, tmp_path):
    construido, libros = banco
    carpeta = tmp_path / "corrida"
    ronda = _ronda(libros, carpeta, Guion(construido))
    turnos_1, turnos_2 = _cota_a_mano([p.fichas for p in ronda.peticiones])
    tope = turnos_1 + turnos_2 / 2  # alcanza para los turnos 1, no para los 2
    cliente = ClienteDeLotesDeMentira(Guion(construido))

    with _corrida(carpeta, cliente, tope=tope) as corrida:
        assert corrida.preparar(ronda.peticiones).cota == turnos_1  # sin los 2, cabría
        with pytest.raises(TopeExcedido):
            correr_ronda(corrida, ronda)

    assert cliente.llamadas["crear"] == 0
    assert not (carpeta / "diario.jsonl").exists()


# --- las dos rondas ------------------------------------------------------------------------------


@pytest.fixture
def corrida_completa(banco, tmp_path):
    """Las dos rondas y la reanudación, con lo que vio el cliente en cada una."""
    construido, libros = banco
    carpeta = tmp_path / "corrida"
    guion = Guion(construido)
    cliente = ClienteDeLotesDeMentira(guion)
    rondas: list[RondaDeSentido] = []
    resultados = []
    with _corrida(carpeta, cliente) as corrida:
        for _ in range(3):
            rondas.append(_ronda(libros, carpeta, guion))
            resultados.append(correr_ronda(corrida, rondas[-1]))
    return construido, carpeta, cliente, rondas, resultados


def test_la_ronda_2_envia_solo_los_turnos_2_que_pidio_el_revisor(corrida_completa):
    _, _, cliente, rondas, _ = corrida_completa
    primera, segunda = rondas[0], rondas[1]
    assert [len(claves) for _, claves in cliente.creados] == [4, 2]
    assert set(cliente.creados[0][1]) == {p.clave for p in primera.peticiones}
    enviadas = set(cliente.creados[1][1])
    assert enviadas == {p.clave for p in segunda.peticiones}
    assert sorted(segunda.de_quien[c] for c in enviadas) == [("LIB-01", 1, 2), ("LIB-01", 2, 2)]
    assert segunda.por_venir == ()  # los turnos 2 ya existen: su cota es la de su petición


def test_el_turno_1_y_el_turno_2_tienen_claves_distintas(corrida_completa):
    _, _, _, rondas, _ = corrida_completa
    de_quien = rondas[-1].de_quien  # la reproducción final ve todas las claves
    assert sorted(de_quien.values()) == [
        ("LIB-01", 1, 1), ("LIB-01", 1, 2), ("LIB-01", 2, 1), ("LIB-01", 2, 2),
        ("LIB-02", 1, 1), ("LIB-02", 2, 1),
    ]  # fmt: skip
    assert len(set(de_quien)) == 6  # turno 1 ≠ turno 2, y r = 1 ≠ r = 2


def test_reanudar_con_todo_grabado_no_envia_nada(corrida_completa):
    _, carpeta, cliente, rondas, resultados = corrida_completa
    final = rondas[2]
    lote, resultado = resultados[2]
    assert final.completa and final.peticiones == () and final.por_venir == ()
    assert (lote.por_enviar, lote.cota) == (0, Decimal(0))
    assert resultado.estado is EstadoDeCorrida.COMPLETA and resultado.trabajos_creados == 0
    assert cliente.llamadas["crear"] == 2  # solo las dos rondas
    with _corrida(carpeta, cliente) as otra:  # otra reanudación, con otro conductor
        correr_ronda(otra, final)
    assert cliente.llamadas["crear"] == 2


def test_el_costo_registrado_y_lo_gastado_son_los_calculados_a_mano(corrida_completa):
    _, carpeta, _, rondas, resultados = corrida_completa
    assert rondas[2].costos == {
        "LIB-01": CostoDelLibro(
            revisiones=2, turnos=4, entrada=5000, salida=1000, costo=Decimal("0.020")
        ),
        "LIB-02": CostoDelLibro(
            revisiones=2, turnos=2, entrada=2000, salida=400, costo=Decimal("0.008")
        ),
    }
    gastado = gastado_en(carpeta, TARIFAS)
    assert gastado == Decimal("0.028")
    lote_1, _ = resultados[0]
    assert gastado <= lote_1.cota  # la cota de antes de correr acota lo gastado


def test_la_ronda_final_se_mide_con_la_clave(corrida_completa, banco):
    construido, _, _, rondas, _ = corrida_completa
    vistas = {lib.id: lib.partidas for lib in construido.libros}
    for r in range(1, K + 1):
        medicion = medir(vistas, construido.clave, rondas[2].avisos(r))
        assert medicion.total == (len(construido.clave), len(construido.clave))
        assert medicion.falsos == 0


# --- el tope de 120 s de B (RNF-34), medido con lo que tardó Google (decisión del 2026-12-23) ----
# B tiene su propio tope de tiempo: `TopesDeRevision.segundos` = 120 por revisión, que el
# `RevisorIA` mira entre turnos (`>=`). La ronda le da el reloj del `ProveedorGrabado`, que avanza
# lo que tardó cada respuesta grabada: un turno 1 con rechazos que tardó 120 s ya no pide el turno
# de corrección, como en el producto.


@pytest.mark.parametrize(
    ("segundos", "turnos_2", "motivo"),
    [(120.0, 0, MotivoFin.TOPE_DE_TIEMPO), (119.75, 2, MotivoFin.ERROR_DE_PROVEEDOR)],
)
def test_un_turno_1_que_tardo_120_segundos_no_pide_el_turno_2(
    banco, tmp_path, segundos, turnos_2, motivo
):
    construido, libros = banco
    carpeta = tmp_path / "corrida"
    guion = Guion(construido)
    with _corrida(carpeta, ClienteDeLotesDeMentira(guion)) as corrida:
        primera = _ronda(libros, carpeta, guion)
        correr_ronda(corrida, primera)
    latencias = {c: segundos for c, (libro, _, _) in primera.de_quien.items() if libro == "LIB-01"}

    segunda = _ronda(libros, carpeta, guion, latencias=latencias)

    assert (
        sorted(segunda.de_quien[p.clave] for p in segunda.peticiones)
        == [("LIB-01", r, 2) for r in range(1, K + 1)][:turnos_2]
    )
    # Con 119,75 s el turno 2 se pide y todavía no está grabado: falla del proveedor grabado.
    assert {segunda.revisiones[("LIB-01", r)].motivo_fin for r in range(1, K + 1)} == {motivo}
    assert {segunda.revisiones[("LIB-02", r)].motivo_fin for r in range(1, K + 1)} == {
        MotivoFin.TERMINAR
    }
