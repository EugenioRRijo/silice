# Acta del re-congelado único (2026-12-07): el experimento y los sellos de las reglas

**Fecha:** 2026-12-07 · **Rama:** `feature/sellado-tras-medicion` (`.worktrees/tanda`), sobre `260067bf`, que ya une
el carril del núcleo (`ac275bb9`: AUD-E1, E2, E3, E4 y E6 rebanada 1) y `main` con D-1 (#183) · **Autoriza:** Eugenio,
2026-12-06, con la decisión «Adelantar ya»: hacer lo sellado (tarea 5 de D-1, `a_decimal`, L5, L7 y AUD-E5) y al final
**un solo** re-congelado con acta ([2026-12-06-sellado-tras-medicion.md](2026-12-06-sellado-tras-medicion.md)) ·
**Procedimiento:** el de las actas anteriores
([2026-12-03-recongelado-experimento-4.md](2026-12-03-recongelado-experimento-4.md) y las que cita): el acta y los
cambios en un commit, y el congelado aparte, con el árbol limpio.

Es **un solo** re-congelado para dos cosas que hasta hoy se sellaban por separado:

1. el congelado del experimento del asistente (`asistente/experimento/congelado.json`, RS-9);
2. los sellos de las reglas (`tests/unit/test_sellos_de_reglas.py` y `SELLOS_ETIQUETA` de
   `tests/unit/test_manifiesto_corrida.py`), que pasan de la etiqueta `reglas-congeladas-2026-11-24` a
   `reglas-congeladas-2026-12-07`.

`medicion-v1` **no cambia**: las sesiones con personas siguen con esa etiqueta, que no se mueve ni se borra.

## Por qué

- La decisión «Adelantar ya» (2026-12-06) cambió archivos sellados y del auditor: la tarea 5 de D-1, `a_decimal`, L5,
  L7 y AUD-E5, que parte `aplicacion/hoja.py` en el paquete `aplicacion/hoja/`.
- Después se partieron los dos módulos protegidos que quedaban: `aplicacion/composicion.py` y
  `adapters/hoja_empresa/reglas.py`.
- El carril del núcleo (AUD-E1, E2, E3, E4 y E6 rebanada 1) cambió `core/` con el aval del tutor.
- La unión de esas ramas dejó 16 pruebas en rojo (abajo, «Línea base»). Catorce se resuelven aquí; dos eran choques
  de la unión y se corrigieron antes, en commits propios.

Lo que **no** cambia en este re-congelado: las reglas, los umbrales, el texto del criterio de fracaso (el plan no
circular sellado), la taxonomía de plantilla y los resultados. `umbrales.py`, `core/verification/reglas.py`,
`adapters/vial/reglas.py`, `adapters/vial/constantes.py`, `aplicacion/causas_raiz.py`, el plan no circular y
`docs/tesis/taxonomia_fallas_plantilla.toml` conservan su huella (tabla de sellos). En `protocolo.json` solo cambia la
lista `archivos_del_auditor`; `umbrales`, `criterio_de_conteo`, `hipotesis_de_deteccion`, `semilla` y
`n_por_tipo_de_mutacion` quedan iguales (`git diff` del archivo).

El **cálculo** de la cifra que decide el criterio sí cambió después de la etiqueta del 2026-11-24, antes de
`medicion-v1` y fuera de los sellos; ver «El cálculo de la cifra de detección y el modo oficial», más abajo.

> **Añadido tras la revisión independiente (2026-12-07).** Las secciones «El cálculo de la cifra de detección y el
> modo oficial», «La maquinaria de los sellos después de la etiqueta», «Cambios de conducta de entrada» y «Límite
> heredado de la huella del auditor», la fila de los scripts en la tabla de sellos y la corrección de las filas de
> `espacio.py` y `versiones.py` se escribieron después del congelado (`ae25da14`). Responden a los hallazgos menores
> de la revisión. El commit declarado en `congelado.json` sigue siendo `2e9cfc79`: ninguno de esos cambios toca
> `archivos_del_auditor` (`congelado.verificar()` sigue en `[]`).

## El experimento no tuvo ninguna corrida de evaluación desde el anterior

El congelado existe para que nadie ajuste reglas viendo resultados (`asistente/experimento/congelado.py`, docstring).

- `git log --all -- docs/resultados_asistente_corridas.json` sale vacío: ninguna rama guardó jamás una corrida de
  evaluación.
- En el árbol no existen `docs/resultados_asistente_corridas.json` ni `docs/piloto_asistente_corridas.json`.
- Desde el congelado anterior (`ae1b617a`, commit declarado `6113577f`) el único commit que toca
  `asistente/experimento/congelado.json`, `docs/resultados_asistente*.json` o `docs/resultados_asistente.md` es el
  propio `ae1b617a`.
- La corrida de evaluación del asistente (T20) sigue «luego» y sin gasto (`docs/ESTADO.md`).

No hay resultados que estos cambios pudieran favorecer.

## Choques de la unión, corregidos antes del re-congelado

| Commit | Qué |
|---|---|
| `d55b15ca` | `api/esquemas_hoja.py` volvía a 1.043 líneas, sobre su tope de 1.042 en `MODULOS_GRANDES`: en `main` llegó justo al tope y `123eca05` alargó un docstring en una línea. El docstring vuelve a dos líneas; el tope no sube |
| `ec24fa2e` (rojo) → `4a661014` | `PENDIENTES` de `tests/unit/test_reloj.py` nombraba `aplicacion/hoja.py`, que ya es un paquete. Esos archivos y otros dos estaban en la lista solo «hasta `medicion-v1`». Salen de la lista y pasan al reloj único: `aplicacion/hoja/guardado.py` (`crear_primera_version`) y `asistente/registro.py` (`RegistroIA`) con `reloj.ahora_sin_zona`, y `api/rutas/libros.py` (`_ahora`) con `sesion_web.ahora()`, como `api/rutas/produccion.py`, porque una ruta no importa `core.reloj` (`test_las_rutas_no_entran_al_nucleo_por_dentro`) |

## El cálculo de la cifra de detección y el modo oficial

Esta sección deja constancia. No corrige la cifra ni la interpreta.

**Qué la calcula.** Seguí los imports desde `scripts/medir_auditoria_libro.py` y los comandos de
[docs/tesis/2026-11-25-guion-dia-de-medicion.md](../tesis/2026-11-25-guion-dia-de-medicion.md). Deciden la cifra:

| Archivo | Qué decide |
|---|---|
| `scripts/medir_auditoria_libro.py` | `deteccion` (el conteo), `criterio_de_fracaso`, `MODO_OFICIAL` (`:341`) y el intervalo de Wilson como texto |
| `scripts/medir_inyeccion.py` | Cuenta la detección de las fallas inyectadas en los dos modos (`--una-por-vez` y todas a la vez) y aplica `MODO_OFICIAL` |
| `scripts/medir_partidas.py` | El kappa experto–Sílice por partida, que también decide el criterio de fracaso |
| `scripts/hallazgos_previos.py` | El descuento de los hallazgos que el libro base ya tenía |
| `scripts/inyector_fallas.py` | Siembra las fallas de la taxonomía sellada: decide qué se cuenta como falla |
| `asistente/experimento/metricas.py` | `wilson`: el intervalo al 95 %. Ya estaba en `archivos_del_auditor` |

Lo demás de la cadena es código del producto: `fusion/proceso.py::procesar_libro`, `aplicacion/oraculo_hoja.py` y
`aplicacion/trasplante_valores.py`. Las reglas que corre ese código están selladas, pero esos tres archivos no; es el
mismo límite que describe «Límite heredado de la huella del auditor».

**La historia del modo oficial.**

- El 2026-11-25 Eugenio decidió que la cifra oficial era la de **todas las fallas a la vez**
  ([2026-11-25-cifra-oficial-de-deteccion.md](2026-11-25-cifra-oficial-de-deteccion.md)).
- Hasta el 2026-12-03 ese modo estaba fijo en `scripts/medir_inyeccion.py`. El commit `cdcbb4a8` (2026-12-03,
  «feat(medicion): MODO_OFICIAL decide la cifra oficial en un solo lugar») creó `MODO_OFICIAL =
  "una_por_vez"` en `scripts/medir_auditoria_libro.py`. En el docstring de `medir_inyeccion.py` borró este texto:
  «La cifra OFICIAL de detección es la de TODAS LAS FALLAS A LA VEZ, la de este modo (decisión de Eugenio,
  `docs/bitacora/2026-11-25-cifra-oficial-de-deteccion.md`). `--una-por-vez` da la cifra secundaria y no decide el
  criterio de fracaso.»
- La segunda enmienda de esa acta, del 2026-12-03, lo declara. Cito su texto literal:

  > **Decisión de Eugenio (2026-12-03, antes de abrir los libros nuevos):** ante la pregunta «la cifra de detección
  > del ensayo, vuelta a medir, dio 3 de 12 (25 %) cuando se exige el hallazgo en la celda exacta, y 11 de 12 (92 %)
  > cuando cuenta cualquier hallazgo nuevo. El umbral de fracaso es 50 %. ¿Qué hacemos?», eligió «Cambiar a
  > "cualquier hallazgo"».

  > El auditor avisa de la falla aunque no la marque en su celda, y eso es lo que usa el economista. **El cambio se
  > decidió después de ver el ensayo ficticio**, que favorece a la medida elegida; por eso:

- El cambio es anterior a `medicion-v1`: `git merge-base --is-ancestor cdcbb4a8 medicion-v1` sale con 0.
  `git log medicion-v1..HEAD` de los seis archivos de la tabla sale vacío: nadie los tocó después.
- El modo elegido coincide con el plan sellado, `docs/planes/2026-11-23-plan-auditoria-no-circular.md:143-147`
  (huella sin cambios desde la etiqueta). Su tabla dice «**12 fallas una por vez** (pruebas de mutación: detectada si
  la auditoría da un hallazgo que el libro limpio no daba)», y debajo: «Cómo se mide: `scripts/medir_inyeccion.py
  --una-por-vez`».
- Entre la etiqueta del 2026-11-24 y `medicion-v1` los cinco scripts cambiaron en nueve commits (`metricas.py` no cambió): `a1d32b17`, `710209f3`,
  `904db2e2`, `2951ba20`, `3cfa6d48`, `ed703169`, `06ba7491`, `fdd20ca1` y `cdcbb4a8`. `medir_partidas.py` y
  `hallazgos_previos.py` no existían en la etiqueta.

**Desde este re-congelado quedan sellados.** Los seis archivos de la tabla entran en `SELLOS` de
`tests/unit/test_sellos_de_reglas.py`: rojo en `f7fc0610` y huellas en `2f98afdd`. Sus huellas son las de hoy, iguales
a las de `medicion-v1`. Un cambio del conteo, del modo oficial, del criterio, del descuento, de la siembra o de Wilson
pone en rojo esa prueba y necesita un acta.

No entran en `SELLOS_ETIQUETA` (`tests/unit/test_manifiesto_corrida.py`). Por diseño, esa lista es igual a
`manifiesto()["reglas"]`, las huellas de `ARCHIVOS_REGLAS` de `aplicacion/manifiesto_corrida.py`: las **reglas** que
el manifiesto de cada corrida guarda junto al resultado. Los scripts no son reglas. Añadirlos exigiría cambiar
`ARCHIVOS_REGLAS` y el manifiesto que ya escriben las corridas, y eso cambiaría código fuera de este encargo.

## La maquinaria de los sellos después de la etiqueta

Tres commits posteriores a la etiqueta cambiaron **cómo** se calcula y se comprueba una huella, no las huellas:

- `710209f3` (2026-11-25). `aplicacion/manifiesto_corrida.py` pasa a `_huella_lf`: el SHA-256 del contenido con los
  CRLF cambiados por LF. Antes hasheaba los bytes del árbol de trabajo, que en Windows traen CRLF. Además suma
  `umbrales.py` a `ARCHIVOS_REGLAS`.
- `2951ba20` (2026-11-25). `test_manifiesto_corrida.py` deja de leer la etiqueta con `pytest.skip` y fija los SHA-256
  sellados en `SELLOS_ETIQUETA`.
- `d0e52fd9` (2026-11-27). Crea `tests/unit/test_sellos_de_reglas.py` con la misma regla LF, `SELLOS`,
  `HUELLA_DE_CORE` y la comparación con la etiqueta.

**Por qué los hashes siguen siendo correctos.**

- En la etiqueta, los blobs no tienen ningún CR: 0 CR en cada uno de los diez archivos de su mensaje. Por eso, para
  esos blobs, el SHA-256 crudo y el SHA-256 con LF son el mismo.
- Los diez valores del mensaje de `reglas-congeladas-2026-11-24` coinciden con los dos (comprobado con
  `git show reglas-congeladas-2026-11-24:<archivo>`, crudo y con LF), y son los que tenían `SELLOS` y
  `SELLOS_ETIQUETA`.
- En la línea base, `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta` pasó la comprobación de los doce archivos
  fijados contra la etiqueta. Solo falló después, en `core/`, porque el árbol ya tenía dos módulos que la etiqueta no
  tiene.

## Cambios de conducta de entrada

Son cambios en cómo se lee lo que alguien escribe. No son reglas de auditoría; se anotan para quien compare el
programa con `medicion-v1` o con la etiqueta del 2026-11-24:

- **El umbral de los libros** (`api/rutas/libros.py::_umbral`, `65839dc6`). Ya no acepta «5e-2», «+0.05», «.05» ni
  «0.0_5», ni cifras arábigas: da 422 con el mismo mensaje del rango. Antes se leían como 0,05.
- **`PATRON_NUMERO`** (`asistente/herramientas.py`, `a498eb08`) pasó de `\d` a `[0-9]`. El esquema que ve el modelo
  rechaza los dígitos que no son 0-9 con `NUMERO_INVALIDO`. `a_decimal` (`305a31b4`) lee «-0», «-0,0» y «-0.000» como
  0.
- **`decimal_desde_texto`** (hoy en `aplicacion/composicion/tablas.py`) rechaza la notación científica («1e3»), el
  guion bajo («1_000»), el signo «+» y los dígitos que no son 0-9. Viene de `9b29d82f` (D-1, tarea 2). Ya lo declaró
  el cuarto re-congelado ([2026-12-03-recongelado-experimento-4.md](2026-12-03-recongelado-experimento-4.md)), y
  `9b29d82f` es ancestro de `6113577f`: entra en esta acta solo al comparar con la etiqueta del 2026-11-24.
- **Los `__all__` nuevos** de `aplicacion/hoja/`, `aplicacion/composicion/` y `adapters/hoja_empresa/reglas/` quedan
  fuera del recuento de definiciones de las particiones: se escribieron al partir y reexportan los nombres públicos
  de antes. No cambian conducta.

## Límite heredado de la huella del auditor

La huella `auditor` cubre solo las rutas de `archivos_del_auditor`, no todo lo que se carga al medir. Al correr
`medicion_controlada` se cargan 196 módulos del repositorio, sin contar el guion; 65 están en la lista y 131 no.

- De esos 131, los 45 de `core/` (entre ellos `core/reloj.py` y `core/budget/libro.py`) quedan cubiertos por
  `HUELLA_DE_CORE`.
- `adapters/vial/reglas.py` y `adapters/vial/constantes.py` quedan cubiertos por `SELLOS`.
- Los demás no los cubre ninguna huella: por ejemplo `aplicacion/cifras.py`, `seguridad/*`,
  `adapters/hoja_empresa/modelo.py` y `asistente/registro.py`.

Es un límite heredado: la lista del congelado anterior ya los dejaba fuera. Hoy no afecta: la medición controlada da
el mismo JSON byte a byte en `6113577f` y en este árbol. Ampliar la lista cambiaría el protocolo, así que queda para
una decisión aparte.

## Huellas del experimento

| Huella | Congelado anterior (commit declarado `6113577f`) | Re-congelado único (2026-12-07) | Por qué |
|---|---|---|---|
| `banco` | `29446b12…a3a0b2` | igual | Las tareas del banco (`tests/fixtures/asistente/tareas/`) no cambiaron |
| `protocolo` | `e769c507…075bb6` | `1f6569d0…0db8b9` | `archivos_del_auditor` nombra los 14 módulos de `aplicacion/hoja/` y los 10 de `aplicacion/composicion/` en lugar de `aplicacion/hoja.py` y `aplicacion/composicion.py`. La lista pasa de 50 a 72 rutas y todas existen. Ninguna otra ruta cambió de lugar |
| `auditor` | `b9dee821…7b8680` | `cc2abac5…494002` | Por la lista nueva y por los archivos que cambiaron (tabla siguiente) |

El commit declarado en el nuevo `congelado.json` es el de esta acta.

**Archivos del auditor que cambiaron desde `6113577f`** (`git diff --stat 6113577f HEAD` de cada ruta del protocolo;
los demás, sin diferencias):

| Archivo | Commits | Qué |
|---|---|---|
| `aplicacion/hoja.py` → `aplicacion/hoja/` | `c08b7af9` (L5), `9dc3d795` y `29e4cc0b` (L7), `7d75470a` y `f50433c9` (AUD-E5), `4a661014` (reloj único) | Partición en 14 módulos. De 169 definiciones de primer nivel, 166 tienen el mismo árbol sintáctico, sin docstrings. Las 3 distintas son `plan_desde_filas` (L5), `_recorridos_declarados` (L7) y `crear_primera_version` (AUD-E5 y reloj). Son nuevas `_destino` (L7), `_lista_de_la_primera` y `_obra_sin_versiones` (`7d75470a`) |
| `aplicacion/composicion.py` → `aplicacion/composicion/` | `5fd4d3cb` (partición; rojo `abc3099a`) y `123eca05` (solo docstrings) | 76 definiciones: 75 iguales y 1 distinta a propósito, `_RAIZ_REPOSITORIO` (`parents[1]` → `parents[2]`, porque el módulo baja un nivel) |
| `asistente/herramientas.py` | `305a31b4` (`a_decimal`; rojo `03599b44`) y `a498eb08` (`PATRON_NUMERO` con `[0-9]`; rojo `7d6a90de`) | `a_decimal` lee con la regla única; con todo texto que cumple el patrón da lo mismo, salvo el cero negativo, que se lee como cero |

## Huellas de los sellos

Contra la etiqueta `reglas-congeladas-2026-11-24` (`723fb7ed`), con `git diff reglas-congeladas-2026-11-24 -- <archivo>`
y `git log`. Cada diferencia viene de un commit revisado. Después del último commit que explica cada archivo no hay
ninguna otra diferencia, y las uniones no agregaron nada a `core/`: `git diff 96a52910 HEAD -- core/` sale vacío.

| Archivo sellado | Huella en `2026-11-24` | Huella nueva | Commits que lo explican |
|---|---|---|---|
| `core/verification/reglas.py` | `e4fb1579…a8f8c2` | igual | — |
| `adapters/hoja_empresa/reglas.py` | `ff620d51…6cf8c1` | sale: lo sustituyen los diez de abajo | `4abffcc7` (partición; rojo `31255a89`). Las 27 definiciones tienen el mismo árbol sintáctico, sin docstrings: no falta ni sobra ninguna |
| `adapters/hoja_empresa/reglas/__init__.py` | — | `c1ed2c27…c769e` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/entrada.py` | — | `12937b42…e9ad` | `4abffcc7` y `123eca05` (solo docstring) |
| `adapters/hoja_empresa/reglas/l1.py` | — | `7806678c…1b184` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l2.py` | — | `078a43e3…383ec` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l3.py` | — | `367e3593…3e11a` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l5.py` | — | `63838ee1…6fab7` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l6.py` | — | `1e1e72f6…d9f1b` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l7.py` | — | `447228cf…c0332` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l8.py` | — | `9e9eb20b…4ec9e` | `4abffcc7` |
| `adapters/hoja_empresa/reglas/l9.py` | — | `263cfe8a…41039` | `4abffcc7` |
| `adapters/hoja_empresa/reglas_calculo.py` | `0231d006…a57a54` | `09cde1a4…ec40e4` | `123eca05`: solo el docstring, que nombra `reglas/entrada.py` |
| `adapters/hoja_empresa/reglas_contexto.py` | `c938aa19…09b57b` | `56c07382…08d24c` | `123eca05`: solo el docstring, que nombra el paquete `reglas/` |
| `adapters/hoja_empresa/umbrales.py` | `a8da53e3…4df9d` | igual | — |
| `adapters/vial/reglas.py` | `531eb72c…4c6961` | igual | — |
| `adapters/vial/constantes.py` | `ebb5c6e5…ff512b` | igual | — |
| `aplicacion/causas_raiz.py` | `bb2a53a4…f0c9d6` | igual | — |
| `docs/planes/2026-11-23-plan-auditoria-no-circular.md` | `370fc28d…8af6b2` | igual | — |
| `docs/tesis/taxonomia_fallas_plantilla.toml` | `f622ad95…217494` | igual | — |
| `api/rutas/libros.py` | `e26b2e85…25144e` | `cc4b8513…80384` | `65839dc6` (tarea 5 de D-1: el umbral con `decimal_de_maquina`; rojo `08385be3`); `ffcbad65` y `31c0590d` (el `_rechazo` delega en `api.errores.rechazo`; rojo `c3d8995f`); `4a661014` (reloj único). `d2351052` y `9e891118` se deshicieron en `fc78cbeb`: entre la etiqueta y `fc78cbeb`, `git diff` sale vacío |
| `aplicacion/hoja.py` | `bd92dfd1…155bd6` | sale: lo sustituyen los catorce de abajo | `c08b7af9` (L5), `9dc3d795` y `29e4cc0b` (L7), `7d75470a` y `f50433c9` (AUD-E5) |
| `aplicacion/hoja/__init__.py` | — | `02a34b02…5d7ef` | `f50433c9` |
| `aplicacion/hoja/cambios.py` | — | `49e94b00…c4960` | `f50433c9` |
| `aplicacion/hoja/elaborar.py` | — | `ceee63c9…1cb1e` | `f50433c9` |
| `aplicacion/hoja/espacio.py` | — | `7eeebd17…2282c` | `9dc3d795` (L7, en `hoja.py` antes de partir), `f50433c9` y `29e4cc0b` (L7, el mensaje, ya sobre el módulo) |
| `aplicacion/hoja/estado.py` | — | `79b55fdd…feec5` | `f50433c9` |
| `aplicacion/hoja/exportar.py` | — | `648ea17e…31b75` | `f50433c9` |
| `aplicacion/hoja/guardado.py` | — | `78d39048…51495` | `7d75470a` (en `hoja.py` antes de partir) y `f50433c9` (AUD-E5); `4a661014` (reloj único) |
| `aplicacion/hoja/items.py` | — | `71e57ece…bd31c` | `f50433c9` |
| `aplicacion/hoja/modelo.py` | — | `6b1dd9bc…e81fa` | `f50433c9` |
| `aplicacion/hoja/plan.py` | — | `ece6a21f…29eb6` | `c08b7af9` (L5, en `hoja.py` antes de partir) y `f50433c9` |
| `aplicacion/hoja/planos.py` | — | `36d1d82f…4f3a88` | `f50433c9` |
| `aplicacion/hoja/precios.py` | — | `10c1fbec…6a5d3` | `f50433c9` |
| `aplicacion/hoja/trabajo.py` | — | `78673519…b8dff` | `f50433c9` |
| `aplicacion/hoja/versiones.py` | — | `e3ccbb52…a6c8` | `f50433c9` |
| `asistente/experimento/metricas.py` | — (nuevo en los sellos) | `b5e4956b…81f11e` | Sin cambios desde la etiqueta. Entra en `f7fc0610` (rojo) y `2f98afdd` |
| `scripts/hallazgos_previos.py` | — (nuevo en los sellos) | `63ba6308…4e94a13` | Creado tras la etiqueta: `ed703169` y `06ba7491`; entra en `f7fc0610` y `2f98afdd` |
| `scripts/inyector_fallas.py` | — (nuevo en los sellos) | `953cf9fa…fe7d2f43` | `710209f3` y `2951ba20`; entra en `f7fc0610` y `2f98afdd` |
| `scripts/medir_auditoria_libro.py` | — (nuevo en los sellos) | `a121425a…2dc45e25` | `a1d32b17`, `904db2e2`, `3cfa6d48`, `ed703169`, `06ba7491`, `fdd20ca1` y `cdcbb4a8`; entra en `f7fc0610` y `2f98afdd` |
| `scripts/medir_inyeccion.py` | — (nuevo en los sellos) | `881cddcc…39e73496` | `a1d32b17`, `904db2e2`, `3cfa6d48`, `ed703169`, `06ba7491` y `cdcbb4a8`; entra en `f7fc0610` y `2f98afdd` |
| `scripts/medir_partidas.py` | — (nuevo en los sellos) | `462600e0…9fe18d2` | Creado tras la etiqueta: `3cfa6d48`, `ed703169` y `06ba7491`; entra en `f7fc0610` y `2f98afdd` |
| `core/` (`HUELLA_DE_CORE`, `MODULOS_DE_CORE`) | `551d6475…67e1e725`, 62 módulos | `2c98ed4f…f70a4e`, 64 módulos | Carril del núcleo, con aval del tutor: `f7a4180f` (AUD-E1), `8da68753`, `70cbcbcb` y `0172be18` (AUD-E2; nuevo `core/reloj.py`), `a2eceed9` (AUD-E3) y `96a52910` (AUD-E6 rebanada 1; nuevo `core/budget/libro.py`). Ningún otro commit toca `core/` desde la etiqueta |

Las huellas completas están en `SELLOS` (`tests/unit/test_sellos_de_reglas.py`) y en `SELLOS_ETIQUETA`
(`tests/unit/test_manifiesto_corrida.py`). Esta última lleva los diez módulos de `reglas/` en lugar de `reglas.py`,
como `ARCHIVOS_REGLAS` de `aplicacion/manifiesto_corrida.py`.

Sobre un módulo de un paquete, `git log reglas-congeladas-2026-11-24..HEAD -- <archivo>` solo muestra los commits
desde la partición. Los anteriores (`c08b7af9`, `9dc3d795` y `7d75470a`) cambiaron `aplicacion/hoja.py`, y la
tabla los atribuye al módulo donde vive hoy la definición que cambiaron: `plan_desde_filas` en `plan.py`,
`_recorridos_declarados` y `_destino` en `espacio.py`, y `crear_primera_version` en `guardado.py`.

`ETIQUETA` de `test_sellos_de_reglas.py` apunta ya a `reglas-congeladas-2026-12-07`. **La etiqueta la pone el
orquestador después de la revisión independiente**, sobre el último commit de este re-congelado. Este constructor no
crea etiquetas ni hace push. Mientras la etiqueta no exista, `test_lo_fijado_aqui_es_lo_que_dice_la_etiqueta` no
compara nada: es la única prueba que depende de ella.

## La medición controlada no cambia

Es la medición del protocolo: determinista, sin IA y sin costo (`scripts/evaluar_asistente.py mutaciones`, S4 §9.5). Usa
solo el banco construido de `tests/fixtures/asistente/tareas/` y los casos ficticios OF-001 y TI-001. No lee datos reales.

1. **Hallazgo por hallazgo.** Un guion fuera del repositorio corre lo mismo que `medicion_controlada`: los 170
   mutantes E1–E8 con la semilla y el n del protocolo. Guarda en un JSON ordenado cada hallazgo del auditor, con regla,
   severidad, descripción, impacto, filas citadas y valores, de cada mutante y de cada referencia, más el veredicto del
   comparador. Se corrió en tres árboles:
   - el del congelado anterior, `6113577f`, extraído con `git archive`;
   - la cabeza antes de este trabajo, `260067bf`;
   - el árbol de esta acta.

   Los tres JSON son **idénticos byte a byte** (SHA-256 `cb7417b1546c5b1a4f2fca0cb5676b07f88f443e77c6cb8b14ec19950caa024b`):
   170 mutantes, 699 hallazgos de mutantes, 39 de las 12 referencias, 0 falsas alarmas.
2. **El comando del protocolo**, tras el congelado, con salida fuera del repositorio:
   `uv run python scripts/evaluar_asistente.py mutaciones --salida <scratchpad>`. Da lo mismo que
   `docs/resultados_asistente_controlado.json` (`226409b6`), que no se toca: E1 0/24, E2 24/24, E3 0/24, E4 24/24,
   E5 0/24, E6 0/24, E7 24/24, E8 2/2. La salida literal está en el informe de entrega del constructor.

```
mutantes=170 hallazgos_de_mutantes=699
resumen (detectados/n): E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5 0/24, E6 0/24, E7 24/24, E8 2/2
IDENTICOS byte a byte
```

## Línea base y comprobación

**Línea base** (`260067bf`; `uv run pytest -W error -q -n 4 --dist loadfile`): 15.435 verdes y 16 rojas.

- **14 se resuelven con el re-congelado:**
  - `test_sellos_de_reglas`, 7: `reglas.py` y `hoja.py` ya no existen; `reglas_calculo.py`, `reglas_contexto.py` y
    `libros.py` tienen otra huella; `core` tiene 64 módulos y otra huella; y la etiqueta vieja no tiene los módulos
    nuevos de `core/`.
  - `test_manifiesto_corrida`, 1: la huella de la etiqueta.
  - `test_experimento_congelado`, 5, y `test_experimento_congelado_vigente`, 1: «archivos del auditor que no existen:
    ['aplicacion/composicion.py', 'aplicacion/hoja.py']».
- **2 eran choques de la unión:** `test_un_modulo_grande_no_crece_sobre_su_tope` («api/esquemas_hoja.py: 1042 ->
  1043») y `test_fuera_del_nucleo_solo_los_pendientes_leen_el_reloj_sin_zona` (sobraba `aplicacion/hoja/guardado.py`;
  faltaba `aplicacion/hoja.py`).

**Antes del congelado**, con esta acta y los cambios, en `test_sellos_de_reglas`, `test_experimento_congelado*`,
`test_arquitectura`, `test_reloj` y `test_manifiesto_corrida`, solo queda en rojo
`test_experimento_congelado_vigente`, con «protocolo cambio desde el congelado» y «auditor cambio desde el congelado».
Después del congelado (commit siguiente) pasa.

**Tras la revisión** (después de `ae25da14`). Con `-W error -n 3 --dist loadfile`, `test_sellos_de_reglas`,
`test_manifiesto_corrida`, `test_experimento_congelado*` y `test_asistente_registro` dan 62 verdes y 0 rojas.
`uv run ruff check .` da «All checks passed!» y `congelado.verificar()` da `[]`. Desde `ae25da14` solo cambian
`tests/unit/test_sellos_de_reglas.py`, `tests/unit/test_asistente_registro.py` y esta acta: ninguno está en
`archivos_del_auditor`.

- **Rojo de los scripts** (`f7fc0610`): seis fallos, uno por entrada, todos «assert '<huella real>' ==
  '000000000000...'».
- **Rojo de `RegistroIA`**: con el valor por omisión devuelto a mano y sin commit a `datetime.now`, «assert
  datetime.datetime(2026, 12, 7, 17, 27, 45, 271656) == datetime.datetime(2026, 12, 6, 22, 0)». Después se restauró
  con `git checkout`; el código confirmado es el de `4a661014`.

## Cómo se hace y cómo se revierte

`congelar(<commit de esta acta>)` de `asistente/experimento/congelado.py`, con el árbol limpio y en un commit aparte:
`chore(experimento): quinto re-congelado con acta (2026-12-07)`.

**Revertir:**

1. Revertir el commit del congelado y el de esta acta. Vuelven `congelado.json`, `protocolo.json`, `SELLOS`,
   `SELLOS_ETIQUETA` y la etiqueta `reglas-congeladas-2026-11-24` en `ETIQUETA`. Los añadidos tras la revisión se
   revierten aparte: `f7fc0610` y `2f98afdd` (los scripts en `SELLOS`), `42ded9e6` (la prueba del reloj de
   `RegistroIA`) y el commit que corrige esta acta.
2. Si hiciera falta volver al programa sellado, revertir además los commits de cada fila de las tablas. La etiqueta
   `reglas-congeladas-2026-12-07`, si ya existe, se borra solo con decisión de Eugenio. `medicion-v1` no se toca en
   ningún caso.
