# 2026-12-21: F11, la revisión de sentido (B) en el peldaño 1

**Pedido de Eugenio:** probar A y B con Gemini («quiero probar un presupuesto o cualquier cosa con el modelo A y B
de gemini»), y seguir con los pendientes del cronograma. F11 está en el diseño del peldaño 3 (lote 2): «se agrega B
al peldaño 1 (1 libro de desarrollo, 2 peticiones; gratis) y Eugenio lo corre otra vez». Rama `feature/peldano-1-b`,
sobre `feature/modelo-helium`.

## Qué hace

1. A, como antes: 3 cotizaciones con su huella fijada, como mucho 3 peticiones por vez.
2. Con A completa, B: el libro `LIB-01` del banco de desarrollo de sentido, k = 1, como mucho
   `MAXIMO_DE_B` = `TopesDeRevision().turnos` = 2 peticiones (el turno 1 y el de corrección).
3. **Cada fase tiene su cupo:** un cliente con límite propio por fase, para que los reintentos de A no gasten los
   turnos de B. La prueba lo cubre: con un 503 en A, salen 3 de A y ninguna de B.
4. Las rondas de B son las del peldaño 3 (`ronda_de_sentido` y `correr_ronda`). A se corre conociendo las
   peticiones de B que faltan (S3 del peldaño 3), así que un corte a mitad de B se reanuda sin reenviar nada.
5. El informe agrega «Revisión de sentido (B)»: cada turno con lo que respondió, las funciones que pidió el modelo,
   el uso y el `modelVersion`, y al final el resultado (cómo terminó, avisos aceptados, rechazados, repetidos,
   descartados y turnos). Si A no terminó, dice que B espera.

## El libro de B y por qué no lleva huella fija

El `.xlsx` no se versiona (`scripts/meta_datos.py`, D4) y no sale idéntico byte a byte. Se generó dos veces con la
misma semilla: mismo tamaño, otra huella, porque lleva su fecha dentro. Por eso no puede llevar una huella fija como
las cotizaciones de A (P5). Lo que se hizo:

- El peldaño lo genera en `<carpeta de la corrida>/banco-b` con la semilla del banco de desarrollo (fuera del
  repositorio; `generar_banco` lo exige).
- Antes de enviar **nada** (tampoco A), la vista de `LIB-01` leída del `.xlsx` con el lector del producto
  (`vista_del_xlsx`, nueva y pública en `banco_sentido.py`) tiene que ser igual a la versionada en
  `tests/fixtures/sentido/LIB-01.json`. Esa vista es lo que se envía, así que el ancla queda en el contenido y no en
  los bytes.
- El banco se abre sellado con su manifiesto (`manifiesto_de_b` y `BancoSellado.abrir`), para que el libro sea un
  `CasoConstruido` y salga con D2 = «No».

## Pruebas

- `tests/unit/test_peldano_1_b.py`, nuevo, con 8 pruebas: A y después B; dos turnos como mucho (5 peticiones); sin
  A completa no sale B; con otra vista no sale nada; el banco se escribe en la carpeta de la corrida; los reintentos
  de A no gastan B; reanudar no reenvía; la clave no sale.
- Primero en rojo (6 de 7 por la razón esperada). En la primera versión había un cupo único de 5 por vez, y la
  prueba de A con 503 mostró que A se gastaba los lugares de B; de ahí salió el cupo por fase.
- `tests/unit/test_peldano_1.py`: sus 43 pruebas son de A y pasan con `con_b=False` en su ayudante, porque su doble
  de Google solo contesta lecturas.

## Lo que no cambia

Ningún archivo congelado ni sellado. `peldano_1.py` sigue en mypy estricto. Los 19 errores de mypy de
`banco_sentido.py` (líneas 646 y 732) ya estaban: ese archivo no está en la lista estricta.
