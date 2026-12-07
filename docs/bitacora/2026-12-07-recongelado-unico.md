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

Lo que **no** cambia: las reglas, los umbrales, el criterio de fracaso, la taxonomía de plantilla y los resultados.
`umbrales.py`, `core/verification/reglas.py`, `adapters/vial/reglas.py`, `adapters/vial/constantes.py`,
`aplicacion/causas_raiz.py`, el plan no circular y `docs/tesis/taxonomia_fallas_plantilla.toml` conservan su huella
(tabla de sellos). En `protocolo.json` solo cambia la lista `archivos_del_auditor`; `umbrales`, `criterio_de_conteo`,
`hipotesis_de_deteccion`, `semilla` y `n_por_tipo_de_mutacion` quedan iguales (`git diff` del archivo).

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
| `aplicacion/hoja/espacio.py` | — | `7eeebd17…2282c` | `f50433c9` |
| `aplicacion/hoja/estado.py` | — | `79b55fdd…feec5` | `f50433c9` |
| `aplicacion/hoja/exportar.py` | — | `648ea17e…31b75` | `f50433c9` |
| `aplicacion/hoja/guardado.py` | — | `78d39048…51495` | `7d75470a` y `f50433c9` (AUD-E5); `4a661014` (reloj único) |
| `aplicacion/hoja/items.py` | — | `71e57ece…bd31c` | `f50433c9` |
| `aplicacion/hoja/modelo.py` | — | `6b1dd9bc…e81fa` | `f50433c9` |
| `aplicacion/hoja/plan.py` | — | `ece6a21f…29eb6` | `c08b7af9` (L5) y `f50433c9` |
| `aplicacion/hoja/planos.py` | — | `36d1d82f…4f3a88` | `f50433c9` |
| `aplicacion/hoja/precios.py` | — | `10c1fbec…6a5d3` | `f50433c9` |
| `aplicacion/hoja/trabajo.py` | — | `78673519…b8dff` | `f50433c9` |
| `aplicacion/hoja/versiones.py` | — | `e3ccbb52…a6c8` | `9dc3d795` y `29e4cc0b` (L7) y `f50433c9` |
| `core/` (`HUELLA_DE_CORE`, `MODULOS_DE_CORE`) | `551d6475…67e1e725`, 62 módulos | `2c98ed4f…f70a4e`, 64 módulos | Carril del núcleo, con aval del tutor: `f7a4180f` (AUD-E1), `8da68753`, `70cbcbcb` y `0172be18` (AUD-E2; nuevo `core/reloj.py`), `a2eceed9` (AUD-E3) y `96a52910` (AUD-E6 rebanada 1; nuevo `core/budget/libro.py`). Ningún otro commit toca `core/` desde la etiqueta |

Las huellas completas están en `SELLOS` (`tests/unit/test_sellos_de_reglas.py`) y en `SELLOS_ETIQUETA`
(`tests/unit/test_manifiesto_corrida.py`). Esta última lleva los diez módulos de `reglas/` en lugar de `reglas.py`,
como `ARCHIVOS_REGLAS` de `aplicacion/manifiesto_corrida.py`.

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

## Cómo se hace y cómo se revierte

`congelar(<commit de esta acta>)` de `asistente/experimento/congelado.py`, con el árbol limpio y en un commit aparte:
`chore(experimento): quinto re-congelado con acta (2026-12-07)`.

**Revertir:**

1. Revertir el commit del congelado y el de esta acta. Vuelven `congelado.json`, `protocolo.json`, `SELLOS`,
   `SELLOS_ETIQUETA` y la etiqueta `reglas-congeladas-2026-11-24` en `ETIQUETA`.
2. Si hiciera falta volver al programa sellado, revertir además los commits de cada fila de las tablas. La etiqueta
   `reglas-congeladas-2026-12-07`, si ya existe, se borra solo con decisión de Eugenio. `medicion-v1` no se toca en
   ningún caso.
