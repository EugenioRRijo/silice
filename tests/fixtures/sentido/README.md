# Banco ficticio de errores de sentido (capacidad B, tarjeta E0-04)

APU **inventados** para medir la revisión de sentido (C2) contra su línea base por palabras clave.
Los libros se construyen con `tests/fixtures/libros_empresa.py` (obra, insumos y partidas
ficticios; no salen de ninguna empresa, NORMAS §1), se leen con el único lector
(`adapters/hoja_empresa/lector.py`) y se siembran con una semilla fija.

- `LIB-nn.json`: la **vista** de cada partida, lo que C2 recibe y nada más: fila del PRESUPUESTO,
  descripción, unidad, hoja APU, rendimiento e insumos con su cantidad, **sin precios**; cada
  dato con su celda `HOJA!CELDA`. Las cifras van con coma decimal.
- `clave.json`: un error por partida sembrada, con el libro, la fila, el tipo
  (`componente_faltante`, `rendimiento_fuera_de_rango`, `unidad_incorrecta` o
  `partida_duplicada`), qué se cambió, el valor original, las celdas y, en la duplicada, la fila
  de la partida original (`par`).
- `indice.json`: la semilla, los libros y la clave.

Los `.xlsx` no se versionan (`scripts/meta_datos.py`, D4); el banco completo, con los libros, se
genera fuera del repositorio con la misma semilla:

```powershell
uv run python scripts/medicion_ia/banco_sentido.py --destino D:/medicion/sentido
```

Esta carpeta se regenera, no se edita a mano (una prueba compara cada archivo con la salida del
generador):

```powershell
uv run python scripts/medicion_ia/banco_sentido.py --destino tests/fixtures/sentido --sin-libros
```

Se mide con `scripts/medir_sentido.py --banco tests/fixtures/sentido --salida <carpeta fuera>`.

Es un banco **de DESARROLLO**. La detección de la línea base (o de cualquier revisor) sobre él es
una **COTA OPTIMISTA**: el mismo autor escribió la siembra y las palabras clave, así que el banco
trae sobre todo lo que las reglas ya prevén (cada oficio tiene una redacción sin su palabra, pero
también la escribió el mismo autor). La cifra oficial sale de la siembra a ciegas de Nicolaz sobre
libros que él construye (protocolo de evaluación, §4.3).
