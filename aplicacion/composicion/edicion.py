"""Editar una partida existente (UC-11): las tablas de texto desde una composición y el motivo
para no reemplazarla.
"""

from __future__ import annotations

from decimal import Decimal

from aplicacion.cifras import texto_de_cifra
from core.contracts.apu import ComposicionAPU
from core.contracts.unidades import unidades_equivalentes

# --- Editar una partida existente (UC-11): precarga y guarda antes de reemplazar -----------------
#
# Auditoria del PR #7: la pantalla arrancaba siempre con las tres tablas vacias (el paso 1 de UC-11,
# "el sistema precarga sus tres tablas de insumos", no estaba implementado) y guardar sobre una
# partida existente llamaba a `Catalogo.reemplazar_composicion` con lo que hubiera en pantalla, que
# borra las lineas sin impedir una composicion de cero lineas y no actualiza ni la descripcion ni
# la unidad de la partida. Las dos decisiones viven aqui, puras; `ui/paginas/componer.py` solo
# pinta y llama. `core/` no se toca (NORMAS.md §9).


def _decimal_como_texto(valor: Decimal) -> str:
    """El `Decimal` tal como lo teclea una persona (`aplicacion.cifras.texto_de_cifra`): coma
    decimal y punto de miles, notación fija, sin exponente ni perder escala. Vuelve a leerse igual
    con `cifra_escrita`, así que precargar y guardar sin tocar nada no cambia ninguna cifra."""
    return texto_de_cifra(valor)


def filas_desde_composicion(
    composicion: ComposicionAPU,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Las tres tablas de texto de la pantalla a partir de una composicion (UC-11, paso 1).

    Es la inversa de `composicion_desde_tablas`: mismas claves por fila (materiales `descripcion`,
    `unidad`, `cantidad`, `precio`; equipos `descripcion`, `cantidad`, `precio`, `depreciacion`;
    mano de obra `descripcion`, `cantidad`, `sueldo`, `modalidad`), todo como texto, de modo que
    volver a leerlas reproduce la misma composicion.
    """
    materiales = [
        {
            "descripcion": linea.descripcion,
            "unidad": linea.unidad,
            "cantidad": _decimal_como_texto(linea.cantidad),
            "precio": _decimal_como_texto(linea.precio),
        }
        for linea in composicion.materiales
    ]
    equipos = [
        {
            "descripcion": linea.descripcion,
            "cantidad": _decimal_como_texto(linea.cantidad),
            "precio": _decimal_como_texto(linea.precio),
            "depreciacion": _decimal_como_texto(linea.depreciacion),
        }
        for linea in composicion.equipos
    ]
    mano_obra = [
        {
            "descripcion": linea.descripcion,
            "cantidad": _decimal_como_texto(linea.cantidad),
            "sueldo": _decimal_como_texto(linea.sueldo),
            "modalidad": linea.modalidad.value,
        }
        for linea in composicion.mano_obra
    ]
    return materiales, equipos, mano_obra


def motivo_para_no_reemplazar(
    descripcion_registrada: str,
    unidad_registrada: str,
    composicion: ComposicionAPU,
) -> str | None:
    """Por que no se debe reemplazar la composicion de una partida existente, o `None` si se puede.

    Se evalua antes de `Catalogo.reemplazar_composicion` (UC-11) con la descripcion y la unidad que
    la partida tiene en el catalogo:

    - una composicion sin ninguna linea en las tres tablas no reemplaza nada: borraria el desglose
      de la partida (el defecto reproducido con `DEMO-01-INST`, 3/2/2 -> 0/0/0);
    - la cabecera de una partida existente no se edita por esta via: `reemplazar_composicion` solo
      sustituye lineas y rendimiento, asi que una unidad o una descripcion distintas se
      descartarian en silencio. Las unidades se comparan con `unidades_equivalentes` (`m³` es
      `m3`), no por igualdad de texto; la descripcion, sin los espacios de borde.
    """
    codigo = composicion.codigo_partida
    if not (composicion.materiales or composicion.equipos or composicion.mano_obra):
        return (
            f"la partida {codigo} ya existe y la composición no tiene ninguna línea de insumo: "
            "guardarla borraría su desglose. Declare al menos una línea en materiales, equipos "
            "o mano de obra."
        )
    if not unidades_equivalentes(composicion.unidad, unidad_registrada):
        return (
            f"la partida {codigo} ya existe con la unidad {unidad_registrada!r} y la cabecera dice "
            f"{composicion.unidad!r}: la cabecera de una partida existente no se edita desde esta "
            "pantalla. Escriba la unidad registrada o use otro código para una partida nueva."
        )
    if composicion.descripcion.strip() != descripcion_registrada.strip():
        return (
            f"la partida {codigo} ya existe con la descripción {descripcion_registrada!r} y la "
            f"cabecera dice {composicion.descripcion!r}: la cabecera de una partida existente no "
            "se edita desde esta pantalla. Escriba la descripción registrada o use otro código "
            "para una partida nueva."
        )
    return None
