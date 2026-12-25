"""La corrida oficial en la capa gratuita (`una_falla_por_dia`): una clave con una falla técnica se
repite una vez por día (F7 b del peldaño 3, 2026-12-18) y nunca detiene la corrida (decisión de
Eugenio del 2026-12-24).

Antes, dos fallas de una clave en días distintos detenían la corrida para siempre: el conductor las
releía del diario en cada orden y no había cómo reanudar. Con `una_falla_por_dia`:

- la clave que falló no se vuelve a enviar hasta 24 horas después de su última falla; las demás
  claves siguen;
- cuando solo quedan claves en esa espera, la corrida vuelve `FALLAS_POR_REPETIR`, que no es
  `EN_PAUSA` (el cupo): quien la usa puede seguir con otro plan de la misma carpeta;
- no hay tope de rondas: se repite cada día, y quien la usa decide cuándo cerrarla (`cerradas`).

Sin el parámetro, el conductor hace lo de antes (lo prueban `test_medicion_corrida.py` y
`test_cliente_uno_por_uno.py`). Sin red: un cliente uno por uno de mentira y un reloj falso.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path

import pytest

from asistente.proveedores.base import Tarifa, Uso
from asistente.proveedores.gemini import MODELO
from asistente.proveedores.trabajos import EstadoDeTrabajo, ResultadoDeLinea, TrabajoListado
from scripts.medicion_ia.corrida import Corrida, CorridaDetenida, EstadoDeCorrida
from scripts.medicion_ia.diario import Diario
from scripts.medicion_ia.grabaciones import (
    GRATIS,
    Grabacion,
    Peticion,
    anexar_grabacion,
    leer_grabaciones,
)

DIA = 24 * 60 * 60.0
TARIFAS = {MODELO: Tarifa(Decimal("1.5"), Decimal("7.5"), Decimal("0.075"))}
INICIO = 1_000_000.0


class Reloj:
    def __init__(self) -> None:
        self.ahora = INICIO

    def __call__(self) -> float:
        return self.ahora


class ClienteDeMentira:
    """Un cliente uno por uno: contesta cada petición con `responder` (un texto es una falla
    técnica) y anota qué claves le pidieron crear."""

    tarifa = MODELO
    uno_por_uno = True

    def __init__(self, responder: Callable[[Peticion], str | None]) -> None:
        self.responder = responder
        self.creados: list[tuple[str, ...]] = []
        self._trabajos: dict[str, tuple[str, list[str]]] = {}

    def crear(self, display_name: str, peticiones: Sequence[Peticion]) -> str:
        self.creados.append(tuple(p.clave for p in peticiones))
        lineas = []
        for p in peticiones:
            falla = self.responder(p)
            lineas.append(json.dumps({"clave": p.clave, "falla": falla}))
        nombre = f"uno_por_uno/{display_name}"
        self._trabajos[nombre] = (display_name, lineas)
        return nombre

    def estado(self, nombre: str) -> EstadoDeTrabajo:
        return EstadoDeTrabajo.CON_EXITO

    def resultados(self, nombre: str) -> str:
        return "".join(f"{linea}\n" for linea in self._trabajos[nombre][1])

    def listar(self) -> Sequence[TrabajoListado]:
        return [
            TrabajoListado(display, nombre, EstadoDeTrabajo.CON_EXITO)
            for nombre, (display, _) in self._trabajos.items()
        ]

    def analizar(self, linea: str) -> ResultadoDeLinea:
        datos = json.loads(linea)
        if datos["falla"] is not None:
            return ResultadoDeLinea(datos["clave"], None, datos["falla"], Uso())
        return ResultadoDeLinea(datos["clave"], {"ok": True}, None, Uso(entrada=1, salida=1))


def _peticiones(n: int) -> list[Peticion]:
    return [Peticion.de({"cuerpo": i}, 1, fichas=10, tope_salida=10) for i in range(n)]


def _correr(carpeta: Path, cliente: ClienteDeMentira, reloj: Reloj, peticiones: list[Peticion]):
    with Corrida(
        carpeta, cliente, clave_de_google=GRATIS, tarifas=TARIFAS, esperar=lambda _: None,
        reloj=reloj, una_falla_por_dia=True,
    ) as corrida:  # fmt: skip
        return corrida.correr(peticiones)


def test_la_clave_que_fallo_no_se_repite_el_mismo_dia_y_si_al_siguiente(tmp_path: Path):
    peticiones = _peticiones(2)
    intentos = {"n": 0}

    def responder(p: Peticion) -> str | None:
        if p.clave == peticiones[0].clave:
            intentos["n"] += 1
            return "503: modelo sobrecargado" if intentos["n"] == 1 else None
        return None

    cliente = ClienteDeMentira(responder)
    reloj = Reloj()
    espera = EstadoDeCorrida.FALLAS_POR_REPETIR
    assert _correr(tmp_path, cliente, reloj, peticiones).estado is espera
    assert len(cliente.creados) == 1  # la que falló no volvió a salir ese día

    reloj.ahora += 3600  # una hora después: todavía el mismo día de 24 horas
    assert _correr(tmp_path, cliente, reloj, peticiones).estado is espera
    assert len(cliente.creados) == 1

    reloj.ahora = INICIO + DIA + 1  # al día siguiente sí
    assert _correr(tmp_path, cliente, reloj, peticiones).estado is EstadoDeCorrida.COMPLETA
    assert cliente.creados[-1] == (peticiones[0].clave,)


def test_la_que_falla_todos_los_dias_sale_una_vez_por_dia_y_no_detiene_la_corrida(tmp_path: Path):
    """Los 15 días de la ventana, con tres órdenes por día: la clave que siempre falla sale 15
    veces, la otra una sola, y ninguna orden se detiene."""
    peticiones = _peticiones(2)
    cliente = ClienteDeMentira(
        lambda p: "503: modelo sobrecargado" if p.clave == peticiones[0].clave else None
    )
    reloj = Reloj()
    for dia in range(15):
        for hora in range(3):
            reloj.ahora = INICIO + dia * DIA + hora * 3600
            resultado = _correr(tmp_path, cliente, reloj, peticiones)
            assert resultado.estado is EstadoDeCorrida.FALLAS_POR_REPETIR
            assert resultado.pendientes == 1
    assert (
        cliente.creados
        == [tuple(sorted(p.clave for p in peticiones))] + [(peticiones[0].clave,)] * 14
    )


def test_dos_fallas_el_mismo_dia_la_espera_cuenta_desde_la_ultima(tmp_path: Path):
    """Dos trabajos del mismo día con la misma clave fallida (por ejemplo, dos órdenes seguidas de
    una versión anterior): la clave espera 24 horas desde la última falla."""
    (peticion,) = _peticiones(1)
    diario = Diario(tmp_path / "diario.jsonl")
    for n, cuando in enumerate((INICIO, INICIO + 3600)):
        display = f"trabajo-{n}"
        diario.anotar(
            "por_crear", display_name=display, claves=[peticion.clave], cota="0",
            tarifa=MODELO, clave_de_google=GRATIS, peldano_1=False,
        )  # fmt: skip
        diario.anotar("creado", display_name=display, nombre=f"uno_por_uno/{display}")
        diario.anotar(
            "recogido", display_name=display, lineas=1, cuando=cuando, fallas=[peticion.clave]
        )
        anexar_grabacion(
            tmp_path / "grabaciones.jsonl",
            Grabacion(peticion.clave, 1, Uso(), MODELO, GRATIS, falla_tecnica="503"),
            omitir_repetida=False,
        )
    cliente = ClienteDeMentira(lambda _p: None)
    reloj = Reloj()
    reloj.ahora = INICIO + 3600 + DIA - 1  # 24 horas de la primera falla, pero no de la última
    estado = _correr(tmp_path, cliente, reloj, [peticion]).estado
    assert estado is EstadoDeCorrida.FALLAS_POR_REPETIR
    assert cliente.creados == []
    reloj.ahora = INICIO + 3600 + DIA
    assert _correr(tmp_path, cliente, reloj, [peticion]).estado is EstadoDeCorrida.COMPLETA
    assert cliente.creados == [(peticion.clave,)]


def test_el_recogido_anota_la_hora_y_las_claves_que_fallaron(tmp_path: Path):
    peticiones = _peticiones(2)
    cliente = ClienteDeMentira(lambda p: "503" if p.clave == peticiones[1].clave else None)
    reloj = Reloj()
    _correr(tmp_path, cliente, reloj, peticiones)
    recogidos = [
        e for e in Diario(tmp_path / "diario.jsonl").eventos() if e["evento"] == "recogido"
    ]
    assert [(e["cuando"], e["fallas"]) for e in recogidos] == [(INICIO, [peticiones[1].clave])]


# --- T1: las fronteras de 24 horas ---------------------------------------------------------------


@pytest.mark.parametrize(("despues", "sale"), [(DIA - 1, False), (DIA, True)])
def test_la_clave_que_fallo_sale_justo_a_las_24_horas(tmp_path: Path, despues: float, sale: bool):
    (peticion,) = _peticiones(1)
    intentos = {"n": 0}

    def responder(_p: Peticion) -> str | None:
        intentos["n"] += 1
        return "503" if intentos["n"] == 1 else None

    cliente = ClienteDeMentira(responder)
    reloj = Reloj()
    espera = EstadoDeCorrida.FALLAS_POR_REPETIR
    assert _correr(tmp_path, cliente, reloj, [peticion]).estado is espera
    reloj.ahora = INICIO + despues
    estado = _correr(tmp_path, cliente, reloj, [peticion]).estado
    assert estado is (EstadoDeCorrida.COMPLETA if sale else espera)
    assert len(cliente.creados) == (2 if sale else 1)


@pytest.mark.parametrize("cerrada", [True, False])
def test_la_cerrada_no_se_repite_aunque_pasen_24_horas(tmp_path: Path, cerrada: bool):
    """Quien usa la corrida decide cuándo una clave deja de repetirse (`cerradas`): con ella
    cerrada, el plan está completo sin su respuesta."""
    (peticion,) = _peticiones(1)
    cliente = ClienteDeMentira(lambda _p: "503: modelo sobrecargado")
    reloj = Reloj()
    _correr(tmp_path, cliente, reloj, [peticion])
    reloj.ahora = INICIO + 2 * DIA
    with Corrida(
        tmp_path, cliente, clave_de_google=GRATIS, tarifas=TARIFAS, esperar=lambda _: None,
        reloj=reloj, una_falla_por_dia=True,
        cerradas=lambda: {peticion.clave} if cerrada else set(),
    ) as corrida:  # fmt: skip
        estado = corrida.correr([peticion]).estado
    assert estado is (EstadoDeCorrida.COMPLETA if cerrada else EstadoDeCorrida.FALLAS_POR_REPETIR)
    assert len(cliente.creados) == (1 if cerrada else 2)


# --- S3: un corte a mitad de otro plan (B) se reanuda sin detener la corrida ----------------------


def _corte_en_b(carpeta: Path, b: list[Peticion]) -> None:
    """Lo que deja un corte entre `por_crear` y `creado` de un envío de B."""
    Diario(carpeta / "diario.jsonl").anotar(
        "por_crear", display_name="lote-b-1", claves=[p.clave for p in b], cota="0",
        tarifa=MODELO, clave_de_google=GRATIS, peldano_1=False,
    )  # fmt: skip


def test_un_corte_en_b_se_reconcilia_con_las_conocidas_y_no_detiene_la_corrida(tmp_path: Path):
    peticiones = _peticiones(4)
    a, b = peticiones[:2], peticiones[2:]
    cliente = ClienteDeMentira(lambda _p: None)
    reloj = Reloj()
    _corte_en_b(tmp_path, b)
    with Corrida(
        tmp_path, cliente, clave_de_google=GRATIS, tarifas=TARIFAS, esperar=lambda _: None,
        reloj=reloj, una_falla_por_dia=True,
    ) as corrida:  # fmt: skip
        resultado = corrida.correr(a, conocidas=b)
    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert resultado.pendientes == 0
    assert cliente.creados[0] == tuple(p.clave for p in b)  # se terminó de crear el de B
    grabadas = {g.clave for g in leer_grabaciones(tmp_path / "grabaciones.jsonl")}
    assert grabadas == {p.clave for p in peticiones}


def test_sin_las_conocidas_el_corte_en_b_detiene_la_corrida(tmp_path: Path):
    peticiones = _peticiones(4)
    a, b = peticiones[:2], peticiones[2:]
    _corte_en_b(tmp_path, b)
    with pytest.raises(CorridaDetenida, match="desconocida"):
        _correr(tmp_path, ClienteDeMentira(lambda _p: None), Reloj(), a)
