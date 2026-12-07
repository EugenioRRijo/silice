# Lo sellado tras `medicion-v1` (2026-12-06)

**Rama:** `feature/sellado-tras-medicion`, que sale de `feature/deuda-d1` (788a07ad). No se ha subido.

**Decisión:** Eugenio decidió el 2026-12-06 «Adelantar ya». Se hace lo sellado (la tarea 5 de D-1, `a_decimal` y
AUD-E5) y al final va **un solo** re-congelado con acta.

Esta rama todavía no hace el re-congelado, y tampoco parte `composicion.py` ni `adapters/hoja_empresa/reglas.py`.
Las sesiones con personas siguen usando `medicion-v1`.

## Lo hecho, por tarea

| Tarea | Commits (rojo → verde) | Qué cambia |
|---|---|---|
| Tarea 5 de D-1 (A1) | `08385be3` → `65839dc6` | `_umbral` de `api/rutas/libros.py` lee con `decimal_de_maquina`. Un trinquete nuevo, `tests/unit/test_frontera_decimales_api.py`, vigila la frontera: 6 `PERMITIDOS`, medidos hoy |
| Unión del `_rechazo` de los libros | `c3d8995f` → `ffcbad65`, y `31c0590d` | El `_rechazo` de libros es ahora una línea que delega en `api.errores.rechazo` y le pasa `ERRORES_DEL_USUARIO`. `31c0590d` devolvió `libros.py` a 993 líneas: la primera versión lo dejaba en 1018 |
| `a_decimal` | `03599b44` → `305a31b4` | Lee con la regla única: con coma usa `cifra_escrita`; sin coma, `decimal_de_maquina` |
| L5 | `bff21364` → `c08b7af9` | `plan_desde_filas` rechaza los períodos con la misma etiqueta |
| L7 | `dd686793` → `9dc3d795`; revisión: `024fd9ac` → `29e4cc0b` | Un recorrido declarado no va a dos destinos. El mensaje dice qué tramo es y cómo corregirlo |
| Tildes del 422 de guardar | — | Ya estaban hechas desde el re-congelado 2 del 2026-11-13 (acta, punto 4). La nota de ESTADO §5.3 está desactualizada |
| AUD-E5 | `73cb3c60` (rojo); `7d75470a` (antes de partir); `f50433c9` (partición) | `aplicacion/hoja.py` (3.235 líneas) pasa a ser el paquete `aplicacion/hoja/` |
| Revisión de ECC, punto 2 | `7d6a90de` → `a498eb08` | `PATRON_NUMERO` exige las cifras `[0-9]`. Antes, un dígito arábigo llegaba a `a_decimal`, que lanzaba `CifraInvalida`, y el asistente respondía con un 500 |

**Detalle de AUD-E5:**

- `7d75470a`, antes de partir: `crear_primera_version` busca la obra con `proyecto_por_nombre` y su complejidad baja
  de 15 a 10.
- `f50433c9`, la partición:
  - Las 172 sentencias de primer nivel se movieron tal cual. Su árbol sintáctico es idéntico antes y después.
  - Es un solo commit, no una rebanada por responsabilidad. Cada rebanada dejaba un `__init__` de más de
    1.000 líneas fuera de `MODULOS_GRANDES`.
  - Las pruebas que leen la Hoja por su ruta, y los `monkeypatch`, pasan al módulo donde se busca cada nombre
    (DS-39).

**Corrección de dos mensajes de commit:** `29e4cc0b` y `a498eb08` dicen «136 passed», pero la corrida dio
«125 passed».

## Mapa de `aplicacion/hoja/`

