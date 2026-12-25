# 2026-12-24: tres hallazgos abiertos (lectura de PDF, dependencias y tamaño de los libros)

Los dos primeros salieron mientras se preparaba la fusión de la cadena de la medición (#261 y #262);
el tercero, el 2026-12-25, de la revisión de seguridad de la
[recepción de los bancos](2026-12-25-recibir-bancos.md). Ninguno afecta la medición. Quedan aquí con su
medida y una recomendación; no se cambió código.

## 1. Un PDF pequeño puede hacer gastar a pdfminer sin tope, aunque sus flujos pesen poco

El tope de `adapters/hoja_empresa/pdf_flujos.py` acota cuánto se **infla** un PDF. No acota lo que
pdfminer hace al **interpretar** lo inflado. Hay al menos tres lugares donde recorre un rango cuyo
tamaño lo escribe el PDF: los anchos `/W` de una fuente CID (`get_widths`), los rangos de un
`ToUnicode` (`CMapParser`) y la tabla `cmap` de una fuente TrueType (E4).

Medido con `capa_de_texto` sobre PDF construidos de 1,3 a 1,4 KB, con rangos chicos a propósito
(tiempos con `tracemalloc` encendido, que los alarga):

| Caso | Rango de 100.000 | Rango de 400.000 |
|---|---|---|
| Anchos `/W` | 0,4 s; 10 MiB | 1,3 s; 41 MiB |
| `ToUnicode` | 5,9 s; 15 MiB | 23,1 s; 61 MiB |
| `cmap` formato 12 | 0,9 s; 24 MiB | 3,1 s; 96 MiB |

Los tres PDF se leyeron: nada los rechaza. El formato admite rangos de hasta 4.294.967.296.

**Qué cambia.** El lote previsto para E1 a E4 ([bitácora de D1 y D2](2026-12-23-pdf-bombas-d1-d2.md),
«Lo que queda fuera») no cerraría el problema. Las defensas de este módulo parten de la misma idea,
predecir lo que pdfminer va a gastar, y cada revisión de seguridad ha encontrado otro camino que la
predicción no veía.

**Recomendación.** No parchar E1 a E4 uno por uno. Leer el PDF en un proceso aparte, con tope de
memoria y de tiempo puestos por el sistema operativo: si se pasa, el proceso muere y Sílice dice que
no pudo leer el PDF. Hacerlo **después de la corrida oficial** (termina el 2027-01-23) y antes del
cierre del código, porque:

- la corrida solo lee PDF construidos por el proyecto;
- Sílice corre en el equipo de quien la usa: un PDF así cuelga su programa, no toca los datos de otros;
- lanzar un proceso por cada PDF es una pieza nueva en el camino de lectura de A, y conviene no
  estrenarla con el código a punto de sellarse.

## 2. Las alertas de dependencias que siguen abiertas

### Python: la capa de similitud espera a la defensa

`pip-audit` sobre el candado entero da 42 abiertas: 39 de `filelock`, 1 de `setuptools`, 1 de
`transformers` y 1 de `pillow`. La de `pillow` es la única que viaja en el instalador básico, y tiene
su excepción con vencimiento ([bitácora](2026-12-24-repeticion-diaria-y-pillow.md), §2).

Cerrar las de `filelock` obliga a subir `huggingface-hub`, y la de `transformers` obliga además a
subir `sentence-transformers`. #193 dejó esas dos librerías quietas hasta la defensa porque tocan la
similitud de partidas, y la decisión se mantiene. Se probó en una rama local que con las cinco al día
solo queda la de `pillow`; no se subió.

### Interfaz: seis paquetes, y ninguno alcanza al producto

`npm audit` corre en la CI sin bloquear. El 2026-12-24 da seis paquetes con alertas:

| Paquete | Gravedad | Por qué no alcanza a Sílice |
|---|---|---|
| `cross-spawn` 7.0.6 | Crítica | Solo desarrollo (eslint y jscpd) |
| `parse5` 8.0.1 | Alta | Solo desarrollo (jsdom) |
| `minimatch` 10.2.6 | Moderada | Solo desarrollo (eslint) |
| `dompurify` 3.4.17 | Alta | Lo trae `@carbon/charts`, que limpia con `ALLOWED_TAGS: []`. La falla está en la opción `SAFE_FOR_TEMPLATES`, que no activa |
| `es-toolkit` 1.52.0 | Alta | Lo trae `@carbon/react`, que solo usa `debounce` y `throttle`. La falla está en `template` |
| `react-router` 7.18.4 | Alta | Las dos fallas son del lado del servidor. Sílice usa `HashRouter`, en el navegador |

**Recomendación.** Subirlos en un solo lote de versiones menores después de la corrida oficial, junto
con los PR de Dependabot #237 a #245. De esos nueve, tres fallan en la CI: #240 (fastapi) y #243
(ifctester), en «pruebas»; #244 (univer), en «construir y probar (basico)» y en «interfaz».

## 3. La guardia de los libros cree el tamaño que declara cada pieza

Un `.xlsx` es un `.zip`, y el `.zip` declara cuánto ocupa cada pieza ya descomprimida.
`adapters/hoja_empresa/guardia.py` rechaza el libro que declara más de 60 MiB en total o 30 MiB en una
pieza. Su documentación dice que lo declarado es «una cota superior fiable de lo que openpyxl
descomprime». **No lo es:** cuando openpyxl pide una pieza entera, `zipfile` la infla primero (hasta
casi 2 GiB de una vez en Python 3.13) y después la corta al tamaño declarado, sin avisar.

Medido con libros inventados que esconden espacios en `xl/styles.xml` y declaran un tamaño pequeño. La
guardia los acepta todos:

| Lo que esconde la pieza | Peso del archivo | Memoria máxima del proceso al abrirlo | Tiempo |
|---|---|---|---|
| Nada | 5 KiB | 509 MiB | 0 s |
| 100 MiB | 104 KiB | 719 MiB | 0,6 s |
| 500 MiB | 502 KiB | 1.569 MiB | 2,7 s |
| 1.000 MiB | 1.000 KiB | 2.585 MiB | 5,6 s |

La memoria es la que el proceso le pide a Windows; los primeros 509 MiB son del programa ya cargado.

**A quién alcanza.** A quien abra en su equipo un libro hecho con mala intención. Sílice puede quedarse
sin memoria y cerrarse; no se leen ni se cambian datos.

**Recomendación.** Que la guardia descomprima cada pieza por su cuenta, hasta lo que declara más un
byte, y rechace el libro si hay más. Hacerlo **después de la corrida oficial**: la medición de B lee los
libros por este mismo camino, y no conviene cambiarlo en vísperas del sello. La recepción de los bancos
ya no infla de más sus propios `.zip`: de cada pieza pide solo lo que declara
(`scripts/medicion_ia/entrega/archivos.py`).
