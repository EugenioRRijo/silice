"""Los textos que la API y la pantalla Componer muestran tal cual: en llano, con tildes y sin
códigos del expediente.
"""

from __future__ import annotations

# --- Componer por la API y por la página (ola 3 de la migración, S2-B; RB-2 a RB-5) -------------
#
# Lo que `ui/paginas/componer.py` decidía en `render()` y la API necesita sin Streamlit: guardar
# (RB-3, movido de `ui/elaboracion.py`), evaluar en vivo con las advertencias de las ayudas, la
# precarga de UC-11, las similares con su composición y las sugerencias de la referencia. Los
# mensajes son los de la página clásica, letra por letra (paridad, plan de la sesión 2b §3).
# Ninguna función confirma: el `commit` es de quien llama, y solo con resultado.

#: La bienvenida del formulario en blanco (la de `ui/paginas/componer.py`, con tildes).
MENSAJE_FORMULARIO_VACIO = (
    "Comience por la cabecera (código y descripción) y declare al menos un insumo "
    "en alguna de las tres tablas de abajo, o búsquelo en la referencia MaPreX: el "
    "desglose se calcula aquí automáticamente, sin necesidad de guardar."
)


# Los textos que siguen llegan tal cual a la pantalla Componer: en llano, con tildes y sin códigos
# del expediente (prueba en vivo del 2026-10-25). La trazabilidad va en estos comentarios.
#: RF-33: la página deshabilita el botón de guardar sin condiciones; la API lo dice con esto.
MENSAJE_CONDICIONES_OBLIGATORIAS = (
    "Las condiciones del rendimiento son obligatorias para guardar: Sílice no guarda una "
    "composición sin decir en qué condiciones se obtuvo su rendimiento."
)


#: UC-07, flujo 3a: sin PU anterior no hay base para la estimación por reglas.
MENSAJE_PARTIDA_NUEVA = (
    "Partida nueva: todavía no tiene un precio unitario anterior, así que no se puede "
    "contrastar con la estimación por reglas."
)


#: UC-06, flujo 4a: la justificación se liga al rendimiento nuevo; sin él, no se registra.
MENSAJE_SIN_RENDIMIENTO_NUEVO = (
    "El guardado no registró un rendimiento nuevo (el valor y las condiciones son los del "
    "último estimado), así que la justificación no se registró: quedaría ligada a otro "
    "rendimiento."
)


#: UC-06, flujo 4a, y RF-27: la advertencia informa, no bloquea.
MENSAJE_SIN_JUSTIFICACION = (
    "El rendimiento se guardó con la advertencia y sin justificación: la advertencia "
    "informa, no impide guardar."
)
