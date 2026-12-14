"""La vista de cada partida de un libro leído (especificación de B, §3.2): lo que recibe el revisor
de sentido, sin precios, cada dato con su celda `HOJA!REF`.

Una sola traducción del libro a la vista: la usan el servicio de B y el banco de desarrollo
(`scripts/medicion_ia/banco_sentido.py`). El libro se lee antes con el único lector
(`adapters.hoja_empresa.lector.leer_libro`). La `Portada` y los `ParametrosLibro` nunca entran, y
el `precio` de cada línea del APU no se copia (`Componente` no tiene ese campo).
"""

from __future__ import annotations

from adapters.hoja_empresa.modelo import LibroLeido, Rotulo
from adapters.hoja_empresa.perfil import cargar_perfil
from asistente.sentido.contrato import Componente, PartidaVista

__all__ = ["vista_de_libro"]


def vista_de_libro(leido: LibroLeido) -> tuple[PartidaVista, ...]:
    """La vista de cada partida del PRESUPUESTO de `leido`, en su orden (sin precios)."""
    perfil = cargar_perfil(leido.perfil)
    hoja_p = perfil.hoja("PRESUPUESTO")
    col = perfil.columnas_presupuesto
    vista = []
    for p in leido.partidas:
        apu = leido.apu(p.hoja_apu) if p.hoja_apu else None
        celdas = {
            "descripcion": f"{hoja_p}!{col['descripcion']}{p.fila}",
            "unidad": f"{hoja_p}!{col['unidad']}{p.fila}",
        }
        if apu is not None:
            celdas["rendimiento"] = str(apu.rotulos[Rotulo.REND])
        vista.append(
            PartidaVista(
                fila=p.fila,
                descripcion=p.descripcion,
                unidad=p.unidad,
                hoja=None if apu is None else apu.hoja,
                rendimiento=None if apu is None else apu.rendimiento,
                componentes=()
                if apu is None
                else tuple(
                    Componente(
                        ln.codigo, ln.descripcion, ln.unidad, ln.cantidad, str(ln.celda_cantidad)
                    )
                    for ln in apu.lineas
                ),
                celdas=celdas,
            )
        )
    return tuple(vista)
