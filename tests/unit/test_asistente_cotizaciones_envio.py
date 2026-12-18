"""La preparación del envío de una cotización (capacidad A, §3.10, RNF-33; tarea T6).

Se comprueba **qué recibe** el proveedor guionado (`recibidos`), sin abrir la red. Los nombres son
de casos construidos: ninguno es de una empresa, una obra ni una persona real.

La tabla de D2 (§3.10), escrita a mano:

| D2         | Texto a la nube | Imagen a la nube | Al equipo (local) |
|------------|-----------------|------------------|-------------------|
| Sí         | sí              | sí               | todo              |
| Solo texto | sí              | no               | todo              |
| No         | no              | no               | todo              |

El valor de fábrica es «No» (decisión de Eugenio del 2026-12-12: «No, hasta tener facturación»).
"""

from __future__ import annotations

import inspect

import pytest

from asistente.cotizaciones import envio
from asistente.cotizaciones.envio import (
    D2,
    D2_VIGENTE,
    EnvioNegado,
    MotivoDeNoEnvio,
    NombresConocidos,
    _preparar_envio,
    preparar_envio,
)
from asistente.proveedores.base import Adjunto, FinTurno, Mensaje, Turno, Uso
from asistente.proveedores.guionado import ProveedorGuionado

EMPRESA = "Constructora Ficticia del Llano, C.A."
OBRA = "Galpón Modelo Siete"
USUARIO = "Ana Pérez"
NOMBRES = NombresConocidos(empresa=(EMPRESA,), obras=(OBRA,), usuarios=(USUARIO,))

COTIZACION = (
    "COTIZACIÓN N.º 41 para CONSTRUCTORA FICTICIA DEL LLANO, C.A.\n"
    "Obra: Galpón  Mode\u200blo Siete\n"
    "Atención: ana perez\n"
    "Cemento gris tipo I, saco de 42,5 kg: Bs 1.250,00 c/u\n"
)
PNG = Adjunto("image/png", b"\x89PNG\r\n\x1a\n")


def _proveedor(*, nube: bool, admite_adjuntos: bool = True) -> ProveedorGuionado:
    return ProveedorGuionado(
        [Turno("", (), FinTurno.FIN, Uso())],
        envia_fuera_del_equipo=nube,
        admite_adjuntos=admite_adjuntos,
    )


def _enviar(proveedor: ProveedorGuionado, mensaje: Mensaje) -> str:
    """Manda el mensaje al guionado y devuelve todo el texto que recibió."""
    proveedor.turno("sistema", [mensaje], [])
    return "\n".join(m.texto for _, mensajes, _ in proveedor.recibidos for m in mensajes)


def test_d2_de_fabrica_es_no():
    assert D2_VIGENTE is D2.NO


def test_el_nombre_sembrado_de_la_empresa_no_llega_al_proveedor():
    proveedor = _proveedor(nube=False)
    mensaje = _preparar_envio(COTIZACION, (), proveedor, NOMBRES, d2=D2.NO)
    assert isinstance(mensaje, Mensaje)
    recibido = _enviar(proveedor, mensaje).casefold()
    for nombre in ("constructora ficticia", "galpón", "modelo", "siete", "ana", "perez", "pérez"):
        assert nombre not in recibido
    assert "<empresa>" in recibido and "<obra>" in recibido and "<usuario>" in recibido
    assert "cemento gris tipo i, saco de 42,5 kg: bs 1.250,00 c/u" in recibido


def test_un_nombre_solo_se_reemplaza_como_palabra_entera():
    nombres = NombresConocidos(usuarios=("Ana",))
    mensaje = preparar_envio("Banana y Anaconda; firma: ANA.", (), _proveedor(nube=False), nombres)
    assert isinstance(mensaje, Mensaje)
    assert mensaje.texto == "Banana y Anaconda; firma: <usuario>."


def test_el_nombre_mas_largo_gana_y_los_vacios_no_reemplazan_nada():
    nombres = NombresConocidos(empresa=("Ficticia", "Ficticia del Llano"), obras=("", "  "))
    mensaje = preparar_envio(
        "De Ficticia del Llano y de Ficticia.", (), _proveedor(nube=False), nombres
    )
    assert isinstance(mensaje, Mensaje)
    assert mensaje.texto == "De <empresa> y de <empresa>."


@pytest.mark.parametrize(
    "texto",
    ["clave sk-ant-api03-abc", "-----BEGIN PRIVATE KEY-----", "sk-\u200bant-x", "sk\u2010ant-x"],
)
def test_un_secreto_no_se_envia(texto):
    proveedor = _proveedor(nube=False)
    negado = _preparar_envio(f"Cemento Bs 10,00\n{texto}", (), proveedor, NOMBRES, d2=D2.SI)
    assert isinstance(negado, EnvioNegado)
    assert negado.motivo is MotivoDeNoEnvio.SECRETO
    assert "sk-" not in negado.mensaje and "BEGIN" not in negado.mensaje
    assert proveedor.recibidos == []


