# 2026-12-23: PDF, dos bombas de descompresión que pasaban las defensas (D1 y D2)

Rama `fix/pdf-bombas`, sobre `feature/f9-imagenes` (`c8c3f28f`). Encargo del orquestador después de
la tercera revisión de seguridad independiente del lector de PDF (`adapters/hoja_empresa/pdf.py`,
con las defensas de `pdf_flujos.py`). Los dos huecos son anteriores a F9.

## Los hallazgos

- **D1 (media). Un `/ObjStm` al que solo llega el `/Info` lo inflaba `pdfplumber.open` sin tope.**
  `PDF.__init__` de pdfplumber 0.11.10 resuelve cada valor del `/Info` con `resolve_and_decode`
  (`pdfplumber/pdf.py:56-60`). La pasada acotada (`paginas_con_tope`, C1 de la segunda revisión)
  solo inflaba los flujos de objetos que tocan el catálogo y el árbol de páginas. El rechazo
  llegaba después, en la pasada de reparación, y solo en `capa_de_texto`: `leer_pdf_simple` y
  `leer_totales_impresos` aceptaban el PDF.
  - El hueco era más ancho que el `/Info`. pdfplumber resuelve al construir cada página
    `TrimBox`, `BleedBox` y `ArtBox` (`pdfplumber/page.py:205` y `:219`), y pdfminer, al leer, las
    fuentes (anchos, descriptores, descendientes) y el resto de los recursos. Cualquiera de esos
    objetos puede vivir en un `/ObjStm` que el árbol de páginas no toca.
- **D2 (media, desde T9). El programa de una fuente se inflaba sin tope y el PDF se aceptaba.**
  pdfminer decodifica `/FontFile` cuando una Type1 (o una TrueType simple) no trae `/Encoding`
  (`pdfminer/pdffont.py:1064-1068`), y `/FontFile2` en toda fuente CID (`:1134-1136`). Lo hace al
  cargar los recursos de la página, aunque el texto no use la fuente. `_hijos_de_recursos` solo
  seguía el `ToUnicode`.

## Lo que elegí y por qué

### D1: cada flujo que nombran las referencias cruzadas en flujo pasa por el tope

`paginas_con_tope` (`pdf_flujos.py:117`) llama ahora a `_inflar_flujos_de_objetos` (`:128`)
después de abrir el documento acotado y antes de contar las páginas. Para cada tabla en flujo
(`PDFXRefStream`), `_flujos_que_guardan_objetos` (`:149`) junta los números de flujo de las
entradas de tipo 2. Cada uno se decodifica en el documento acotado (`getobj(n).get_data()`), así
que pasa por `_FlujoAcotado.decode`, es decir, por `_inflar_con_tope` contra el mismo `_Presupuesto`
de la pasada. Lo decodificado queda guardado en el flujo, y el árbol de páginas no lo cuenta dos
veces. `_abrir` ya llamaba a la pasada antes que pdfplumber y PDFium: no cambió.

- **Por qué así.** pdfminer solo infla un flujo de objetos cuando alguien pide un objeto de tipo 2
  (`PDFDocument.getobj`, `pdfminer/pdfdocument.py:853`, llama a `_getobj_objstm`, `:769`, y este a
  `_get_objects`, que infla en `:793`), o al cargar la tabla de un lector que repara
  (`PDFXRefFallback.load`, `:243`, que ya va acotada). Si cada flujo que nombra una entrada de
  tipo 2 pasó por el tope, da igual qué camino lo pida después: el `/Info`, una caja de página, una
  fuente o un recurso. Es la sugerencia del revisor («recorrer todos los objid de todos los xrefs y
  resolver cada uno con el mismo presupuesto»), recorriendo entradas en vez de objid.
- **Por qué no `get_objids`.** `PDFXRefStream.get_objids` de pdfminer 20260107 relee cada tramo de
  `/Index` desde la primera entrada de los datos (`offset = self.entlen * i`, con `i` que vuelve a
  0 en cada tramo, `pdfdocument.py:302`). Con dos tramos, para el primer objeto del segundo mira la
  entrada 0, que está libre, y se lo salta. `get_pos` (`:308`), el que usa pdfplumber al resolver,
  cuenta los tramos uno tras otro y sí lo encuentra. La prueba arma justo ese caso.
  `_flujos_que_guardan_objetos` lee las entradas como `get_pos`: con cuentas no negativas, los
  tramos ocupan en orden las entradas de la 0 a la suma de las cuentas.
