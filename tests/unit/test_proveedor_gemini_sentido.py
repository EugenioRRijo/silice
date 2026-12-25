"""T10 de la capacidad B con Gemini, sin red y sin clave (especificación de B, §7, T10; diseño de la
corrida, §4 y §6).

- **La petición con herramientas** (`peticion_gemini` con las dos de B): la salida estructurada de
  Gemini lleva UNA herramienta (la de A); con varias se usan las llamadas a funciones de Gemini
  (`tools.functionDeclarations`, modo `ANY`). El turno 2 lleva el turno del modelo tal como llegó
  (`crudo`, con su `thoughtSignature`) y una `functionResponse` por llamada, en el orden de las
  llamadas: lo que arma el `RevisorIA` (`historial_de_correccion`).
- **La lectura de la respuesta** (`turno_de_llamadas`): cada `functionCall` es una llamada.
- **La guarda con D2 = «No»**: solo sale la revisión de un caso construido (`SentidoDeCaso`, que
  solo arma `preparar_sentido_de_caso` desde un `CasoConstruido`). Todo el cuerpo se rehace: el
  turno 1 es la vista del caso y el turno 2 es la respuesta que Google ya dio (la que recibió el
  mismo adaptador o la que guardó el mismo cliente) con los resultados que da el revisor.

La forma de las llamadas a funciones de Gemini (`parametersJsonSchema`, `functionCall.id` y
`thoughtSignature`) se comprueba contra Google en el peldaño 1 [verificar]: aquí se fija lo que
Sílice envía. Libros ficticios del banco de desarrollo (`construir_banco`), en un `BancoSellado`
de `tmp_path`; los oráculos son las respuestas escritas a mano.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from asistente.cotizaciones.casos_construidos import (
    CasoConstruido,
    PeticionDeSentido,
    SentidoDeCaso,
    es_peticion_de_sentido,
    es_sentido_de_caso,
    preparar_sentido_de_caso,
)
from asistente.cotizaciones.envio import D2, D2_VIGENTE
from asistente.esquema_gemini import esquema_para_gemini
from asistente.orquestador import MotivoFin
from asistente.proveedores.base import (
    ErrorDeProveedor,
    FinTurno,
    LlamadaHerramienta,
    Mensaje,
    ResultadoHerramienta,
    Tarifa,
    Turno,
    Uso,
)
from asistente.proveedores.gemini import (
    MODELO,
    RAZONAMIENTO,
    SOLO_CASOS_CONSTRUIDOS,
    ClienteUnoPorUno,
    PeticionNoAutorizada,
    ProveedorGemini,
    peticion_gemini,
    turno_de_llamadas,
)
from asistente.proveedores.trabajos import clave_de_peticion
from asistente.sentido.revisor import (
    HERRAMIENTAS,
    INSTRUCCIONES,
    RevisorIA,
    TopesDeRevision,
    historial_de_correccion,
)
from asistente.sentido.servicio import RevisionNegada
from scripts.medicion_ia.banco_sentido import Banco, construir_banco
from scripts.medicion_ia.grabaciones import Peticion
from tests.fixtures.medicion_ia.bancos import sellado

TARIFA = Tarifa(entrada=Decimal(2), salida=Decimal(10))
FIRMA = "ZmlybWEtZGUtcmF6b25hbWllbnRvLWZpY3RpY2lh"
SALIDA_DE_B = 16_384
#: Lo que respondió gemini-helium por el libro construido LIB-01: el turno 1 en el peldaño 1d
#: (2026-12-23) y el turno 2 en el 1e (2026-12-25).
GRABADAS_DE_B = (
    Path(__file__).resolve().parents[1] / "fixtures" / "medicion_ia" / "respuestas_gemini_sentido"
)
GRABADA_B = GRABADAS_DE_B / "grabada_peldano_1d_lib_01_turno_1.json"
GRABADA_B_TURNO_2 = GRABADAS_DE_B / "grabada_peldano_1e_lib_01_turno_2.json"


# --- el caso construido --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def banco(tmp_path_factory: pytest.TempPathFactory) -> tuple[Banco, CasoConstruido]:
    construido = construir_banco(libros=1, por_tipo=1)
    (libro,) = construido.libros
    carpeta = tmp_path_factory.mktemp("banco_b_t10")
    (carpeta / f"{libro.id}.xlsx").write_bytes(libro.datos)
    abierto = sellado(carpeta, {f"{libro.id}.xlsx": hashlib.sha256(libro.datos).hexdigest()})
    return construido, CasoConstruido.cargar(carpeta / f"{libro.id}.xlsx", banco=abierto)


@pytest.fixture(scope="module")
def sentido(banco: tuple[Banco, CasoConstruido]) -> SentidoDeCaso:
    _, caso = banco
    preparado = preparar_sentido_de_caso(caso)
    assert isinstance(preparado, SentidoDeCaso)
    return preparado


def _aviso_de_la_clave(construido: Banco) -> dict[str, Any]:
    error = construido.clave[0]
    return {
        "fila": error.fila,
        "tipo": error.tipo.value,
        "evidencia": "error de sentido sembrado en esta partida",
        "celdas": list(error.celdas),
    }


def _aviso_inventado(construido: Banco) -> dict[str, Any]:
    return {
        "fila": construido.clave[0].fila,
        "tipo": "unidad_incorrecta",
        "evidencia": "la unidad no es la del oficio",
        "celdas": ["PRESUPUESTO!Z999"],
    }


def _respuesta(
    *llamadas: tuple[str, Mapping[str, Any], str | None],
    fin: str = "STOP",
    texto: str | None = None,
    entrada: int = 1000,
    salida: int = 200,
) -> dict[str, Any]:
    """Una respuesta de `generateContent` con llamadas a funciones, escrita a mano. La primera
    llamada lleva la firma del razonamiento, como dice Google para el modo con funciones."""
    partes: list[dict[str, Any]] = []
    if texto is not None:
        partes.append({"text": texto})
    for i, (nombre, argumentos, ident) in enumerate(llamadas):
        llamada: dict[str, Any] = {"name": nombre, "args": dict(argumentos)}
        if ident is not None:
            llamada["id"] = ident
        parte: dict[str, Any] = {"functionCall": llamada}
        if i == 0:
            parte["thoughtSignature"] = FIRMA
        partes.append(parte)
    return {
        "candidates": [{"content": {"role": "model", "parts": partes}, "finishReason": fin}],
        "usageMetadata": {"promptTokenCount": entrada, "candidatesTokenCount": salida},
        "modelVersion": MODELO,
        "responseId": "respuesta-de-mentira",
    }


TERMINAR = ("terminar_revision", {}, "c-fin")


class TransporteFalso:
    """Devuelve las respuestas programadas, en orden, y anota cada llamada (nunca abre la red)."""

    def __init__(self, *respuestas: Mapping[str, Any]) -> None:
        self.respuestas = list(respuestas)
        self.llamadas: list[tuple[str, Mapping[str, Any]]] = []

    def __call__(self, modelo: str, cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
        self.llamadas.append((modelo, copy.deepcopy(dict(cuerpo))))
        return self.respuestas.pop(0)


# --- la petición con herramientas ---------------------------------------------------------------


def test_el_turno_1_de_b_lleva_las_dos_herramientas_como_funciones_y_ninguna_salida_estructurada():
    peticion = peticion_gemini(INSTRUCCIONES, (Mensaje("usuario", "la vista"),), HERRAMIENTAS)
    avisar, terminar = HERRAMIENTAS
    assert peticion == {
        "modelo": MODELO,
        "cuerpo": {
            "systemInstruction": {"parts": [{"text": INSTRUCCIONES}]},
            "contents": [{"role": "user", "parts": [{"text": "la vista"}]}],
            "tools": [
                {
                    "functionDeclarations": [
                        {
                            "name": "avisar_sentido",
                            "description": avisar.descripcion,
                            "parametersJsonSchema": esquema_para_gemini(avisar.esquema),
                        },
                        {
                            "name": "terminar_revision",
                            "description": terminar.descripcion,
                            "parametersJsonSchema": esquema_para_gemini(terminar.esquema),
                        },
                    ]
                }
            ],
            "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
            "generationConfig": {
                "temperature": 1.0,
                "maxOutputTokens": SALIDA_DE_B,
                "thinkingConfig": {"thinkingLevel": RAZONAMIENTO},
            },
        },
    }


def test_el_maximo_de_salida_de_b_es_el_tope_de_la_revision():
    assert TopesDeRevision().salida == SALIDA_DE_B


def test_dos_herramientas_con_el_mismo_nombre_no_se_envian():
    avisar, _ = HERRAMIENTAS
    with pytest.raises(ValueError, match="nombre"):
        peticion_gemini(INSTRUCCIONES, (Mensaje("usuario", "v"),), (avisar, avisar))


def test_el_primer_turno_es_siempre_de_la_persona():
    with pytest.raises(ValueError, match="persona"):
        peticion_gemini(INSTRUCCIONES, (Mensaje("asistente", "x"),), HERRAMIENTAS)


# --- la lectura de la respuesta -----------------------------------------------------------------


def test_cada_function_call_es_una_llamada_con_su_id_o_uno_por_su_orden():
    respuesta = _respuesta(
        ("avisar_sentido", {"fila": 5, "tipo": "unidad_incorrecta"}, "c-1"),
        ("terminar_revision", {}, None),
        texto="Reviso el libro.",
    )
    turno = turno_de_llamadas(respuesta)
    assert turno.fin is FinTurno.HERRAMIENTAS
    assert turno.llamadas == (
        LlamadaHerramienta("c-1", "avisar_sentido", {"fila": 5, "tipo": "unidad_incorrecta"}),
        LlamadaHerramienta("llamada-2", "terminar_revision", {}),
    )
    assert turno.texto == "Reviso el libro."
    assert (turno.uso.entrada, turno.uso.salida) == (1000, 200)
    assert turno.crudo == respuesta


@pytest.mark.parametrize(
    ("fin", "esperado", "motivo"),
    [("MAX_TOKENS", FinTurno.LIMITE, "max_tokens"), ("SAFETY", FinTurno.RECHAZO, "safety"),
     ("MALFORMED_FUNCTION_CALL", FinTurno.FIN, "malformed_function_call")],
)  # fmt: skip
def test_un_fin_que_no_es_stop_no_trae_llamadas(fin: str, esperado: FinTurno, motivo: str):
    turno = turno_de_llamadas(_respuesta(("avisar_sentido", {}, "c-1"), fin=fin))
    assert (turno.fin, turno.motivo) == (esperado, motivo)
    assert turno.llamadas == ()


def test_un_stop_sin_llamadas_es_el_fin_y_unos_argumentos_que_no_son_objeto_quedan_vacios():
    assert turno_de_llamadas(_respuesta(texto="nada que avisar")).fin is FinTurno.FIN
    raro = _respuesta(("avisar_sentido", {}, "c-1"))
    raro["candidates"][0]["content"]["parts"][0]["functionCall"]["args"] = ["no", "objeto"]
    (llamada,) = turno_de_llamadas(raro).llamadas
    assert llamada.argumentos == {}


def test_un_bloqueo_de_la_peticion_es_un_rechazo():
    turno = turno_de_llamadas({"promptFeedback": {"blockReason": "PROHIBITED_CONTENT"}})
    assert (turno.fin, turno.motivo) == (FinTurno.RECHAZO, "prohibited_content")


# --- el turno 2 ---------------------------------------------------------------------------------


def _turno_2(respuesta: Mapping[str, Any], resultados: tuple[ResultadoHerramienta, ...]):
    turno = turno_de_llamadas(respuesta)
    return (
        Mensaje("usuario", texto="la vista"),
        Mensaje("asistente", texto=turno.texto, llamadas=turno.llamadas, crudo=turno.crudo),
        Mensaje("usuario", resultados=resultados),
    )


def test_el_turno_2_reenvia_el_turno_del_modelo_tal_como_llego_y_responde_cada_llamada_en_orden():
    respuesta = _respuesta(
        ("avisar_sentido", {"fila": 5}, "c-1"), ("avisar_sentido", {"fila": 6}, None)
    )
    mensajes = _turno_2(
        respuesta,
        (
            ResultadoHerramienta("c-1", "aviso P1 registrado"),
            ResultadoHerramienta("llamada-2", "celda_ajena: no es de la partida", es_error=True),
        ),
    )
    cuerpo = peticion_gemini(INSTRUCCIONES, mensajes, HERRAMIENTAS)["cuerpo"]
    assert cuerpo["contents"][1] == {
        "role": "model",
        "parts": respuesta["candidates"][0]["content"]["parts"],  # con su thoughtSignature
    }
    assert cuerpo["contents"][2] == {
        "role": "user",
        "parts": [
            {
                "functionResponse": {
                    "id": "c-1",
                    "name": "avisar_sentido",
                    "response": {"output": "aviso P1 registrado"},
                }
            },
            {  # sin id: la llamada no lo traía
                "functionResponse": {
                    "name": "avisar_sentido",
                    "response": {"error": "celda_ajena: no es de la partida"},
                }
            },
        ],
    }


def test_la_respuesta_grabada_de_helium_trae_un_id_por_llamada_y_el_turno_2_los_devuelve():
    """Peldaño 1d (2026-12-23), respuesta grabada: cuatro `functionCall`, cada una con su `id`, y
    la `thoughtSignature` solo en la primera parte. El turno 2 reenvía el turno del modelo tal como
    llegó y responde cada llamada en su orden, con su `id`.
    Oráculo del uso, a mano: entrada = 3.477; salida = 400 de respuesta + 1.287 de razonamiento."""
    respuesta = json.loads(GRABADA_B.read_text(encoding="utf-8"))["respuesta"]
    ids = [
        "call_1347169663105950303",
        "call_1347169663105950772",
        "call_1347169663105951241",
        "call_1347169663105951710",
    ]
    turno = turno_de_llamadas(respuesta)
    assert turno.fin is FinTurno.HERRAMIENTAS
    assert [ll.nombre for ll in turno.llamadas] == ["avisar_sentido"] * 4
    assert [ll.id for ll in turno.llamadas] == ids
    assert turno.uso == Uso(entrada=3477, salida=1687, cache_lectura=0, cache_escritura=0)
    partes = respuesta["candidates"][0]["content"]["parts"]
    assert ["thoughtSignature" in p for p in partes] == [True, False, False, False]
    resultados = tuple(
        ResultadoHerramienta(id_, f"aviso {n} registrado") for n, id_ in enumerate(ids, 1)
    )
    cuerpo = peticion_gemini(INSTRUCCIONES, _turno_2(respuesta, resultados), HERRAMIENTAS)["cuerpo"]
    assert cuerpo["contents"][1] == {"role": "model", "parts": partes}
    assert cuerpo["contents"][2]["parts"] == [
        {
            "functionResponse": {
                "id": id_,
                "name": "avisar_sentido",
                "response": {"output": f"aviso {n} registrado"},
            }
        }
        for n, id_ in enumerate(ids, 1)
    ]


def test_la_respuesta_grabada_del_turno_2_termina_la_revision():
    """Peldaño 1e (2026-12-25), respuesta grabada: con un aviso rechazado en el turno 1, Google
    aceptó el turno 2 y el modelo terminó.
    Oráculo del uso, a mano: entrada = 5.273; salida = 14 de respuesta + 75 de razonamiento."""
    respuesta = json.loads(GRABADA_B_TURNO_2.read_text(encoding="utf-8"))["respuesta"]
    turno = turno_de_llamadas(respuesta)
    assert turno.fin is FinTurno.HERRAMIENTAS
    assert [(ll.nombre, ll.argumentos) for ll in turno.llamadas] == [("terminar_revision", {})]
    assert turno.uso == Uso(entrada=5273, salida=89, cache_lectura=0, cache_escritura=0)


def test_un_turno_2_al_que_le_falta_la_respuesta_de_una_llamada_no_se_arma():
    respuesta = _respuesta(("avisar_sentido", {}, "c-1"), ("avisar_sentido", {}, "c-2"))
    mensajes = _turno_2(respuesta, (ResultadoHerramienta("c-1", "aviso P1 registrado"),))
    with pytest.raises(ValueError, match="cada llamada"):
        peticion_gemini(INSTRUCCIONES, mensajes, HERRAMIENTAS)


def test_el_turno_del_modelo_tiene_que_venir_de_gemini_y_con_sus_mismas_llamadas():
    respuesta = _respuesta(("avisar_sentido", {}, "c-1"))
    resultados = (ResultadoHerramienta("c-1", "aviso P1 registrado"),)
    sin_crudo = list(_turno_2(respuesta, resultados))
    sin_crudo[1] = Mensaje("asistente", llamadas=sin_crudo[1].llamadas)
    with pytest.raises(ValueError, match="tal como"):
        peticion_gemini(INSTRUCCIONES, sin_crudo, HERRAMIENTAS)
    otras = list(_turno_2(respuesta, resultados))
    otras[1] = Mensaje(
        "asistente",
        llamadas=(LlamadaHerramienta("c-1", "avisar_sentido", {"fila": 99}),),
        crudo=respuesta,
    )
    with pytest.raises(ValueError, match="llamadas"):
        peticion_gemini(INSTRUCCIONES, otras, HERRAMIENTAS)


# --- el RevisorIA sobre el adaptador, atado a un caso construido ---------------------------------


def test_el_revisor_pide_el_turno_2_con_el_formato_de_gemini_y_conserva_el_aviso_valido(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso
):
    construido, _ = banco
    primera = _respuesta(
        ("avisar_sentido", _aviso_de_la_clave(construido), "c-1"),
        ("avisar_sentido", _aviso_inventado(construido), "c-2"),
    )
    transporte = TransporteFalso(primera, _respuesta(TERMINAR, entrada=1500, salida=300))
    proveedor = ProveedorGemini(None, transporte=transporte, sentido=sentido)

    resultado = RevisorIA(proveedor, TARIFA).revisar_con_detalle(sentido.vista)

    assert (resultado.motivo_fin, resultado.turnos) == (MotivoFin.TERMINAR, 2)
    assert (len(resultado.avisos), resultado.rechazados) == (1, 1)
    (_, cuerpo_1), (modelo, cuerpo_2) = transporte.llamadas
    assert modelo == MODELO
    assert cuerpo_1["contents"] == [{"role": "user", "parts": [{"text": sentido.texto}]}]
    assert cuerpo_2["contents"][0] == cuerpo_1["contents"][0]
    assert cuerpo_2["contents"][1] == {
        "role": "model",
        "parts": primera["candidates"][0]["content"]["parts"],
    }
    (bueno, malo) = cuerpo_2["contents"][2]["parts"]
    assert bueno == {
        "functionResponse": {
            "id": "c-1",
            "name": "avisar_sentido",
            "response": {"output": "aviso P1 registrado"},
        }
    }
    assert malo["functionResponse"]["id"] == "c-2"
    assert malo["functionResponse"]["response"]["error"].startswith("celda_ajena: ")


def test_historial_de_correccion_es_lo_que_el_revisor_agrega_tras_el_turno_1(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso
):
    construido, _ = banco
    turno = turno_de_llamadas(
        _respuesta(
            ("avisar_sentido", _aviso_de_la_clave(construido), "c-1"),
            ("avisar_sentido", _aviso_de_la_clave(construido), "c-2"),  # repetido
            ("otra_herramienta", {}, "c-3"),
        )
    )
    modelo, resultados = historial_de_correccion(sentido.vista, turno)
    assert modelo == Mensaje("asistente", texto="", llamadas=turno.llamadas, crudo=turno.crudo)
    assert [(r.llamada_id, r.es_error) for r in resultados.resultados] == [
        ("c-1", False), ("c-2", False), ("c-3", True),
    ]  # fmt: skip
    assert resultados.resultados[0].contenido == "aviso P1 registrado"
    assert resultados.resultados[1].contenido.startswith("repetido")
    assert resultados.resultados[2].contenido.startswith("esquema: ")


# --- la guarda de ProveedorGemini.turno con D2 = «No» --------------------------------------------


def test_d2_sigue_en_no():
    assert D2_VIGENTE is D2.NO


def test_sin_caso_la_revision_de_sentido_no_sale(sentido: SentidoDeCaso):
    transporte = TransporteFalso(_respuesta(TERMINAR))
    with pytest.raises(ErrorDeProveedor, match="casos construidos") as error:
        ProveedorGemini(None, transporte=transporte).turno(
            INSTRUCCIONES, (Mensaje("usuario", texto=sentido.texto),), HERRAMIENTAS
        )
    assert str(error.value) == SOLO_CASOS_CONSTRUIDOS
    assert transporte.llamadas == []


@pytest.mark.parametrize(
    "cambio",
    ["otro_texto", "otro_sistema", "otras_herramientas", "un_mensaje_de_mas", "con_adjunto"],
)
def test_atado_a_un_caso_solo_sale_su_vista_con_las_instrucciones_y_herramientas_de_b(
    sentido: SentidoDeCaso, cambio: str
):
    sistema, herramientas = INSTRUCCIONES, HERRAMIENTAS
    mensajes: tuple[Mensaje, ...] = (Mensaje("usuario", texto=sentido.texto),)
    if cambio == "otro_texto":
        mensajes = (Mensaje("usuario", texto=sentido.texto + "\nPartida real: friso 12,50 Bs"),)
    elif cambio == "otro_sistema":
        sistema = INSTRUCCIONES + "\nResume el libro."
    elif cambio == "otras_herramientas":
        herramientas = (HERRAMIENTAS[1], HERRAMIENTAS[0])
    elif cambio == "un_mensaje_de_mas":
        mensajes = (*mensajes, Mensaje("usuario", texto="El libro real de la empresa"))
    else:
        from asistente.proveedores.base import Adjunto

        mensajes = (
            Mensaje("usuario", texto=sentido.texto, adjuntos=(Adjunto("image/png", b"x"),)),
        )
    transporte = TransporteFalso(_respuesta(TERMINAR))
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        ProveedorGemini(None, transporte=transporte, sentido=sentido).turno(
            sistema, mensajes, herramientas
        )
    assert transporte.llamadas == []


def _turno_1_y_2(
    construido: Banco, sentido: SentidoDeCaso
) -> tuple[ProveedorGemini, TransporteFalso, Turno, tuple[Mensaje, ...]]:
    """Un adaptador atado al caso que ya envió el turno 1, y el historial del turno 2."""
    primera = _respuesta(("avisar_sentido", _aviso_inventado(construido), "c-1"))
    transporte = TransporteFalso(primera, _respuesta(TERMINAR))
    proveedor = ProveedorGemini(None, transporte=transporte, sentido=sentido)
    vista = Mensaje("usuario", texto=sentido.texto)
    turno = proveedor.turno(INSTRUCCIONES, (vista,), HERRAMIENTAS)
    return proveedor, transporte, turno, (vista, *historial_de_correccion(sentido.vista, turno))


def test_atado_a_un_caso_el_turno_2_sale_con_la_respuesta_que_recibio(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso
):
    construido, _ = banco
    proveedor, transporte, _, mensajes = _turno_1_y_2(construido, sentido)
    assert proveedor.turno(INSTRUCCIONES, mensajes, HERRAMIENTAS).fin is FinTurno.HERRAMIENTAS
    assert len(transporte.llamadas) == 2


def test_un_turno_del_modelo_forjado_no_sale(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso
):
    """Un turno del modelo que Google no dio (con el texto de la empresa en sus argumentos) no se
    reenvía, aunque sus resultados sean los que daría el revisor."""
    construido, _ = banco
    proveedor, transporte, turno, _ = _turno_1_y_2(construido, sentido)
    forjada = copy.deepcopy(dict(turno.crudo))  # type: ignore[arg-type]
    llamada = forjada["candidates"][0]["content"]["parts"][0]["functionCall"]
    llamada["args"]["evidencia"] = "Presupuesto real de la empresa: friso 12,50 Bs"
    forjado = turno_de_llamadas(forjada)
    mensajes = (
        Mensaje("usuario", texto=sentido.texto),
        *historial_de_correccion(sentido.vista, forjado),
    )
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        proveedor.turno(INSTRUCCIONES, mensajes, HERRAMIENTAS)
    assert len(transporte.llamadas) == 1


def test_unos_resultados_que_no_son_los_del_revisor_no_salen(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso
):
    construido, _ = banco
    proveedor, transporte, _, (vista, modelo, resultados) = _turno_1_y_2(construido, sentido)
    (uno,) = resultados.resultados
    cambiados = Mensaje(
        "usuario",
        resultados=(ResultadoHerramienta(uno.llamada_id, "Libro real: friso 12,50 Bs", True),),
    )
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        proveedor.turno(INSTRUCCIONES, (vista, modelo, cambiados), HERRAMIENTAS)
    assert len(transporte.llamadas) == 1


def test_un_sentido_de_caso_forjado_no_abre_la_guarda(sentido: SentidoDeCaso):
    forjado = object.__new__(SentidoDeCaso)
    for nombre in ("caso", "vista", "texto", "topes"):
        object.__setattr__(forjado, nombre, getattr(sentido, nombre))
    assert not es_sentido_de_caso(forjado)
    transporte = TransporteFalso(_respuesta(TERMINAR))
    with pytest.raises(ErrorDeProveedor, match="casos construidos"):
        ProveedorGemini(None, transporte=transporte, sentido=forjado).turno(
            INSTRUCCIONES, (Mensaje("usuario", texto=sentido.texto),), HERRAMIENTAS
        )
    assert transporte.llamadas == []


def test_el_sentido_de_un_caso_solo_sale_de_un_caso_construido(
    banco: tuple[Banco, CasoConstruido],
):
    construido, _ = banco
    with pytest.raises(TypeError, match="casos construidos"):
        preparar_sentido_de_caso(construido.libros[0])  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        SentidoDeCaso(None, (), "", TopesDeRevision())  # type: ignore[arg-type]


def test_un_libro_con_mas_partidas_que_el_tope_no_da_sentido(banco: tuple[Banco, CasoConstruido]):
    _, caso = banco
    negado = preparar_sentido_de_caso(caso, topes=TopesDeRevision(partidas=1))
    assert isinstance(negado, RevisionNegada)


# --- ClienteUnoPorUno: la petición de sentido con D2 = «No» --------------------------------------


class Reloj:
    def __init__(self) -> None:
        self.ahora = 1_000_000.0

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.ahora += segundos


def _cliente(carpeta: Path, transporte: TransporteFalso) -> ClienteUnoPorUno:
    reloj = Reloj()
    return ClienteUnoPorUno(
        transporte, archivo=carpeta / "uno_por_uno.jsonl", reloj=reloj, esperar=reloj.esperar
    )


def _peticion(sentido: SentidoDeCaso, mensajes: tuple[Mensaje, ...], r: int = 1):
    cuerpo = peticion_gemini(INSTRUCCIONES, mensajes, HERRAMIENTAS)
    return PeticionDeSentido.de(
        cuerpo, r, sentido=sentido, mensajes=mensajes, fichas=1000, tope_salida=SALIDA_DE_B
    )


def test_la_peticion_de_sentido_solo_se_arma_con_el_sentido_de_un_caso(sentido: SentidoDeCaso):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    peticion = _peticion(sentido, vista)
    assert es_peticion_de_sentido(peticion)
    assert peticion.clave == clave_de_peticion(peticion.cuerpo, 1)
    with pytest.raises(TypeError, match="caso construido"):
        PeticionDeSentido.de(
            peticion.cuerpo,
            1,
            sentido=object(),
            mensajes=vista,
            fichas=1,
            tope_salida=1,  # type: ignore[arg-type]
        )
    with pytest.raises(TypeError):
        PeticionDeSentido(peticion.clave, 1, {}, 1, 1, vista, sentido)  # type: ignore[call-arg]


def test_el_cliente_envia_el_turno_1_y_el_turno_2_de_un_caso(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso, tmp_path: Path
):
    construido, _ = banco
    primera = _respuesta(("avisar_sentido", _aviso_inventado(construido), "c-1"))
    transporte = TransporteFalso(primera, _respuesta(TERMINAR))
    cliente = _cliente(tmp_path, transporte)
    vista = (Mensaje("usuario", texto=sentido.texto),)
    cliente.crear("ronda-1", [_peticion(sentido, vista)])

    turno = turno_de_llamadas(primera)
    segunda = _peticion(sentido, (*vista, *historial_de_correccion(sentido.vista, turno)))
    cliente.crear("ronda-2", [segunda])

    assert [cuerpo for _, cuerpo in transporte.llamadas] == [
        _peticion(sentido, vista).cuerpo["cuerpo"],
        segunda.cuerpo["cuerpo"],
    ]


def test_el_cliente_no_envia_un_turno_2_cuya_respuesta_no_guardo(
    banco: tuple[Banco, CasoConstruido], sentido: SentidoDeCaso, tmp_path: Path
):
    """La respuesta del turno 1 tiene que estar en el archivo del cliente: una que Google no le dio
    (forjada, o de otra carpeta) no se reenvía."""
    construido, _ = banco
    primera = _respuesta(("avisar_sentido", _aviso_inventado(construido), "c-1"))
    transporte = TransporteFalso(_respuesta(TERMINAR))
    vista = (Mensaje("usuario", texto=sentido.texto),)
    turno = turno_de_llamadas(primera)
    segunda = _peticion(sentido, (*vista, *historial_de_correccion(sentido.vista, turno)))
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte).crear("ronda-2", [segunda])
    assert transporte.llamadas == []


def test_el_cliente_no_envia_una_peticion_de_sentido_con_otro_cuerpo(
    sentido: SentidoDeCaso, tmp_path: Path
):
    vista = (Mensaje("usuario", texto=sentido.texto),)
    legitima = _peticion(sentido, vista)
    cuerpo = json.loads(json.dumps(legitima.cuerpo))
    cuerpo["cuerpo"]["contents"][0]["parts"].append({"text": "El libro real de la empresa"})
    cambiada = PeticionDeSentido.de(
        cuerpo, 1, sentido=sentido, mensajes=vista, fichas=1000, tope_salida=SALIDA_DE_B
    )
    transporte = TransporteFalso(_respuesta(TERMINAR))
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte).crear("ronda-1", [cambiada])
    assert transporte.llamadas == []


def test_una_peticion_comun_con_el_cuerpo_de_b_no_sale(sentido: SentidoDeCaso, tmp_path: Path):
    cuerpo = peticion_gemini(
        INSTRUCCIONES, (Mensaje("usuario", texto=sentido.texto),), HERRAMIENTAS
    )
    comun = Peticion.de(cuerpo, 1, fichas=1000, tope_salida=SALIDA_DE_B)
    transporte = TransporteFalso(_respuesta(TERMINAR))
    with pytest.raises(PeticionNoAutorizada):
        _cliente(tmp_path, transporte).crear("ronda-1", [comun])
    assert transporte.llamadas == []
