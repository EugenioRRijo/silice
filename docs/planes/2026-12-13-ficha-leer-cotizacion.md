# Ficha de la pantalla: Leer cotización (T10 de la capacidad A)

> Diseño: [`docs/especificaciones/2026-12-02-capacidad-a-design.md`](../especificaciones/2026-12-02-capacidad-a-design.md)
> §3.2 (pantallas), §3.3 (estados), §3.9 (el flujo sin IA) y la fila T10 de la §6. Método: skill
> `disenar-desde-la-tarea` y su capa `.agents/skills/interfaz-silice/`. Rutas y cliente de T9:
> `api/rutas/cotizaciones.py` y `frontend-desktop/src/api/cotizaciones.ts`.

**Decisión D2 (Eugenio, 2026-12-12): «No, hasta tener facturación».** Con D2 = «No» la lectura automática no tiene proveedor
hoy (la ruta de T9 lo informa con `disponible = false` y su categoría). El camino principal real es **teclear**: la
pantalla lo explica sin dejar nada roto y manda a teclear sin perder lo escrito.

> **Enmienda de diseño (2026-12-13, revisión de T10).** Los supuestos S1, S2 y S3 de la §9 quedaron **resueltos** por el
> orquestador, que adoptó la recomendación del revisor: ninguno de los tres deja pasar un dato equivocado en silencio. Los
> textos de cara a la persona ya no dicen «IA» ni «modelo local» (H5). Las demás correcciones (H2, H3, H4) están en la §8 y la §10.

## 1. Historia de trabajo

Cuando recibo la cotización de un proveedor (un texto pegado, un PDF o una foto), quiero que Sílice proponga el precio de
cada línea y yo decidir cuáles anoto, **para poder tener los precios del mercado al día en el estudio de mi insumo** sin
teclear cada cifra. Y cuando la lectura automática no está (hoy, con D2 = «No»), quiero **teclear la observación** sin
tropezar con una pantalla que no sirve.

## 2. De dónde viene y a dónde va

- **Viene de** «Estudio de mercado» (la persona tiene una cotización a la mano). Es una pestaña más del estudio, «Leer
  cotización», que solo ve quien edita (la misma regla de «Lo que compramos»).
- **Va a** «Lo que compramos», con el insumo elegido y su estudio a la vista: cada línea anotada ofrece «Ver el estudio de
  {insumo}». Sin lectura automática, «Teclear la observación» lleva a «Lo que compramos» con el foco en «Insumo».
- Con todas las líneas decididas, el paso siguiente es «Leer otra cotización».

## 3. Quién la usa y qué sabe

- La economista o el presupuestista (acción `editar_hoja`): conoce la cotización y el catálogo de su carpeta, no sabe qué
  es «leer automáticamente» ni qué hace Sílice con su documento.
- Por eso: antes de enviar, la pantalla dice **a dónde va** el documento («este equipo» o el nombre del servicio); cada
  línea muestra **el fragmento citado con el precio resaltado**, para que la persona compruebe contra su papel; y la
  ayuda larga queda tras «¿Qué es esto?».
- El modelo no ve el catálogo: **el insumo se elige siempre a mano**, con el mismo buscador de «Lo que compramos».

## 4. Camino crítico

1. Pegar el texto o subir el archivo y pulsar «Leer la cotización».
2. Por cada línea: elegir el insumo de la carpeta.
3. Aceptar la propuesta (o editar el precio, la moneda y la fecha, o rechazarla).
4. Ver el estudio del insumo.

Ocasionales: leer otra vez, teclear una línea rechazada o ilegible, mirar la tasa declarada, la validez, el flete y el IVA.
**No hay «Aceptar todas»**: cada línea necesita su insumo.

## 5. Tipo de vista y pregunta

**Editor por pasos** (entrada, resultado de la lectura, decisión por línea). La pregunta que responde cada línea:
**«¿Es este el precio que quiero anotar para este insumo?»**. Frase que va encima del resultado: «Sílice leyó N líneas;
revise cada una y elija su insumo: ninguna se anota sola.»

