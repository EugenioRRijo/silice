"""`ClienteUnoPorUno`, el único cliente de la corrida (capacidad A, T12; diseño de la corrida,
§3, §4 y §6; requisitos de la revisión de T11 en la fila T12).

La clave de Google de la tesis es solo de la capa gratuita, con los límites de AI Studio para
Helium: 5 peticiones por minuto, 250.000 fichas de entrada por minuto y 20 peticiones por día. El
cliente:
- persiste cada respuesta al recibirla, en un archivo local de la carpeta de la corrida, y `listar`
  y `resultados` leen de ese archivo (un corte no pierde lo ya pagado ni lo ya contestado);
- al llegar al límite diario vuelve normalmente con menos líneas: ni lanza el 429 ni las marca
  como falla técnica, y la corrida queda `EN_PAUSA`;
- respeta el ritmo de 5 por minuto con una espera inyectada (nada de `sleep` real).

Ninguna prueba abre la red: el transporte es falso y el reloj es de mentira (la espera lo adelanta).
"""

from __future__ import annotations

import functools
import io
import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from asistente.cotizaciones.casos_construidos import (
    CasoConstruido,
    MensajeDeCaso,
    PeticionDeCaso,
    preparar_envio_de_caso,
)
from asistente.cotizaciones.envio import NombresConocidos
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, INSTRUCCIONES
from asistente.proveedores.base import Tarifa, Uso
from asistente.proveedores.gemini import (
    FICHAS_POR_MINUTO,
    LIMITE_DIARIO,
    PETICIONES_POR_MINUTO,
    ClienteUnoPorUno,
    PeticionNoAutorizada,
    ProveedorGemini,
    TransporteHTTP,
    peticion_gemini,
)
from asistente.proveedores.trabajos import ErrorDeTransporte, EstadoDeTrabajo
from scripts.medicion_ia.corrida import Corrida, CorridaDetenida, EstadoDeCorrida
from scripts.medicion_ia.grabaciones import GRATIS, Peticion, leer_grabaciones

NORMAL = "gemini-helium"
TARIFAS = {NORMAL: Tarifa(Decimal("1.5"), Decimal("7.5"), Decimal("0.075"))}
CLAVE = "AIzaFICTICIA-de-prueba_0123456789abcdefghij"
DIA = 24 * 60 * 60.0
BANCO = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"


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
                "content": {"parts": [{"text": json.dumps({"eco": _caso(cuerpo)})}]},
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


@functools.cache
def _mensajes() -> tuple[MensajeDeCaso, ...]:
    """Un mensaje de caso construido por cotización de texto del banco de desarrollo (36)."""
    mensajes = []
    for archivo in sorted(BANCO.glob("COT-*.txt")):
        caso = CasoConstruido.cargar(archivo)
        mensaje = preparar_envio_de_caso(caso, ProveedorGemini(None), NombresConocidos())
        assert isinstance(mensaje, MensajeDeCaso)
        mensajes.append(mensaje)
    assert len({m.texto for m in mensajes}) == len(mensajes)
    return tuple(mensajes)


def _caso(cuerpo: Mapping[str, Any]) -> int:
    """Qué cotización lleva un cuerpo de `generateContent`: la posición de su texto."""
    texto = cuerpo["contents"][0]["parts"][-1]["text"]
    return [m.texto for m in _mensajes()].index(texto)