TABLA_D2 = [
    # (d2, envía fuera del equipo, con imagen, ¿sale?)
    (D2.SI, True, False, True),
    (D2.SI, True, True, True),
    (D2.SOLO_TEXTO, True, False, True),
    (D2.SOLO_TEXTO, True, True, False),
    (D2.NO, True, False, False),
    (D2.NO, True, True, False),
    (D2.SI, False, True, True),
    (D2.SOLO_TEXTO, False, True, True),
    (D2.NO, False, False, True),
    (D2.NO, False, True, True),
]


@pytest.mark.parametrize(("d2", "nube", "con_imagen", "sale"), TABLA_D2)
def test_la_tabla_de_d2(d2, nube, con_imagen, sale):
    proveedor = _proveedor(nube=nube)
    adjuntos = (PNG,) if con_imagen else ()
    resultado = _preparar_envio(COTIZACION, adjuntos, proveedor, NOMBRES, d2=d2)
    if sale:
        assert isinstance(resultado, Mensaje)
        assert resultado.rol == "usuario" and resultado.adjuntos == adjuntos
    else:
        assert isinstance(resultado, EnvioNegado)
        assert resultado.motivo is MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO


def test_con_d2_solo_texto_una_imagen_no_va_a_la_nube():
    proveedor = _proveedor(nube=True)
    negado = _preparar_envio(COTIZACION, (PNG,), proveedor, NOMBRES, d2=D2.SOLO_TEXTO)
    assert isinstance(negado, EnvioNegado)
    assert negado.motivo is MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO
    assert proveedor.recibidos == []


def test_con_el_valor_de_fabrica_ni_el_texto_sale_a_la_nube():
    negado = preparar_envio(COTIZACION, (), _proveedor(nube=True), NOMBRES)
    assert isinstance(negado, EnvioNegado)
    assert negado.motivo is MotivoDeNoEnvio.DESTINO_NO_AUTORIZADO


def test_con_el_valor_de_fabrica_todo_va_al_equipo():
    proveedor = _proveedor(nube=False)
    mensaje = preparar_envio(COTIZACION, (PNG,), proveedor, NOMBRES)
    assert isinstance(mensaje, Mensaje) and mensaje.adjuntos == (PNG,)
    _enviar(proveedor, mensaje)
    assert proveedor.recibidos[0][1][0].adjuntos == (PNG,)


def test_un_adjunto_no_va_a_un_proveedor_que_no_los_admite():
    proveedor = _proveedor(nube=False, admite_adjuntos=False)
    negado = _preparar_envio(COTIZACION, (PNG,), proveedor, NOMBRES, d2=D2.SI)
    assert isinstance(negado, EnvioNegado)
    assert negado.motivo is MotivoDeNoEnvio.PROVEEDOR_SIN_ADJUNTOS


def test_la_funcion_publica_no_deja_elegir_d2():
    """H1 de la revision de seguridad de T6: la defensa no depende del llamador."""
    assert "d2" not in inspect.signature(preparar_envio).parameters
    with pytest.raises(TypeError):
        preparar_envio(COTIZACION, (), _proveedor(nube=True), NOMBRES, d2=D2.SI)  # type: ignore[call-arg]


def test_la_funcion_publica_lee_d2_vigente_al_llamarla(monkeypatch):
    monkeypatch.setattr(envio, "D2_VIGENTE", D2.SOLO_TEXTO)
    assert isinstance(preparar_envio(COTIZACION, (), _proveedor(nube=True), NOMBRES), Mensaje)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Atención: Ana Pe\u0301rez", "Atención: <usuario>"),
        ("Constructora Ficticia del Llano, C.A. (Galpo\u0301n Modelo Siete)", "<empresa> (<obra>)"),
    ],
)
def test_un_nombre_con_la_tilde_descompuesta_tambien_se_reemplaza(texto, esperado):
    """H2: el texto con la tilde aparte (NFD) se pasa a NFC antes de reemplazar."""
    mensaje = preparar_envio(texto, (), _proveedor(nube=False), NOMBRES)
    assert isinstance(mensaje, Mensaje)
    assert mensaje.texto == esperado


def test_un_nombre_guardado_con_la_tilde_descompuesta_reemplaza_al_texto_compuesto():
    nombres = NombresConocidos(usuarios=("Ana Pe\u0301rez",))
    mensaje = preparar_envio("Atención: Ana Pérez", (), _proveedor(nube=False), nombres)
    assert isinstance(mensaje, Mensaje)
    assert mensaje.texto == "Atención: <usuario>"


#: Claves INVENTADAS, armadas por partes: ninguna es real.
_GOOGLE = "AIza" + "PRUEBAinventada_" + "0" * 15 + "9876"
_GOOGLE_AQ = "AQ." + "Ab8PRUEBAinventada" + "x" * 30


@pytest.mark.parametrize(
    "texto",
    [
        _GOOGLE,
        _GOOGLE_AQ,
        "x-goog-api-key: valorinventado",
        "sk-ant-\napi03-inventada",
        "sk - ant - api03-inventada",
    ],
)
def test_una_clave_de_google_o_partida_por_blancos_no_se_envia(texto):
    """H3: `contiene_secreto` usa la tabla única de `seguridad/formatos_de_clave.py`."""
    negado = preparar_envio(f"Cemento Bs 10,00\n{texto}", (), _proveedor(nube=False), NOMBRES)
    assert isinstance(negado, EnvioNegado) and negado.motivo is MotivoDeNoEnvio.SECRETO
