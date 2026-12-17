# Ficha de la pantalla: Revisión de sentido (T8 de la capacidad B)

> Diseño: [`docs/especificaciones/2026-12-02-capacidad-b-design.md`](../especificaciones/2026-12-02-capacidad-b-design.md)
> §3.6 (dónde se muestran los «S» y el flujo sin IA), §3.8 (las rutas) y la fila T8 de la §7. Método: skill
> `disenar-desde-la-tarea` y su capa `.agents/skills/interfaz-silice/`. Rutas de T7: `api/rutas/libros_sentido.py` y
> `docs/api.json`. Modelo seguido: [`2026-12-13-ficha-leer-cotizacion.md`](2026-12-13-ficha-leer-cotizacion.md) (T10 de A).

> **Enmienda de diseño (2026-12-14, revisiones de seguridad y de diseño; decidió el orquestador).** A la persona no se le
> dice «IA» (D1): el título del apartado es «Revisión de sentido (informativa)» (el §3.6 decía «(IA, informativa)») y el rótulo
> de la evidencia es «Lo que dice la lectura automática (puede equivocarse)». Las demás correcciones (D2 a D6 y S4) están en la
> §8 y la §10; los pendientes que pasan a T10, en la §11.

**Alcance.** Hoy no hay revisora conectada (`revisora_de_la_instalacion` responde «no conectada» hasta T10 de B). El camino
que la persona ve **hoy** es el de «sin disponibilidad»: una línea con el motivo y nada más. La pantalla con avisos queda
construida y probada con respuestas simuladas, lista para cuando exista la revisora. Ninguna parte toca Python ni el
dictamen de la auditoría.

## 1. Historia de trabajo

Cuando ya tengo abierta la auditoría de un libro de la empresa y quiero saber si algún APU «no tiene sentido» (un
rendimiento absurdo, una unidad que no cuadra, un componente que falta o una partida repetida) aunque cumpla todas las
reglas, quiero pedir una segunda lectura y decidir yo, aviso por aviso, si es un error, **para poder corregir en el libro lo
que de verdad está mal** sin que una lectura automática cambie la auditoría ni me haga perder tiempo con falsas alarmas.

## 2. De dónde viene y a dónde va

- **Viene de** la auditoría del libro (`Visor`): la persona ya abrió el libro y vio sus hallazgos por reglas. El apartado
  vive en el panel lateral, **debajo** de «Hallazgos (n)».
- **Va a** la celda del libro: elegir un aviso (o una celda citada) lleva la hoja a esa celda con el mismo `irACelda` de la
  lista de hallazgos. Con todos los avisos decididos, el paso siguiente es **corregir en su libro** las celdas marcadas «Es
  un error» (botón «Ver la primera celda marcada»). Sin avisos, la revisión simplemente termina y la auditoría sigue como está.

## 3. Quién la usa y qué sabe

- La economista, la presupuestista o el auditor de la empresa (la misma puerta que «Libro de la empresa»): conoce sus APU,
  **no** sabe qué es «revisar el sentido» ni qué hace Sílice con su libro.
- Por eso: antes de pedir la revisión, la pantalla dice **a dónde va el texto** («otro servicio, fuera del equipo» o «este
  equipo»), la ayuda larga queda tras «¿Qué es esto?» y cada código «S1» a «S4» va **siempre con su nombre**
  («Rendimiento fuera de rango»), nunca solo.
- **Seguridad (H9):** el libro es una entrada hostil. Un texto dentro de una celda puede intentar «hablar como Sílice» o como
  la lectura automática. Por eso cada aviso separa a la vista **lo que dice la lectura automática** (la evidencia) de **lo que dice el libro** (el contenido
  tal cual de cada celda citada), con su rótulo y su caja, y todo se pinta como texto, nunca como HTML.

## 4. Camino crítico

1. Pulsar «Revisar el sentido».
2. Por cada aviso: leer la evidencia y mirar la celda (en la hoja y en la cita).
3. Decidir: «Es un error» o «No lo es».
4. Corregir en el libro lo marcado.

Ocasionales: ver las celdas citadas una por una, leer el recuento de avisos descartados, revisar otra vez. **No hay «Marcar
todos»**: cada aviso necesita un ojo.

