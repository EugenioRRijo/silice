# 2026-12-21: F12, las métricas de la §3.5 que faltaban en el JSON de A

**Pendiente del cronograma** (diseño del peldaño 3, lote 2): «faltan métricas del protocolo §3.5 en el JSON de A:
discordancias IA frente a regla, línea completa correcta, omitidas e inventadas, desglose por formato; se completan
antes del sello del 2027-01-08». Rama `feature/f12-metricas`, sobre `feature/peldano-1-b`.

## Qué se agregó (`scripts/medir_cotizaciones.py`, no congelado)

Tres funciones puras que salen de `aciertos_por_linea`, la cuenta por línea que la medición ya hacía para pass^k, sin
emparejar dos veces:

| Clave del JSON | Cómo se calcula (protocolo §3.5) | En el de la regla | En cada corrida de la IA |
|---|---|---|---|
| `linea_completa_correcta` | líneas emparejadas con precio, moneda y tasa bien / líneas de la verdad, con su intervalo de Wilson | sí | sí |
| `lineas_omitidas` | líneas de la verdad sin pareja / líneas de la verdad (una rechazada por el validador cuenta aquí) | sí | sí |
| `lineas_inventadas` | propuestas sin pareja / propuestas | sí | sí |
| `por_campo_por_formato` | la exactitud por campo de cada formato (texto, pdf, png) | sí | sí |
| `discordancias_con_la_regla` | por campo crítico, las líneas que acierta solo la IA, solo la regla, las dos o ninguna; en todo el banco y solo en texto, porque la regla solo lee texto. Es descriptiva, sin prueba de hipótesis (§6) | — | sí |

- La regla se corre una vez sobre el mismo banco dentro de `_carga_ia`, para la otra mitad de las discordancias.
- La cuenta por línea (`por_linea`) no se escribe en el JSON.
- El resumen en pantalla de la IA agrega la línea completa, las omitidas y las inventadas por corrida.

## Pruebas

- `tests/unit/test_metricas_de_a.py` (nuevo, 7 pruebas): oráculos calculados a mano sobre registros construidos,
  incluida la tabla 2×2 casilla por casilla, el caso sin líneas y la verdad que no coincide entre la IA y la regla.
  Primero en rojo (las funciones no existían).
- `tests/unit/test_extractor_ia.py`: una prueba de integración con la grabación de prueba y las cuentas a mano que ya
  usaba la prueba de la tabla por campo. En la corrida 1, 13 de 15 líneas completas y 1 omitida; en la corrida 2, 15
  de 15. Cada tabla de discordancias suma 15.
- `tests/unit/test_linea_base_cotizaciones.py`: la lista exacta de claves del JSON de la regla, con las 4 nuevas.
- Verdes también: banco de evaluación, peldaño 3 y la guardia de mypy estricto.

`sha256_metrica`, la huella de `medir_cotizaciones.py` en el manifiesto, cambia con esto. Por eso tenía que entrar
antes del sello.

## Adenda (2026-12-24): «sin emparejar dos veces» no era cierto, y ya lo es (F6)

La revisión de #254 (F6) vio que `_una_corrida_ia` volvía a llamar a `aciertos_por_linea` con lo que `_resultado` ya
había guardado en `una["por_linea"]`. Desde `fix/revisiones-cadena` usa `una["por_linea"]`: una sola cuenta por línea por
cotización, como decía esta bitácora. El comportamiento no cambia (las pruebas de `tests/unit/test_extractor_ia.py`
siguen igual). En la misma rama, las métricas por línea salen también por formato y solo en texto, omitidas e inventadas
llevan su intervalo de Wilson y `lineas_propuestas` de la corrida es el mismo denominador de las inventadas
(`docs/bitacora/2026-12-24-revisiones-cadena.md`).
