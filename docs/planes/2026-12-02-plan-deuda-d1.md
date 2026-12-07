# Plan de implementación de la tarea de deuda D-1

> **Para agentes:** SUB-SKILL REQUERIDA: usar `superpowers:subagent-driven-development` (recomendada) o
> `superpowers:executing-plans` para ejecutarlo tarea por tarea. Cada paso lleva una casilla (`- [ ]`). Cada encargo
> a un subagente dice «carga ub-mode» (prueba en rojo primero, después el cambio mínimo).

**Objetivo:** cerrar los hallazgos A1 a A6 y los atajos C de la auditoría de código limpio del 2026-11-29, sin tocar
`core/`, para que la IA A (C3, cotizaciones) se construya sobre una sola lectura de cifras, una sola frontera de
errores y un front que valida lo que recibe.

**Arquitectura:** cada regla queda en un solo lugar: las cifras en `aplicacion/cifras.py`, la traducción de errores a
HTTP en un módulo nuevo `api/errores.py` y los lectores de respuesta en `frontend-desktop/src/api/`. Lo que exige
tocar muchas llamadas se migra por grupos de archivos, con una prueba de trinquete que impide volver atrás.

**Tecnología:** Python 3.12, FastAPI, pytest con xdist, ruff, mypy (nuevo); React 19, TypeScript, Vitest y ESLint 9.

