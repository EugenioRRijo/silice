"""La entrada pública de las reglas del libro: el catálogo `REGLAS_LIBRO` (L1-L9) y
`reglas_del_libro`, que las aplica en orden de regla.
"""

from __future__ import annotations

from adapters.hoja_empresa import reglas_calculo as calc
from adapters.hoja_empresa.modelo import LibroLeido
from adapters.hoja_empresa.perfil import Perfil, cargar_perfil
from adapters.hoja_empresa.reglas.l1 import _l1
from adapters.hoja_empresa.reglas.l2 import _l2
from adapters.hoja_empresa.reglas.l3 import _l3
from adapters.hoja_empresa.reglas.l5 import _l5
from adapters.hoja_empresa.reglas.l6 import _l6
from adapters.hoja_empresa.reglas.l7 import _l7
from adapters.hoja_empresa.reglas.l8 import _l8
from adapters.hoja_empresa.reglas.l9 import _l9
from adapters.hoja_empresa.reglas_contexto import _Contexto
from core.contracts.verificacion import Hallazgo

REGLAS_LIBRO: tuple[tuple[str, str], ...] = (
    ("L1", "Referencia desalineada"),
    ("L2", "Enlace partida ↔ APU roto"),
    ("L3", "Valor guardado ≠ fórmula"),
    ("L4", "Componente fuera del total"),
    ("L5", "Referencia rota o externa"),
    ("L6", "Parámetro global sobrescrito"),
    ("L7", "Dato dentro de fórmula"),
    ("L8", "Número de partida duplicado"),
    ("L9", "Cuadre interno"),
)


# --- Entrada pública ------------------------------------------------------------------------------


def reglas_del_libro(libro: LibroLeido, perfil: Perfil | None = None) -> list[Hallazgo]:
    """Aplica L1-L9 al libro y devuelve los hallazgos en orden de regla; dentro de una regla, cada
    revisión va completa y en orden de celda (L1 de `reglas.py` y después la del BUSCARV).

    `perfil` es la plantilla con que se leyó el libro (por defecto `libro.perfil`). Las reglas no
    modifican el libro ni lanzan por una rareza: lo que no se puede juzgar se omite (ver los
    límites declarados en la cabecera del módulo).
    """
    ctx = _Contexto(libro, perfil or cargar_perfil(libro.perfil))
    reglas = (_l1, calc.l1_buscarv, _l2, _l3, calc.l4, _l5, calc.l5_celdas_con_error)
    hallazgos: list[Hallazgo] = []
    for regla in (*reglas, _l6, _l7, _l8, _l9):
        hallazgos.extend(regla(ctx))
    return hallazgos