## 5. Tipo de vista y pregunta

**Lista de decisiones** (tabla de resultados con decisión por fila), en un panel lateral estrecho. La pregunta que responde
cada aviso: **«¿Es esto un error de verdad en mi libro?»**. Frase que va encima de la lista: «La revisión leyó el libro y
dejó N avisos. Ninguno cambia la auditoría; usted decide cuáles son errores.»

## 6. Reparto de controles

**A la vista** (8 o menos):
- *Antes de revisar:* «Revisar el sentido» (1 control), con la frase de a dónde va el texto y «¿Qué es esto?».
- *Cada aviso pendiente:* el título del aviso (elige la celda), «Es un error» y «No lo es» (3 controles). Las celdas citadas
  son botones pequeños («Ir a HOJA!F12») solo cuando la referencia es una celda de la hoja.
  Con 100 avisos (el tope de la API) la lista desplaza dentro del panel; por aviso nunca hay más de 3 + celdas citadas.
- *Sin disponibilidad:* ningún control.

**En «¿Qué es esto?»** (a pedido, un solo nivel): qué es la revisión, que es informativa, que no cambia la auditoría y a dónde
va el texto.

Omisión dicha en una frase visible: «Los avisos no cambian la auditoría ni el conteo de hallazgos.»

## 7. Punto de partida

No hay formulario que llenar: la revisión usa **el libro que ya está abierto** en el visor (no se vuelve a subir ni a
escoger). Nunca en blanco: con el libro abierto, el botón ya está listo.

## 8. Tabla de estados

| Estado | Qué pasó | Un solo paso siguiente |
|---|---|---|
| Revisando si hay revisión | La pantalla pregunta a la API si hay quién revise (`GET /disponible`) | (nada: el texto visible es «Consultando si hay revisión de sentido…», sin anuncio; D6) |
| No se pudo saber | El aviso de error con el `detalle`; sin botón | (la auditoría sigue; recargar el libro vuelve a preguntar) |
| **Sin disponibilidad** (apagada, sin permiso, tope del mes, no conectada) | **Solo el motivo, en una línea**, en lenguaje llano; sin «IA» ni «modelo»; sin botón | — (la auditoría queda igual) |
| Disponible, sin revisar | Dice a dónde va el texto | «Revisar el sentido» |
| Revisando | El botón queda a la vista con `aria-disabled` y su clic se ignora; no se pierde el foco. Con una lista vieja a la vista («Revisar otra vez» de la franja) se ve «Revisando…» y la lista se queda; la revisión en vuelo no se repite (guarda de reentrada, D2) | (esperar; se anuncia «Revisando el libro…») |
| Revisión fallida (409, 422, 503, 5xx, red) | El `detalle` de la API tal cual, sin borrar nada de la hoja ni de la auditoría | «Revisar el sentido» (otra vez) |
| Completa con avisos | La frase de respuesta, «Quedan N por decidir. M marcados como error.» (D4), la advertencia «Esta lista se pierde al abrir otro libro o al recargar la página.» (S4) y la lista; el foco va al resultado | Decidir el primer aviso |
| Completa sin avisos | «La revisión no encontró nada que avisar. La auditoría sigue igual.» | «Revisar otra vez» |
| Incompleta (`motivo_fin` distinto de `terminar` y `fin_del_modelo`) | Los avisos válidos que llegaron y el motivo del fin en palabras de la persona | Decidir los avisos que llegaron |
| Con descartados | Una línea: «No se muestran N avisos: R no pasaron la validación, P repetían otro y D pasaron el tope.» | — |
| Decidiendo un aviso | Sus dos botones usan `aria-disabled` y el clic se ignora | (esperar) |
| Aviso decidido | «Marcado como error» o «Marcado como no es un error», con ícono y palabra; el foco va a esa línea. Cada decisión es definitiva en esta revisión (lo dice la ayuda, D4) | Seguir con otro aviso |
| Aviso ya decidido (409) | «Ya estaba decidido» con el `detalle` de la API; los botones desaparecen y el aviso queda como la API dice | Seguir con otro aviso |
| Aviso no existe (404) u otro error | El `detalle` en el mismo aviso; los botones se quedan | Volver a pulsar la decisión |
| Sin permiso | El apartado no se pinta si la API contesta 403; con 401 se expira la sesión | — |
| Éxito (todos decididos) | Se queda en pantalla con el recuento de errores marcados | «Ver la primera celda marcada» (si hay errores) o «Revisar otra vez» |

