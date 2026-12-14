# Ficha de la pantalla: Revisión de sentido (T8 de la capacidad B)

> Diseño: [`docs/especificaciones/2026-12-02-capacidad-b-design.md`](../especificaciones/2026-12-02-capacidad-b-design.md)
> §3.6 (dónde se muestran los «S» y el flujo sin IA), §3.8 (las rutas) y la fila T8 de la §7. Método: skill
> `disenar-desde-la-tarea` y su capa `.agents/skills/interfaz-silice/`. Rutas de T7: `api/rutas/libros_sentido.py` y
> `docs/api.json`. Modelo seguido: [`2026-12-13-ficha-leer-cotizacion.md`](2026-12-13-ficha-leer-cotizacion.md) (T10 de A).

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
  la IA. Por eso cada aviso separa a la vista **lo que dice la IA** (la evidencia) de **lo que dice el libro** (el contenido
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
| Revisando si hay revisión | La pantalla pregunta a la API si hay quién revise (`GET /disponible`) | (nada: se anuncia «Revisando si se puede revisar el sentido…») |
| No se pudo saber | El aviso de error con el `detalle`; sin botón | (la auditoría sigue; recargar el libro vuelve a preguntar) |
| **Sin disponibilidad** (apagada, sin permiso, tope del mes, no conectada) | **Solo el motivo, en una línea**, en lenguaje llano; sin «IA» ni «modelo»; sin botón | — (la auditoría queda igual) |
| Disponible, sin revisar | Dice a dónde va el texto | «Revisar el sentido» |
| Revisando | El botón queda a la vista con `aria-disabled` y su clic se ignora; no se pierde el foco | (esperar; se anuncia «Revisando el libro…») |
| Revisión fallida (409, 422, 503, 5xx, red) | El `detalle` de la API tal cual, sin borrar nada de la hoja ni de la auditoría | «Revisar el sentido» (otra vez) |
| Completa con avisos | La frase de respuesta y la lista; el foco va al título de la lista | Decidir el primer aviso |
| Completa sin avisos | «La revisión no encontró nada que avisar. La auditoría sigue igual.» | «Revisar otra vez» |
| Incompleta (`motivo_fin` distinto de `terminar` y `fin_del_modelo`) | Los avisos válidos que llegaron y el motivo del fin en palabras de la persona | Decidir los avisos que llegaron |
| Con descartados | Una línea: «No se muestran N avisos: R no pasaron la validación, P repetían otro y D pasaron el tope.» | — |
| Decidiendo un aviso | Sus dos botones usan `aria-disabled` y el clic se ignora | (esperar) |
| Aviso decidido | «Marcado como error» o «Marcado como no es un error», con ícono y palabra; el foco va a esa línea | Seguir con otro aviso |
| Aviso ya decidido (409) | «Ya estaba decidido» con el `detalle` de la API; los botones desaparecen y el aviso queda como la API dice | Seguir con otro aviso |
| Aviso no existe (404) u otro error | El `detalle` en el mismo aviso; los botones se quedan | Volver a pulsar la decisión |
| Sin permiso | El apartado no se pinta si la API contesta 403; con 401 se expira la sesión | — |
| Éxito (todos decididos) | Se queda en pantalla con el recuento de errores marcados | «Ver la primera celda marcada» (si hay errores) o «Revisar otra vez» |

Un error nunca borra la lista ni las decisiones ya tomadas.

## 9. Supuestos de negocio (por confirmar)

| # | Supuesto | Quién lo confirma |
|---|---|---|
| S1 | **«Es un error» envía `aceptada` y «No lo es» envía `rechazada`.** El aviso se «acepta» como hallazgo de la IA. Coincide con la ruta de T7 (`{estado: "aceptada" \| "rechazada"}`) y con el texto de la §3.6 | Orquestador |
| S2 | **El motivo sin disponibilidad es el del servidor, salvo que diga «IA», «modelo» o «D2»**: en ese caso la pantalla dice una frase fija («La revisión de sentido no está disponible en esta instalación. La auditoría por reglas sigue igual.»). Los motivos de `asistente/fabrica.py` traen «modelo local» y «D2 = «No»», jerga que la persona no domina (H5 de A) | Orquestador |
| S3 | **La pantalla no ofrece la vista previa.** `POST /vista-previa` tiene su lector (cada ruta lo tiene, §3.8) pero ningún control lo usa hoy: sin revisora conectada no hay nada que previsualizar. La pantalla sí dice a dónde irá el texto (`envia_fuera_del_equipo`). «Ver qué se enviaría» se añade en T10, cuando exista la revisora | Eugenio, con el orquestador |
| S4 | **Los avisos no sobreviven a cambiar de libro** (la clave del apartado es el SHA-256 del libro abierto). Cambiar la fecha de la revisión del visor **no** los borra, porque no cambia el libro. Si el visor se desmonta por una sesión vencida, hay que revisar otra vez (no se guardan en el almacén del visor) | Orquestador |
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
- **H9:** la evidencia («Lo que dice la IA») y el contenido de cada celda («Lo que dice el libro») están en regiones
  distintas, cada una con su rótulo; un texto con HTML o con una falsa «Sílice dice:» se pinta como texto;
- elegir un aviso o una celda llama a `irACelda` con la celda correcta; una referencia que no es celda no es botón;
- «Es un error» y «No lo es» llaman a la ruta con el cuerpo exacto; el aviso queda decidido con ícono y palabra y el foco va a
  esa línea; el 409 muestra «Ya estaba decidido» y no rompe;
- un error de revisión muestra el `detalle` y deja volver a pulsar; los avisos y decisiones ya hechas se conservan;
- los controles visibles por omisión son 8 o menos; el éxito muestra el paso siguiente; un error no borra lo hecho.

`frontend-desktop/src/visor/Visor.test.tsx` (Vitest):
- el conteo «Hallazgos (n)», los filtros por severidad, «Por causa raíz» y el resumen por hoja de las pestañas **no
  cambian** antes y después de una revisión con avisos «S»; y «Revisión de sentido» queda debajo de «Hallazgos».
