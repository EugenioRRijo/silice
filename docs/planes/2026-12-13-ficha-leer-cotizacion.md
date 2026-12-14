# Ficha de la pantalla: Leer cotización (T10 de la capacidad A)

> Diseño: [`docs/especificaciones/2026-12-02-capacidad-a-design.md`](../especificaciones/2026-12-02-capacidad-a-design.md)
> §3.2 (pantallas), §3.3 (estados), §3.9 (el flujo sin IA) y la fila T10 de la §6. Método: skill
> `disenar-desde-la-tarea` y su capa `.agents/skills/interfaz-silice/`. Rutas y cliente de T9:
> `api/rutas/cotizaciones.py` y `frontend-desktop/src/api/cotizaciones.ts`.

**Decisión D2 (Eugenio, 2026-12-12): «No, hasta tener facturación».** Con D2 = «No» la lectura con IA no tiene proveedor
hoy (la ruta de T9 lo informa con `disponible = false` y su categoría). El camino principal real es **teclear**: la
pantalla lo explica sin dejar nada roto y manda a teclear sin perder lo escrito.

## 1. Historia de trabajo

Cuando recibo la cotización de un proveedor (un texto pegado, un PDF o una foto), quiero que Sílice proponga el precio de
cada línea y yo decidir cuáles anoto, **para poder tener los precios del mercado al día en el estudio de mi insumo** sin
teclear cada cifra. Y cuando la lectura con IA no está (hoy, con D2 = «No»), quiero **teclear la observación** sin tropezar
con una pantalla que no sirve.

## 2. De dónde viene y a dónde va

- **Viene de** «Estudio de mercado» (la persona tiene una cotización a la mano). Es una pestaña más del estudio, «Leer
  cotización», que solo ve quien edita (la misma regla de «Lo que compramos»).
- **Va a** «Lo que compramos», con el insumo elegido y su estudio a la vista: cada línea anotada ofrece «Ver el estudio de
  {insumo}». Sin IA, «Teclear la observación» lleva a «Lo que compramos» con el foco en «Insumo».
- Con todas las líneas decididas, el paso siguiente es «Leer otra cotización».

## 3. Quién la usa y qué sabe

- La economista o el presupuestista (acción `editar_hoja`): conoce la cotización y el catálogo de su carpeta, no sabe qué
  es «leer con IA» ni qué hace el modelo con su documento.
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
- *Cada línea propuesta:* el insumo de su carpeta, «Aceptar», «Editar» y «Rechazar» (4 controles).

**Plegado en «Editar»** (un solo nivel): el precio, la moneda, la fecha y la nota. Omisión dicha en una frase visible:
«Se anota con el precio, la moneda y la fecha leídos; sin fecha en la cotización, con la de hoy. Cambiar.»

**Plegado en «Teclear esta línea»** (líneas rechazadas e ilegibles): el insumo, de dónde sale, la fuente, la fecha, la
moneda, el precio y la nota: el mismo formulario de «Anotar una observación» (una sola puerta de entrada, §3.9).

## 7. Punto de partida

Nunca en blanco: cada línea llega **ya llena** con lo leído (precio, moneda, fecha, unidad, proveedor y condiciones),
y «Editar» y «Teclear esta línea» abren el formulario de teclear con esos valores. Solo el insumo se elige a mano.

## 8. Tabla de estados

| Estado | Qué pasó | Un solo paso siguiente |
|---|---|---|
| Revisando si hay lectura | La pantalla pregunta a la API si hay quién lea | (nada: se anuncia «Revisando…») |
| Sin lectura con IA (D2 = «No», asistente apagado, sin conexión, tope del mes, clave) | El texto por categoría dice por qué | «Teclear la observación» |
| Leyendo | Se envió; no se repite sola | (se anuncia «Leyendo la cotización…») |
| En curso (una sesión sin fin, vista desde el registro) | «La lectura todavía no terminó» | «Ver si ya terminó» |
| Completa | «Lectura terminada: N líneas para revisar» | Elegir el insumo de cada línea |
| Incompleta (`limite_de_salida`, `esquema_invalido`) | El mensaje de la API; las líneas que sí se leyeron | Revisar lo leído y teclear lo que falte |
| Fallida (`rehusado`, `error_de_proveedor`, `tope_de_tiempo`) | El mensaje de la API; ninguna propuesta | «Teclear la observación» (y «Leer otra vez») |
| Línea ya decidida (409) | «Ya se decidió»: la línea quedó como la API dice; no se rompe nada | Seguir con las demás |
| Línea aceptada o editada | «Observación n.º N anotada», con el aviso de la tasa si lo hay (no bloquea) | «Ver el estudio de {insumo}» |
| Línea rechazada | La línea queda marcada, sin anotar nada | Seguir con las demás |
| Sin permiso | La pestaña no se pinta (quien solo revisa no la ve) | — |
| Éxito (sin líneas pendientes) | Se queda en pantalla con lo que se anotó | «Leer otra cotización» |

Un error nunca borra lo escrito (el texto pegado y lo tecleado en «Editar» se conservan).

## 9. Supuestos de negocio (por confirmar)

| # | Supuesto | Quién lo confirma |
|---|---|---|
| S1 | Una cotización sin fecha se anota con la de hoy (se dice en la línea y «Editar» permite cambiarla) | Eugenio |
| S2 | Un insumo con otra unidad que la cotización («saco» frente a «kg») entra **sin convertir**; la pantalla muestra las dos unidades y lo advierte antes de aceptar (P11 del diseño) | Eugenio |
| S3 | En una línea rechazada, que no trae moneda, el formulario arranca en bolívares (Bs) | Eugenio |
| S4 | La pantalla es una pestaña del estudio y no un diálogo: una captura larga y repetida va en página (UX-23) y conserva la lectura al ir al estudio y volver | Eugenio |

## 10. Las pruebas que lo fijan

`frontend-desktop/src/paginas/mercado/LeerCotizacion.test.tsx` (vitest):
- sin IA, el botón explica por qué (el texto de la categoría) y «Teclear la observación» lleva al estudio de compra;
- cada línea pide el insumo: «Aceptar» sin insumo dice qué falta, lleva el foco al campo y no envía nada;
- las líneas rechazadas y las ilegibles ofrecen «Teclear esta línea», con el formulario ya lleno;
- aceptar, editar y rechazar llaman a las rutas de T9 con el cuerpo exacto; el 409 se muestra como «Ya se decidió» y
  no rompe;
- el aviso de la tasa se muestra y no bloquea;
- la unidad del insumo va junto a la de la propuesta y avisa si son distintas;
- los estados completa, incompleta, fallida y en curso muestran su mensaje y su paso siguiente;
- accesibilidad: el foco, el teclado, los roles y las etiquetas, y el anuncio de cada estado;
- los controles visibles por omisión son 8 o menos; el éxito muestra el paso siguiente; un error no borra lo escrito.
