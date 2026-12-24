# Validación, ronda 3: trazabilidad de requisitos (2026-12-09)

Rama `feature/validacion-rf-sin-prueba`. Sigue a la [ronda 2](2026-12-07-validacion-ronda-2.md): ella dejó 31 RF sin fila en
`docs/plan_pruebas.md` §8 y 24 cláusulas sin prueba automática. Este lote solo añade pruebas y documentación: ningún archivo
de producto cambió.

## Cifra

`RF_SIN_PRUEBA` (`tests/unit/test_arquitectura.py`) baja de 31 a 18: los 12 números reservados y RF-189 ganaron fila. Quedaban
RF-168 y la cadena con IA (RF-226 a RF-242, 17); RF-168 se cerró después, el mismo día (ver «RF-168: cerrado»).

## Método

1. Cada cláusula del ERS se llevó al código que la cumple (`frontend-desktop/src/` o `aplicacion/`) y se buscó una prueba que la
   fije. Donde no la había, se escribió con un oráculo literal (texto, ruta o cifra escritos a mano, no copiados de la salida).
2. Cada prueba nueva se comprobó con una mutación a mano del código de producto (restaurado después): sin el código que la hace
   pasar, cae. Detalle por prueba abajo.
3. Los 12 números reservados se comprobaron contra `docs/ERS.md`: ninguno tiene fila `| RF-N |` y todos se nombran solo dentro
   de un rango o de una nota de reserva. Tienen una fila cada uno en §8.0l.
4. Donde el producto no cumple una cláusula no se arregló: se anota abajo como hallazgo y el RF queda en la lista.

## Qué fija cada prueba y qué la hace caer

| RF | Cláusula | Prueba | Mutación que la rompe |
|---|---|---|---|
| 189 | los enlaces de la ayuda preguntan antes de salir | `frontend-desktop/src/comun/ayuda/EnlaceDeAyuda.test.tsx` (4 fuentes de enlaces × 3 casos, más Ctrl+clic) | quitar la consulta a `formulariosSucios` en `EnlaceDeAyuda.tsx`: caen 8; quitar `esClicSimple`: cae el de Ctrl+clic |
| 187 | sin normas ni cifras que Sílice no aplique | `frontend-desktop/src/comun/ayuda/glosarioSinCifrasAjenas.test.ts` | meter «12 %» y «Ley del IVA» en una definición: caen 3; cambiar la alícuota en `aplicacion/impuestos.py`: cae la comprobación contra el código |
| 188 | carpetas omitidas o con error; quien solo revisa; nada en el navegador | cinco pruebas en `frontend-desktop/src/paginas/inicio/VistaGeneral.test.tsx` | quitar `carpetas_omitidas === 0` en `paginas/inicio/index.tsx`: cae la de carpetas omitidas; escribir en `localStorage` desde `EmpiezaAqui`: cae la del navegador |
| 201 | el número completo es el que viaja | `frontend-desktop/src/paginas/hoja/ComponerEnPanel.test.tsx` («el precio que se lee «5,04» viaja completo al evaluar y al guardar») | truncar a dos decimales el precio que pone el catálogo en `paginas/componer/autocompletado.ts`: cae (y cae también la del Esc) |

## Hallazgos (no se corrigieron)

### RF-168: «un código escrito sin elegir ni confirmar no se guarda» no se cumple

El ERS (línea 1668) y el diseño del autocompletado (`docs/especificaciones/2026-10-21-autocompletado-de-campos-design.md` §7.1 y D-3)
piden que un código tecleado y no elegido de la lista ni confirmado deje «Guardar» deshabilitado. El código de hoy no lo hace:

- `frontend-desktop/src/paginas/componer/Guardar.tsx` deshabilita el botón por `sinCondiciones`, `guardando`, `sinLista` y
  `codigoInvalido`; este último solo es «el código no tiene forma de código» (`codigo.ts`, `esCodigoValido`).
- `CampoDelCodigo.tsx` pasa cada tecla a `alCambiar`, de modo que lo tecleado entra en la cabecera de inmediato; «Usar «…» como
  código» solo confirma el valor para el Esc del panel.