## 6. Reparto de controles

**A la vista** (8 o menos en cada paso):
- *Entrada:* «Cómo entra la cotización» (2 botones de opción), el cuadro de texto o la zona del archivo, «Leer la
  cotización». Son 3 a 4 controles. Sin IA: «Leer cotización» (inactivo, explica) y «Teclear la observación».
- *Cada línea propuesta:* el insumo de su carpeta, «Aceptar», «Editar» y «Rechazar» (4 controles). Controles más solo
  cuando hacen falta: la **fecha**, si la cotización no la trae (S1), y la **confirmación** «Entiendo que el precio entra sin
  convertir» con su «Cancelar», si el insumo tiene otra unidad (S2). Con todo a la vez son 7 a la vista (insumo, fecha, tres
  botones, confirmar y cancelar), dentro del tope de 8.

**Plegado en «Editar»** (un solo nivel): el precio, la moneda, la fecha y la nota. Omisión dicha en una frase visible:
«Aceptar anota el precio, la moneda y la fecha tal como se leyeron; «Editar» deja cambiarlos.» Sin fecha en la cotización no
hay omisión: la fecha se escribe (S1), y mientras «Editar» está abierto el campo de la línea se pliega para que la fecha viva
en un solo sitio.

**Plegado en «Teclear esta línea»** (líneas rechazadas e ilegibles): el insumo, de dónde sale, la fuente, la fecha, la
moneda, el precio y la nota: el mismo formulario de «Anotar una observación» (una sola puerta de entrada, §3.9).

## 7. Punto de partida

Nunca en blanco: cada línea llega **ya llena** con lo leído (precio, moneda, fecha, unidad, proveedor y condiciones),
y «Editar» y «Teclear esta línea» abren el formulario de teclear con esos valores. Solo el insumo se elige a mano.

## 8. Tabla de estados

| Estado | Qué pasó | Un solo paso siguiente |
|---|---|---|
| Revisando si hay lectura | La pantalla pregunta a la API si hay quién lea | (nada: se anuncia «Revisando…») |
| Sin lectura automática (D2 = «No», apagada, sin conexión, tope del mes, clave) | El texto por categoría dice por qué, sin jerga | «Teclear la observación» |
| Leyendo | Se envió; no se repite sola | (se anuncia «Leyendo la cotización…») |
| En curso (una sesión sin fin, vista desde el registro) | «La lectura todavía no terminó» | «Ver si ya terminó» |
| Completa | «Lectura terminada: N líneas para revisar» | Elegir el insumo de cada línea |
| Incompleta (`limite_de_salida`, `esquema_invalido`) | El mensaje de la API; las líneas que sí se leyeron | Revisar lo leído y teclear lo que falte |
| Fallida (`rehusado`, `error_de_proveedor`, `tope_de_tiempo`) | El mensaje de la API; ninguna propuesta; el foco va al estado de la lectura (H4) | «Teclear la observación» (y «Leer otra vez») |
| «Ver si ya terminó» falla | El aviso de error se ve también con la lectura en pantalla (H2); el botón conserva el foco | Volver a pulsar «Ver si ya terminó» o «Teclear la observación» |
| Enviando (leer, aceptar, editar, rechazar) | El botón queda a la vista con `aria-disabled` y su clic se ignora; no se pierde el foco (H3) | (esperar; un error deja el foco en el botón y dice qué pasó) |
| Línea ya decidida (409) | «Ya se decidió»: la línea quedó como la API dice; no se rompe nada | Seguir con las demás |
| Línea aceptada o editada | «Observación n.º N anotada», con el aviso de la tasa si lo hay (no bloquea) | «Ver el estudio de {insumo}» |
| Línea rechazada | La línea queda marcada, sin anotar nada | Seguir con las demás |
| Sin permiso | La pestaña no se pinta (quien solo revisa no la ve) | — |
| Éxito (sin líneas pendientes) | Se queda en pantalla con lo que se anotó | «Leer otra cotización» |