- **Por qué se rechaza un `/W` o un `/Index` con números negativos** (`_no_negativo`, `:170`). Con
  una cuenta negativa, `get_pos` acumula un índice negativo y lee entradas desde el final de los
  datos (el corte de Python), fuera de las que suman las cuentas. La norma no admite cuentas
  negativas. Rechazarlo como ilegible es más simple y más seguro que imitar esa aritmética.
- **Lo que no se puede leer no se rechaza aquí.** Una entrada de tipo 2 que nombra un flujo que no
  existe (un PDF descuidado) se salta: `except Exception: continue`, salvo `FlujoDemasiadoGrande`,
  que sube. Lo decide el lector que necesite ese objeto.
- **Costo.** Un recorrido por las entradas de cada tabla en flujo, ya inflada con el tope. En un
  PDF de la empresa son cientos o miles. Solo se leen los flujos de tipo 2 distintos, no cada
  objeto.
- **Se descartó correr antes la pasada de reparación** (la otra opción del revisor).
  `PDFXRefFallback` busca `N 0 obj` al principio de cada línea, y en ese modo el analizador no usa
  `/Length`: lee hasta la línea que contiene `endstream` (`pdfminer/pdfparser.py:87-120`). Un
  `/ObjStm` a mitad de línea no se ve, y uno con `endstream` dentro de sus bytes comprimidos se
  lee recortado. En los dos casos la lectura normal lo inflaría entero.
- **También se descartó que pdfplumber lea sobre el documento acotado** (una subclase de
  `pdfplumber.PDF` con el analizador de la pasada). Cubriría de raíz todo lo que pdfminer
  decodifique, pero copia el `__init__` interno de pdfplumber y cambia cuándo llega el rechazo
  (dentro de la lectura, envuelto en `PdfminerException`). Queda como salida si aparecen más
  caminos.

### D2: el programa de cada fuente cuenta en el presupuesto

`_hijos_de_recursos` (`pdf_flujos.py:196`) llama a `_flujos_de_fuente` (`:218`). De cada fuente, y
de cada una que desciende de una Type0 (`DescendantFonts`, una vez cada una), devuelve su
`ToUnicode` y `FontFile`, `FontFile2` y `FontFile3` de su `FontDescriptor` (`_PROGRAMAS_DE_FUENTE`,
`:215`). `vigilar_flujos` los infla con tope contra su presupuesto, como al contenido.

- Se cuentan siempre, también cuando pdfminer no los decodifica (una Type1 con `/Encoding`, una de
  las 14 estándar, una TrueType simple con `FontFile2`). Es más simple que imitar las condiciones de
  pdfminer y nunca cuenta de menos.
- `FontFile3` hoy no lo lee pdfminer: la clase `CFFFont` existe, pero no se usa. Cuenta igual, por
  si una versión nueva lo lee, como sugirió el revisor.
- El `ToUnicode` de una fuente descendiente también cuenta: pdfminer lo usa cuando la Type0 no
  trae el suyo (`pdfminer/pdfinterp.py:243-245`).
- Costo para un PDF legítimo: una fuente incrustada como subconjunto pesa decenas de KiB, y
  completa, unos pocos MiB. Cabe holgada en los 32 MiB; el comentario de `MAX_BYTES_INFLADOS`
  (`pdf.py:101`) lo dice ahora.

Archivos tocados: `adapters/hoja_empresa/pdf_flujos.py` (el arreglo) y `adapters/hoja_empresa/pdf.py`
(solo comentarios). Ninguno está congelado ni sellado. Sin dependencias nuevas.

## Las pruebas

En `tests/unit/test_pdf_bomba_de_descompresion.py`, con un presupuesto de 20.000 bytes inyectado
(monkeypatch): ninguna infla más de unos KiB. Los PDF se arman a mano en
`tests/fixtures/pdf_paginas.py`:

- `pdf_con_info_en_flujos_de_objetos(*rellenos, huerfana=False)`: un `/Info` con un valor por
  relleno, cada uno en su `/ObjStm`, en el segundo tramo del `/Index`. Con `huerfana`, además, un
  objeto que nadie pide en un flujo que no existe.
