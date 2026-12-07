# Validación, ronda 2: trazabilidad de RF-101 a RF-214 (2026-12-07)

Rama `feature/validacion-ronda-2`. Meta de la validación: 0 RF del ERS sin fila en `docs/plan_pruebas.md` §8 al 28-02.

## Cifra

`RF_SIN_PRUEBA` (`tests/unit/test_arquitectura.py`) baja de 87 a 31. Ganaron fila 56 RF, en `docs/plan_pruebas.md` §8.0k.

## Método

1. Un constructor (Claude) leyó cada RF del ERS, buscó pruebas en `tests/` y en las pruebas Vitest, comprobó que cada cita
   `archivo::prueba` existe y la corrió. Solo puso fila donde la prueba comprueba lo que el RF exige.
2. Verificación adversarial: 8 lotes de revisores de requisitos y un juez. Ninguna fila se quitó; el juez pidió anotar 31
   (citas faltantes, cláusulas sin prueba automática, lo que queda a una prueba manual V4/V5 o a la CI) y mantuvo RF-110 como estaba.
3. Las notas del juez están escritas en cada fila, y la lista de abajo reúne las cláusulas sin prueba automática.

## Los 31 RF que siguen sin fila

| RF | Motivo |
|---|---|
| 119, 126 | Reservados por la ruta de sesiones; el ERS los nombra solo en un rango y no los define. |
| 137, 140 | El ERS dice que no se usan y quedan libres. |
| 147, 155 | Reservados para la migración de Streamlit; el ERS no los define. |
| 156, 159 | Solo numeración propuesta en el diseño del asistente de IA; el ERS no los define. |
| 161, 166 | Reservados por el diseño de bienvenida; siguen reservados. |
| 202, 204 | Reservados sin usar (nota N7 del árbitro de la ola 2). |
| 168 | Definido. «Solo partidas del contrato» en Control tiene prueba; sin prueba que la cabecera de una partida elegida en Componer no se edite ni que un código escrito sin elegir ni confirmar no se guarde. |
| 189 | Definido. `?tema=` y «la ayuda se lee aunque falle la versión» tienen prueba; sin prueba que los enlaces de la ayuda pregunten antes de salir con cambios sin guardar. |
| 226 a 242 (17) | Cadena con IA, sin construir; tendrán fila cuando se construyan. |

## Huecos: cláusulas sin prueba automática (entrada de la ronda 3)

Una por línea: RF, cláusula y archivo de código. Las que quedan a la prueba manual V5 (RF-180, y de RF-181 solo lo que la ventana real muestra) o a la CI
(`scripts/guardia_nucleo.py` en RF-173, `scripts/meta_datos.py` en RF-110) no se cuentan como huecos de pytest.

- RF-107: calcado celda a celda de PORTADA, MEDICIONES, INSUMOS y PRESUPUESTO (`adapters/hoja_empresa/escritor/copia.py`)
- RF-108: escritura de la sección «REGLAS EVALUADAS» de la hoja AUDITORÍA (`adapters/hoja_empresa/escritor/silice.py`)
- RF-167: autocompletado de código de partida, serie de índices y versión; fuentes MaPreX y lista de la versión (`aplicacion/consulta.py`)
- RF-177: hoja de APU sin renglón en el presupuesto (AH7 en la celda del número de la hoja) (`fusion/apu_por_hoja.py`)
- RF-178: «nada se guarda» en la ruta `apu-por-hoja` (`api/rutas/libros.py`)
- RF-181: cerrar la consola detiene Sílice; consola minimizada con el código visible; sin procesos huérfanos reales (`operacion/lanzador.py`)
- RF-184: misma CSP en la ventana que en el navegador (`operacion/ventana.py`)
- RF-187: las definiciones del glosario no llevan normas ni cifras que Sílice no aplique (`frontend-desktop/src/comun/ayuda/textos.ts`)
- RF-188: cartera con carpetas omitidas o con error no abre el bloque; caso de quien solo revisa; nada se guarda en el navegador (`frontend-desktop/src/comun/ayuda/BloqueEmpiezaAqui.tsx`)
- RF-191: tramo guardado de antes sin la clave `suministro`; columna `suministro` vacía como «no» (`adapters/vial/tabular.py`)
- RF-192: VR4 con el `patron_banda` del perfil local de la instalación (`aplicacion/vial.py`)
- RF-193: «ni en meses cabe» por el guardado y el 422 HTTP; plan ya elegido se guarda sin aviso (`aplicacion/hoja_guardado.py`)
- RF-197: Reajuste sigue con una opción por código (`aplicacion/reajuste.py`)
- RF-198: 422 HTTP de un plan que no cabe (`aplicacion/plan_rendimientos.py`)
- RF-200: parámetros de ensayo no se escriben en la obra ni en la partida; lectura real de los parámetros de una obra abierta (`aplicacion/componer_parametros.py`)
- RF-201: el número completo es el que viaja (prueba directa) (`frontend-desktop/src/paginas/componer/TablaInsumos.tsx`)
- RF-205: cantidad de un renglón que solo trae una de las hojas (`fusion/apu_por_hoja.py`)
- RF-208: `POST /v1/libros/hojas` no lee celdas (`api/rutas/libros.py`)
- RF-209: 409 HTTP de «Reemplazar» con un JSON de otro tipo; pestaña Empresa solo con `administrar_empresa` (`api/rutas/admin_empresa.py`)
- RF-210: tipo TABULAR por renglón, porcentajes del libro = los del borrador y composición del catálogo (prueba directa) (`aplicacion/libro_a_la_hoja.py`)
- RF-211: renglón pendiente contado aparte, sin sumar (`aplicacion/frentes.py`)
- RF-212: R4 no lee `_frente`; 422 de un renglón existente que no es propio (`aplicacion/frentes.py`)
- RF-213: resumen de la auditoría en el encabezado, carta, letra Vera incrustada, fecha de emisión distinta (`aplicacion/presupuesto_pdf.py`)
- RF-214: responsable = persona de la sesión; valor en USD con la tasa de compra; identidad del cálculo (RNF-14) (`aplicacion/indices_usd.py`)

Total: 24 líneas.
