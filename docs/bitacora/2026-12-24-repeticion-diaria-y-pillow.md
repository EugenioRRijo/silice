# 2026-12-24: la repetición diaria en la corrida oficial y la excepción de Pillow

Rama `fix/revisiones-cadena` (#261). Dos decisiones de Eugenio del 2026-12-24 («apruebo todo»), tomadas antes del sello
del 2027-01-08 y de la primera corrida de evaluación. Ninguna usa datos reales ni abre la red.

## 1. La falla rápida se repite una vez por día y no detiene la corrida

### Lo que pasaba

La revisión final de #261 encontró que dos fallas rápidas (un 503, por ejemplo) de una misma petición en días distintos
detenían toda la corrida oficial. No se podía reanudar: `Corrida` releía las fallas del diario en cada orden y se
detenía otra vez sin enviar nada. La regla venía del diseño del 2026-12-02 («con un tope de 2 rondas por clave»),
pensada para trabajos por lotes.

Los 503 no son raros en la capa gratuita: 6 de 6 peticiones a Hydrogen el 2026-12-21 y 1 de 5 a Helium en el peldaño 1d.
Con un 5 % de fallas rápidas independientes y 200 peticiones, la probabilidad de que alguna falle dos veces es
1 − (1 − 0,05²)²⁰⁰ ≈ 39 %. Es una cuenta de orden de magnitud: la tasa real no se conoce.

### La decisión

Eugenio aprobó esta regla, que ratifica la enmienda de la §3.6 del
[protocolo](../tesis/2026-11-29-protocolo-evaluacion-ia.md):

- lo que el producto habría cortado a los 90 s cuenta como fallida y no se repite (sin cambios);
- la falla rápida se repite una vez por día hasta el final de la ventana, sin detener la corrida;
- la que Google no contestó cuenta como fallida y se informa aparte, como falla del servicio;
- un 400, 401 o 403 sigue deteniendo la corrida y se puede reanudar. Con lo construido en `c26fbef1` eso no era cierto
  siempre: ver §3, G1.

**Por qué no favorece la cifra.** La que Google no contestó queda en el denominador con todas sus líneas omitidas. Repetir no
elige entre respuestas: una petición con respuesta no se repite nunca.

### Lo que decidió el orquestador al construirla

| Decisión | Por qué |
|---|---|
| Una lectura de A que falla no frena a B, y un turno 1 de B no frena los turnos 2 de otros libros | Antes B esperaba a que A estuviera completa. Con la regla nueva, una sola cotización sin respuesta habría bloqueado B hasta el 23 de enero. El orden de envío no cambia lo que se mide: cada petición es independiente |
| Una petición se cierra cuando la repetición, 24 horas después de su última falla, caería después del 23, o cuando la ventana ya terminó | Así la corrida puede quedar completa el mismo 23, y la que falló el 22 conserva su intento del 23 |
| La que nunca se envió, o solo recibió un 429 rápido, no se cierra: `medir` se niega | No es una falla de Google sino cupo que faltó. Contarla como fallida mediría el calendario y no el modelo |
| La espera que se anuncia es la de la última falla del día, no la de la primera | A esa hora salen todas con una sola orden |
| Los trabajos por lotes y el peldaño 1 conservan el tope de 2 rondas | La decisión es sobre la corrida oficial |

### Lo que cambió en `c26fbef1`

La revisión lo rechazó y parte se rehízo: lo vigente está en la §3.

| Archivo | Cambio |
|---|---|
| `scripts/medicion_ia/corrida.py` | Con `una_falla_por_dia` no hay tope de rondas; estado nuevo `FALLAS_POR_REPETIR`; `ProveedorGrabado` reproduce la que nunca contestó como `FallaDelServicio`. Se quitó `_dias_con_falla`, que ya no tenía uso |
| `scripts/medicion_ia/peldano_3.py` | `ya_no_se_repite` (la frontera de la ventana) y `Llevado`: lo que la carpeta dice de cada clave, leído en un solo sitio por `correr`, `estado` y `medir` |
| `scripts/medicion_ia/sentido_ia.py`, `scripts/medicion_ia/extractor_ia.py` | La revisión y la lectura sin respuesta de Google quedan marcadas (`sin_servicio`) |
| `scripts/medir_cotizaciones.py`, `scripts/medir_sentido.py` | `fallas_del_servicio` (por corrida y total) en el JSON y una línea en el resumen. Cambia `sha256_metrica`, antes del sello |

Con TDD: 24 pruebas en rojo antes del código. Las que fijan la regla están en `tests/unit/test_peldano_3.py` (los 15 días
de la ventana, las fronteras al segundo, A y B) y `tests/unit/test_medicion_corrida_un_dia.py`.

## 2. PIL-1: la excepción de Pillow

`pip-audit` hace fallar el instalador por `GHSA-rr9w-vmjp-9cg9` (CVE-2026-137940) en `pillow 13.0.0`, la última versión.
PyPI y OSV no dan versión corregida (consultados el 2026-12-24).

- **La falla.** `ImageMath` divide `INT32_MIN` entre −1 y el programa se cierra. Hace falta que el programa use
  `ImageMath` con una imagen manipulada.
- **Por qué no alcanza a Sílice.** Ningún módulo de Sílice usa `ImageMath`, y una búsqueda en las dependencias instaladas
  tampoco encontró quien lo use.
- **La excepción.** Aprobada por Eugenio, en `docs/pip-audit-aceptadas.toml`, y **vence el 2027-01-31**: desde el 1 de
  febrero el instalador vuelve a fallar si no se actualizó Pillow.
- **Lo que la fija.** `tests/unit/test_auditar.py`: es la única excepción, vence ese día y ningún `.py` de Sílice nombra
  `ImageMath`.

## 3. La revisión independiente rechazó `c26fbef1`, y lo que se rehízo

Un revisor que no lo construyó corrió el programa sobre una copia, con un Google de mentira, y reprodujo tres fallas que
habrían dañado la corrida oficial. Después del sello el código no se puede corregir, así que habrían quedado para siempre.

| Hallazgo | Qué pasaba | Qué se hizo |
|---|---|---|
| **G1 (grave)** | Un corte, o un 400, en un envío de B después de una petición de 90 s o más dejaba la corrida sin poder reanudarse («clave desconocida en el diario»). El mismo defecto ya estaba antes, con las cortadas; el cierre de la ventana le abría otro camino | El programa intentaba terminar el envío a medias, y para eso necesitaba saber qué pedía. Ahora lo cierra con lo que llegó y lo que falta se decide otra vez. A conoce todas las peticiones de B (`RondaDeSentido.pedidas`), no solo las que faltan, para recoger sus respuestas |
| **G2 (grave)** | Con un corte el 23, `medir` contaba el 24 como «Google no contestó» una respuesta que sí había llegado y nadie había recogido | `medir` se niega si hay un envío a medias y pide correr «correr» una vez más; `estado` lo dice |
| **G3 (grave)** | La falla llevaba la hora en que se recogía. Una falla del 22 recogida el 23, después de un corte, perdía su intento del 23 | Las fallas se leen del archivo de envíos, con la hora en que llegaron (`fallas_rapidas`). El diario ya no las repite: queda una sola fuente |
| **M1** | Después del 23, `correr` seguía enviando y nada lo decía | Se mantiene y se declara: `progreso.md` y el informe cuentan cuántas salieron después |
| **M2** | Un equipo sin internet el 23 cerraba todo como falla de Google, y cualquier otro día gastaba el cupo | Si la petición falla rápido y sin código, se comprueba la dirección de Google, sin clave ni datos. Si tampoco contesta, el envío se detiene ese día y no cuenta como falla |
| **M2, el texto** | El informe decía «una falla rápida cada vez» de una petición que salió una sola vez | Dice cuántas fallas tuvo y cuándo fue la última |
| **M3** | Mutantes vivos: diez cambios en el código que ninguna prueba notaba | Una prueba por cada uno |
| **Bajo** | Una revisión de B podía contar a la vez como falla del servicio y como tope de tiempo | Va en una sola casilla: la falla del servicio |
| **Bajo** | El protocolo y la especificación le atribuían a Eugenio detalles que no vio | El protocolo cita la regla que ratificó y lista aparte lo que fijó el orquestador |

**La decisión de M1 es del orquestador.** Si lo que nunca salió no pudiera salir después del 23, un cupo corto dejaría la
corrida sin poder medirse. Queda declarado y se puede cambiar hasta el sello.

**Límites que quedan.** Un equipo que pierde el internet a mitad de una espera larga puede tardar 90 s o más en notarlo, y
esa petición cuenta como fallida por el tope de tiempo. La petición que falla por falta de internet cuenta en el cupo del
día, aunque quizá no llegó a Google. Si Google respondiera siempre con un 429 a una misma petición, el envío se detendría
en ella cada día: nadie lo ha visto, y el tope de fichas por minuto se comprueba antes de enviar.

**Piezas nuevas.** `peldano_3.py` pasaba de 1.000 líneas, el máximo de un módulo. Salieron de él `llevado.py` (lo que la
carpeta dice de cada petición y la ventana) y `plan_oficial.py` (el plan de la tanda), los dos con mypy estricto. La cuenta
de lo que quedó en vuelo, que estaba escrita dos veces, vive en `asistente/proveedores/trabajos.py`.

**Cómo se comprobó.** Las pruebas nuevas están en `tests/unit/test_peldano_3_cortes.py`: 15 en rojo antes del código. De 41
mutantes, 38 murieron a la primera; los otros tres señalaron pruebas flojas, se completaron y murieron también.
