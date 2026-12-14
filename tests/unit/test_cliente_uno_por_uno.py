"""`ClienteUnoPorUno`, el único cliente de la corrida (capacidad A, T12; diseño de la corrida,
§3, §4 y §6; requisitos de la revisión de T11 en la fila T12).

La clave de Google de la tesis es solo de la capa gratuita, con los límites de AI Studio para
Hydrogen: 5 peticiones por minuto, 250.000 fichas de entrada por minuto y 20 peticiones por día. El
cliente:
- persiste cada respuesta al recibirla, en un archivo local de la carpeta de la corrida, y `listar`
  y `resultados` leen de ese archivo (un corte no pierde lo ya pagado ni lo ya contestado);
- al llegar al límite diario vuelve normalmente con menos líneas: ni lanza el 429 ni las marca
  como falla técnica, y la corrida queda `EN_PAUSA`;
- respeta el ritmo de 5 por minuto con una espera inyectada (nada de `sleep` real).

Ninguna prueba abre la red: el transporte es falso y el reloj es de mentira (la espera lo adelanta).
"""

from __future__ import annotations

import io
import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from asistente.proveedores.base import Tarifa, Uso
from asistente.proveedores.gemini import (
    FICHAS_POR_MINUTO,
    LIMITE_DIARIO,
    PETICIONES_POR_MINUTO,
    ClienteUnoPorUno,
    TransporteHTTP,
)
from asistente.proveedores.trabajos import ErrorDeTransporte, EstadoDeTrabajo
from scripts.medicion_ia.corrida import Corrida, CorridaDetenida, EstadoDeCorrida
from scripts.medicion_ia.grabaciones import GRATIS, Peticion, leer_grabaciones

NORMAL = "gemini-4-hydrogen"
TARIFAS = {NORMAL: Tarifa(Decimal("1.5"), Decimal("7.5"), Decimal("0.075"))}
CLAVE = "AIzaFICTICIA-de-prueba_0123456789abcdefghij"
DIA = 24 * 60 * 60.0


class Reloj:
    """Un reloj de mentira: la espera lo adelanta y nada duerme de verdad."""

    def __init__(self, inicio: float = 1_000_000.0) -> None:
        self.ahora = inicio
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.ahora += segundos


class Transporte:
    """Contesta una respuesta de Gemini por petición; `fallas` programa errores por número de
    llamada (desde 1). Anota el instante de cada llamada."""

    def __init__(self, reloj: Reloj, fallas: Mapping[int, BaseException] | None = None) -> None:
        self.reloj = reloj
        self.fallas = dict(fallas or {})
        self.llamadas: list[tuple[float, Mapping[str, Any]]] = []

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        self.llamadas.append((self.reloj(), cuerpo))
        falla = self.fallas.get(len(self.llamadas))
        if falla is not None:
            raise falla
        return _respuesta(cuerpo)