| Módulo | Líneas | Qué vive ahí |
|---|---|---|
| `__init__` | 286 | El docstring nuevo. Reexporta en `__all__` los 109 nombres públicos de antes, más `HojaInvalida` y `CambioEditado` |
| `modelo` | 154 | `Borrador`, `ResultadoHoja`, `EstadoFila`, `cifra_de_celda`, `texto_editable` y `COLUMNAS_CIFRA` |
| `espacio` | 500 | `COLUMNAS`, los rótulos, `filas_desde_espacio` y `espacio_desde_filas` |
| `items` | 153 | Los ítems derivados, sus claves y las cantidades escritas a mano |
| `plan` | 202 | Los parámetros, el plan, la curva y el punto de equilibrio |
| `estado` | 143 | `estado_de_filas` y `estado_de_items` |
| `elaborar` | 157 | `elaborar_hoja`, `elaborar_borrador` y `con_plan_secuencial` |
| `trabajo` | 260 | La edición del APU y `filas_del_presupuesto` |
| `cambios` | 295 | `cambios_entre` |
| `versiones` | 487 | `abrir_version`, el historial y la trazabilidad |
| `guardado` | 452 | Guardar, crear la primera versión, restaurar, cotizar, retirar y convertir |
| `precios` | 255 | `precios_de_version` y `tabla_de_precios` |
| `exportar` | 118 | `exportar_excel` y `excel_de_hoja_en_bytes` |
| `planos` | 306 | Importar un plano DXF o IFC y fusionarlo |

## Cambios de conducta

- **El umbral de los libros.** «5e-2», «+0.05», «.05», «0.0_5» y las cifras arábigas ahora dan 422, con el mismo
  mensaje del rango. Antes se leían como 0,05.
- **`a_decimal`.** «-0», «-0,0» y «-0.000» se leen como 0. Con todo texto que cumple el patrón da lo mismo que antes;
  se comprobó con 3.402.380 textos. Fuera del patrón, «1.234,56» se lee como 1234,56, y «1e3», NaN y «+5» lanzan
  `CifraInvalida`.
- **El esquema del asistente.** Las herramientas rechazan los dígitos que no son 0-9 con `NUMERO_INVALIDO`. Cambia el
  patrón del esquema que ve el modelo.
- **L5.** Dos períodos del plan con la misma etiqueta dan `HojaInvalida`. Antes el reparto se duplicaba sin aviso.
- **L7.** Un tramo que nombra otro destino que el de su primer tramo da `HojaInvalida`:
  - vale también cuando el primer tramo vino en blanco y otro nombra un punto;
  - un tramo en blanco sigue el destino de su recorrido;
  - el mensaje dice: «el tramo N del recorrido 'R' va … y su primer tramo …; escriba en todos sus tramos el mismo
    punto o circuito».
- **Los 500 de los libros.** Su traza va ahora al registro `silice.api`, que se escribe en `silice.log`. Antes iba a
  `api.rutas.libros`, que no está bajo `silice`.

## `datetime.now()` sin zona que quedan

No se tocaron: los cambia el carril del reloj único.

- `aplicacion/hoja/guardado.py`, en `crear_primera_version`: `fecha_hora=ahora or datetime.now()`.
- `api/rutas/libros.py`, en `_ahora`: `datetime.now().replace(microsecond=0)`.

## Lo que debe hacer el re-congelado

1. En `asistente/experimento/protocolo.json:59` (`archivos_del_auditor`), sustituir `aplicacion/hoja.py` por los
   módulos de `aplicacion/hoja/`. Después hay que congelar otra vez el protocolo, el auditor y el commit.
2. En `SELLOS` (`tests/unit/test_sellos_de_reglas.py`), sustituir `aplicacion/hoja.py` por los módulos del paquete y
   volver a sellar `api/rutas/libros.py`.
3. Correr de nuevo la medición controlada del protocolo, como en las actas anteriores, para mostrar que los hallazgos
   del auditor no cambian. El árbol sintáctico de la Hoja es idéntico salvo L5, L7 y `crear_primera_version`, que el
   experimento no recorre.
4. Pruebas que hoy fallan **solo** por eso:
   - `test_sellos_de_reglas.py`: `aplicacion/hoja.py` ya no existe y `libros.py` tiene otra huella;
   - `test_experimento_congelado_vigente.py`;
   - cinco de `test_experimento_congelado.py`, que copian la lista del protocolo.

   Las huellas del banco y del protocolo siguen iguales.

## Partición de `composicion.py` y de `reglas.py` (añadido el 2026-12-06)

