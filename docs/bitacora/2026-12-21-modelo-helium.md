# 2026-12-21: el modelo de la medición pasa de Gemini 4 Hydrogen a Gemini Helium

**Decisión de Eugenio (2026-12-21):** «haz el cambio si». Rama `feature/modelo-helium`, sobre `feature/peldano-3`
(`ae855ee2`). Este registro es la base del acta del **séptimo re-congelado**, que también lleva F9 (las imágenes) y se
cierra con árbitro antes del peldaño 3 (sello del 2027-01-08).

## Lo que pasó en el peldaño 1

- Carpeta `C:\SiliceCorridas\peldano-1` (fuera del repositorio): 6 peticiones a `gemini-4-hydrogen`, 3 a las 12:15 y 3
  a las 12:18. Las 6 respondieron **503 UNAVAILABLE**: «This model is currently experiencing high demand».
- A la segunda ronda, la regla de 2 rondas por clave (`scripts/medicion_ia/corrida.py`, `RONDAS_POR_CLAVE`) detuvo la
  corrida, como estaba previsto.
- AI Studio, en la página de uso del proyecto de Eugenio: 6 solicitudes, todas con error 503, 2.802 fichas de entrada y
  0 de salida. En la de límites, Hydrogen quedó en **6 de 20 por día**. **Los 503 se descuentan del cupo diario.**
- No hubo ninguna respuesta. Las instrucciones y la temperatura siguen sin congelar, así que el cambio no invalida nada.

## Lo verificado (WebFetch, 2026-12-21)

| Dato | Valor | Fuente |
|---|---|---|
| Helium sucede a Hydrogen | «Gemini Helium (`gemini-helium`) generally available (GA)», 2026-12-18; «Succeeding `gemini-4-hydrogen`» | https://aistudio.google.com/docs/changelog |
| Hydrogen sigue existiendo | En la lista de modelos, sin fecha de retiro ni redirección | https://aistudio.google.com/docs/models |
| Google redirige modelos viejos | Gemini 4 Argon: obsoleto; desde el 2026-12-15, sus peticiones van a `gemini-4-carbon` | https://aistudio.google.com/docs/models |
| Capa gratuita y precios | Helium: gratis en la capa gratuita; 1,50 / 7,50 USD por millón en la de pago, los mismos de Hydrogen | https://aistudio.google.com/docs/pricing |
| Lo que usa la petición | Razonamiento minimal, low, medium, high y xhigh; salida estructurada y llamadas a funciones; texto, imagen y PDF; 1.048.576 fichas de contexto; caché 0,075 (solo implícita); lotes 0,75 / 3,75 | https://aistudio.google.com/docs/models/gemini-helium |
| Límites de la capa gratuita | Helium: 5 por minuto, 250.000 fichas por minuto, 20 por día, con cupo propio (0 de 20 usados) | AI Studio, «Límites de frecuencia» del proyecto de Eugenio (captura del 2026-12-21) |

**Queda para el peldaño 1 con Helium** (como estaba para Hydrogen): que acepte `generationConfig.responseFormat` con
`$defs` y `anyOf`, `thinkingLevel: LOW`, la temperatura 1,0 y, en B, `parametersJsonSchema` y la firma del turno.

## Lo que cambió

| Archivo | ¿Congelado? | Cambio |
|---|---|---|
| `asistente/proveedores/gemini.py` | No | `MODELO = "gemini-helium"`; comentarios del contrato y de los límites |
| `asistente/precios_ia.json` | **Sí** (`asistente/experimento/protocolo.json:93`) | La entrada `gemini-4-hydrogen` pasa a `gemini-helium`, con los mismos precios, fecha 2026-12-21 y su fuente |
| `docs/fuentes/asistente_verificacion.md` | No | Fila nueva de Helium; la de Hydrogen queda como historia |
| `docs/especificaciones/2026-12-02-corrida-api-design.md` | — | Enmienda al §2 |
| Pruebas y fixtures de `tests/` que nombraban el modelo | No | El nombre nuevo (las respuestas sintéticas, las tarifas de mentira y las grabaciones de ejemplo) |

**Por qué Helium y no un modelo Flash:** los Flash con capa gratuita (`gemini-3.8-flash`, `3.6-flash` y
`3.5-flash-lite`) probablemente estén menos saturados, pero son menos capaces para leer cotizaciones y revisar libros.
Quedan como respaldo, si Helium tampoco responde durante varios días; eso exigiría otra decisión con su acta.

## Pruebas

- Primero en rojo (4): el modelo y el razonamiento, el cuerpo del peldaño 1 y las dos de las tarifas.
- Después, las pruebas de la IA, de la medición, del peldaño 1 y del congelado (`-n 8`): todas en verde salvo
  `test_experimento_congelado_vigente`, que queda **en rojo a propósito** hasta el séptimo re-congelado porque cambió
  `precios_ia.json`.
- `uv run ruff check`: sin hallazgos.

## Pendiente

1. Eugenio repite el peldaño 1 con Helium en una carpeta nueva (`C:\SiliceCorridas\peldano-1b`). La carpeta
   `peldano-1` se conserva: muestra la saturación de Hydrogen.
2. El acta del séptimo re-congelado, con F9 y este cambio, y su árbitro, antes del 2027-01-08.
3. Comprobar que el registro de envíos por clave del peldaño 3 cuenta también las peticiones fallidas, porque Google
   las descuenta del cupo.
