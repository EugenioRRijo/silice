"""Funciones puras de composición de un APU a mano (Sesión P2.1, UC-10 y UC-11).

La lógica de convertir las tres tablas de la pantalla Componer (`frontend-desktop/`, por la ruta
`api/rutas/composicion.py`) en un `ComposicionAPU` del contrato vive aquí, fuera de la interfaz,
para que se pueda probar sin pintar (spec de diseño §4,
`2026-09-16-prototipo-composicion-apu-design.md`).

Las filas son diccionarios de texto (las claves que produce cada tabla de la pantalla), nunca
`Decimal` ni objetos del contrato: el usuario escribe texto y esta capa es la única que decide qué
significa "vacío" y qué mensaje de error señala la fila y el campo culpables.

Depende de `core.costing` solo para `desglose` (`calcular_apu` es una función pura). Desde la ola 3
de la migración (S2-B, RB-3) la persistencia de una composición (`guardar_composicion`) y lo que la
API comparte para componer (`evaluar_composicion`, `precarga_de_partida`,
`similares_con_composicion`, `sugerencias_de_referencia`, `guardar_desde_tablas`) también viven
aquí: escriben filas, nunca confirman (el `commit` es de quien llama).

Hasta el 2026-12-06 era un solo archivo de 1.469 líneas (`aplicacion/composicion.py`). Se partió
en este paquete, un módulo por responsabilidad, moviendo cada definición tal cual:

| Módulo | Qué hace |
|---|---|
| `tablas` | de las tres tablas de texto a la `ComposicionAPU`: `composicion_desde_tablas`, `texto_de_celda`, `decimal_desde_texto`, `desglose` |
| `edicion` | editar una partida existente (UC-11): `filas_desde_composicion`, `motivo_para_no_reemplazar` |
| `referencia` | la referencia MaPreX: `buscar_referencia` y la fila que completa cada tabla |
| `ayudas` | las cuatro ayudas de `ml/` (spec §3.7), que sugieren y nunca deciden |
| `mensajes` | los textos que la pantalla muestra tal cual |
| `evaluacion` | el desglose en vivo con sus advertencias: `evaluar_composicion` |
| `guardado` | `guardar_composicion` y `guardar_desde_tablas` |
| `precarga` | la precarga de UC-11, las similares con su composición y las sugerencias de la referencia |
| `prevision` | `prever_guardado`: la lista de hoy y las variantes, sin dejar nada escrito |

Este `__init__` reexporta (con `__all__`) los mismos nombres públicos que tenía el archivo, así que
`from aplicacion.composicion import X` y `composicion.X` siguen igual. Los módulos se importan entre
sí por su ruta completa (`aplicacion.composicion.tablas`), nunca por este paquete.

Para las pruebas: un `monkeypatch` va al módulo donde se **busca** el nombre al llamarlo (DS-39).
`buscar_referencia` busca `_RAIZ_REPOSITORIO` en `aplicacion.composicion.referencia`;
`similares_con_composicion` busca `_importar_normalizacion` en `aplicacion.composicion.precarga`, y
`evaluar_composicion` busca `_importar_anomalia` y `_importar_prediccion` en
`aplicacion.composicion.evaluacion`: parchearlos en este paquete no los alcanza.

Sin Streamlit, `pandas`, `sqlalchemy` ni `core.budget`; lo vigila `tests/unit/test_arquitectura.py`.
"""  # noqa: E501 (la tabla de módulos lleva una fila por línea)

from __future__ import annotations

from aplicacion.composicion.ayudas import (
    ContrasteAace,
    advertencia_precio_atipico,
    contrastar_precio_con_reglas,
    sugerir_partidas_similares,
    veredicto_ml_rendimiento,
)
from aplicacion.composicion.edicion import filas_desde_composicion, motivo_para_no_reemplazar
from aplicacion.composicion.evaluacion import (
    Advertencia,
    ContrasteEvaluado,
    Evaluacion,
    evaluar_composicion,
)
from aplicacion.composicion.guardado import (
    Guardado,
    ResultadoGuardado,
    guardar_composicion,
    guardar_desde_tablas,
    presentar,
)
from aplicacion.composicion.mensajes import (
    MENSAJE_CONDICIONES_OBLIGATORIAS,
    MENSAJE_FORMULARIO_VACIO,
    MENSAJE_PARTIDA_NUEVA,
    MENSAJE_SIN_JUSTIFICACION,
    MENSAJE_SIN_RENDIMIENTO_NUEVO,
)
from aplicacion.composicion.precarga import (
    TIPOS_DE_REFERENCIA,
    Precarga,
    SimilarConComposicion,
    SugerenciaReferencia,
    TablasDeTexto,
    precarga_de_partida,
    similares_con_composicion,
    sugerencias_de_referencia,
)
from aplicacion.composicion.prevision import AvisoVariante, Prevision, prever_guardado
from aplicacion.composicion.referencia import (
    FilaReferencia,
    buscar_referencia,
    etiqueta_referencia,
    fila_equipos_desde_referencia,
    fila_mano_obra_desde_referencia,
    fila_materiales_desde_referencia,
)
from aplicacion.composicion.tablas import (
    ComposicionInvalida,
    composicion_desde_tablas,
    decimal_desde_texto,
    desglose,
    formulario_vacio,
    item_desde_cantidad,
    rendimiento_desde_texto,
    texto_de_celda,
)

__all__ = [
    "Advertencia",
    "AvisoVariante",
    "ComposicionInvalida",
    "ContrasteAace",
    "ContrasteEvaluado",
    "Evaluacion",
    "FilaReferencia",
    "Guardado",
    "MENSAJE_CONDICIONES_OBLIGATORIAS",
    "MENSAJE_FORMULARIO_VACIO",
    "MENSAJE_PARTIDA_NUEVA",
    "MENSAJE_SIN_JUSTIFICACION",
    "MENSAJE_SIN_RENDIMIENTO_NUEVO",
    "Precarga",
    "Prevision",
    "ResultadoGuardado",
    "SimilarConComposicion",
    "SugerenciaReferencia",
    "TIPOS_DE_REFERENCIA",
    "TablasDeTexto",
    "advertencia_precio_atipico",
    "buscar_referencia",
    "composicion_desde_tablas",
    "contrastar_precio_con_reglas",
    "decimal_desde_texto",
    "desglose",
    "etiqueta_referencia",
    "evaluar_composicion",
    "fila_equipos_desde_referencia",
    "fila_mano_obra_desde_referencia",
    "fila_materiales_desde_referencia",
    "filas_desde_composicion",
    "formulario_vacio",
    "guardar_composicion",
    "guardar_desde_tablas",
    "item_desde_cantidad",
    "motivo_para_no_reemplazar",
    "precarga_de_partida",
    "presentar",
    "prever_guardado",
    "rendimiento_desde_texto",
    "similares_con_composicion",
    "sugerencias_de_referencia",
    "sugerir_partidas_similares",
    "texto_de_celda",
    "veredicto_ml_rendimiento",
]