Un error nunca borra la lista ni las decisiones ya tomadas.

## 9. Supuestos de negocio (por confirmar)

| # | Supuesto | Quién lo confirma |
|---|---|---|
| S1 | **«Es un error» envía `aceptada` y «No lo es» envía `rechazada`.** El aviso se «acepta» como hallazgo de la IA. Coincide con la ruta de T7 (`{estado: "aceptada" \| "rechazada"}`) y con el texto de la §3.6 | Orquestador **Ratificado por el orquestador el 2026-12-14, tal como está.** |
| S2 | **El motivo sin disponibilidad es el del servidor, salvo que diga «IA», «modelo» o «D2»**: en ese caso la pantalla dice una frase fija («La revisión de sentido no está disponible en esta instalación. La auditoría por reglas sigue igual.»). Los motivos de `asistente/fabrica.py` traen «modelo local» y «D2 = «No»», jerga que la persona no domina (H5 de A) | Orquestador **Ratificado por el orquestador el 2026-12-14, tal como está.** |
| S3 | **La pantalla no ofrece la vista previa.** `POST /vista-previa` tiene su lector (cada ruta lo tiene, §3.8) pero ningún control lo usa hoy: sin revisora conectada no hay nada que previsualizar. La pantalla sí dice a dónde irá el texto (`envia_fuera_del_equipo`). «Ver qué se enviaría» se añade en T10, cuando exista la revisora | Eugenio, con el orquestador **Ratificado por el orquestador el 2026-12-14, tal como está.** |
| S4 | **Los avisos no sobreviven a cambiar de libro ni a recargar, y la pantalla lo advierte** («Esta lista se pierde al abrir otro libro o al recargar la página.») (la clave del apartado es el SHA-256 del libro abierto). Cambiar la fecha de la revisión del visor **no** los borra, porque no cambia el libro. Si el visor se desmonta por una sesión vencida, hay que revisar otra vez (no se guardan en el almacén del visor) | Orquestador **Ratificado por el orquestador el 2026-12-14, tal como está.** |
| S5 | Sin halos en la hoja en el primer corte (§3.6): elegir un aviso solo lleva a su celda | Diseño de B (ya decidido) |

## 10. Las pruebas que lo fijan

`frontend-desktop/src/api/sentido.test.ts` (Vitest):
- cada lector devuelve lo que el contrato publicado (`docs/api.json`) declara, con sus claves exactas y el costo como texto
  decimal con punto, sin convertirlo en número;
- una respuesta mal formada (falta un campo, un código fuera de «S1» a «S4», un estado desconocido, un costo con coma, una
  celda sin `contenido`) llega como `respuesta_invalida`;
- las llamadas usan el método, la ruta y el cuerpo exactos (`libro` multipart; `{estado}` JSON).

`frontend-desktop/src/visor/ListaSentido.test.tsx` (Vitest):
- sin disponibilidad, solo el motivo en una línea, sin botón y sin «IA» ni «modelo» en ese mensaje, aunque el servidor los diga;
- con disponibilidad, «Revisar el sentido» envía el libro abierto y muestra la frase de respuesta y los avisos;
- **H9:** la evidencia («Lo que dice la lectura automática») y el contenido de cada celda («Lo que dice el libro») están en regiones
  distintas, cada una con su rótulo; un texto con HTML o con una falsa «Sílice dice:» se pinta como texto;
- elegir un aviso o una celda llama a `irACelda` con la celda correcta; una referencia que no es celda no es botón;
- «Es un error» y «No lo es» llaman a la ruta con el cuerpo exacto; el aviso queda decidido con ícono y palabra y el foco va a
  esa línea; el 409 muestra «Ya estaba decidido» y no rompe;
