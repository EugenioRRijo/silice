"""Los proveedores que la instalacion tiene disponibles, y por que no el otro (S4 §3.1 9a, 9b).

Nunca cambia de proveedor en silencio (RS4-5): ofrece los que estan disponibles y dice por que no
lo esta cada uno de los demas. El modo local con un anfitrion que no resuelve a bucle local se
trata como nube (`envia_fuera_del_equipo`) y la pantalla lo avisa.
"""

from __future__ import annotations

from typing import Any, cast

from asistente.clave import ClaveDeIA
from asistente.configuracion import PROVEEDORES, ConfiguracionIA
from asistente.cotizaciones.envio import puede_leer_cotizaciones
from asistente.proveedores.base import ProveedorIA
from asistente.proveedores.claude import ProveedorClaude
from asistente.proveedores.gemini import ProveedorGemini
from asistente.proveedores.ollama_local import ProveedorOllama
from asistente.registro import CapacidadIA

Oferta = tuple[ProveedorIA | None, str]
APAGADO = "El asistente esta apagado: lo activa el administrador de la instalacion."
SIN_MODELO_LOCAL = "No hay un modelo local configurado."
#: Por que no se ofrece un proveedor para leer cotizaciones con D2 = «No» (RNF-33).
NO_AUTORIZADO = (
    "La empresa no autorizo que sus cotizaciones salgan del equipo (D2 = «No»): "
    "solo se ofrece el modelo local."
)


def proveedores(
    configuracion: ConfiguracionIA,
    clave: ClaveDeIA | None,
    version_minima_ollama: tuple[int, ...],
    *,
    capacidad: CapacidadIA,
    **ollama: Any,
) -> dict[str, Oferta]:
    """`{nombre: (proveedor, "")}` si esta disponible, `{nombre: (None, motivo)}` si no.

    El asistente apagado no ofrece ninguno. Para leer cotizaciones, un proveedor que D2 no autoriza
    (hoy, todo el que envia fuera del equipo) no se ofrece: RNF-33 y la §3.10 de la capacidad A.
    La capacidad es obligatoria para que la defensa no dependa de quien llama.
    """
    if not configuracion.activo:
        return {n: (None, APAGADO) for n in PROVEEDORES}
    ofertas: dict[str, Oferta] = {}
    claude = ProveedorClaude(
        clave.vigente if clave is not None else None, modelo=configuracion.modelo_claude
    )
    ofertas["claude"] = _oferta(claude, capacidad)
    if configuracion.modelo_local:
        local = ProveedorOllama(
            configuracion.modelo_local,
            anfitrion=configuracion.anfitrion_ollama,
            version_minima=version_minima_ollama,
            **ollama,
        )
        # `ProveedorIA` (congelado) declara `envia_fuera_del_equipo` como variable y Ollama lo da
        # como propiedad de solo lectura; se corrige en el protocolo al descongelar el experimento.
        ofertas["ollama"] = _oferta(cast(ProveedorIA, local), capacidad)
    else:
        ofertas["ollama"] = (None, SIN_MODELO_LOCAL)
    # La clave de la instalación es la de Claude: a Gemini nunca se le da (T12). Con D2 = «No» no se
    # ofrece para ninguna capacidad; cuando D2 cambie, hace falta guardar una clave por proveedor.
    ofertas["gemini"] = _oferta(ProveedorGemini(None), capacidad)
    return ofertas


def _oferta(proveedor: ProveedorIA, capacidad: CapacidadIA) -> Oferta:
    if capacidad is CapacidadIA.COTIZACIONES and not puede_leer_cotizaciones(proveedor):
        return (None, NO_AUTORIZADO)
    disponibilidad = proveedor.disponible()
    return (proveedor, "") if disponibilidad.disponible else (None, disponibilidad.motivo)