Último paso antes del re-congelado. Los dos módulos protegidos que quedaban pasan a paquetes, sin cambiar conducta;
cada `__init__` reexporta con `__all__` los nombres públicos de antes y nadie cambia una importación. El guion
de la Hoja se generalizó (`partir2.py`, en el scratchpad) y `comprobar.py` comparó el `ast.dump` de cada sentencia.

| Commits (rojo → partición) | Archivo | Igualdad sintáctica |
|---|---|---|
| `abc3099a` → `5fd4d3cb` | `aplicacion/composicion.py` (1.469) | 76 de 76; faltan 0, sobran 0. Salida del guion: 0 distintas. Después, 1 distinta a propósito: `_RAIZ_REPOSITORIO` pasa de `parents[1]` a `parents[2]`, porque el módulo baja un nivel |
| `31255a89` → `4abffcc7` | `adapters/hoja_empresa/reglas.py` (1.145) | 27 de 27; faltan 0, sobran 0, distintas 0 |

**`aplicacion/composicion/`:** `__init__` 153, `tablas` 329 (de las tablas de texto a la `ComposicionAPU`),
`edicion` 107 (UC-11), `referencia` 189 (MaPreX), `ayudas` 177 (las cuatro de `ml/`), `mensajes` 51, `evaluacion`
234 (`evaluar_composicion`), `guardado` 235, `precarga` 149 (precarga, similares y sugerencias) y `prevision` 142.

**`adapters/hoja_empresa/reglas/`:** `__init__` 66 (la cabecera de siempre), `l1` 283, `l2` 117, `l3` 141, `l5` 122,
`l6` 159, `l7` 56, `l8` 70, `l9` 222 y `entrada` 50 (`REGLAS_LIBRO` y `reglas_del_libro`). L4 sigue en
`reglas_calculo.py`.

**Lo que se puso al día por ruta:**

- Sale la fila de cada módulo de `MODULOS_GRANDES`.
- Los `monkeypatch` de `_RAIZ_REPOSITORIO` y `_importar_normalizacion` van a `referencia` y a `precarga` (DS-39).
- La guardia de jerga y `SinExtra` recorren todos los módulos del paquete, y P7 de `meta_prototipo.py` lee el paquete.
- Las tres claves del trinquete se renombran a `reglas/l1.py`, `l2.py` y `l3.py`, con los mismos valores; sigue en 117.
- `ARCHIVOS_REGLAS` de `aplicacion/manifiesto_corrida.py` nombra los diez módulos del paquete. Sin el cambio,
  `manifiesto()` lanzaba `FileNotFoundError`.

**Suite final** (`uv run pytest -W error -n 4 --dist loadfile`): «10 failed, 15027 passed in 2338.12s». Todas fallan
por la ruta o por la huella, y las arregla el re-congelado:

- `test_sellos_de_reglas` falla en tres casos. `[adapters/hoja_empresa/reglas.py]` es nuevo y falla porque el
  archivo no existe. `[api/rutas/libros.py]` (huella) y `[aplicacion/hoja.py]` (no existe) ya fallaban.
- `test_manifiesto_corrida::test_huellas_coinciden_con_las_selladas_en_la_etiqueta_de_reglas_congeladas` es nuevo:
  `SELLOS_ETIQUETA` todavía nombra `reglas.py`.
- Fallan cinco de `test_experimento_congelado.py` y `test_experimento_congelado_vigente.py`. Antes faltaba
  `aplicacion/hoja.py`; ahora el mensaje dice «archivos del auditor que no existen: ['aplicacion/composicion.py',
  'aplicacion/hoja.py']».

`uv run ruff check .`: «All checks passed!».

**Lo que debe hacer además el re-congelado:**

- En `protocolo.json`, sustituir también `aplicacion/composicion.py` por los módulos de su paquete.
- En `SELLOS` y en `SELLOS_ETIQUETA` (`tests/unit/test_manifiesto_corrida.py`), sustituir
  `adapters/hoja_empresa/reglas.py` por los diez módulos de `reglas/`.