- La propia suite lo muestra: `frontend-desktop/src/paginas/componer/index.test.tsx` («guarda con condiciones, fecha y
  justificación, y muestra el resultado») teclea `FIC-1` sin elegir nada, pulsa «Guardar composición» y el cuerpo de `POST
  /v1/composicion/guardar` lleva `codigo: "FIC-1"`.

La desviación parece deliberada (pulido F5, Tarea 1: «uno propio se puede usar tal cual solo si tiene forma de código»), pero la
enmienda no se registró en el ERS ni en el diseño. Decisión pendiente: o el ERS se corrige a lo construido («un código mal formado
no se guarda») o el producto vuelve al estado «escrito, sin confirmar». Por eso RF-168 sigue en `RF_SIN_PRUEBA` y no tiene fila en §8.

Observación de la otra cláusula («su cabecera se rellena y no se edita»): la cabecera se rellena (`ComponerPartida.test.tsx`, «el
«Código» se busca por la descripción en el catálogo y en las partidas viales; elegir del catálogo llena lo vacío») y el servidor
rechaza cambiarla con 422 (`tests/unit/test_api_composicion.py::test_guardar_con_otra_cabecera_sobre_una_existente_es_422_con_el_motivo`,
`tests/unit/test_composicion.py::test_otra_descripcion_no_reemplaza_y_dice_la_registrada`), pero los campos «Descripción» y «Unidad» siguen
editables en pantalla: el diseño (P-18) los daba por bloqueados. El rechazo llega al guardar, no al teclear.

### RF-168: cerrado (2026-12-09)

D-3 de P-18 cerrada por Eugenio el 2026-12-09: bloquear la cabecera y confirmar la partida nueva; RF-168 cumplido. Lo construyó `feature/rf168-componer`: la descripción y la unidad de una partida elegida de la lista quedan de solo lectura, con su motivo, y un código tecleado sin elegir ni confirmar («Usar «X» como código») deja «Guardar composición» deshabilitado con el motivo a la vista. La fila de RF-168 está en `docs/plan_pruebas.md` §8.0k y `RF_SIN_PRUEBA` baja a 17 (solo la cadena con IA).

Decisiones de alcance que el revisor pidió dejar escritas:

- Con el código vacío, «Guardar composición» sigue habilitado: el «sin elegir» del ERS habla de un código escrito, y el servidor es la red de seguridad.
- Un código que llega por `codigoInicial` (la URL `?codigo=` o el panel «Agregar partida») no se bloquea aunque la partida exista: ya viene decidido del paso anterior y el servidor protege con 422.
- Corrección del revisor, mismo día: al volver al código de la partida elegida, el bloqueo restituye la descripción y la unidad del catálogo (antes podían quedar las que se escribieron entre tanto); un código tecleado que coincide con una partida ya devuelta por la búsqueda y se pulsa «Usar «X» como código» se elige como si fuera de la lista (cabecera del catálogo y bloqueada); y la región viva de la cabecera anuncia que la descripción y la unidad quedaron bloqueadas.
- Deuda: un código tecleado que existe en el catálogo pero que la búsqueda aún no devolvió (no se abrió la lista) se confirma como partida nueva; si su cabecera difiere de la registrada, el servidor responde 422 al guardar. El diseño P-18 lo resolvía al salir del campo con `partida(codigo)`; no se hizo para no rediseñar.

## Lo que queda

- RF-226 a RF-242 (cadena con IA, sin construir): 17. RF-168 se cerró el mismo día (arriba).
- Los huecos de la ronda 2 que no entraban en este lote siguen abiertos (21 de 24): RF-107, 108, 167, 177, 178, 181, 184, 191, 192,
  193, 197, 198, 200, 205, 208, 209, 210, 211, 212, 213 y 214.
- RF-187 conserva una cláusula revisada leyendo: que la redacción de cada definición sea fiel a cómo usa Sílice el término. Las cifras,
  las siglas y las normas que citan sí tienen prueba.