Un error nunca borra lo escrito (el texto pegado y lo tecleado en «Editar» se conservan).

## 9. Supuestos de negocio (por confirmar)

| # | Supuesto | Quién lo confirma |
|---|---|---|
| S1 | **RESUELTO 2026-12-13.** Una cotización sin fecha **no** se anota con la de hoy: el campo de fecha aparece abierto en la línea, fuera de «Editar», sin valor por omisión y obligatorio para aceptar; sin fecha no se acepta y el error lleva el foco al campo (antes: «hoy» en silencio) | Orquestador, con la recomendación del revisor |
| S2 | **RESUELTO 2026-12-13.** Un insumo con otra unidad que la cotización («saco» frente a «kg») entra **sin convertir**, pero «Aceptar» ya no anota a ciegas: pide en la misma línea «Entiendo que el precio entra sin convertir» (la confirmación se retira si se cambia de insumo); «Editar» queda como la otra salida (P11 del diseño) | Orquestador, con la recomendación del revisor |
| S3 | **RESUELTO 2026-12-13.** En una línea rechazada o ilegible la moneda arranca **sin elegir** y es obligatoria; si el texto de la línea dice una sola moneda («USD 12»), arranca en esa. Antes arrancaba en bolívares: «USD 12» se anotaba como Bs | Orquestador, con la recomendación del revisor |
| S4 | La pantalla es una pestaña del estudio y no un diálogo: una captura larga y repetida va en página (UX-23) y conserva la lectura al ir al estudio y volver | Eugenio |

## 10. Las pruebas que lo fijan

`frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx` (vitest):
- sin lectura automática, el botón explica por qué (el texto de la categoría, sin «IA» ni «modelo») y «Teclear la observación» lleva al estudio de compra;
- cada línea pide el insumo: «Aceptar» sin insumo dice qué falta, lleva el foco al campo y no envía nada;
- las líneas rechazadas y las ilegibles ofrecen «Teclear esta línea», con el formulario ya lleno;
- aceptar, editar y rechazar llaman a las rutas de T9 con el cuerpo exacto; el 409 se muestra como «Ya se decidió» y
  no rompe;
- el aviso de la tasa se muestra y no bloquea;
- la unidad del insumo va junto a la de la propuesta y avisa si son distintas;
- los estados completa, incompleta, fallida y en curso muestran su mensaje y su paso siguiente;
- accesibilidad: el foco, el teclado, los roles y las etiquetas, y el anuncio de cada estado;
- los controles visibles por omisión son 8 o menos; el éxito muestra el paso siguiente; un error no borra lo escrito.

Correcciones de diseño del 2026-12-13 (cada una con prueba en rojo primero):
- S1: sin fecha, el campo está abierto y vacío, no se acepta sin fecha y el foco va al campo; «Editar» tampoco acepta sin fecha;
- S2: con «saco» frente a «kg», un clic en «Aceptar» no llama a la API hasta confirmar; cancelar devuelve el foco a «Aceptar»;
- S3: una línea rechazada con «USD 12» arranca en dólares; sin moneda dicha, no se anota hasta elegirla;
- H2: el error de «Ver si ya terminó» se ve con la lectura en pantalla;
- H3: «Leer la cotización», «Aceptar», «Editar», «Rechazar» y el botón de enviar de «Editar» usan `aria-disabled` mientras
  envían, ignoran el clic y no sueltan el foco; tras un error el foco queda en «Aceptar»;
- H4: el párrafo de unidades solo es región viva cuando advierte; una lectura fallida o vacía lleva el foco al estado;
- H5: sin «IA» ni «modelo» de cara a la persona. Quedan para después H6 (plegar las líneas ya decididas) y H7.