- `pdf_con_fuente_incrustada(relleno, cid=False)`: una segunda fuente en los recursos de la página,
  una Type1 sin `/Encoding` con `/FontFile`, o una Type0 que desciende a una CIDFontType2 con
  `/FontFile2`.
- `pdf_con_tramo_negativo(relleno)`: el valor del `/Info` solo se alcanza con
  `/Index [9 -2 9 1 0 9]`.

Los casos:

1. Cada bomba (D1, D2 Type1 y D2 CID) de 30.000 bytes, en los tres lectores: `ArchivoRechazado`
   («se infla») y pdfminer no infló nada de más de 20.000 bytes. Que se rechace no alcanza, porque
   en `capa_de_texto` el D1 ya se rechazaba, tarde. Lo mide la espía `mayor_inflado_sin_tope`, que
   envuelve `PDFStream.decode` y guarda el flujo más grande que pdfminer decodificó de verdad.
2. La misma bomba de 10.000 bytes se lee en los tres lectores, y `capa_de_texto` saca «Pagina 1».
3. Dos `/ObjStm` de 12.000 bytes en el `/Info`: cada uno pasa solo, y juntos se rechazan
   (24.000 > 20.000). El presupuesto es del documento.
4. El `/Index` con una cuenta negativa se rechaza en los tres lectores, como ilegible, sin que
   pdfminer infle de más.
5. Una entrada en un flujo de objetos que no existe no impide leer.

En rojo, antes del código (resumen de la salida literal):

```
..................FFFFFFFFF............F                                 [100%]
E   AssertionError: pdfminer la infló sin tope antes del rechazo
    assert 30017 <= 20000
E   Failed: DID NOT RAISE ArchivoRechazado            (las otras 8 bombas)
E   Failed: DID NOT RAISE ArchivoRechazado            (los dos flujos que comparten el presupuesto)
10 failed, 30 passed
```

Los casos 4 y 5 los escribí después del código y los vi en rojo contra su mutante. Sin la regla de
los negativos, la bomba pasa (`DID NOT RAISE` en dos lectores; en `capa_de_texto`, el rechazo tardío,
«se infla»). Con `raise` en vez de `continue`, el PDF descuidado se rechaza
(`PDFObjectNotFound: 99`).

## Las mediciones

Con las bombas del revisor (`hacer_bomba_info.py` y `hacer_bomba_fuente.py`, 400 MiB) y una CID
armada igual, fuera del repositorio. Lector `capa_de_texto`; pico de tracemalloc y pico del conjunto
de trabajo del proceso (Windows):

| Bomba (unos 408 KB) | Antes | Después |
|---|---|---|
| D1, `/Info` → `/ObjStm` | rechazada tarde: 11,92 s; 838 MiB (tracemalloc), 842 MiB (proceso) | rechazada: 1,40 s; 46 MiB, 103 MiB |
| D2, Type1 con `/FontFile` | **aceptada**: 11,66 s; 840 MiB, 854 MiB | rechazada: 1,19 s; 46 MiB, 103 MiB |
| D2, CID con `/FontFile2` | **aceptada**: 4,06 s; 840 MiB, 854 MiB | rechazada: 1,26 s; 46 MiB, 103 MiB |

Después del arreglo, `leer_pdf_simple` y `leer_totales_impresos` también rechazan las tres, entre
1,21 y 1,38 s y con 46 MiB. El revisor había medido el D1 en 10,9 s y 834 MiB, y el D2 en 9,8 s y
843 MiB.

## Lo que queda fuera

Al construir encontré tres huecos más del mismo tope, anteriores a F9 y con otra causa:
`_inflar_con_tope` no imita entero a `PDFStream.decode` de pdfminer. Los comprobé con sondas fuera
del repositorio, con un presupuesto de 20.000 bytes, `capa_de_texto` y la misma espía:

- **E1. Un PDF cifrado que esconde el `/Encrypt`.** Con clave de usuario vacía y el trailer escrito
  `/Encr#79pt` (un nombre con escape que pdfminer lee como `Encrypt`), `_verificar_bytes`
  (`pdf.py:139`) no lo ve en los bytes crudos. pdfminer descifra (`pdfminer/pdftypes.py:318`), y
  `_inflar_con_tope` mide el texto cifrado: zlib falla al primer byte, cuenta 0 y deja pasar. Un
  contenido de 30.085 bytes se infló sin tope y el PDF se leyó. Afecta a todo lo que mide
  `vigilar_flujos` (contenido, formularios y fuentes), no solo a D2. Por la misma razón debería
  alcanzar a los flujos de objetos de la pasada acotada (D1), porque `_FlujoAcotado` mide antes de
  que pdfminer descifre; eso no lo probé. Arreglo sugerido: descifrar antes de medir, como `decode`.
- **E2. `CCITTFaxDecode`.** `_decodificar` lo deja pasar con su tamaño crudo, pero pdfminer lo
  expande (`pdfminer/pdftypes.py:348`): cada bit puede ser una fila de `Columns/8` bytes, y el
  decodificador recorre cada píxel en Python. 200 bytes con `/Columns 8000` se inflaron a
  1.600.000 bytes en 26,7 s, y el PDF se leyó. Arreglo sugerido: rechazar ese filtro en los flujos
  que se miden (contenido, formularios, fuentes, `/XRef` y `/ObjStm`). Es un filtro de imágenes de
  1 bit y ninguno de ellos lo usa de verdad.
- **E3. El predictor PNG.** `apply_png_predictor` arma `list(b"\x00" * columns)` antes de mirar los
  datos (`pdfminer/utils.py:171`), y `_inflar_con_tope` no mira `/DecodeParms`. Un PDF de 670 bytes
  con `/Predictor 12 /Columns 10000000` llevó el pico de tracemalloc de 11 a 96 MiB, y crece en
  proporción a `Columns`. Arreglo sugerido: acotar `Columns` (y lo que pdfminer arma con él) contra
  el presupuesto.

Los tres comparten causa y piden un solo diseño: que el inflado con tope imite a `decode` entero
(descifrado, cada filtro y los predictores). No entran en este encargo; quedan para un lote propio,
con su revisión.

Siguen sin cubrir, como antes:

- El tiempo de CPU. El tope acota la memoria y lo que se infla, no el tiempo de interpretar: un PDF
  que llega al tope puede tardar decenas de segundos en pdfminer.
- PDFium decodifica al contar las páginas lo que necesita según su propia lectura de las
  referencias cruzadas; la pasada acotada usa la de pdfminer.
- Un PDF cifrado con clave vacía y el `/Encrypt` escondido se lee en vez de rechazarse. Si E1 se
  arregla midiendo después de descifrar, deja de ser una bomba, pero sigue siendo un PDF cifrado
  que la regla de `_verificar_bytes` quería rechazar.

## La suite

Antes, lo cercano: las pruebas tocadas y las de PDF (`test_hoja_empresa_pdf`, `test_hallazgos_pdf`,
`test_api_hoja_pdf`, el informe PDF y la hoja del libro), cotizaciones de entrada y de servicio,
`test_asistente_cota_de_costo`, `test_mypy_estricto`, `test_arquitectura` y
`test_arquitectura_asistente` dieron 1.258 verdes (antes de los casos 4 y 5).

La suite completa (`uv run --no-sync pytest -W error -q -n auto --dist loadfile`, sobre `107c210f`):
19.021 pruebas, 19.019 verdes y 2 rojas, sin errores ni omitidas. Las conté en la línea de avance:
el `-q` de `addopts` más el de la orden quitan la línea final de cuentas.

- `test_experimento_congelado_vigente`: la esperada, roja a propósito hasta el re-congelado.
- `test_arranque_real.py::test_arranca_en_el_bucle_local_y_se_detiene`: la inestable conocida de
  arranque («Uvicorn no respondió en 150 s», con el lanzador terminado en 1). Sola pasa: 1 verde en
  33 s.

Después de la suite, la prueba de los dos flujos que comparten el presupuesto tenía una afirmación
débil (`assert capa_de_texto(...)` sobre una tupla, siempre verdadera). Ahora exige que se lea la
página (`leer_totales_impresos(...).paginas == 1`). El archivo de bombas da 44 verdes, y las pruebas
que leen la documentación, 351 verdes con esta entrada. `ruff check .` queda limpio y
`meta_datos.py` da 4 de 4.