**De dónde sale:** [plan maestro, §5 bis](2026-11-29-plan-maestro-tesis.md) (aprobado por Eugenio el 2026-12-01) y el
informe «Auditoría de código limpio (ub-mode + ECC), 2026-11-29», que vive fuera del repositorio, en la carpeta de
decisiones de Eugenio. ADR 16 y 18 de [arquitectura.md](../arquitectura.md#6-decisiones-de-arquitectura).

**Empieza:** el 2026-12-16, cuando se descongela el producto (después de la medición v1). Rama `feature/deuda-d1`
desde `main`; Eugenio fusiona el PR.

## Restricciones globales

- **`core/` no cambia** (`scripts/guardia_nucleo.py` en la CI). Lo que lo pida se declara «requiere expediente» y sale
  del plan (ver «Fuera del plan»).
- **Coma decimal y punto de miles** en todo lo que teclea la persona (`cifra_escrita`); **punto decimal** en el
  contrato de la API (DESCRIPCION de `api/main.py`: «los montos viajan como texto»). Las dos reglas viven en
  `aplicacion/cifras.py`.
- **TDD:** la prueba en rojo se ve fallar por la razón esperada antes del cambio. Si la tarea solo reordena código
  (refactor), primero una prueba que fija el comportamiento actual, después el cambio, después la prueba en verde.
- **Comandos de verificación** (AGENTS.md): `uv run pytest -W error -q -n auto --dist loadfile`, `uv run ruff check .`,
  y en `frontend-desktop/`: `npm run lint` y `npx vitest run --maxWorkers=3`.
- **Suite completa** al cerrar cada ola (no en cada tarea).
- **Ningún dato real**: las pruebas usan casos construidos.
- **Commits** en español, estilo del repositorio (`fix(api): …`, `refactor(aplicacion): …`), uno por tarea, con el
  porqué y la prueba que lo demuestra.
- **Herramientas de ub-mode sin instalar** (crapper, dryer y mutator): no se usan hasta que Eugenio lo decida. El
  trinquete de C901 (tarea 16) es su sustituto declarado.
- **Enmienda del 2026-12-03 (cierre de la Ola 1; [bitácora](../bitacora/2026-12-03-d1-ola1-cierre.md)).** Todo
  encargo de código:
  - lista los archivos sellados (`tests/unit/test_sellos_de_reglas.py`) y los congelados
    (`archivos_del_auditor` de `asistente/experimento/protocolo.json`);
  - exige correr esas dos pruebas, `tests/unit/test_experimento_congelado_vigente.py` y `tests/unit/test_arquitectura.py`
    antes de entregar.

  `api/rutas/libros.py` queda sellado hasta la medición («Respetar el sello», Eugenio). Por eso la tarea 5 y la unión
  de su `_rechazo` con `api/errores.py` van después de `medicion-v1`.

## Lo que se comprobó en el código antes de escribir (2026-12-01)

- **A1 no es «pasar a `cifra_escrita`».** `decimal_desde_texto` (`aplicacion/composicion.py:92`) lee el decimal **de
  máquina** con punto: el front lo convierte antes de enviar con `leerCifra` (`frontend-desktop/src/indicadores/
  cifraEscrita.ts:36`), y Componer y la Hoja mandan lo tecleado, que ya lee `cifra_escrita`. Cambiarlo a
  `cifra_escrita` leería «1.234» (uno coma dos tres cuatro) como mil doscientos treinta y cuatro. El defecto real es otro:
  `Decimal(texto)` acepta «1e3», «1_000», «+5» y cifras arábigas, y la regla del punto está **copiada**:
  `_DECIMAL` en `api/rutas/fcas.py:52` y `api/rutas/riesgo.py:128`, `_DECIMAL_CON_PUNTO` en `api/rutas/mercado.py:119`,
  `_CIFRA` en `api/esquemas_vial.py:34`, y `Decimal(texto)` sin regla en `api/rutas/produccion.py:227`,
  `api/rutas/libros.py:447` y `api/rutas/hoja_llevar.py:137,142`.
- **Hay un segundo lector de cifras fuera de `api/`:** `asistente/validacion.py:88-103` (`normalizar` y
  `numeros_de`) lleva su propia regla de miles y coma para comprobar que cada cifra de la IA esté en su cita. Es la
  regla con la que se validará la IA A (ADR 16: «leída con la misma regla `cifra_escrita`»), así que tiene dueño en
  este plan (tarea 20). `asistente` puede importar `aplicacion.cifras` (`tests/unit/test_arquitectura_asistente.py:54-60`).
- **Excepción declarada:** `adapters/vial/tabular.py:62` (`_SIN_COMA`) repite la regla del decimal con punto. Se
  queda: un adaptador no importa `aplicacion` (la regla de dependencias), y la copia está documentada en el mismo
  archivo como «la regla de `aplicacion/cifras.py`».
- **Las «más de 100 llamadas»** no se confirman: `decimal_desde_texto` tiene 14 llamadas de producción en 7 archivos
  (`api/rutas/presupuestos_ayudas.py`, `api/rutas/rendimientos.py`, `aplicacion/composicion.py`, `elaboracion.py`,
  `hoja.py`, `reajuste.py` y la reexportación de `api/esquemas.py:15`). Como su firma no cambia, ninguna se toca.
- **A4:** hay 44 `except … ValueError` en `api/rutas/*.py`; 22 responden 422 con el mensaje del error, igual que el
  manejador global de `api/main.py:278`. Ese manejador, y el de `LookupError` (404, `api/main.py:272`), convierten
  también un defecto propio en «dato inválido» o «no existe», **sin registrarlo**.
- **A3:** `api/main.py:106` ya registra la traza y lo prueba
  `tests/unit/test_api_lifespan_primer_arranque.py::test_un_fallo_se_registra_sin_el_codigo_y_no_impide_servir`. Solo
  falta la consola del lanzador.
- **A5:** `pedir` con `leer` ya existe y está probado (`frontend-desktop/src/api/cliente.test.ts:341-360`); falta
  usarlo. Las rutas que usará la IA según el [diseño de la cadena](../especificaciones/2026-11-29-cadena-ia-design.md):
  A (C3) desemboca en el estudio de mercado (`/v1/mercado/*`) y B (C2) en la auditoría del libro
  (`POST /v1/libros/auditoria`, `LibroAuditadoRespuesta`, que hoy pide `frontend-desktop/src/visor/Visor.tsx:173,206`).
  Los avisos «S» de B no se mezclan con los hallazgos de las reglas.
- **C:** ruff no tiene trinquete propio y `--add-noqa` escribiría en `core/`; por eso el trinquete de C901 es un
  guion con su línea base. Las prohibiciones de `Number(` en el front hoy son expresiones regulares repetidas en 14
  archivos de prueba.

## Mapa de archivos

| Archivo | Responsabilidad | Tareas |
|---|---|---|
| `aplicacion/cifras.py` | las dos reglas de cifra: tecleada (`cifra_escrita`) y de máquina (`decimal_de_maquina`, nueva) | 1 |
| `aplicacion/composicion.py` | `decimal_desde_texto` delega en `decimal_de_maquina` y añade el campo | 2 |
| `api/rutas/{fcas,riesgo,produccion}.py` | sus lectores `_decimal` usan la regla única | 3, 9 |
| `api/rutas/mercado.py`, `api/rutas/hoja_llevar.py`, `api/esquemas_vial.py` | ídem | 4, 10 |
| `asistente/validacion.py` | `normalizar` y `numeros_de` toman la regla de `aplicacion/cifras.py` | 20 |
| `api/rutas/libros.py` | `_umbral` usa la regla; `_rechazo` se muda a `api/errores.py` | 5, 6 |
| `api/errores.py` (nuevo) | la única frontera de errores a HTTP | 6, 7 |
| `api/rutas/hoja_libro.py` | usa la frontera (A2) | 6 |
| `api/main.py` | instala los manejadores de `api/errores.py` | 7 |
| `operacion/lanzador.py` | aviso en consola si no hay código de instalación | 11 |
| `aplicacion/manifiesto_corrida.py`, `scripts/medicion_ia/__init__.py` | una sola `huella_lf` | 12 |
| `frontend-desktop/src/api/lectores.ts` (nuevo) | lectores pequeños y combinables | 13 |
| `frontend-desktop/src/api/mercado.ts` (nuevo) | las llamadas de `/v1/mercado/*` con su lector | 14 |
| `frontend-desktop/src/api/librosAuditoria.ts` (nuevo) | `POST /v1/libros/auditoria` con el lector de `LibroAuditadoRespuesta` | 15 |
| `scripts/trinquete_complejidad.py` y `.json` (nuevos) | trinquete de C901 | 16 |
| `pyproject.toml`, `uv.lock`, `.github/workflows/ci.yml` | mypy y los pasos nuevos de la CI | 16, 17 |
| `frontend-desktop/eslint.config.js` | la regla contra `Number()` en las carpetas de montos | 18, 19 |

## Foco de revisión

Lo que ninguna prueba ejercita por accidente y más puede morder a una persona, con su prueba en la tarea dueña:

1. **Un decimal raro que hoy pasa en silencio** («1e3», «1_000», «+5», «١٢», «Infinity») en una ruta de la API: debe
   ser 422 con el nombre del campo, nunca 1000. → tareas 2, 3, 4 y 5.
2. **Un monto largo** («12345678901234567890.123456789012345») se lee exacto, sin pasar por `float` ni perder
   cifras. → tarea 1.
3. **Un defecto del programa al llevar un libro a la Hoja** sale como 500 con un mensaje fijo y deja su traza en el
   registro; un libro ilegible sigue siendo 422 con su mensaje. → tarea 6.
4. **Un `ValueError` del núcleo con datos del usuario** («utilidad no puede ser negativo») sigue siendo 422 con su
   mensaje (no se convierte en 500), pero ahora deja una línea en el registro. → tarea 7.
5. **Una respuesta de la API a la que le falta un campo** (por ejemplo, el estudio de mercado sin `observaciones`) se
   muestra como «respuesta inválida» y no rompe la pantalla. → tareas 14 y 15.

---

## Ola 1 (hasta 3 agentes en paralelo; carriles sin archivos en común)

### Tarea 1 (A1-a): la regla del decimal de máquina, en un solo lugar

**Archivos:**
- Modificar: `aplicacion/cifras.py` (después de `cifra_escrita`, línea 67; añadir los nombres a `__all__`)
- Prueba: `tests/unit/test_aplicacion_cifras.py`

**Interfaces:**
- Produce: `MENSAJE_DECIMAL_DE_MAQUINA: str = "Escriba un número decimal con punto, sin separador de miles: por
  ejemplo 1234.5."` y `decimal_de_maquina(texto: str) -> Decimal`, que lanza `CifraInvalida` (un `ValueError`) con ese
  mensaje. La regla es la que hoy está copiada en cuatro módulos de `api/`: `-?[0-9]+(?:\.[0-9]+)?` con `fullmatch`,
  tras `texto.strip(BLANCOS)`. El cero negativo se devuelve como cero (`copy_abs`), igual que `cifra_escrita`.

- [ ] **Paso 1: prueba en rojo**

```python
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("7.5", "7.5"), (" 7.5 ", "7.5"), ("-0.5", "-0.5"), ("12", "12"), ("-0.0", "0.0"),
     ("12345678901234567890.123456789012345", "12345678901234567890.123456789012345")],
)
def test_decimal_de_maquina_lee_el_punto_exacto(texto, esperado):
    assert decimal_de_maquina(texto) == Decimal(esperado)
    assert str(decimal_de_maquina(texto)) == esperado  # sin perder la escala ni el exponente

@pytest.mark.parametrize(
    "texto", ["", "  ", "1e3", "1E-7", "1_000", "+5", "1,5", "1.234,5", ".5", "5.", "NaN",
              "Infinity", "-Infinity", "١٢", "１２", "1 000", "--1"],
)
def test_decimal_de_maquina_rechaza_lo_que_no_es_el_contrato(texto):
    with pytest.raises(CifraInvalida, match="punto"):
        decimal_de_maquina(texto)
```

- [ ] **Paso 2:** `uv run pytest -W error -q tests/unit/test_aplicacion_cifras.py` → falla con `ImportError` de
  `decimal_de_maquina`.
- [ ] **Paso 3:** implementar `decimal_de_maquina` en `aplicacion/cifras.py`. Ampliar el docstring del módulo: hay dos
  reglas, la tecleada y la del contrato, y las dos viven aquí.
- [ ] **Paso 4:** la misma orden → verde; `uv run ruff check aplicacion/cifras.py` limpio.
- [ ] **Paso 5:** commit `feat(aplicacion): una sola regla para el decimal de máquina (A1)`.

### Tarea 2 (A1-b): `decimal_desde_texto` delega en la regla

**Archivos:**
- Modificar: `aplicacion/composicion.py:92-105`
- Prueba: `tests/unit/test_composicion.py`, `tests/integration/test_api_rendimientos.py`

**Interfaces:**
- Consume: `decimal_de_maquina` y `CifraInvalida` (tarea 1).
- Produce: la misma firma `decimal_desde_texto(texto: str, campo: str) -> Decimal`; lanza `ComposicionInvalida` con el
  mensaje de hoy, `f"{campo}: {texto!r} no es un numero decimal valido"`. Las 14 llamadas no cambian.

- [ ] **Paso 1: prueba en rojo**

```python
@pytest.mark.parametrize("texto", ["1e3", "1_000", "+5", "١٢", "Infinity"])
def test_decimal_desde_texto_solo_acepta_el_punto_del_contrato(texto):
    with pytest.raises(ComposicionInvalida, match="cantidad"):
        decimal_desde_texto(texto, "cantidad")
```

  En `tests/integration/test_api_rendimientos.py`, `test_un_valor_con_exponente_es_422_y_nombra_el_campo`: el
  `POST /partidas/{codigo}/rendimientos` con `valor="1e3"` responde 422 y `"valor"` está en `detalle` (hoy guarda
  1000). Copiar el cuerpo válido de una prueba existente del mismo archivo y cambiar solo `valor`.
- [ ] **Paso 2:** `uv run pytest -W error -q tests/unit/test_composicion.py tests/integration/test_api_rendimientos.py`
  → las dos fallan (no se lanza la excepción; la ruta responde 201).
- [ ] **Paso 3:** el cuerpo de `decimal_desde_texto` llama a `decimal_de_maquina` y traduce `CifraInvalida` a
  `ComposicionInvalida` con el campo. Desaparece el chequeo `is_finite()` (la regla ya lo excluye).
- [ ] **Paso 4:** verde, y además `tests/integration/test_api.py::test_un_monto_ilegible_en_la_api_es_422_y_nombra_el_campo`
  y `tests/unit/test_arquitectura.py::test_una_sola_lectura_de_decimal_de_maquina` siguen en verde.
- [ ] **Paso 5:** commit `fix(aplicacion): decimal_desde_texto ya no acepta exponentes ni guiones bajos (A1)`.

### Tarea 3 (A1-c): los lectores de fcas, riesgo y producción

**Archivos:**
- Modificar: `api/rutas/fcas.py:52,115-121` (borrar `_DECIMAL`), `api/rutas/riesgo.py:128,142-149` (borrar `_DECIMAL`),
  `api/rutas/produccion.py:224-232`
- Prueba: `tests/integration/test_api_fcas.py`, `tests/integration/test_api_riesgo.py`,
  `tests/integration/test_api_produccion.py`

**Interfaces:**
- Consume: `decimal_de_maquina`, `CifraInvalida` (tarea 1). Cada `_decimal` conserva su firma y su mensaje de 422.

- [ ] **Paso 1: pruebas.** En fcas y riesgo, fijar el comportamiento actual (ya rechazan «1e3»): una petición con
  «1e3» en un campo decimal responde 422 con el mensaje de hoy, palabra por palabra. En producción, **en rojo**:
  `test_un_decimal_con_exponente_o_nan_es_422` con «1e3» y «NaN» en un campo decimal (hoy `Decimal` los acepta).
- [ ] **Paso 2:** correr los tres archivos → solo la de producción falla.
- [ ] **Paso 3:** cada `_decimal` hace `try: return decimal_de_maquina(texto)` y, ante `CifraInvalida`, lanza su
  `HTTPException(422, …)` de siempre.
- [ ] **Paso 4:** los tres archivos en verde; `uv run ruff check api/rutas`.
- [ ] **Paso 5:** commit `refactor(api): fcas, riesgo y produccion leen el decimal con la regla unica (A1)`.

### Tarea 4 (A1-d): mercado, llevar a la Hoja y vial

**Archivos:**
- Modificar: `api/rutas/mercado.py:119,344` (borrar `_DECIMAL_CON_PUNTO`), `api/rutas/hoja_llevar.py:137,142`,
  `api/esquemas_vial.py:34,85-93` (borrar `_CIFRA`; `LARGO_CIFRA` se queda)
- Prueba: `tests/unit/test_api_mercado.py`, `tests/unit/test_api_hoja_llevar.py`, `tests/integration/test_api_vial.py`

**Interfaces:**
- Consume: `decimal_de_maquina` (tarea 1) y `decimal_desde_texto` (tarea 2, vía `api.esquemas`).
- `hoja_llevar` usa `decimal_desde_texto(p.cantidad, f"cantidad de {p.codigo}")` y
  `decimal_desde_texto(valor, f"parametro {nombre} de {p.codigo}")`, como ya hace `presupuestos_ayudas.py:284-290`.
- **No entra:** `adapters/vial/tabular.py:62` (`_SIN_COMA`), excepción declarada arriba: un adaptador no importa
  `aplicacion`.

- [ ] **Paso 1: pruebas.** Mercado y vial: fijar el 422 actual ante «1e3» (ya lo rechazan). Hoja, **en rojo**:
  `test_una_cantidad_con_exponente_es_422_y_nombra_la_partida`: `POST /v1/hoja/llevar` con `cantidad="1e3"` → 422 con
  `"cantidad de "` en `detalle` (hoy lleva 1000), y con `cantidad="abc"` → el mismo mensaje con el campo (hoy el
  genérico «un importe esta mal formado»).
- [ ] **Paso 2:** correr los tres archivos → solo la de la Hoja falla.
- [ ] **Paso 3:** reemplazar cada lectura a mano por la regla; cada módulo conserva su mensaje.
- [ ] **Paso 4:** verde.
- [ ] **Paso 5:** commit `fix(api): llevar a la Hoja ya no acepta exponentes; mercado y vial sin copia de la regla (A1)`.

### Tarea 20 (A1-f): una sola regla para la cifra citada, y la validación de la IA la usa

**Archivos:**
- Modificar: `aplicacion/cifras.py` (añadir), `asistente/validacion.py:80-103` (`normalizar`, `numeros_de` y
  `_NUMERO`)
- Crear: `tests/fixtures/cifras_citadas.json` (la tabla de oráculos, escrita a mano)
- Prueba: `tests/unit/test_asistente_validacion.py`, `tests/unit/test_aplicacion_cifras.py`

**Interfaces:**
- Consume: `cifra_escrita` y `decimal_de_maquina` (tarea 1).
- Produce: `cifra_citada(texto: str, *, con_punto_decimal: bool) -> Decimal` en `aplicacion/cifras.py`. Es **la regla
  única** para leer una cifra **dentro de un texto citado** (una cotización, la respuesta de la IA). Se lee con
  `cifra_escrita`; si no cumple, con la forma anglosajona inequívoca, en los dos modos (miles con coma **y**
  decimales con punto, `-?[0-9]{1,3}(,[0-9]{3})+\.[0-9]+`: «1,250.00» es 1250; P6 b de la especificación A, decidida
  el 2026-12-02); solo si `con_punto_decimal` es verdadero y no cumple ninguna, se lee como `decimal_de_maquina`.
  Lanza `CifraInvalida` si no la acepta. Con `con_punto_decimal=True` hace lo que hoy hace `normalizar` a mano:
  «1.200» es 1200, «1.234,56» es 1234.56, «7.5» es 7.5 y «1.2345» es 1.2345. El parámetro es **obligatorio y con
  nombre**, sin valor por omisión: cada llamada declara si acepta la vía del punto.
- Produce: `PUNTO_DECIMAL_EN_COTIZACIONES: Final[bool] = False` en `aplicacion/cifras.py`, con el comentario «falso
  por la pregunta P6 (a) de la especificación de la capacidad A, decidida el 2026-12-02». Es **el único lugar** donde se decide
  si A acepta la vía del punto: la capacidad A pasa siempre esta constante y nunca un literal. La forma
  «1,250.00» (P6 b, aceptada el 2026-12-02) se lee dentro de `cifra_citada`, no en quien la llama.
- `asistente/validacion.py` llama `cifra_citada(..., con_punto_decimal=True)`, para conservar lo que acepta hoy. Sigue
  encargándose del **rastreo** (encontrar los números en el texto y las unidades mm/cm/m) y convierte cada número con
  `cifra_citada`. La regla de miles y coma sale de `normalizar`, que solo junta los espacios y reescribe cada número
  en su forma canónica para la comparación literal (`validacion.py:204,214`).
- **Contrato para `cifras_en`** (T1 de la [especificación de la capacidad A](../especificaciones/2026-12-02-capacidad-a-design.md)):
  se construye sobre `cifra_citada`. El rastreo de candidatos lo define **solo** la T1 de A (§3.6), no este plan.
  Aplica `cifra_citada` a cada candidato y descarta los que lanzan
  `CifraInvalida`. **No lleva ninguna otra gramática de números.** Su firma pasa el parámetro sin cambiarlo:
  `cifras_en(texto: str, *, con_punto_decimal: bool) -> tuple[Decimal, ...]`. La T1 añade esta prueba, que lee la
  misma tabla:

```python
@pytest.mark.parametrize("caso", _tabla("cifras_citadas.json"), ids=lambda c: c["texto"])
@pytest.mark.parametrize("con_punto", [False, True])
def test_cifras_en_da_lo_mismo_que_cifra_citada(caso, con_punto):
    try:
        esperado = (cifra_citada(caso["texto"], con_punto_decimal=con_punto),)
    except CifraInvalida:
        esperado = ()
    assert cifras_en(caso["texto"], con_punto_decimal=con_punto) == esperado
```

- [ ] **Paso 1: fijar y rojo.** En `test_asistente_validacion.py`, una tabla que fija lo que `numeros_de` y
  `normalizar` devuelven hoy («1.200 m», «1.234,56 Bs», «7.5 cm», «1.2345», «12 mm», «2,5», «1,250.00»). Pasa hoy.
  Escribir `tests/fixtures/cifras_citadas.json`, con filas `{"texto", "sin_punto", "con_punto"}`: el valor esperado
  en cada modo, o `null` si se rechaza. Por ejemplo, «7.5» es `null` sin punto y `"7.5"` con punto; «1.234,56» es
  `"1234.56"` en los dos; «1e3» y «١٢» son `null` en los dos; «1,250.00» es `"1250.00"` en los dos (P6 b). En `test_aplicacion_cifras.py`,
  en rojo: `test_cifra_citada_cumple_la_tabla` con los dos modos, más
  `test_la_capacidad_a_no_acepta_el_punto_de_maquina`
  (`assert PUNTO_DECIMAL_EN_COTIZACIONES is False`).
- [ ] **Paso 2:** correr → solo fallan las de `cifra_citada` (`ImportError`).
- [ ] **Paso 3:** implementar `cifra_citada` y la constante; `validacion.py` las importa (lo permite
  `tests/unit/test_arquitectura_asistente.py:54-60`, que admite `aplicacion.cifras`).
- [ ] **Paso 4:** en verde la tabla fijada, `test_asistente_validacion.py`, `tests/unit/test_asistente_explicar_riesgo.py`
  y `tests/unit/test_arquitectura_asistente.py`. Si un caso fijado cambia (lo esperable es «1,250.00», que hoy
  `normalizar` parte en pedazos y la regla única lee como 1250 por P6 b), el cambio se anota en el commit con su
  razón: lo inequívoco se lee y lo ambiguo se rechaza. No se ajusta la
  regla para imitar lo de antes.
- [ ] **Paso 5:** commit `refactor(asistente): las cifras citadas se leen con la regla unica de aplicacion/cifras.py (A1, ADR 16)`.

### Tarea 6 (A2): un error del programa no se presenta como culpa del archivo

(Va en este carril antes que la 5 porque crea `api/errores.py` y toca `libros.py`.)

**Archivos:**
- Crear: `api/errores.py`
- Modificar: `api/rutas/libros.py:524-533` (borrar `_rechazo`; sus 6 llamadas, 552-957, usan `rechazo`),
  `api/rutas/hoja_libro.py:158-161`
- Prueba: `tests/unit/test_api_errores.py` (nuevo), `tests/integration/test_api_hoja_libro.py`

**Interfaces:**
- Produce: en `api/errores.py`, `LOG = logging.getLogger("silice.api")` y
  `rechazo(error: Exception, *, del_usuario: tuple[type[Exception], ...], mensaje_fijo: str, que: str) -> HTTPException`:
  422 con `str(error)` si `isinstance(error, del_usuario)`; si no, `LOG.error("%s: fallo inesperado (%s)", que,
  type(error).__name__, exc_info=error)` y 500 con `mensaje_fijo`. Es `_rechazo` de `libros.py` con su nombre público.

- [ ] **Paso 1: pruebas en rojo.** Unitarias de `rechazo` (422 con el mensaje del usuario; 500 con el mensaje fijo y un
  registro de nivel ERROR con `exc_info` y `que` en el texto). Integración:
  `test_un_defecto_al_auditar_es_500_con_traza_y_no_culpa_al_archivo`: con `monkeypatch` sobre
  `api.rutas.hoja_libro.auditar_apu_por_hoja` lanzando `RuntimeError("defecto")`, `POST /v1/hoja/libro` → 500,
  `detalle == MENSAJE_LIBRO`, y `caplog` tiene el registro con `"POST /v1/hoja/libro"`. Y
  `test_un_libro_ilegible_sigue_siendo_422`: con `LibroNoInterpretable("hoja sin APU")` → 422 y ese mensaje.
- [ ] **Paso 2:** correr → falla la importación de `api.errores` y la integración responde 422 en vez de 500.
- [ ] **Paso 3:** crear `api/errores.py`; `libros.py` importa `rechazo`; en `hoja_libro.py` los dos `except` (líneas
  158-161) quedan en uno: `except Exception as error: raise rechazo(error, del_usuario=(PerfilInvalido,
  ArchivoRechazado, LibroNoInterpretable), mensaje_fijo=MENSAJE_LIBRO, que="POST /v1/hoja/libro") from None`.
- [ ] **Paso 4:** verde, y siguen verdes `tests/integration/test_api_libros*.py` (el nombre del registro cambia de
  `api.rutas.libros` a `silice.api`: si una prueba lo filtra por nombre, se ajusta en este paso).
  `grep -rn "_rechazo" api/rutas/libros.py` no devuelve nada.
- [ ] **Paso 5:** commit `fix(api): un fallo al llevar un libro a la Hoja es 500 con traza, no culpa del archivo (A2)`.

### Tarea 7 (A4-a): el traductor único en la frontera

**Archivos:**
- Modificar: `api/errores.py` (añadir), `api/main.py:254-311` (los seis manejadores se mudan)
- Prueba: `tests/unit/test_api_errores.py`

**Interfaces:**
- Consume: `LOG` y `rechazo` (tarea 6).
- Produce: `instalar_manejadores(app: FastAPI) -> None`, que registra los seis manejadores de hoy con el mismo estado y
  el mismo cuerpo `{"detalle": …}`. Cambio de conducta, uno solo: los de `ValueError` (422) y `LookupError` (404)
  registran en `LOG` con nivel WARNING, la ruta y `exc_info`. Así un defecto que sale como «dato inválido» o «no
  existe» deja su traza. `api/main.py` llama `instalar_manejadores(app)` donde hoy están los decoradores.
- **No toca `api/rutas/`** ni fija tope alguno: el carril 1 edita esos `except` en la misma ola (tareas 3 y 4). El
  trinquete se mide en la tarea 8, después de unir la Ola 1.

- [ ] **Paso 1: pruebas en rojo.** Con una app mínima de FastAPI y `instalar_manejadores`:
  `test_un_valueerror_es_422_con_su_mensaje_y_deja_traza` (cuerpo `{"detalle": "utilidad no puede ser negativo"}`,
  registro WARNING con `exc_info`), `test_un_keyerror_es_404_y_deja_traza`,
  `test_sqlalchemyerror_sigue_siendo_503_con_mensaje_fijo`, `test_arithmeticerror_sigue_siendo_422_fijo`.
- [ ] **Paso 2:** correr → falla la importación de `instalar_manejadores`.
- [ ] **Paso 3:** mudar los manejadores; añadir el registro a los dos.
- [ ] **Paso 4:** verde; `tests/integration/test_api.py` y `tests/unit/test_openapi.py` en verde (el contrato no
  cambia).
- [ ] **Paso 5:** commit `refactor(api): una sola frontera de errores a HTTP, con traza de lo que se traduce (A4)`.

### Tarea 11 (A3): el primer arranque no falla en silencio

**Archivos:**
- Modificar: `operacion/lanzador.py:299-305` (más el aviso después de leer el código, línea 307)
- Prueba: `tests/unit/test_lanzador.py`

**Interfaces:**
- Produce: `AVISO_SIN_CODIGO: str = "No se pudo preparar el código de instalación. Si todavía no hay un administrador,
  no podrá crearlo: revise el registro en {carpeta}."` (`carpeta` = `config.carpeta_registros(entorno)`).

- [ ] **Paso 1: pruebas en rojo** con el `Escenario` del archivo:
  `test_si_no_se_pudo_emitir_el_codigo_se_avisa_en_la_consola_y_se_registra_con_traza(entorno, caplog)`: `asegurar`
  lanza `RuntimeError("disco lleno")` y no hay archivo de código → `correr(...) == 0`; una línea de `salida` empieza por
  `"AVISO: No se pudo preparar el código de instalación"`; el registro ERROR tiene `exc_info`.
  `test_si_falla_pero_el_codigo_ya_esta_no_avisa`: el archivo ya tiene un código → se imprime el código y no aparece
  el aviso.
- [ ] **Paso 2:** correr → falta el aviso y `exc_info` es `None`.
- [ ] **Paso 3:** `logger.error(..., exc_info=error)` en el `except`; recordar el fallo y, si después `texto` queda
  vacío, `avisos.append(AVISO_SIN_CODIGO.format(...))` (el bucle de avisos ya lo imprime y lo registra).
- [ ] **Paso 4:** verde, incluida la prueba de que el código nunca llega al registro (`test_lanzador.py:405-409`).
- [ ] **Paso 5:** commit `fix(operacion): si no hay codigo de instalacion, el lanzador lo avisa en la consola (A3)`.

### Tarea 12 (A6): una sola huella LF

**Precondición:** `scripts/medicion_ia/` ya está en `main` (llega con la rama de E0-04). Si no, esta tarea espera.

**Archivos:**
- Modificar: `aplicacion/manifiesto_corrida.py:57-60` (`_huella_lf` pasa a `huella_lf`, en `__all__`),
  `scripts/medicion_ia/__init__.py:72-74` (borra su copia e importa la de `aplicacion`; conserva `huella_lf` en su
  `__all__`)
- Prueba: `tests/unit/test_manifiesto_corrida.py`

**Interfaces:**
- Produce: `aplicacion.manifiesto_corrida.huella_lf(ruta: Path) -> str`, el SHA-256 con CRLF → LF.

- [ ] **Paso 1: pruebas en rojo:** `test_la_huella_lf_es_publica_y_una_sola`: `scripts.medicion_ia.huella_lf is
  aplicacion.manifiesto_corrida.huella_lf`; y `huella_lf` de un archivo con «a\r\nb\r\n» igual a
  `sha256(b"a\nb\n")`.
- [ ] **Paso 2:** correr → `ImportError` de `huella_lf`.
- [ ] **Paso 3:** renombrar y reexportar.
- [ ] **Paso 4:** verde, y siguen verdes `tests/unit/test_linea_base_cotizaciones.py` y
  `tests/unit/test_linea_base_sentido.py`. Las huellas de los manifiestos ya escritos no cambian (no cambia el
  algoritmo).
- [ ] **Paso 5:** commit `refactor(aplicacion): una sola huella_lf, publica (A6)`.

### Tarea 13 (A5-a): lectores de respuesta pequeños

**Archivos:**
- Crear: `frontend-desktop/src/api/lectores.ts`, `frontend-desktop/src/api/lectores.test.ts`

**Interfaces:**
- Produce: `type Lector<T> = (datos: unknown, ruta?: string) => T` y `texto`, `decimal` (texto que cumple
  `^-?[0-9]+(\.[0-9]+)?$`, la misma regla de la tarea 1; **nunca** `number`), `entero`, `booleano`,
  `opcional<T>(l)`, `nulable<T>(l)`, `lista<T>(l)`, `objeto<T>(campos: { [K in keyof T]: Lector<T[K]> })`. Cada uno
  lanza `Error` con la ruta del dato que falló («observaciones[2].precio»). Los campos que el lector no declara se
  ignoran (la API puede crecer sin romper el front).

- [ ] **Paso 1: prueba en rojo:** `objeto({ precio: decimal })({ precio: "12.50" })` devuelve `{ precio: "12.50" }`;
  `{ precio: 12.5 }` y `{ precio: "1e3" }` lanzan un error que menciona `precio`;
  `lista(objeto({ id: entero }))([{ id: 1 }, { id: "2" }])` lanza un error que menciona `[1].id`.
- [ ] **Paso 2:** `cd frontend-desktop; npx vitest run src/api/lectores.test.ts` → falla la importación.
- [ ] **Paso 3:** implementar sin dependencias nuevas.
- [ ] **Paso 4:** verde; `npm run lint`; `npm run muerto` (knip) no marca exportaciones sin uso (si las marca, se
  exportan solo los lectores que usen las tareas 14 y 15).
- [ ] **Paso 5:** commit `feat(front): lectores de respuesta para la frontera con la API (A5)`.

### Tarea 14 (A5-b): las rutas del estudio de mercado (IA A, C3)

**Archivos:**
- Crear: `frontend-desktop/src/api/mercado.ts`
- Modificar: `frontend-desktop/src/paginas/mercado/{AnotarObservacion,EstudioDelLado,Observaciones,UsarPrecio}.tsx`,
  `paginas/mercado/logica.ts` (sus `ruta…` y los tipos pasan a `api/mercado.ts`), `paginas/hoja/ObjetivoDeMercado.tsx:61`
- Prueba: `frontend-desktop/src/api/mercado.test.ts` (nuevo) y las pruebas existentes de `paginas/mercado/`

**Interfaces:**
- Consume: `pedir` con `leer` (`api/cliente.ts:179`) y los lectores de la tarea 13.
- Produce: una función por llamada (`anotarObservacion`, `estudioDelLado`, `anularObservacion`, `usarPrecio`,
  `afectadosDeCompra`, `objetivosDeMercado`), cada una con `pedir(ruta, { …, leer })`. Los tipos `Estudio` y vecinos
  se declaran una sola vez, en este archivo.

- [ ] **Paso 1: prueba en rojo** en `mercado.test.ts`, con `fetch` falso: `estudioDelLado` con una respuesta sin
  `observaciones` rechaza con `ErrorDeApi` de tipo `"respuesta_invalida"`; con una respuesta completa devuelve los
  montos como texto, sin convertir.
- [ ] **Paso 2:** `npx vitest run src/api/mercado.test.ts` → falla la importación.
- [ ] **Paso 3:** crear el módulo y cambiar las páginas para que lo llamen; borrar los `pedir<…>` sueltos.
- [ ] **Paso 4:** verdes `src/api/mercado.test.ts` y `src/paginas/mercado/`; `npm run lint`.
- [ ] **Paso 5:** commit `feat(front): el estudio de mercado valida lo que responde la API (A5, ADR 18)`.

### Tarea 15 (A5-c): la auditoría del libro (IA B, C2)

**Archivos:**
- Crear: `frontend-desktop/src/api/librosAuditoria.ts`
- Modificar: `frontend-desktop/src/visor/Visor.tsx:173,206` (las dos llamadas a `POST /v1/libros/auditoria`);
  `LibroAuditadoRespuesta` sale de `frontend-desktop/src/api/tipos.ts` y se declara una sola vez en el módulo nuevo
  (`Visor.test.tsx:5` cambia su importación)
- Prueba: `frontend-desktop/src/api/librosAuditoria.test.ts` (nuevo) y `src/visor/Visor.test.tsx`

**Interfaces:**
- Produce: `auditarLibro(cuerpo: FormData, senal?: AbortSignal): Promise<LibroAuditadoRespuesta>`, con
  `pedir("/v1/libros/auditoria", { metodo: "POST", cuerpo, leer })` y el lector de `LibroAuditadoRespuesta` (el
  modelo de `api/rutas/libros.py:218`). Los avisos «S» de C2 **no** se mezclan con los hallazgos de las reglas: este
  lector no les reserva lugar; su forma la decide la Etapa 3.

- [ ] **Paso 1: prueba en rojo:** una respuesta con un hallazgo sin su regla rechaza con `"respuesta_invalida"`; una
  completa vuelve igual, con los montos como texto.
- [ ] **Paso 2:** `npx vitest run src/api/librosAuditoria.test.ts` → falla la importación.
- [ ] **Paso 3:** crear el módulo; `Visor.tsx` lo llama en sus dos lugares.
- [ ] **Paso 4:** verdes el archivo nuevo y `src/visor/`; `npm run lint`.
- [ ] **Paso 5:** commit `feat(front): la auditoria del libro valida lo que responde la API (A5, ADR 18)`.

### Tarea 18 (C3): ESLint prohíbe convertir cifras en las carpetas de montos

**Archivos:**
- Modificar: `frontend-desktop/eslint.config.js`
- Crear: `frontend-desktop/src/reglasDeLint.test.ts`

**Interfaces:**
- Produce: un bloque con `files` = las carpetas y archivos que hoy vigilan las 14 pruebas con expresiones regulares
  (lista exacta: lo que recorre cada una; hoy son `src/paginas/hoja/**`, `src/paginas/versiones/**`,
  `src/paginas/mercado/**`, `src/bienvenida/**`, `src/comun/CampoConBusqueda.tsx` y
  `src/paginas/control/AntesYDespues.tsx`; más `src/api/mercado.ts` y `src/api/librosAuditoria.ts`, que crean las
  tareas 14 y 15, por eso la lista se mide después de ellas), `ignores: ["**/*.test.*"]`, y `no-restricted-syntax` con estos
  selectores y el mensaje «Los montos viajan como texto: use formatoEsVe o leerCifra, nunca Number.»:
  `CallExpression[callee.name=/^(Number|parseFloat|parseInt)$/]`,
  `CallExpression[callee.object.name='Number'][callee.property.name=/^(parseFloat|parseInt)$/]`,
  `CallExpression[callee.property.name='toFixed']` y `UnaryExpression[operator='+']`.

- [ ] **Paso 1: prueba en rojo** (`// @vitest-environment node`), con la clase `ESLint` del paquete `eslint` y
  `lintText`: `"const x = Number(precio);"` con `filePath: "src/paginas/hoja/x.ts"` da un mensaje de
  `no-restricted-syntax`; lo mismo con `"src/marco/x.ts"` no da ninguno; `"const y = +total;"` en la Hoja da uno.
- [ ] **Paso 2:** `npx vitest run src/reglasDeLint.test.ts` → falla (sin mensajes).
- [ ] **Paso 3:** añadir el bloque a `eslint.config.js`.
- [ ] **Paso 4:** verde, y `npm run lint` sin errores sobre el código actual (las pruebas con expresiones regulares ya
  garantizan que hoy está limpio).
- [ ] **Paso 5:** commit `build(front): ESLint prohibe convertir montos con Number en sus carpetas (C)`.

### Tarea 19 (C3-b): quitar las expresiones regulares que la regla ya cubre

**Archivos:**
- Modificar: los 14 archivos de prueba listados por
  `grep -rlE "bNumber|Number\(" frontend-desktop/src --include=*.test.*` que comprueban `Number(`, `parseFloat`,
  `parseInt`, `toFixed` o el `+` unario.

- [ ] **Paso 1:** en cada archivo, borrar solo esa parte de la expresión. Lo demás que vigile (`dangerouslySetInnerHTML`,
  `innerHTML`) se queda. Una prueba que quede vacía se borra.
- [ ] **Paso 2: comprobación de que la regla sustituye a la prueba:** escribir `Number(precio)` en un archivo de
  `src/paginas/hoja/` → `npm run lint` falla; revertir.
- [ ] **Paso 3:** `npx vitest run --maxWorkers=3` y `npm run lint` en verde.
- [ ] **Paso 4:** commit `test(front): la regla de ESLint reemplaza 14 vigilancias por expresion regular (C)`.

## Ola 2 (después de cerrar la Ola 1 con la suite completa)

### Tarea 5 (A1-e): el último lector y el trinquete de la frontera de cifras

**Archivos:**
- Modificar: `api/rutas/libros.py:441-452` (`_umbral`)
- Crear: `tests/unit/test_frontera_decimales_api.py`
- Prueba: `tests/integration/test_api_libros.py`

**Interfaces:**
- Produce: `PERMITIDOS: frozenset[str]`, de la forma `"archivo.py:función"`: las llamadas `Decimal(<no literal>)` de
  `api/` que leen un valor del propio servidor y no una entrada. Se miden ese día; el 2026-12-01 eran
  `presentacion.py` (línea 26), `esquemas_hoja.py` (línea 299) y `libros.py` (línea 624). La prueba recorre con `ast`
  `api/**/*.py` y exige que el conjunto encontrado sea un subconjunto de `PERMITIDOS`.

- [ ] **Paso 1: pruebas en rojo:** `test_un_umbral_con_exponente_es_422`: `POST /v1/libros` con `umbral="5e-2"`
  → 422 (hoy se lee como 0,05). Y la prueba del trinquete.
- [ ] **Paso 2:** correr → las dos fallan (el trinquete encuentra `libros.py:_umbral`).
- [ ] **Paso 3:** `_umbral` usa `decimal_de_maquina` y conserva su mensaje y su rango.
- [ ] **Paso 4:** verde.
- [ ] **Paso 5:** commit `fix(api): el umbral del libro usa la regla unica y un trinquete cierra la frontera (A1)`.

### Tareas 8, 9 y 10 (A4-b, c y d): migrar los `except ValueError` por grupos

El mismo procedimiento para cada grupo; cada grupo es un commit y una revisión.

| Tarea | Archivos de `api/rutas/` |
|---|---|
| 8 | `indices.py` (7), `precios_empresa.py` (4), `fcas.py` (1) |
| 9 | `produccion.py` (3), `vial.py` (3), `riesgo.py` (2), `revision.py` (2), `auditorias.py` (2), `rendimientos.py` (2) |
| 10 | los de una sola ocurrencia: `admin_asistente`, `admin_claves_api`, `admin_empresas_registradas`, `casos`, `computos`, `control`, `hoja`, `hoja_cadena`, `hoja_exportar`, `hoja_lecturas`, `hoja_plano`, `listas`, `mercado`, `presupuestos`, `primer_arranque`, `procura`, `reajuste`, `sesion`, `tablero` |

**Interfaces:**
- Consume: `instalar_manejadores` y `rechazo` (tareas 6 y 7).
- **La tarea 8 crea el trinquete**, con el conteo medido **después de unir la Ola 1** (44 el 2026-12-01; las tareas
  3 y 4 pueden cambiarlo): `tests/unit/test_trinquete_errores_api.py` con `TOPE_EXCEPT_VALUEERROR: int`. Recorre con
  `ast` `api/rutas/*.py`, cuenta los `except` cuyo tipo incluye `ValueError` y exige `cuenta <= TOPE`. Es su paso 0:
  pasa en verde al crearse, porque fija el estado de ese día. Las tareas 8 a 10 bajan el tope.
- **Regla de decisión, una por `except`:**
  1. Responde 422 con `str(error)` y no hace nada más → se borra (lo hace el manejador global, que ahora deja
     traza).
  2. Responde otro estado (400, 409) o un mensaje propio → se acota a la subclase que lo lanza. Si `aplicacion/`
     lanza un `ValueError` desnudo, se crea allí una subclase con nombre del dominio (como `ComposicionInvalida`) y se
     lanza esa. Si quien lo lanza es `core/`, se deja como está, con el comentario
     `# ValueError del núcleo: requiere expediente`.
  3. Atrapa todo para traducirlo con un mensaje fijo → `rechazo(...)`.

- [ ] **Paso 1: fijar.** Por cada `except` del grupo, una prueba de la ruta que lo dispara y fija estado y `detalle`.
  Si ya existe, se cita. Estas pruebas pasan hoy.
- [ ] **Paso 2:** aplicar la regla de decisión.
- [ ] **Paso 3:** las pruebas del paso 1 siguen en verde; bajar `TOPE_EXCEPT_VALUEERROR` al nuevo conteo exacto y
  correr `tests/unit/test_trinquete_errores_api.py`.
- [ ] **Paso 4:** `uv run pytest -W error -q -n auto --dist loadfile tests/integration tests/unit -k "api"` en verde.
- [ ] **Paso 5:** commit `refactor(api): <grupo> deja la traduccion de errores a la frontera (A4)`.

### Tarea 16 (C1): trinquete de complejidad C901

**Archivos:**
- Crear: `scripts/trinquete_complejidad.py`, `scripts/trinquete_complejidad.json` (línea base),
  `tests/unit/test_trinquete_complejidad.py`
- Modificar: `.github/workflows/ci.yml` (trabajo `calidad`, después del paso «Ruff»)

**Interfaces:**
- Produce: `UMBRAL = 10`; `leer_salida(json_de_ruff: str) -> dict[str, list[int]]` (clave `"ruta/posix.py::función"`,
  valor la lista de complejidades de mayor a menor, porque varios métodos pueden compartir nombre; se lee del mensaje
  `` `nombre` is too complex (N > 10) ``); `comparar(base: Mapping[str, list[int]], actual: Mapping[str, list[int]])
  -> list[str]` (un texto por violación: una clave nueva, más funciones que en la base, o una complejidad mayor que la
  de la misma posición); `main(argv: list[str] | None = None) -> int` (0 si no hay violaciones; `--actualizar`
  reescribe la base solo para bajar, nunca para subir). La medición es
  `ruff check --select C901 --config lint.mccabe.max-complexity=10 --output-format json --exit-zero .`: solo lee, y
  mide también `core/` sin escribir en él.

- [ ] **Paso 1: pruebas en rojo:** `comparar({"a.py::f": [12]}, {"a.py::f": [13]})` da una violación que nombra
  `a.py::f`; con `[11]` no da ninguna; una clave nueva da una violación; `leer_salida` de un JSON de ejemplo con
  `extender_semanas` de complejidad 32 da `{"adapters/hoja_empresa/escritor/programacion.py::extender_semanas": [32]}`.
- [ ] **Paso 2:** `uv run pytest -W error -q tests/unit/test_trinquete_complejidad.py` → falla la importación.
- [ ] **Paso 3:** implementar; generar la línea base (88 funciones el 2026-11-29) y añadir a la CI
  `uv run --no-sync python scripts/trinquete_complejidad.py`.
- [ ] **Paso 4:** verde; el guion devuelve 0 sobre el árbol; con una función nueva de complejidad 11 en un archivo de
  prueba temporal devuelve 1 (se comprueba y se borra).
- [ ] **Paso 5:** commit `ci: trinquete de complejidad C901 (no empeorar lo que ya existe) (C)`.

### Tarea 17 (C2): mypy en la CI, empezando por los módulos nuevos

**Archivos:**
- Modificar: `pyproject.toml` (`mypy>=1.13` en `[dependency-groups].dev`; sección `[tool.mypy]`), `uv.lock`,
  `.github/workflows/ci.yml` (trabajo `pruebas`, solo en la pierna `ubuntu-latest`, después de «Entorno completo»; el
  trabajo `calidad` no instala FastAPI)

**Interfaces:**
- `[tool.mypy]`: `python_version = "3.12"`, `strict = true`, `follow_imports = "silent"`,
  `files = ["aplicacion/cifras.py", "api/errores.py", "scripts/medicion_ia"]`. Cada módulo nuevo de la Etapa 3 de la
  IA se añade a `files` en su propio PR.

- [ ] **Paso 1 (rojo honesto: no hay prueba de pytest que valga aquí):** `uv run mypy` falla porque mypy no está
  instalado.
- [ ] **Paso 2:** añadir la dependencia, `uv lock`, la sección y el paso de la CI
  (`if: matrix.etiqueta == 'ubuntu-latest'`, `run: uv run --no-sync mypy`).
- [ ] **Paso 3:** `uv run mypy` sin errores. Si hay errores, se corrigen **solo** dentro de los archivos de `files`;
  nunca con `# type: ignore` sin motivo escrito.
- [ ] **Paso 4:** commit `ci: mypy estricto sobre los modulos nuevos (C)`.

---

## Orden y paralelo

**Ola 1: tres carriles, sin archivos en común.**

| Carril | Tareas, en orden | Archivos que toca |
|---|---|---|
| 1. Cifras | 1 → 2 → 3 → 4 → 20 | `aplicacion/cifras.py`, `aplicacion/composicion.py`, `asistente/validacion.py`, `api/rutas/{fcas,riesgo,produccion,mercado,hoja_llevar}.py`, `api/esquemas_vial.py` |
| 2. Errores y arranque | 6 → 7 → 11 → 12 | `api/errores.py`, `api/rutas/{libros,hoja_libro}.py`, `api/main.py`, `operacion/lanzador.py`, `aplicacion/manifiesto_corrida.py`, `scripts/medicion_ia/__init__.py` |
| 3. Front | 13 → 14 → 15 → 18 → 19 | `frontend-desktop/src/api/*`, `paginas/mercado/*`, `visor/Visor.tsx`, `api/tipos.ts`, `paginas/hoja/ObjetivoDeMercado.tsx`, `eslint.config.js` y las 14 pruebas |

Las pruebas nuevas de cada carril van en archivos propios: nadie toca `tests/unit/test_arquitectura.py`.

Cierre de la Ola 1: suite completa de Python y del front, `ruff`, `meta_datos.py`, guardia del núcleo.

**Ola 2: dos carriles.**

| Carril | Tareas | Por qué después |
|---|---|---|
| 1. Frontera | 5 → 8 → 9 → 10 | 5 toca `libros.py` (carril 2 de la Ola 1); 8 a 10 tocan archivos de las tareas 3 y 4 y necesitan el traductor de la 7; la 8 mide el tope del trinquete sobre la Ola 1 ya unida |
| 2. CI | 16 → 17 | 17 tipa `api/errores.py` y `aplicacion/cifras.py`; las dos tocan `ci.yml` |

**Cómo se reparten los commits:** cada carril trabaja en su propia carpeta (el checkout principal o uno de los dos
árboles de `.worktrees/` que permite NORMAS §3; no se crean nuevos, por el peso del repositorio; ver «Reparto por líneas», Paso 0) y en su propia rama (`feature/deuda-d1-cifras`, `-errores` y `-front`), y
Claude las une en `feature/deuda-d1` al cerrar la ola. Los revisores `silice-rev-*` y el árbitro revisan cada tarea;
`ecc:code-review` revisa la rama entera.

**Orden si hay un solo agente:** 1, 2, 20, 6, 11, 3, 4, 7, 5, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19. Primero va lo que
condiciona la IA A y el primer arranque, como pedía la recomendación de la auditoría.

## Reparto por líneas (2026-12-02)

Eugenio decidió el 2026-12-02 trabajar en tres líneas con agentes (manual de orquestación, §5, regla 13). Esta sección
asigna las tareas de arriba a esas líneas sin cambiar su contenido. Los carriles de «Orden y paralelo» siguen valiendo:
cada carril es un agente.

**Lo que resulta del mapa de archivos:**
- **Ninguna tarea de D-1 toca `migraciones/` ni el esquema de `instalacion.db`.** La línea de base de datos
  (`silice-base-datos`) no tiene tarea en D-1. Su lugar entre los 3 agentes lo ocupa el segundo carril del back.
- **Ninguna tarea cambia una ruta.** Las tareas 3, 4, 5 y 8 a 10 cambian qué entrada da 422, no la forma de las
  respuestas. La tarea 7 deja `tests/unit/test_openapi.py` en verde. Las 14 y 15 leen respuestas que ya están en
  `docs/api.json`: el front trabaja contra el contrato del commit en que empieza la ola, no contra el back de la otra
  línea. Si una tarea descubre que necesita cambiar `docs/api.json`, se detiene. La línea back hace primero el commit del
  contrato, que sale del código (regla 13: el modelo, la firma de la ruta, su prueba de contrato y `docs/api.json`
  regenerado).

| Tarea | Línea (agente) | Ola y carril | Archivos de producción | Espera a |
|---|---|---|---|---|
| 1 | back (`silice-backend`) | 1, cifras | `aplicacion/cifras.py` | — |
| 2 | back (`silice-backend`) | 1, cifras | `aplicacion/composicion.py` | 1 |
| 3 | back (`silice-backend`) | 1, cifras | `api/rutas/{fcas,riesgo,produccion}.py` | 1 |
| 4 | back (`silice-backend`) | 1, cifras | `api/rutas/{mercado,hoja_llevar}.py`, `api/esquemas_vial.py` | 1, 2 |
| 20 | back (`silice-asistente-ia`) | 1, cifras | `aplicacion/cifras.py`, `asistente/validacion.py`, `tests/fixtures/cifras_citadas.json` | 1 (mismo archivo: va después de 4, en el mismo árbol) |
| 6 | back (`silice-backend`) | 1, errores | `api/errores.py` (nuevo), `api/rutas/{libros,hoja_libro}.py` | — |
| 7 | back (`silice-backend`) | 1, errores | `api/errores.py`, `api/main.py` | 6 |
| 11 | back (`silice-backend`) | 1, errores | `operacion/lanzador.py` | — (va en el carril para no abrir un cuarto agente) |
| 12 | back (`silice-backend`) | 1, errores | `aplicacion/manifiesto_corrida.py`, `scripts/medicion_ia/__init__.py` | `scripts/medicion_ia/` en `main` |
| 13 | front (`silice-frontend`) | 1, front | `frontend-desktop/src/api/lectores.ts` | — |
| 14 | front (`silice-frontend`) | 1, front | `src/api/mercado.ts`, `src/paginas/mercado/*`, `src/paginas/hoja/ObjetivoDeMercado.tsx` | 13 |
| 15 | front (`silice-frontend`) | 1, front | `src/api/librosAuditoria.ts`, `src/visor/Visor.tsx`, `src/api/tipos.ts` | 13 |
| 18 | front (`silice-frontend`) | 1, front | `frontend-desktop/eslint.config.js` | 14 y 15 (su lista `files` incluye `src/api/mercado.ts` y `src/api/librosAuditoria.ts`, que crean ellas) |
| 19 | front (`silice-frontend`) | 1, front | las 14 pruebas con expresiones regulares | 18 y 14 (`Cotizaciones.test.tsx` y `sinCalculo.test.ts` son de `paginas/mercado/`; ninguna de las 14 está en `visor/`) |
| 5 | back (`silice-backend`) | 2, frontera | `api/rutas/libros.py` | cierre de la Ola 1 (6 tocó `libros.py`) |
| 8 | back (`silice-backend`) | 2, frontera | `api/rutas/{indices,precios_empresa,fcas}.py` | 7 y la Ola 1 unida (mide el tope) |
| 9 | back (`silice-backend`) | 2, frontera | `api/rutas/{produccion,vial,riesgo,revision,auditorias,rendimientos}.py` | 8 |
| 10 | back (`silice-backend`) | 2, frontera | los 19 archivos de una sola ocurrencia | 9 |
| 16 | back (`silice-backend`) | 2, CI | `scripts/trinquete_complejidad.py` y `.json`, `ci.yml` | cierre de la Ola 1 |
| 17 | back (`silice-backend`) | 2, CI | `pyproject.toml`, `uv.lock`, `ci.yml` (y, si mypy lo pide, `aplicacion/cifras.py`, `api/errores.py` y `scripts/medicion_ia/`) | 16 (`ci.yml`), la Ola 1 (tipa `api/errores.py` y `aplicacion/cifras.py`) y `scripts/medicion_ia/` en `main` (PR #164) |

**Por línea:**
- **Back:** tareas 1 a 12, 16, 17 y 20, en dos carriles con un agente cada uno. En la Ola 1 son cifras
  (1 → 2 → 3 → 4 → 20) y errores (6 → 7 → 11 → 12). En la Ola 2 son frontera (5 → 8 → 9 → 10) y CI (16 → 17).
  La tarea 20 la hace `silice-asistente-ia` en el árbol del carril de cifras, después de la 4: comparte
  `aplicacion/cifras.py` con la 1.
- **Front:** tareas 13, 14, 15, 18 y 19, en la Ola 1 (13 → 14 → 15 → 18 → 19). En la Ola 2 no tiene tareas.
- **Base de datos:** ninguna.

**Agentes a la vez:** 3 en la Ola 1 (cifras, errores y front) y 2 en la Ola 2 (frontera y CI). Nunca más de 3.

**Ola 2, archivos compartidos (2026-12-02):** el carril de frontera (5, 8, 9 y 10) no edita `aplicacion/cifras.py`,
`api/errores.py` ni `scripts/`, que pueden ser de la tarea 17; si una tarea de 8 a 10 necesita una subclase de
error, la crea en el módulo de `aplicacion/` que lanza el error. Si la 17 necesita tocar un archivo del carril de
frontera para corregir mypy, espera a que ese carril lo suelte (un archivo, una línea a la vez: regla 13).

**Paso 0, antes del 2026-12-16 (lo decide Eugenio):** hoy hay 7 árboles vivos en `.worktrees/`, más de los dos sin
núcleo que permite NORMAS §3 además del checkout principal, y solo uno está limpio. Cambios sin guardar el
2026-12-02 (`git -C .worktrees/<x> status --porcelain`): `s2m3` 3, `s2mb-maprex` 156, `s2mc` 9, `s4` 13, `s43` 1,
`sf` 0 y `tanda` 1. Eugenio decide qué árboles se retiran y qué pasa con su trabajo sin guardar (guardarlo en una
rama o descartarlo él). Se retiran con `git worktree remove <árbol>`, **nunca con `--force`**: si el comando se niega
porque hay cambios, se para y se pregunta. Nada se borra a mano. Al final quedan dos árboles limpios para la Ola 1.

**Carpetas y ramas:** un carril trabaja en el checkout principal y los otros dos en los dos árboles limpios del
Paso 0 (regla 13: un árbol por carril, dentro del tope de NORMAS §3). Ningún árbol que se use tiene trabajo sin
guardar
(`git -C <árbol> status` limpio). Las ramas son `feature/deuda-d1-cifras`, `-errores` y `-front` en la Ola 1, y
`-frontera` y `-ci` en la Ola 2, todas desde `feature/deuda-d1`.

**Integración:** los agentes no hacen commit. El integrador (Claude) corre las pruebas de la tarea y hace sus commits
(rojo y después verde). Al cerrar cada ola une los carriles en `feature/deuda-d1` en este orden:

- **Ola 1:** errores → cifras → front. Errores crea `api/errores.py`, que nadie más toca, y los tres conjuntos de
  archivos no se cruzan.
- **Ola 2:** frontera → CI.

Después de cada unión corre la suite completa y las guardias. Las fronteras entre capas las vigilan
`tests/unit/test_arquitectura.py` y `scripts/guardia_nucleo.py`. Ningún carril edita `test_arquitectura.py`.

## Fuera del plan

- **Requiere expediente (toca `core/`):** que un `ValueError` o un `KeyError` desnudos dejen de ser «dato inválido» o
  «no existe» y pasen a 500. `core/` lanza 192 `ValueError` y usa `KeyError` para decir «no existe»
  (`core/budget/_modelo.py:24`, `core/catalog/repositorio.py:80`): distinguir el defecto del dato pide clases de error
  propias en el núcleo. Hasta entonces, la tarea 7 hace que esos errores al menos dejen su traza.
- **Lista «después de defender»:** los hallazgos B6 a B12 de la auditoría, incluido el tipo `ExistenciaRespuesta`
  desactualizado (sin `ultimo_conteo`), que no es una ruta de la IA; también generar los tipos desde `docs/api.json`
  (ADR 18).
- **CI por área** (fue la tarea 21, añadida y retirada el 2026-12-02): el repositorio es público, los minutos no
  cuestan y el ahorro era de unos 3 minutos por PR (ub-mode: Subtract Before You Add). Con eso quedan sin objeto los
  hallazgos LA4 a LA8 de su revisión (la lista blanca de `resumen`, «ante la duda, corre todo», el fin de línea en
  Windows, la clave `on` de YAML y la protección de `main`). Si se retoma, se corrigen antes. Hoy `main` no tiene
  protección de ramas (verificado por la revisión el 2026-12-02).

## Riesgos

| Riesgo | Qué hacer |
|---|---|
| Un cliente o un banco de pruebas manda hoy «1e3», «+5» o un exponente a una ruta de máquina, y pasará a recibir 422 | la suite completa al cerrar la Ola 1 lo muestra; `exacto` (`api/presentacion.py:62`) y `leerCifra` nunca los escriben. Si aparece, se corrige quien escribe, no la regla |
| El banco del experimento o el asistente (`aplicacion/hoja.py:538`) escriben decimales que la regla estricta rechaza | correr `tests/unit/test_linea_base_*.py` y las pruebas de la Hoja en la tarea 2; la medición v1 ya está cerrada |
| El registro WARNING de la tarea 7 llena el registro con errores normales del usuario | nivel WARNING, una línea por petición; si molesta, el nivel lo baja `ajustes.nivel_registro`, no el código |
| La reestructuración del front cambia `paginas/mercado/` o `visor/` mientras corre el carril 3 | el carril 3 empieza solo si esas pantallas no están abiertas en otra rama; las funciones de `src/api/` sobreviven al cambio de cara |
| Las pruebas de registro filtran por el nombre `api.rutas.libros` | la tarea 6, paso 4, las ajusta |
| La línea base de C901 congela funciones que nadie va a bajar | es el propósito del trinquete: no exige arreglar, solo impide empeorar; `--actualizar` solo baja |

## Deuda observada en la CI (2026-12-03)

Tres pruebas fallan a veces cuando la máquina está cargada y pasan al repetirlas, con el mismo código. Se
arreglan por causa raíz (ub-mode: «A guard that only hides the crash is not a fix»), nunca subiendo el tiempo:
- `tests/unit/test_api_aprobaciones.py:768` (`assert tardo < 4`; dio 7,49 s con «database is locked», CI del
  2026-12-02);
- `tests/unit/test_api_hoja_versiones.py::test_dos_peticiones_a_la_vez_obtienen_codigos_distintos_y_la_cadena_queda_sana`
  (falló en local bajo carga el 2026-12-02 y pasó tres veces sola);
- `tests/unit/test_vial_derivacion.py:316` (`test_rendimiento_quinientos_tramos`, `< 2` s; dio 2,84 s en Ubuntu,
  CI run 46998016200).
Se asignan a la línea back en la Ola 2 (carril de frontera), después de las tareas de errores.

## Ola de la auditoría del tutor (desde el 2026-12-17)

**Nota fechada (2026-12-03).** El tutor entregó una auditoría técnica (H01 a H22, R1 a R15), resumida y verificada en
[la bitácora del 2026-12-03](../bitacora/2026-12-03-auditoria-del-tutor.md). Eugenio la ordenó «por fases»: lo que
no cambia el programa va ahora en `feature/auditoria-tutor-ci` (R8 y la parte de CI de R13); lo de abajo entra con
D-1 desde el 2026-12-17; lo que toca `core/` o `aplicacion/hoja.py` espera el aval del tutor
([expedientes AUD-E1 a AUD-E6](../expedientes/2026-12-03-expedientes-auditoria.md)). Las restricciones globales de
este plan valen igual (TDD, comandos de verificación, ningún dato de la empresa, commits del integrador). El número 21
lo tuvo la CI por área, retirada el 2026-12-02 sin código («Fuera del plan»); desde aquí lo lleva R6.

**El front no se toca aún** (Eugenio, 2026-12-03): ninguna tarea de esta ola cambia `frontend-desktop/`. Si una ruta
cambia, cambia de forma compatible: los parámetros nuevos son opcionales y la respuesta de hoy no cambia.

| Tarea | R (H) | Línea (regla 13) | Espera a | Aval |
|---|---|---|---|---|
| 21 | R6 (H10) | back | cierre de la Ola 1 (la tarea 7 toca `api/main.py`) y `feature/front-b1` en `main` | — |
| 22 | R5 (H09) | back; base de datos para la migración | 21 | — |
| 23 | R12 (H07, H18) | base de datos para los índices; back para el N+1 y la paginación | cierre de la Ola 1 | la parte de `core/models/`: **espera el aval AUD-E2** |
| 24 | R11 (H17) | back, carril de cifras | 20 | — |
| 25 | R7 (H11) | back; base de datos para la migración | 22 | — |
| 26 | R4 (H08) | back | 11 (toca `operacion/lanzador.py`) | — |
| 27 | R10 (H16) | back | cierre de la Ola 1 | — |

### Tarea 21 (R6, H10): límite de solicitudes por equipo y por ruta, sin freno global

**Archivos:** `seguridad/cuentas.py:88-119` (`FrenoGlobal`, sale), `seguridad/limites.py` (nuevo: la única regla de
límites), `api/main.py` (la instala en las rutas que escriben), `seguridad/solicitudes.py:594-595` (deja de usar
`FRENO`; el archivo llega con `feature/front-b1`). Prueba: `tests/unit/test_limites.py` (nueva).

**Diseño:** una sola regla con la clave (equipo, ruta). El equipo sale de `clave_de_equipo`, que hoy está en
`seguridad/solicitudes.py` de `feature/front-b1` (IPv6 agrupado por `/64`) y se muda a `seguridad/limites.py`. La IP
es `request.client.host`; no se confía en `X-Forwarded-For` (no hay proxy). El estado vive en el proceso, como
declara ADR 9. El freno por cuenta del login se queda: protege una contraseña, no el servidor.

- [ ] **Paso 1: prueba en rojo.** (a) 20 fallos de login desde el equipo A no hacen esperar al equipo B (hoy sí: el
  freno es global y cualquiera bloquea a todos); (b) pasado el tope, una ruta que escribe y no es el login responde
  429 con `Retry-After` (hoy no hay límite); (c) el tope de una ruta no consume el de otra.
- [ ] **Paso 2:** correr → fallan (a), (b) y (c) por la razón esperada.
- [ ] **Paso 3:** `seguridad/limites.py`; `api/main.py` la instala; sale `FrenoGlobal`; `solicitudes.py` usa la regla.
- [ ] **Paso 4:** verde, y `tests/unit/test_cuentas*.py` y `tests/unit/test_api_sesion*.py` en verde.
- [ ] **Paso 5:** commit `fix(seguridad): limite por equipo y por ruta en vez del freno global (R6, H10)`.

### Tarea 22 (R5, H09): la clave de API con alcance y con nombre en la bitácora

**Archivos:** `api/sesion_web.py:127-129` (hoy acepta la clave sin mirar el rol), `seguridad/claves_api.py` (`crear`
recibe el alcance), el modelo `ClaveApi` de `seguridad/modelo.py`, `seguridad/eventos.py` (la acción hecha con una
clave queda a su nombre) y una migración de `instalacion.db` (la siguiente libre, hoy `ins_0013`, con `downgrade`).
Prueba: `tests/unit/test_claves_api_alcance.py` (nueva).

- [ ] **Paso 1: prueba en rojo.** (a) una clave de alcance «leer» que llama una ruta de `EDITAR` recibe 403 (hoy
  pasa); (b) una acción hecha con una clave deja en la bitácora la etiqueta de la clave (`claves_api.etiqueta`), no un
  actor vacío; (c) tras la migración, las claves que ya existen pueden lo mismo que hoy (el alcance por omisión es el
  de hoy; Eugenio puede restringirlas después).
- [ ] **Paso 2:** correr → fallan (a) y (b).
- [ ] **Paso 3:** la línea de base de datos hace la migración (columna de alcance, `downgrade` y la prueba de subir,
  bajar y subir); la línea back, el resto. El alcance se resuelve con la misma tabla de `seguridad/permisos.py`: una
  clave tiene un rol, no una lista propia de permisos.
- [ ] **Paso 4:** verde, y `tests/unit/test_claves_api_y_red.py` y `tests/unit/test_openapi.py` en verde.
- [ ] **Paso 5:** commits `feat(migraciones): alcance de las claves de API` y `fix(api): la clave de API respeta su
  alcance y firma la bitacora (R5, H09)`.

### Tarea 23 (R12, H07 y H18): índices, N+1 y paginación

**Archivos:** migraciones de casos y de `instalacion.db` con los índices de las claves foráneas de las tablas **fuera**
de `core/` (`aplicacion/tablas_*.py`, `seguridad/modelo.py`); `aplicacion/tablero.py:171-173` (N+1);
`api/rutas/catalogo.py:21-29` y una consulta paginada en `aplicacion/` (no en `core/catalog/`). Pruebas:
`tests/unit/test_indices_fuera_del_nucleo.py` (nueva), `tests/unit/test_aplicacion_tablero.py` y
`tests/integration/test_api.py`.

**Espera el aval AUD-E2** la parte de los modelos de `core/models/` y las fechas con zona; esta tarea no los toca.

- [ ] **Paso 1: prueba en rojo.** (a) toda clave foránea de las tablas fuera de `core/` tiene un índice que empieza
  por ella (hoy falla con la lista); (b) el tablero de un caso construido con 30 versiones hace un número de consultas
  que no crece con las versiones (se cuentan con el evento `before_cursor_execute`; hoy crece); (c)
  `GET /partidas?limite=10&desde=10` devuelve las filas 11 a 20 en el orden de hoy, y sin parámetros devuelve lo mismo
  que hoy.
- [ ] **Paso 2:** correr → fallan (a), (b) y (c).
- [ ] **Paso 3:** la línea de base de datos hace las migraciones (con `downgrade`); la línea back, el N+1 (una sola
  consulta) y la paginación. La paginación cambia la firma de la ruta: contrato primero (regla 13), con `docs/api.json`
  regenerado. Los parámetros son opcionales y el front no cambia.
- [ ] **Paso 4:** verde, y `tests/unit/test_aplicacion_tablero.py`, `tests/integration/test_api.py` y
  `tests/unit/test_openapi.py`.
- [ ] **Paso 5:** commits `feat(migraciones): indices de las claves foraneas fuera del nucleo (R12, H07)`,
  `perf(aplicacion): el tablero sin N+1 (R12, H18)` y `feat(api): paginacion opcional de partidas e insumos (R12, H18)`.

### Tarea 24 (R11, H17): una sola regla para escribir los miles, unida a la tarea 20

**Archivos:** `aplicacion/cifras.py` (el mismo archivo y el mismo carril que las tareas 1 y 20; va después de la 20),
`aplicacion/consulta.py:123-128` (`_con_coma`) y `aplicacion/plan_rendimientos.py:139-140` (`_entero_con_miles`).
Prueba: `tests/unit/test_aplicacion_cifras.py`.

**Sin duplicar la tarea 20:** la 20 deja en `aplicacion/cifras.py` la regla para **leer** cifras citadas; esta añade
solo la de **escribir** los miles, junto a `texto_de_cifra` (`aplicacion/cifras.py:85`), que ya la lleva por dentro.
No crea otra gramática de números ni otro módulo.

- [ ] **Paso 1: fijar y rojo.** Una tabla fija lo que `_con_coma` y `_entero_con_miles` escriben hoy («1.234,50»,
  «0,00», «1.000»; `_con_coma` completa a dos decimales y `texto_de_cifra` no, y así se quedan). En rojo:
  `test_escribir_miles_es_una_sola_regla` (`ImportError` de la función nueva).
- [ ] **Paso 2:** correr → solo falla la nueva.
- [ ] **Paso 3:** la función de miles en `aplicacion/cifras.py`; `texto_de_cifra`, `_con_coma` y `_entero_con_miles` la
  usan.
- [ ] **Paso 4:** verde la tabla fijada, `tests/unit/test_aplicacion_cifras.py`,
  `tests/unit/test_consulta_unidades_y_proveedores.py` y `tests/unit/test_plan_rendimientos.py`.
- [ ] **Paso 5:** commit `refactor(aplicacion): una sola regla para escribir los miles (R11, H17)`.

**`_parsear_especificaciones` no se une en esta tarea.** Tiene 4 copias (`adapters/civil/tabular.py:49`,
`adapters/industrial/adaptador.py:26`, `adapters/sistemas/adaptador.py:44`, `adapters/telecom/adaptador.py:26`), y un
adaptador solo importa la biblioteca estándar, `core.contracts` y su propio paquete (`tests/unit/test_arquitectura.py:3`).
Un lugar común sería `core/contracts/` (pide expediente) o un cambio de esa regla. Mientras tanto, una prueba de paridad
corre la misma tabla de casos sobre las cuatro copias para que se comporten igual. Lo decide Eugenio.

### Tarea 25 (R7, H11): membresía por caso

**Archivos:** una tabla de membresía (caso, usuario, rol) en `instalacion.db` con su migración (`downgrade`);
`seguridad/permisos.py` (la decisión de permiso mira el rol **y** la membresía, en una sola función);
`api/caso_web.py` (elegir un caso exige ser miembro); la lista de casos en `aplicacion/`; rutas nuevas para administrar
miembros (contrato primero, regla 13; el front las usará más adelante). Prueba: `tests/unit/test_membresia_caso.py`
(nueva).

- [ ] **Paso 1: prueba en rojo.** (a) un usuario con rol de armar que no es miembro de un caso recibe 403 al abrirlo
  (hoy lo abre); (b) la lista de casos solo muestra aquellos de los que es miembro; (c) el administrador ve todos; (d)
  tras la migración, todo usuario que existía es miembro de todo caso que existía (nadie pierde acceso el día del
  cambio).
- [ ] **Paso 2:** correr → fallan (a), (b) y (d).
- [ ] **Paso 3:** la línea de base de datos, la tabla y la migración; la línea back, la regla y las rutas.
- [ ] **Paso 4:** verde, y `tests/unit/test_permisos.py`, `tests/unit/test_api_casos*.py`,
  `tests/unit/test_api_caso_web_hoja.py` y `tests/unit/test_openapi.py`.
- [ ] **Paso 5:** commits `feat(migraciones): membresia por caso` y `feat(seguridad): permisos por caso (R7, H11)`.

**Enmienda del 2026-12-05 (decisiones de Eugenio; [especificación](../especificaciones/2026-12-05-membresia-por-caso-design.md)).**
La tarea se construye según la especificación. Lo de arriba queda como estaba; esto es lo que cambia:

- **Archivos.** La tabla de la instalación es `caso_miembro (caso_identificador, usuario_id)`, **sin rol**
  (especificación §4.2), en `ins_0018`. Se suma una tabla de identidad dentro de cada caso, `caso_identidad`, en
  `caso_0027` (§4.1 y §9). Por eso la tarea espera también a `caso_0026` de la línea de datos.
- **Paso 1.** (a) cambia: elegir un caso ajeno da 404 y trabajar en uno ajeno ya abierto da 403 (§7). (c) se extiende:
  quien revisa y las cuentas mixtas también ven todo, y la clave de API no mira miembros (decisiones 2 y 3). **(d) se
  reemplaza:** la migración no siembra nada; tras ella `caso_miembro` está vacía, todo caso sin miembros sigue abierto y
  nadie pierde acceso (decisión 1). Se suman las pruebas (e) a (k) y las de la §10.
- **Paso 2.** Fallan todas, cada una por la razón que da la tabla de la §10.
- **Paso 3.** Orden de commits de la §11: primero la línea de base de datos (las dos migraciones y la identidad), después
  el contrato de las rutas y al final la regla.
- **Paso 4.** Se suman las pruebas que lista la §10.
- **Paso 5.** Los commits son los de la §11.

### Tarea 26 (R4, H08): TLS en la red local y cookie `Secure`

**Archivos:** `api/sesion_web.py:59,63` (`secure` deja de ser `False` fijo), `operacion/lanzador.py` (Uvicorn con
certificado en el modo de red local), `seguridad/red.py` y la creación de un certificado propio de la instalación en
`operacion/`. Prueba: `tests/unit/test_tls_red_local.py` (nueva).

- [ ] **Paso 1: prueba en rojo.** (a) en el modo de red local, la cookie de sesión lleva `Secure`; (b) el modo de red
  local no arranca sin certificado; (c) en el bucle local (`127.0.0.1`) la ventana sigue entrando (los navegadores
  tratan `localhost` como contexto seguro; se comprueba con la ventana de pywebview antes de cerrar la tarea).
- [ ] **Paso 2:** correr → fallan (a) y (b).
- [ ] **Paso 3:** implementar; la regla de cuándo la cookie es `Secure` vive en un solo lugar.
- [ ] **Paso 4:** verde, y `tests/unit/test_api_sesion_web.py`, `tests/unit/test_claves_api_y_red.py` y
  `tests/unit/test_lanzador.py`.
- [ ] **Paso 5:** commit `feat(operacion): TLS en la red local y cookie Secure (R4, H08)`.

### Tarea 27 (R10, H16): un registro de adaptadores

**Archivos:** `api/rutas/computos.py:47-87` (`_adaptador`, la cadena de `if` de las líneas 56-87) y un registro
(dominio y extensión → fábrica) en un solo lugar fuera de `core/`. Prueba: `tests/unit/test_registro_adaptadores.py`
(nueva).

- [ ] **Paso 1: fijar y rojo.** Fijar lo de hoy: civil con `.ifc`, civil tabular con y sin `codigos`, telecom,
  industrial, sistemas, dominio desconocido y el 400 sin el extra de IFC. En rojo: todo `Dominio` tiene su entrada en
  el registro (`ImportError` del registro).
- [ ] **Paso 2:** correr → solo falla la nueva.
- [ ] **Paso 3:** el registro; `_adaptador` lo consulta. Las importaciones siguen siendo perezosas (el extra de IFC
  es opcional).
- [ ] **Paso 4:** verde la tabla fijada, `tests/integration/test_api_computo_coma_decimal.py` y
  `tests/integration/test_api.py`.
- [ ] **Paso 5:** commit `refactor(api): registro de adaptadores en vez de la cadena de if (R10, H16)`.

**Orden si hay un solo agente:** 24 (sigue a la 20 en el carril de cifras), 21, 22, 25, 23, 27 y 26. Como siempre, 3
agentes a la vez como máximo. Lo de núcleo (AUD-E1 a AUD-E4 y AUD-E6) va en su propio carril, uno a la vez, cuando
llegue el aval; AUD-E5 (`aplicacion/hoja.py`), en su rama, después de `medicion-v1` y del aval.
