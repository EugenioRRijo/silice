# 2026-12-25: ensayo en miniatura de la corrida oficial, con Google

Todos los casos son inventados. No es una medición: sirve para ver si el camino completo funciona antes del sello, porque
después del sello no se puede corregir nada.

## 1. Qué se corrió

Las órdenes de la [guía del peldaño 3](../guias/peldano-3.md), en PowerShell y desde un árbol limpio: `comprobar`,
`preparar`, `sellar`, `estado` y `correr`. Falta `medir`, que espera las dos peticiones que Google no contestó.

| Carpeta | Qué llevaba | Envíos |
|---|---|---|
| `C:\SiliceCorridas\ensayo-2026-12-25` | Cuatro cotizaciones (un texto, un PDF que trae su texto, una foto `.jpg` y una captura `.png`) y un libro con cuatro errores, en tres corridas | 15 |
| `C:\SiliceCorridas\ensayo-giradas-2026-12-25` | La misma cotización en cuatro fotos de 12 megapíxeles: derecha, acostada, cabeza abajo y en espejo | 5, hasta agotar las 20 del día |

## 2. Qué respondió Google

| Petición | Respondidas | Segundos |
|---|---|---|
| Texto | 2 de 3 | 28,0 y 49,7 |
| PDF | 2 de 3 | 7,8 y 10,5 |
| Foto y captura pequeñas | 6 de 6 | de 7,6 a 38,4 |
| Libro | 3 de 3 | de 8,5 a 38,0 |
| Foto de 12 megapíxeles | 4 de 5 (la quinta se envió y Google la rechazó: cupo del día agotado, 429) | 49,4; 49,9; 97,6 y 271,1 |

- **El libro:** los cuatro errores, en las tres corridas, sin ninguna falsa alarma.
- **Las fotos grandes:** todas las líneas bien, también en la acostada y en la que estaba cabeza abajo. Pero dos de las
  cuatro pasaron de 90 segundos, y Sílice las habría cortado: en la corrida oficial contarían como fallidas (protocolo,
  §3.6).
- **Dos fallas rápidas de Google** (503, «high demand», a los 1,5 y 2,2 segundos). Se repiten al día siguiente, como manda
  el protocolo. Cuentan para las 20 del día.
- **Una foto de 12 megapíxeles cuesta lo mismo que una pequeña:** 2.880 fichas de entrada.
- **El cupo del día** se renueva a las 4:00 a. m. de Venezuela. Sílice cuenta además 24 horas desde cada envío, que es más
  estricto: la hora que dice la pantalla es la que vale.
- **Dos respuestas quedaron como pruebas de contrato**, la de una foto y la del PDF enviado como archivo
  (`tests/fixtures/medicion_ia/respuestas_gemini/grabada_ensayo_*.json`). Traen lo que ninguna grabada tenía: la
  transcripción que escribe el modelo, las fichas que Google cuenta por el archivo y 823 fichas servidas desde su caché. La
  foto costó 1.064 fichas y la página del PDF 520; Sílice reserva 1.120 y 560.

## 3. Lo que descubrió

### Un PDF con texto se medía por un camino que Sílice no usa

El producto saca el texto de un PDF en el equipo, envía solo ese texto y comprueba contra él cada cita. Un PDF escaneado
viaja como archivo, igual que una foto, y entonces la cita se compara con la transcripción del propio modelo (L-IMG). La
medición enviaba **todo** PDF como archivo. Esa parte es anterior a la extracción del texto, y nadie la puso al día.

Salió al revisar una respuesta real: el modelo escribió «Nº» donde la cotización decía «N°». La medición aceptó esa línea y
el validador del producto la rechaza, porque la cita no es literal. Con una cifra pasa lo mismo: un precio mal copiado, que
Sílice rechaza, habría contado como error peligroso.

**Corregido.** `CasoConstruido.documento` arma el documento con la entrada del producto (`documento_de_archivo`). Una
prueba compara las dos peticiones, la del producto y la de la medición, con un texto, un PDF con texto, uno escaneado, uno
de seis páginas, un `.png` y un `.jpg`: tienen que ser la misma. Un PDF que el producto no admite se cuenta como no leído,
con el mensaje que da Sílice, y no impide sellar. El sello de A incluye ahora los dos archivos que deciden qué sale de un
PDF.

### «Nº» y «N°» no emparejaban

La métrica quita los signos del nombre del insumo, pero el de ordinal («º») se volvía una letra. «Piedra picada Nº 1» y
«Piedra picada N° 1» quedaban distintos, y la línea contaba como omitida y como inventada. De nueve lecturas reales con ese
signo, una volvió con el otro.

**Corregido.** Son el mismo signo, para la regla y para la IA. La recepción de los bancos usa ahora esa misma función para
avisar de un insumo que no está en su cotización: antes avisaba de más por el signo y callaba cuando la clave junta o separa
palabras («15x20» por «15 x 20»), que la métrica sí cuenta como error.

### Cosas menores

- El archivo de errores guardaba cada falla con la clave de la corrida 1. Corregido (`139f78a4`), igual que algunos textos
  en singular («1 días»).
- **La lectura no llega a 60 líneas.** Cada una ocupa unas 230 fichas y la respuesta tiene un tope de 4.096, que incluye lo
  que el modelo gasta en pensar (hasta 888 en el ensayo): caben entre 14 y 17.
  El banco lleva de 2 a 6 por cotización, así que no afecta a la corrida. Queda para después.

## 4. Lo que falta saber

- **Por qué tardaron tanto las fotos grandes.** Salieron todas juntas y al final (de 5:10 a 5:18 a. m.): puede ser su
  tamaño o el momento. Se repite el ensayo con fotos grandes y reducidas alternadas, y solo con ese dato se decide si
  conviene reducirlas antes de enviarlas.
- **El camino corregido, contra Google.** El ensayo se repite con el código nuevo y con un PDF de cada clase: uno con texto
  y uno escaneado.