def _respuesta(cuerpo: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "candidates": [
            {
                "content": {"parts": [{"text": json.dumps({"eco": cuerpo["caso"]})}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 100,
            "candidatesTokenCount": 20,
            "thoughtsTokenCount": 5,
        },
        "modelVersion": NORMAL,
    }


def _peticiones(n: int, *, fichas: int = 1000) -> list[Peticion]:
    return [
        Peticion.de({"modelo": NORMAL, "cuerpo": {"caso": i}}, 1, fichas=fichas, tope_salida=4096)
        for i in range(n)
    ]


def _cliente(tmp_path: Path, transporte: Any, reloj: Reloj, **extra: Any) -> ClienteUnoPorUno:
    return ClienteUnoPorUno(
        transporte,
        archivo=tmp_path / "corrida" / "uno_por_uno.jsonl",
        reloj=reloj,
        esperar=reloj.esperar,
        **extra,
    )


def _corrida(tmp_path: Path, cliente: ClienteUnoPorUno) -> Corrida:
    return Corrida(
        tmp_path / "corrida", cliente, clave_de_google=GRATIS, tarifas=TARIFAS,
        esperar=lambda _: None,
    )  # fmt: skip


def _grabadas(tmp_path: Path) -> list[Any]:
    return leer_grabaciones(tmp_path / "corrida" / "grabaciones.jsonl")


# --- los límites ----------------------------------------------------------------------------------


def test_los_limites_son_los_de_la_capa_gratuita_de_hydrogen():
    assert (PETICIONES_POR_MINUTO, FICHAS_POR_MINUTO, LIMITE_DIARIO) == (5, 250_000, 20)


def test_declara_la_tarifa_normal_y_que_envia_uno_por_uno(tmp_path: Path):
    cliente = _cliente(tmp_path, Transporte(Reloj()), Reloj())
    assert (cliente.tarifa, cliente.uno_por_uno) == (NORMAL, True)


def test_el_ritmo_es_de_cinco_por_minuto_con_la_espera_inyectada(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    _cliente(tmp_path, transporte, reloj).crear("lote-1", _peticiones(7))
    inicio = 1_000_000.0
    assert [t - inicio for t, _ in transporte.llamadas] == [0, 0, 0, 0, 0, 60, 60]
    assert reloj.esperas == [60.0]


def test_las_fichas_por_minuto_tambien_marcan_el_ritmo(tmp_path: Path):
    """Con la cota de 100.000 fichas por petición caben dos por minuto (250.000)."""
    reloj = Reloj()
    transporte = Transporte(reloj)
    _cliente(tmp_path, transporte, reloj).crear("lote-1", _peticiones(3, fichas=100_000))
    assert [t - 1_000_000.0 for t, _ in transporte.llamadas] == [0, 0, 60]


def test_una_peticion_mas_grande_que_el_tope_por_minuto_no_se_envia(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    with pytest.raises(ValueError, match="250"):
        _cliente(tmp_path, transporte, reloj).crear("x", _peticiones(1, fichas=250_001))
    assert transporte.llamadas == []


# --- la persistencia y el límite diario ----------------------------------------------------------


def test_cada_respuesta_se_persiste_al_recibirla_y_listar_lee_del_archivo(tmp_path: Path):
    reloj = Reloj()
    peticiones = _peticiones(2)
    nombre = _cliente(tmp_path, Transporte(reloj), reloj).crear("lote-1", peticiones)

    otro = _cliente(tmp_path, Transporte(reloj), reloj)  # otro proceso: solo tiene el archivo
    (listado,) = otro.listar()
    assert (listado.display_name, listado.nombre) == ("lote-1", nombre)
    assert listado.estado is EstadoDeTrabajo.CON_EXITO
    assert otro.estado(nombre) is EstadoDeTrabajo.CON_EXITO
    lineas = [otro.analizar(x) for x in otro.resultados(nombre).splitlines()]
    assert [r.clave for r in lineas] == [p.clave for p in peticiones]
    assert all(r.falla_tecnica is None for r in lineas)
    assert lineas[0].uso == Uso(entrada=100, salida=25)


def test_en_el_limite_diario_vuelve_con_menos_lineas_y_la_corrida_queda_en_pausa(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    peticiones = _peticiones(25)
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.EN_PAUSA
    assert resultado.pendientes == 5
    assert len(transporte.llamadas) == 20
    grabadas = _grabadas(tmp_path)
    assert len(grabadas) == 20 and all(g.falla_tecnica is None for g in grabadas)

    reloj.ahora += DIA  # el día siguiente: la reanudación sigue con las cinco que faltan
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert len(transporte.llamadas) == 25  # ninguna se envió dos veces
    assert len({g.clave for g in _grabadas(tmp_path)}) == 25


def test_el_limite_diario_cuenta_lo_enviado_en_las_ultimas_24_horas(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    _cliente(tmp_path, transporte, reloj).crear("a", _peticiones(20))
    reloj.ahora += DIA - 3600  # 23 horas después: todavía no
    nombre = _cliente(tmp_path, transporte, reloj).crear("b", _peticiones(1))
    assert _cliente(tmp_path, transporte, reloj).resultados(nombre) == ""
    assert len(transporte.llamadas) == 20


def test_un_429_al_crear_deja_la_corrida_en_pausa_y_no_detenida(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(
        reloj, {3: ErrorDeTransporte(429, "Gemini respondió 429 (quota_exceeded).")}
    )
    peticiones = _peticiones(5)
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.EN_PAUSA
    assert resultado.pendientes == 3
    grabadas = _grabadas(tmp_path)
    assert len(grabadas) == 2 and all(g.falla_tecnica is None for g in grabadas)
    assert len(transporte.llamadas) == 3  # tras el 429 no insiste


def test_un_503_es_una_falla_tecnica_de_esa_peticion_y_vuelve_en_la_ronda_siguiente(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj, {2: ErrorDeTransporte(503, "Gemini respondió 503.")})
    peticiones = _peticiones(3)
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.COMPLETA
    fallas = [g for g in _grabadas(tmp_path) if g.falla_tecnica is not None]
    assert len(fallas) == 1 and "503" in (fallas[0].falla_tecnica or "")
    assert len(transporte.llamadas) == 4  # la que falló, una vez más


@pytest.mark.parametrize("codigo", [400, 401, 403])
def test_un_error_de_clave_o_de_peticion_detiene_la_corrida_de_una_vez(tmp_path: Path, codigo: int):
    reloj = Reloj()
    transporte = Transporte(reloj, {1: ErrorDeTransporte(codigo, f"Gemini respondió {codigo}.")})
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        with pytest.raises(CorridaDetenida):
            corrida.correr(_peticiones(3))
    assert len(transporte.llamadas) == 1


class Apagon(BaseException):
    """El equipo se apaga a mitad de un trabajo."""


def test_un_corte_a_mitad_se_reanuda_sin_reenviar_lo_ya_contestado(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj, {3: Apagon()})
    peticiones = _peticiones(4)
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        with pytest.raises(Apagon):
            corrida.correr(peticiones)

    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        resultado = corrida.correr(peticiones)

    assert resultado.estado is EstadoDeCorrida.COMPLETA
    enviados = [cuerpo["caso"] for _, cuerpo in transporte.llamadas]
    # Las dos primeras quedaron en el archivo y no se reenvían; la del corte y la última, sí.
    assert sorted(enviados) == sorted(
        [*(p.cuerpo["cuerpo"]["caso"] for p in peticiones), enviados[2]]
    )  # type: ignore[index]
    assert len(transporte.llamadas) == 5
    assert len({g.clave for g in _grabadas(tmp_path)}) == 4


def test_un_trabajo_que_no_existe_es_un_error_que_detiene(tmp_path: Path):
    cliente = _cliente(tmp_path, Transporte(Reloj()), Reloj())
    with pytest.raises(ErrorDeTransporte) as error:
        cliente.estado("no-existe")
    assert error.value.codigo == 404


# --- la clave de Google nunca se escribe ---------------------------------------------------------


class _Abrir:
    def __init__(self) -> None:
        self.veces = 0

    def __call__(self, pedido: Any, *, timeout: float) -> io.BytesIO:
        self.veces += 1
        if self.veces == 2:
            import urllib.error

            raise urllib.error.HTTPError(
                f"https://x.invalido/?key={CLAVE}", 503, f"no {CLAVE}", None,  # type: ignore[arg-type]
                io.BytesIO(json.dumps({"error": {"message": CLAVE}}).encode()),
            )  # fmt: skip
        cuerpo = json.loads(pedido.data)
        return io.BytesIO(json.dumps(_respuesta(cuerpo)).encode())


def test_la_clave_nunca_queda_en_el_archivo_ni_en_las_grabaciones(tmp_path: Path):
    reloj = Reloj()
    cliente = _cliente(tmp_path, TransporteHTTP(CLAVE, abrir=_Abrir()), reloj)
    peticiones = _peticiones(3)
    with _corrida(tmp_path, cliente) as corrida:
        corrida.correr(peticiones)
    for archivo in (tmp_path / "corrida").rglob("*"):
        if archivo.is_file():
            assert CLAVE not in archivo.read_text(encoding="utf-8"), archivo.name
    assert CLAVE not in repr(cliente)
