"""Reglas del libro L1-L9 (spec 1.5 §3) sobre un `LibroLeido`.

Cada regla compara lo que el libro **dice** (sus fórmulas) con lo que el libro **calcula** (sus
valores guardados) y con la forma real de cada APU (sus rótulos). Así detecta las causas raíz C1-C6
del análisis de los libros de la empresa sin ejecutar ninguna fórmula: las fórmulas se leen como
texto con expresiones regulares propias y los `INDIRECT` se resuelven con el valor guardado de las
celdas que concatenan (lo mismo que haría Excel en el momento en que se guardó el libro).

Principios:

- **La celda de origen siempre.** Todo hallazgo lleva en `origen_ids` las celdas `HOJA!REF`
  implicadas: la que tiene la fórmula, la que lee y, si la hay, la que debería leer.
- **Descripción para un administrador.** Cada descripción dice qué celda, qué lee, qué debería leer
  y qué efecto tiene, sin jerga de hoja de cálculo más allá de la referencia de celda.
- **El auditor no decide la intención** (F-D7). Lo que puede ser intencional (una utilidad
  escrita a mano, un rendimiento literal) es ADVERTENCIA "a confirmar"; lo que no admite dos
  lecturas es ERROR.
- **Sin falsos positivos por forma.** Una celda que lee el subtotal del bloque (`G12`) en lugar de
  la línea del resumen (`G43 = G12`) lee bien: se acepta toda celda que el rótulo lee o que lee al
  rótulo por referencia pura ("clase de equivalencia" del rótulo).
- **Determinismo.** Mismo libro, mismos hallazgos y en el mismo orden (regla, hoja, fila, columna).

Límites declarados:

- Solo se resuelven `INDIRECT` cuyo argumento concatena textos, celdas y `TEXT(celda,"00")`. Otro
  `INDIRECT` no se juzga (no se adivina).
- L3 compara lecturas puras (directa, `=+X`, nombre de una celda, `N()`, `IFERROR(X,…)`,
  `IF(…,"",X)`, `1/(1/X)`, `INDIRECT` resuelto y `VLOOKUP(código,PRECIOS,k,…)`); no recalcula
  aritmética (eso es F1, con el motor del núcleo).
- L4 y L6 solo miran los APU unidos a una partida: una plantilla sin partida no entra al
  presupuesto (L2 la informa). L4 y los complementos de L1 y L5 viven en `reglas_calculo.py`.
- Los impactos de L6 son informativos: suponen que el resto del APU no cambia.
- En PROCURA, L9 no informa la fila "Dif. vs Costo Directo" si alguna "Dif. vs componente" ya dio
  hallazgo: el Costo Directo es la suma de los cuatro componentes y la contaría dos veces.

Hasta el 2026-12-06 era un solo archivo de 1.145 líneas (`adapters/hoja_empresa/reglas.py`). Se
partió en este paquete, un módulo por regla, moviendo cada definición tal cual (las reglas, sus
umbrales y sus mensajes no cambian):

| Módulo | Qué hace |
|---|---|
| `l1` | L1 Referencia desalineada (PRESUPUESTO, cronograma, AUX y las otras hojas) |
| `l2` | L2 Enlace partida ↔ APU roto |
| `l3` | L3 Valor guardado ≠ fórmula |
| `l5` | L5 Referencia rota o externa |
| `l6` | L6 Parámetro global sobrescrito |
| `l7` | L7 Dato dentro de fórmula |
| `l8` | L8 Número de partida duplicado |
| `l9` | L9 Cuadre interno |
| `entrada` | `REGLAS_LIBRO` y `reglas_del_libro`, la entrada pública |

L4 y los complementos de L1 y L5 siguen en `reglas_calculo.py`; el contexto compartido
(`_Contexto`) y las expresiones regulares, en `reglas_contexto.py`. Este `__init__` reexporta (con
`__all__`) los mismos nombres públicos que tenía el archivo, así que
`from adapters.hoja_empresa.reglas import reglas_del_libro` sigue igual. Los módulos se importan
entre sí por su ruta completa (`adapters.hoja_empresa.reglas.l1`), nunca por este paquete.
"""  # noqa: E501 (la tabla de módulos lleva una fila por línea)

from __future__ import annotations

from adapters.hoja_empresa.reglas.entrada import REGLAS_LIBRO, reglas_del_libro

__all__ = [
    "REGLAS_LIBRO",
    "reglas_del_libro",
]