- un error de revisión muestra el `detalle` y deja volver a pulsar; los avisos y decisiones ya hechas se conservan;
- los controles visibles por omisión son 8 o menos; el éxito muestra el paso siguiente; un error no borra lo hecho;
- D1: «IA» no aparece en ningún texto visible ni nombre accesible del apartado;
- D2: pulsar dos veces «Revisar otra vez» envía una sola revisión y se ve «Revisando…» con la lista vieja;
- D3: cada botón de decisión tiene un nombre accesible único («Es un error: S2, Rendimiento fuera de rango, fila 12») que empieza
  por su texto visible, y el anuncio `aria-live` lleva el título completo;
- D4: la ayuda dice «Cada decisión es definitiva en esta revisión.» y la pantalla dice cuántos quedan por decidir y cuántos se
  marcaron como error;
- D5: el título del aviso elegido usa `aria-current="true"`, no `aria-pressed` (lleva a la celda, no alterna);
- S4: la advertencia de que la lista se pierde está a la vista.

`frontend-desktop/src/visor/Visor.test.tsx` (Vitest):
- el conteo «Hallazgos (n)», los filtros por severidad, «Por causa raíz» y el resumen por hoja de las pestañas **no
  cambian** antes y después de una revisión con avisos «S»; y «Revisión de sentido» queda debajo de «Hallazgos».

## 11. Pendientes de T10 (anotados el 2026-12-14)

| # | Pendiente | Por qué espera |
|---|---|---|
| D7 | El alto del panel: «Revisión de sentido» desplaza dentro de la mitad del panel lateral (`max-block-size: 50%`) y con 100 avisos queda estrecho | Hoy no hay revisora que dé avisos; se mide con una real |
| D8 | La hoja en «Fila N»: el aviso dice la fila pero no a qué hoja pertenece; la hoja sale de la primera celda citada | Va con el rediseño del aviso al conectar la revisora |
| — | «Ver qué se enviaría» (S3, RF-240): la vista previa con su lector ya probado | No hay nada que previsualizar sin revisora |
| — | Atar las peticiones de B a `CasoConstruido` en `_exigir_caso` (API) | Es del carril de Python; sin revisora conectada no hay petición que atar |

**Hechos en T10 (2026-12-17, rama `feature/capacidad-b-t10`).**
- «Ver qué se enviaría» (RF-240, S3): botón secundario («ghost») junto al principal «Revisar el sentido», antes de revisar. Muestra
  a dónde iría el texto, cuántas partidas, la cota del costo de la primera lectura redondeada **hacia arriba** a centésimas con
  el exacto al lado («hasta 0,02 USD (exacto: 0,0125 USD)») y el texto tal cual en una caja que desplaza también con el teclado.
  «Ocultar» devuelve el foco al botón. Sin «IA», «modelo» ni «D2» en lo que ve la persona.
- D7: la cabecera del apartado queda fija (`position: sticky`, opaca) al desplazar los avisos. El alto (la mitad del panel) no
  cambia: se mide con una revisora real.
- D8: «Fila 12 de la hoja PRESUPUESTO». La hoja la trae la API (`hoja` del aviso, la de la celda de la descripción de la
  partida), porque la celda citada puede ser de la hoja del APU; sin hoja, solo «Fila 12».
- Atar las peticiones de B a `CasoConstruido`: hecho en Python (`SentidoDeCaso`, `PeticionDeSentido`).

**Revisión de diseño de T10 (2026-12-17, E1 a E9).** «Ver qué se enviaría» es secundario y dice «Preparando…» mientras pide.
Abierta, la región «Lo que se enviaría» (con su título visible y descrita por el destino y el costo) dice a dónde iría el texto
(en lenguaje llano, por el dato de la disponibilidad), una sola cifra («Costo de la primera lectura: hasta 0,02 USD.», con el
exacto en el `title`), el tope total de la revisión en dinero («Si hace falta corregir, el total de la revisión no pasará de
2,00 USD.», que trae la API) y la decisión («Si está de acuerdo, pulse «Revisar el sentido»; si no, no pulse nada: el libro no
sale del equipo.»), con «Revisar el sentido» y «Ocultar» ahí mismo: mientras está abierta, ese es el único principal. El texto
exacto va en una región nombrada por su rótulo visible. La cabecera fija deja sitio al foco (`scroll-padding-block-start`).
