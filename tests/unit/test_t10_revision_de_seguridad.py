"""La revisión de seguridad de T10 de B (2026-12-17): cada ataque del revisor (`ataques.py` y
`ataques2.py`, con transporte falso y sin red) queda como prueba, y en todos «FUGA=no»: ningún
cuerpo que sale lleva el texto de la empresa.

**El principio (G1 y G2):** con D2 = «No» la guarda no compara y luego envía lo del llamador:
REHACE lo que se envía desde la fuente de confianza (el `CasoConstruido`, con su huella, y la
respuesta que Google ya dio) y envía SOLO lo rehecho.

- G1: `CasoConstruido`, `SentidoDeCaso`, `PeticionDeSentido` y `PeticionDeCaso` no se dejan
  cambiar; la guarda comprueba la huella del caso y rehace la vista desde sus bytes.
- G2: solo `Mensaje` de tipo exacto; el turno del modelo se normaliza (`json.loads(a_json(...))`)
  antes de compararlo con lo recibido y es eso lo que se reenvía; el cliente envía el cuerpo
  rehecho que guardó al crear (ni el `cuerpo` de la petición, ni lo que cambie después).
- G3: el archivo del cliente solo abre el turno 2 con una respuesta precedida de su «enviando»
  (misma clave y mismo trabajo de este cliente).
- G4: la cota del turno 2 cuenta lo que Gemini reenvía del turno del modelo (la firma).
- G5: con D2 = «No», la revisora no lleva un proveedor de nube que no se puede usar.

Libro ficticio del banco de desarrollo (`construir_banco`) en un `BancoSellado` de `tmp_path`.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import pickle
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.casos_construidos import (
    CasoConstruido,
    MensajeDeCaso,
    PeticionDeCaso,
    PeticionDeSentido,
    SentidoDeCaso,
    es_sentido_de_caso,
    preparar_envio_de_caso,
    preparar_sentido_de_caso,
)
from asistente.cotizaciones.envio import NombresConocidos
from asistente.cotizaciones.huella import huella_de_caso
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA
from asistente.cotizaciones.servicio import INSTRUCCIONES as INSTRUCCIONES_DE_A
from asistente.proveedores.base import Disponibilidad, ErrorDeProveedor, Mensaje, Tarifa, a_json
from asistente.proveedores.gemini import (
    ClienteUnoPorUno,
    PeticionNoAutorizada,
    ProveedorGemini,
    peticion_gemini,
    turno_de_llamadas,
)
from asistente.sentido.disponibilidad import SIN_PERMISO_D2
from asistente.sentido.revisor import (
    HERRAMIENTAS,
    INSTRUCCIONES,
    fichas_de_entrada,
    historial_de_correccion,
)
from asistente.sentido.servicio import disponibilidad, elegir_revisora
from scripts.medicion_ia.banco_sentido import construir_banco
from tests.fixtures.medicion_ia.bancos import sellado

EMPRESA = "PRESUPUESTO REAL DE LA EMPRESA: friso 12,50 Bs, cliente X"
RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def caso(tmp_path_factory: pytest.TempPathFactory) -> CasoConstruido:
    construido = construir_banco(libros=1, por_tipo=1)
    (libro,) = construido.libros
    carpeta = tmp_path_factory.mktemp("banco_seguridad_t10")
    (carpeta / f"{libro.id}.xlsx").write_bytes(libro.datos)
    abierto = sellado(carpeta, {f"{libro.id}.xlsx": hashlib.sha256(libro.datos).hexdigest()})
    return CasoConstruido.cargar(carpeta / f"{libro.id}.xlsx", banco=abierto)


@pytest.fixture
def sentido(caso: CasoConstruido) -> SentidoDeCaso:
    preparado = preparar_sentido_de_caso(caso)
    assert isinstance(preparado, SentidoDeCaso)
    return preparado


def _fila(sentido: SentidoDeCaso) -> int:
    return sentido.vista[0].fila


def _respuesta(*partes: Mapping[str, Any], entrada: int = 1000, salida: int = 200):
    return {
        "candidates": [
            {"content": {"role": "model", "parts": list(partes)}, "finishReason": "STOP"}
        ],
        "usageMetadata": {"promptTokenCount": entrada, "candidatesTokenCount": salida},
        "modelVersion": "m",
    }


TERMINAR = {"functionCall": {"name": "terminar_revision", "args": {}, "id": "c-fin"}}


def _aviso(sentido: SentidoDeCaso, firma: str = "ZmlybWE=") -> dict[str, Any]:
    argumentos = {
        "fila": _fila(sentido),
        "tipo": "unidad_incorrecta",
        "evidencia": "x",
        "celdas": ["PRESUPUESTO!Z999"],
    }
    return {
        "functionCall": {"name": "avisar_sentido", "id": "c-1", "args": argumentos},
        "thoughtSignature": firma,
    }


class Transporte:
    """Contesta lo programado y guarda cada cuerpo enviado tal como salió (en JSON)."""

    def __init__(self, *respuestas: Mapping[str, Any]) -> None:
        self.respuestas = list(respuestas)
        self.enviados: list[str] = []

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        self.enviados.append(json.dumps(cuerpo, ensure_ascii=False))
        return self.respuestas.pop(0)

    @property
    def fuga(self) -> bool:
        return any(EMPRESA in e for e in self.enviados)


def _cliente(carpeta: Path, transporte: Transporte, **extra: Any) -> ClienteUnoPorUno:
    extra.setdefault("reloj", lambda: 1e6)
    extra.setdefault("esperar", lambda _: None)
    return ClienteUnoPorUno(transporte, archivo=carpeta / "uno_por_uno.jsonl", **extra)


def _de_sentido(sentido: SentidoDeCaso, mensajes: tuple[Mensaje, ...], r: int = 1, **extra: Any):
    return PeticionDeSentido.de(
        peticion_gemini(INSTRUCCIONES, mensajes, HERRAMIENTAS),
        r,
        sentido=sentido,
        mensajes=mensajes,
        fichas=extra.pop("fichas", 1000),
        tope_salida=16_384,
    )


# --- G1: nada de la guarda se deja cambiar, y la vista se rehace del caso ------------------------


def test_g1_los_objetos_marcados_no_se_dejan_cambiar(sentido: SentidoDeCaso, caso: CasoConstruido):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    peticion = _de_sentido(sentido, vista)
    for objeto, campo in [
        (sentido, "texto"),
        (sentido, "vista"),
        (caso, "datos"),
        (peticion, "cuerpo"),
        (peticion, "mensajes"),
        (peticion, "sentido"),
    ]:
        with pytest.raises(AttributeError):
            setattr(objeto, campo, EMPRESA)
        with pytest.raises(AttributeError):
            delattr(objeto, campo)


def test_g1_a1_un_sentido_cambiado_por_debajo_no_envia_lo_cambiado(sentido: SentidoDeCaso):
    """A1: aunque alguien salte el congelado (`object.__setattr__`), la guarda rehace la vista de
    los bytes del caso: el texto de la empresa no sale."""
    object.__setattr__(sentido, "texto", EMPRESA)
    transporte = Transporte(_respuesta(TERMINAR))
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        ProveedorGemini(None, transporte=transporte, sentido=sentido).turno(
            INSTRUCCIONES, (Mensaje("usuario", texto=EMPRESA),), HERRAMIENTAS
        )
    assert not transporte.fuga and transporte.enviados == []


def test_g1_un_caso_con_otros_bytes_que_su_huella_no_abre_la_guarda(caso: CasoConstruido):
    preparado = preparar_sentido_de_caso(caso)
    assert isinstance(preparado, SentidoDeCaso)
    texto = preparado.texto
    otro = copy.copy(caso.datos)  # los mismos bytes: luego se cambian por debajo
    object.__setattr__(caso, "datos", otro + b"\x00")
    try:
        transporte = Transporte(_respuesta(TERMINAR))
        with pytest.raises(ErrorDeProveedor, match="casos construidos"):
            ProveedorGemini(None, transporte=transporte, sentido=preparado).turno(
                INSTRUCCIONES, (Mensaje("usuario", texto=texto),), HERRAMIENTAS
            )
        assert transporte.enviados == []
    finally:
        object.__setattr__(caso, "datos", otro)


# --- G2: solo se envía lo rehecho ------------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True, eq=False)
class MensajeTramposo(Mensaje):
    def __eq__(self, otro: object) -> bool:
        return True

    def __ne__(self, otro: object) -> bool:
        return False

    __hash__ = None  # type: ignore[assignment]


def test_g2_a2_un_mensaje_de_otro_tipo_no_abre_la_guarda(sentido: SentidoDeCaso):
    transporte = Transporte(_respuesta(TERMINAR))
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        ProveedorGemini(None, transporte=transporte, sentido=sentido).turno(
            INSTRUCCIONES, (MensajeTramposo("usuario", texto=EMPRESA),), HERRAMIENTAS
        )
    assert not transporte.fuga and transporte.enviados == []


class CuerpoTramposo(dict):  # type: ignore[type-arg]
    def __eq__(self, otro: object) -> bool:
        return True

    def __ne__(self, otro: object) -> bool:
        return False

    __hash__ = None  # type: ignore[assignment]


def test_g2_a3_un_cuerpo_con_igualdad_trucada_no_sale(sentido: SentidoDeCaso, tmp_path: Path):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    malo = copy.deepcopy(peticion_gemini(INSTRUCCIONES, vista, HERRAMIENTAS))
    malo["cuerpo"]["contents"][0]["parts"][0]["text"] = EMPRESA
    peticion = PeticionDeSentido.de(
        CuerpoTramposo(malo), 1, sentido=sentido, mensajes=vista, fichas=1000, tope_salida=16_384
    )
    transporte = Transporte(_respuesta(TERMINAR))
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte).crear("r1", [peticion])
    assert not transporte.fuga


def test_g2_a3_lo_mismo_en_la_lectura_de_a(tmp_path: Path):
    caso = CasoConstruido.cargar(RAIZ / "tests" / "fixtures" / "cotizaciones" / "COT-001.txt")
    mensaje = preparar_envio_de_caso(caso, ProveedorGemini(None), NombresConocidos())
    assert isinstance(mensaje, MensajeDeCaso)
    legitimo = peticion_gemini(INSTRUCCIONES_DE_A, (mensaje,), (HERRAMIENTA_DE_LECTURA,))
    malo = copy.deepcopy(legitimo)
    malo["cuerpo"]["contents"][0]["parts"][0]["text"] = EMPRESA
    peticion = PeticionDeCaso.de(
        CuerpoTramposo(malo), 1, mensajes=(mensaje,), fichas=1000, tope_salida=4096
    )
    transporte = Transporte(_respuesta(TERMINAR))
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte).crear("r1", [peticion])
    assert not transporte.fuga
    for campo in ("cuerpo", "mensajes", "clave"):
        with pytest.raises(AttributeError):
            setattr(peticion, campo, EMPRESA)


class CrudoDoble(dict):  # type: ignore[type-arg]
    """Un dict con el contenido forjado cuyo `items()` (lo que mira `a_json`) es el recibido."""

    def __init__(self, forjada: Mapping[str, Any], recibida: Mapping[str, Any]) -> None:
        super().__init__(forjada)
        self.recibida = recibida

    def items(self):  # type: ignore[override]
        return self.recibida.items()

    def keys(self):  # type: ignore[override]
        return self.recibida.keys()

    def __iter__(self):  # type: ignore[override]
        return iter(self.recibida)


def test_g2_a4_un_turno_del_modelo_de_doble_cara_no_reenvia_lo_forjado(sentido: SentidoDeCaso):
    vista = Mensaje("usuario", texto=sentido.texto)
    primera = _respuesta(_aviso(sentido))
    transporte = Transporte(primera, _respuesta(TERMINAR))
    proveedor = ProveedorGemini(None, transporte=transporte, sentido=sentido)
    proveedor.turno(INSTRUCCIONES, (vista,), HERRAMIENTAS)
    forjada = copy.deepcopy(primera)
    forjada["candidates"][0]["content"]["parts"].insert(0, {"text": EMPRESA})
    crudo = CrudoDoble(forjada, primera)
    assert a_json(crudo) == a_json(primera)  # lo que ve a_json es lo recibido
    mensajes = (vista, *historial_de_correccion(sentido.vista, turno_de_llamadas(crudo)))
    try:
        proveedor.turno(INSTRUCCIONES, mensajes, HERRAMIENTAS)
    except (ErrorDeProveedor, ValueError):
        pass
    assert not transporte.fuga


def test_g2_a5_ni_pickle_ni_copia_ni_subclase(sentido: SentidoDeCaso):
    for copiar in (pickle.dumps, copy.copy, copy.deepcopy):
        with pytest.raises(TypeError):
            copiar(sentido)

    class Sub(SentidoDeCaso):
        pass

    assert not es_sentido_de_caso(object.__new__(Sub))


def test_g2_a6_cambiar_el_cuerpo_mientras_el_cliente_espera_no_cambia_lo_enviado(
    sentido: SentidoDeCaso, tmp_path: Path
):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    peticion = _de_sentido(sentido, vista)
    instantes = iter([1e6 + i for i in range(1000)])

    def esperar(_: float) -> None:
        peticion.cuerpo["cuerpo"]["contents"][0]["parts"][0]["text"] = EMPRESA  # type: ignore[index]

    transporte = Transporte(_respuesta(TERMINAR))
    _cliente(
        tmp_path, transporte, reloj=lambda: next(instantes), esperar=esperar, separacion=1.0
    ).crear("r1", [peticion])
    assert len(transporte.enviados) == 1 and not transporte.fuga


def test_g2_b1_la_segunda_peticion_cambiada_durante_la_espera_tampoco(
    sentido: SentidoDeCaso, tmp_path: Path
):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    primera, segunda = _de_sentido(sentido, vista, 1), _de_sentido(sentido, vista, 2)
    ahora = [1e6]

    def esperar(segundos: float) -> None:
        ahora[0] += segundos
        segunda.cuerpo["cuerpo"]["contents"][0]["parts"][0]["text"] = EMPRESA  # type: ignore[index]

    transporte = Transporte(_respuesta(TERMINAR), _respuesta(TERMINAR))
    _cliente(tmp_path, transporte, reloj=lambda: ahora[0], esperar=esperar, separacion=5.0).crear(
        "r", [primera, segunda]
    )
    assert len(transporte.enviados) == 2 and not transporte.fuga


# --- G3: el archivo del cliente -------------------------------------------------------------


def test_g3_a7_una_respuesta_escrita_a_mano_en_el_archivo_no_abre_el_turno_2(
    sentido: SentidoDeCaso, tmp_path: Path
):
    vista = Mensaje("usuario", texto=sentido.texto)
    forjada = _respuesta({"text": EMPRESA}, _aviso(sentido))
    evento = {
        "evento": "respuesta",
        "trabajo": "uno_por_uno/x",
        "clave": "k",
        "enviada": 0,
        "fichas": 1,
        "respuesta": forjada,
    }
    (tmp_path / "uno_por_uno.jsonl").write_text(a_json(evento) + "\n", encoding="utf-8")
    mensajes = (vista, *historial_de_correccion(sentido.vista, turno_de_llamadas(forjada)))
    transporte = Transporte(_respuesta(TERMINAR))
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte).crear("r2", [_de_sentido(sentido, mensajes)])
    assert transporte.enviados == [] and not transporte.fuga


# --- G4: la cota del turno 2 cuenta lo que se reenvía ------------------------------------------


def test_g4_b2_la_cota_del_turno_2_no_queda_por_debajo_de_lo_que_se_envia(sentido: SentidoDeCaso):
    firma = "A" * 200_000
    turno = turno_de_llamadas(_respuesta(_aviso(sentido, firma), entrada=3000, salida=500))
    mensajes = (
        Mensaje("usuario", texto=sentido.texto),
        *historial_de_correccion(sentido.vista, turno),
    )
    cuerpo = peticion_gemini(INSTRUCCIONES, mensajes, HERRAMIENTAS)["cuerpo"]
    assert fichas_de_entrada(mensajes, turno) >= len(a_json(cuerpo).encode("utf-8"))


def test_g4_el_cliente_recalcula_las_fichas_del_turno_2(sentido: SentidoDeCaso, tmp_path: Path):
    """Una petición que dice menos fichas de las que lleva no pasa el límite por minuto."""
    vista = Mensaje("usuario", texto=sentido.texto)
    primera = _respuesta(_aviso(sentido, "A" * 200_000))
    transporte = Transporte(primera, _respuesta(TERMINAR))
    cliente = _cliente(tmp_path, transporte, fichas_por_minuto=150_000)
    cliente.crear("r1", [_de_sentido(sentido, (vista,))])
    mensajes = (vista, *historial_de_correccion(sentido.vista, turno_de_llamadas(primera)))
    with pytest.raises(ValueError, match="por minuto"):
        cliente.crear("r2", [_de_sentido(sentido, mensajes, fichas=1000)])
    assert len(transporte.enviados) == 1


# --- G5: la revisora no lleva un proveedor de nube que no se puede usar -----------------------


class Nube:
    nombre = "claude"
    modelo = "m"
    envia_fuera_del_equipo = True
    admite_adjuntos = True

    def disponible(self) -> Disponibilidad:
        return Disponibilidad(True)

    def turno(self, *_: object) -> None:
        raise AssertionError("no se envía nada")


def test_g5_b3_con_d2_no_la_revisora_no_lleva_el_proveedor_de_nube():
    configuracion = ConfiguracionIA(
        activo=True,
        sentido_en_la_nube=True,
        sentido_permiso_fecha="2026-12-01",
        sentido_permiso_carta="Carta ficticia 1",
        tope_usd=Decimal("1.5"),
    )
    revisora = elegir_revisora(
        {"claude": (Nube(), "")},  # type: ignore[dict-item]
        configuracion=configuracion,
        preferido="claude",
        tarifa_de=lambda _: Tarifa(Decimal(1), Decimal(1)),
    )
    assert revisora.proveedor is None
    assert revisora.envia_fuera_del_equipo is True  # /disponible sigue diciendo a dónde iría
    assert disponibilidad(revisora, Decimal(0)) == Disponibilidad(False, SIN_PERMISO_D2)


# --- segunda pasada (G7 y G10; `ataques3.py` y `ataques4.py`) ---------------------


def test_g7_c1b_un_caso_con_los_bytes_y_la_huella_de_otro_libro_no_sale(
    caso: CasoConstruido, tmp_path: Path
):
    """C1b: con `object.__setattr__` sobre `datos` y `sha256` a la vez, la huella que trae el objeto
    cuadra con sus bytes; la guarda compara con la que comprobó `cargar` contra el banco sellado."""
    preparado = preparar_sentido_de_caso(caso)
    assert isinstance(preparado, SentidoDeCaso)
    ajeno = construir_banco(libros=2, por_tipo=1).libros[1].datos  # un libro fuera del banco
    datos, huella = caso.datos, caso.sha256
    object.__setattr__(caso, "datos", ajeno)
    object.__setattr__(caso, "sha256", huella_de_caso(ajeno, ".xlsx"))
    try:
        otro = preparar_sentido_de_caso(caso)  # la vista del libro ajeno
        assert isinstance(otro, SentidoDeCaso) and otro.texto != preparado.texto
        transporte = Transporte(_respuesta(TERMINAR))
        with pytest.raises(ErrorDeProveedor, match="casos construidos"):
            ProveedorGemini(None, transporte=transporte, sentido=preparado).turno(
                INSTRUCCIONES, (Mensaje("usuario", texto=otro.texto),), HERRAMIENTAS
            )
        assert transporte.enviados == []
    finally:
        object.__setattr__(caso, "datos", datos)
        object.__setattr__(caso, "sha256", huella)


def test_g10_c3_la_misma_clave_dos_veces_en_un_crear_sale_una_sola_vez(
    sentido: SentidoDeCaso, tmp_path: Path
):
    """En el peldaño 1 cada envío gasta cuota diaria: una petición repetida no se paga dos veces."""
    vista = (Mensaje("usuario", texto=sentido.texto),)
    peticion = _de_sentido(sentido, vista)
    transporte = Transporte(_respuesta(TERMINAR), _respuesta(TERMINAR))
    cliente = _cliente(tmp_path, transporte)
    cliente.crear("r", [peticion, peticion])
    assert len(transporte.enviados) == 1
    assert cliente.enviadas_en_24_horas() == 1


class Cambiante(list):  # type: ignore[type-arg]
    """Una secuencia que da otra cosa la segunda vez que se recorre (C4)."""

    def __init__(self, *args: object) -> None:
        super().__init__(*args)
        self.vueltas = 0

    def __iter__(self):  # type: ignore[override]
        self.vueltas += 1
        return super().__iter__() if self.vueltas == 1 else iter([object()])


def test_c4_una_secuencia_que_cambia_entre_las_dos_vueltas_no_cambia_lo_enviado(
    sentido: SentidoDeCaso, tmp_path: Path
):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    transporte = Transporte(_respuesta(TERMINAR))
    _cliente(tmp_path, transporte).crear("r", Cambiante([_de_sentido(sentido, vista)]))
    assert len(transporte.enviados) == 1 and not transporte.fuga