def _peticiones(n: int, *, fichas: int = 1000) -> list[PeticionDeCaso]:
    """Las peticiones que arma la medición: de casos construidos, con el cuerpo de
    `peticion_gemini` (las instrucciones y la herramienta de la lectura)."""
    return [
        PeticionDeCaso.de(
            peticion_gemini(INSTRUCCIONES, (mensaje,), (HERRAMIENTA_DE_LECTURA,)),
            1,
            mensajes=(mensaje,),
            fichas=fichas,
            tope_salida=4096,
        )
        for mensaje in _mensajes()[:n]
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


def test_los_limites_son_los_de_la_capa_gratuita_de_helium():
    """Los que ve Eugenio en AI Studio para Gemini Helium con su proyecto gratuito (2026-12-21)."""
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
    enviados = [_caso(cuerpo) for _, cuerpo in transporte.llamadas]
    # Las dos primeras quedaron en el archivo y no se reenvían; la del corte y la última, sí.
    assert sorted(enviados) == sorted([*range(4), enviados[2]])
    assert len(transporte.llamadas) == 5
    assert len({g.clave for g in _grabadas(tmp_path)}) == 4


def test_despues_de_un_corte_un_503_vuelve_en_la_misma_orden(tmp_path: Path):
    """El trabajo que el corte dejó a medias trae menos líneas de las que pedía, pero eso no dice
    que el límite del día se agotó: la que falla al reanudar se repite en la ronda siguiente."""
    reloj = Reloj()
    falla = ErrorDeTransporte(503, "Gemini respondió 503.")
    transporte = Transporte(reloj, {2: Apagon(), 4: falla})
    peticiones = _peticiones(4)
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        with pytest.raises(Apagon):
            corrida.correr(peticiones)
    with _corrida(tmp_path, _cliente(tmp_path, transporte, reloj)) as corrida:
        resultado = corrida.correr(peticiones)
    assert resultado.estado is EstadoDeCorrida.COMPLETA
    assert len(transporte.llamadas) == 6  # las 4, y otra vez la del corte y la del 503


# --- H5: la petición en vuelo queda anotada y cuenta para el límite -------------------------------


def test_h5_una_peticion_cortada_en_vuelo_cuenta_para_el_limite_y_se_avisa(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj, {3: Apagon()})
    avisos: list[str] = []
    peticiones = _peticiones(5)
    with pytest.raises(Apagon):
        _cliente(tmp_path, transporte, reloj).crear("lote", peticiones)

    cliente = _cliente(tmp_path, transporte, reloj, avisar=avisos.append)
    nombre = cliente.crear("lote", peticiones)

    # Google recibió seis (la del corte, dos veces) y el cliente cuenta las seis.
    assert len(transporte.llamadas) == 6
    assert cliente.enviadas_en_24_horas() == 6
    cortada = sorted(peticiones, key=lambda p: p.clave)  # el orden no importa al cliente
    assert len(avisos) == 1 and any(p.clave[:12] in avisos[0] for p in cortada)
    lineas = cliente.resultados(nombre).splitlines()
    assert len(lineas) == 5


def test_h5_las_enviadas_en_vuelo_cuentan_para_el_limite_diario(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj, {20: Apagon()})
    with pytest.raises(Apagon):
        _cliente(tmp_path, transporte, reloj).crear("lote", _peticiones(20))
    nombre = _cliente(tmp_path, transporte, reloj).crear("lote", _peticiones(20))
    assert len(transporte.llamadas) == 20  # la cortada ya contó: el día está lleno
    assert len(_cliente(tmp_path, transporte, reloj).resultados(nombre).splitlines()) == 19


# --- H2: con D2 = «No», solo peticiones de casos construidos ------------------------------------


def test_h2_con_d2_no_una_peticion_que_no_es_de_un_caso_construido_no_sale(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    ajena = Peticion.de(
        {"modelo": NORMAL, "cuerpo": {"contents": [{"parts": [{"text": "real"}]}]}},
        1,
        fichas=10,
        tope_salida=4096,
    )
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte, reloj).crear("lote", [*_peticiones(1), ajena])
    assert transporte.llamadas == []
    assert not (tmp_path / "corrida" / "uno_por_uno.jsonl").exists()


def test_h2_un_cuerpo_que_no_es_el_de_sus_mensajes_no_sale(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    (legitima,) = _peticiones(1)
    cuerpo = json.loads(json.dumps(legitima.cuerpo))
    cuerpo["cuerpo"]["systemInstruction"] = {"parts": [{"text": "El libro real de la empresa"}]}
    cambiada = PeticionDeCaso.de(cuerpo, 1, mensajes=legitima.mensajes, fichas=10, tope_salida=4096)
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte, reloj).crear("lote", [cambiada])
    assert transporte.llamadas == []


def test_h2_cuando_d2_cambie_el_cliente_envia_cualquier_peticion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from asistente.cotizaciones import envio

    monkeypatch.setattr(envio, "D2_VIGENTE", envio.D2.SOLO_TEXTO)
    reloj = Reloj()
    enviados: list[Mapping[str, Any]] = []

    def transporte(modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        enviados.append(cuerpo)
        return {"candidates": []}

    ajena = Peticion.de({"modelo": NORMAL, "cuerpo": {"x": 1}}, 1, fichas=10, tope_salida=4096)
    _cliente(tmp_path, transporte, reloj).crear("lote", [ajena])
    assert enviados == [{"x": 1}]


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


# --- la separación mínima (revisión de seguridad del peldaño 1, P3) -------------------------------


def _enviando(tmp_path: Path) -> int:
    archivo = tmp_path / "corrida" / "uno_por_uno.jsonl"
    return sum(json.loads(x)["evento"] == "enviando" for x in archivo.read_text().splitlines())


def test_la_separacion_minima_espera_entre_un_envio_y_otro(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    _cliente(tmp_path, transporte, reloj, separacion=13.0).crear("lote-1", _peticiones(3))
    assert [t - 1_000_000.0 for t, _ in transporte.llamadas] == [0, 13, 26]


def test_sin_separacion_el_ritmo_no_cambia(tmp_path: Path):
    reloj = Reloj()
    transporte = Transporte(reloj)
    _cliente(tmp_path, transporte, reloj).crear("lote-1", _peticiones(3))
    assert [t - 1_000_000.0 for t, _ in transporte.llamadas] == [0, 0, 0]


@pytest.mark.parametrize("separacion", [-1.0, 60.5])
def test_la_separacion_va_de_0_a_60_segundos(tmp_path: Path, separacion: float):
    reloj = Reloj()
    with pytest.raises(ValueError, match="separación"):
        _cliente(tmp_path, Transporte(reloj), reloj, separacion=separacion)


def test_un_corte_durante_la_separacion_no_deja_un_envio_fantasma(tmp_path: Path):
    """P3: la espera va ANTES de anotar `enviando`; un Ctrl+C en ella no anota un envío que no
    salió (antes, al reanudar, avisaba en falso que la petición «quedó en vuelo»)."""

    class Corte(Reloj):
        def esperar(self, segundos: float) -> None:
            raise KeyboardInterrupt

    reloj = Corte()
    transporte = Transporte(reloj)
    with pytest.raises(KeyboardInterrupt):
        _cliente(tmp_path, transporte, reloj, separacion=13.0).crear("lote-1", _peticiones(3))
    assert len(transporte.llamadas) == 1
    assert _enviando(tmp_path) == 1
