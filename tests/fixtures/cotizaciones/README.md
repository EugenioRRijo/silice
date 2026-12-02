# Banco ficticio de cotizaciones (capacidad A, tarjeta E0-03)

Cotizaciones de proveedores **inventadas** para medir la lectura de cotizaciones (C3) contra su
línea base por reglas. Los proveedores, insumos, montos, tasas y fechas son ficticios; no salen de
ninguna empresa (NORMAS §1).

- `COT-NNN.txt`: la cotización en texto (chat de WhatsApp, mensaje pegado o nota firmada).
- `COT-NNN.json`: su verdad, una línea por insumo con `insumo`, `unidad`, `precio`, `moneda`,
  `tasa_declarada`, `fecha`, `validez_dias`, `proveedor`, `iva_incluido` y `flete_aparte`.
- `indice.json`: la semilla y la lista de cotizaciones con su formato.

Las cotizaciones en **PDF** y en **imagen PNG** tienen aquí solo su verdad: el PDF no se versiona
fuera de la lista blanca de `scripts/meta_datos.py` (D4). El banco completo se genera fuera del
repositorio con la misma semilla:

```powershell
uv run python scripts/medicion_ia/banco_cotizaciones.py --destino D:/medicion/banco
```

Esta carpeta se regenera, no se edita a mano (una prueba compara cada archivo con la salida del
generador):

```powershell
uv run python scripts/medicion_ia/banco_cotizaciones.py --destino tests/fixtures/cotizaciones --sin-binarios
```

Es un banco **de desarrollo**. La exactitud de la línea base sobre él es una **cota optimista**: el
mismo autor escribió el generador y las reglas, así que el banco trae sobre todo escrituras que las
reglas ya prevén. La cifra oficial sale del banco sembrado a ciegas que fija el protocolo de
evaluación (E0-02).
