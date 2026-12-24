# Acta del séptimo re-congelado del experimento: Gemini Helium y F9 (2026-12-23)

**Fecha:** 2026-12-23 · **Rama:** `chore/septimo-recongelado`, sobre `ef886ab1` (la cima de la cadena:
`fix/pdf-bombas`, #257) · **Autoriza:** Eugenio. Por Helium, «haz el cambio si» (2026-12-21,
[bitácora](2026-12-21-modelo-helium.md)); por F9, «Arreglarlo con acta corta» (2026-12-18); y la decisión del
2026-12-21 de una sola acta para Helium, F9 y lo que pidiera el peldaño 1 · **Procedimiento:** el de las actas
anteriores ([2026-12-07](2026-12-07-recongelado-unico.md), [2026-12-17](2026-12-17-recongelado-capacidades-a-y-b.md)):
el acta en un commit y el congelado aparte, con el árbol limpio.

Este re-congelado toca **solo** el congelado del experimento (`asistente/experimento/congelado.json`). Los sellos de
las reglas (`reglas-congeladas-2026-12-07`, `tests/unit/test_sellos_de_reglas.py`) y `medicion-v1` **no cambian**.

## Qué cambió desde el congelado vigente

El congelado vigente declara el commit `a0af36b1`, el acta del sexto re-congelado. Desde entonces cambiaron
exactamente dos archivos de `archivos_del_auditor`, según `git diff --name-only a0af36b1..ef886ab1` sobre la lista:

| Archivo | Qué cambió | De dónde viene |
|---|---|---|
| `asistente/precios_ia.json` | La clave `gemini-4-hydrogen` pasa a `gemini-helium`, con las mismas tarifas (entrada 1,50, salida 7,50, lectura de caché 0,075 y escritura de caché 0 USD por millón), `fecha_verificacion` del 2026-12-21 y sus dos fuentes. Las tarifas de Claude no cambian | Helium sucede a Hydrogen (registro de cambios de Google, 2026-12-18). Commit `4c86ea30`, con el código y sus pruebas en el mismo commit; [bitácora](2026-12-21-modelo-helium.md); `test_asistente_tarifas` y las pruebas de Gemini |
| `asistente/proveedores/base.py` | F9: `FichasPorAdjunto`, `fichas_por_adjunto` y `FIRMAS`. `fichas_de_entrada_cota` recibe `por_adjunto`, que por omisión es `fichas_en_base64`, la conducta de antes. Lista cerrada de tipos (PNG, JPEG, PDF), PDF sin páginas negado y firma de los bytes exigida | F9, la cota por imagen y por página (PR #256); [bitácora](2026-12-23-f9-imagenes.md); `test_asistente_cota_de_costo` y las de cotizaciones |

**Ninguno toca el criterio de evaluación del experimento.** El experimento del auditor mide con Claude
(`modelo_claude`, sin cambio en `protocolo.json`). Claude no declara cuenta por adjunto, así que su cota sigue siendo
la de base64, como antes. El banco y el protocolo conservan sus huellas.

Fuera de la lista, en `asistente/experimento/` cambiaron dos archivos:
- `mutaciones_viales.py`, que no está congelado: anotaciones de mypy (`cast` y `Any`, de `feature/mypy-asistente`),
  sin cambio de conducta. La medición de abajo lo confirma.
- el propio `congelado.json` del sexto re-congelado (`a05412f8`), que va después de su acta `a0af36b1`.

## El experimento no tuvo ninguna corrida de evaluación

El experimento sigue en «borrador» (`protocolo.json`, `estado`). Desde el sexto re-congelado:

- la corrida oficial de la medición de IA es el peldaño 3 (2027-01-09 a 2027-01-23) y llega **después** de este
  re-congelado;
- los peldaños 1b, 1c y 1d usaron solo los casos ficticios del banco de desarrollo de A y B, no el banco del
  experimento;
- con D2 = «No» ningún dato de la empresa salió a la nube.

No hay resultados que estos cambios pudieran favorecer.

## La medición controlada no cambia

Es la medición del protocolo, determinista, sin IA y sin costo (`medicion_controlada` de
`scripts/evaluar_asistente.py`, S4 §9.5). Mientras el congelado está roto, la orden se niega («La medicion controlada
exige el congelado»). Por eso se corrió la misma función sin la compuerta, sobre dos árboles extraídos con
`git archive` y con el mismo entorno:

- el del congelado vigente, `a0af36b1`;
- el de esta acta, `ef886ab1` (y antes el de F9, `c8c3f28f`, con el mismo resultado).

Los dos JSON son **idénticos byte a byte** (`cmp` sin diferencias; SHA-256
`0b27a444fa4faf35927ef698e2de2c3315434bc1416256c80e2eed0c35d4270b`):

```
E1 0/24, E2 24/24, E3 0/24, E4 24/24, E5 0/24, E6 0/24, E7 24/24, E8 2/2
IDENTICOS byte a byte
```

Después del congelado, la orden del protocolo (`uv run python scripts/evaluar_asistente.py mutaciones --salida
<fuera del repo>`) debe dar lo mismo que `docs/resultados_asistente_controlado.json`, que no se toca.

## Huellas

`congelado.calcular()` sobre `ef886ab1`:

| Huella | Congelado vigente (commit declarado `a0af36b1`) | Séptimo re-congelado |
|---|---|---|
| `banco` | `29446b12…a3a0b2` | `29446b12…a3a0b2` (igual) |
| `protocolo` | `1f6569d0…0db8b9` | `1f6569d0…0db8b9` (igual) |
| `auditor` | `e5c7e884…ea515d` | `f4df6568…d0da46` |

El commit declarado en el nuevo `congelado.json` es el de esta acta.

## Árbitro

Revisor de arquitectura independiente (`silice-rev-arquitectura`, en solo lectura). Su encargo: comprobar que cada
cambio de la tabla viene de una tarea con su prueba, que ninguno toca el criterio de evaluación y que la medición
controlada es la misma.

**Veredicto (2026-12-23): APROBADO CON OBSERVACIONES, nada bloqueante.** El árbitro comprobó por su cuenta, sobre
`d076e89f`:

- la lista: sobre los 72 archivos de `archivos_del_auditor`, solo cambiaron `precios_ia.json` y `base.py`. `claude.py`,
  `ollama_local.py`, `tarifas.py`, `config_ia.json` y `core/` no cambiaron, y la guardia del núcleo da «OK»;
- el origen: F9 trae cada arreglo después de su commit de pruebas en rojo (`3cb32ab6`, `4ad75305`, `22ba9e0e`). El
  diff de `base.py` solo agrega y no modifica tipos que ya existían;
- el criterio: `protocolo.json`, el banco y `docs/resultados_asistente_controlado.json` no cambian.
  `ProveedorClaude` no declara cuenta (`fichas_por_adjunto` da `None`, con `admite_adjuntos = False`). El valor por
  omisión de la cota es la misma expresión de antes, y la cota no está en el camino del experimento
  (`orquestador.py`, `experimento/ejecucion.py`);
- las huellas: las mismas de la tabla, calculadas también en los dos árboles extraídos;
- la medición: la reprodujo en sus propias copias de `a0af36b1` y `ef886ab1`, comprobando que ningún módulo se cargara
  desde fuera del árbol. Los dos JSON son idénticos, con SHA-256 `0b27a444…270b`, y su contenido es el de
  `docs/resultados_asistente_controlado.json`.

Las observaciones, ya atendidas o anotadas: el acta decía por error que `precios_ia.json` tiene tarifas de lotes (O1,
corregido); faltaba nombrar el `congelado.json` del sexto (O2, corregido); Helium trae el código y sus pruebas en un
solo commit (O3, anotado en la tabla); la suite completa queda a cargo del orquestador (O4, abajo); y la deuda de
`MotivoFin` (`asistente/orquestador.py:75-76`) no figura en la lista de abajo porque la decisión del 2026-12-17 la
dejó para después de la corrida oficial, no para el próximo re-congelado (O5).

## Lo que este re-congelado NO arregla

Siguen las deudas anotadas «hasta el próximo re-congelado» (decisión del 2026-12-17; `docs/ESTADO.md` §4 y §7):

- la complejidad de `adapters/espacio/`;
- el mypy estricto de los congelados de `aplicacion/composicion/`;
- las tildes de `aplicacion/hoja/`;
- `_num` de `core/verification/reglas.py`;
- la copia de `destino_fuera_del_repo`.

Esperan a que termine la corrida oficial (2027-01-23), por la misma razón que en el sexto: no agrandar lo que el
árbitro tiene que juzgar a dos semanas del sello.

## Cómo se hace y cómo se revierte

`congelar("<commit de esta acta>")` de `asistente/experimento/congelado.py`, con el árbol limpio y en un commit aparte:
`chore(experimento): séptimo re-congelado con acta (2026-12-23)`. Después, `congelado.verificar()` debe dar `[]`.
Para revertir, se revierte el commit del congelado.

## Comprobación

- **Antes de re-congelar:** la suite completa de la cadena tiene en rojo solo la prueba que esta acta resuelve
  (`test_experimento_congelado_vigente`), más las inestables conocidas, que pasan solas.
- **Después:** la suite completa debe quedar en verde. La salida se anota en la bitácora.

## Adenda (2026-12-24): el modelo ya no ve los topes como restricción del esquema

La pide `docs/bitacora/2026-12-21-peldano-1-esquema-sin-topes.md` («para el acta del 7.º re-congelado») y la anotó la
revisión de #252 y #253 (R3). Desde `8701e7a3` y `963cdbae`, los topes del esquema (largos, cantidades, rangos,
`pattern` y `format`) no salen como restricción: `asistente/esquema_gemini.py` los quita del esquema que recibe Gemini y
los escribe en la `description` de cada subesquema («Debe cumplir: largo máximo 30.»). La validación de Sílice sigue
rechazando lo que los viole (`validar_lectura` en A y `AvisarSentido` en B, con sus modelos Pydantic completos); el
revisor de #252 y #253 lo comprobó con 7 casos. `esquema_gemini.py` no es archivo del auditor, así que este cambio no
mueve el congelado; sí entra, desde la R1 de la misma revisión, en el sello de A y de B (`sha256_adaptador` de
`scripts/medicion_ia/manifiesto.py`).

**Precisión sobre el SHA-256 de la medición controlada (2026-12-24).** El
`0b27a444fa4faf35927ef698e2de2c3315434bc1416256c80e2eed0c35d4270b` de arriba es el SHA de la salida escrita en
Windows, con fin de línea CRLF, y coincide con la copia de trabajo de `docs/resultados_asistente_controlado.json`. El
blob del repositorio va con LF y su SHA es `1427ee6877d8423d60c0d7aa6b4a96c9320c55d8e25571fa8a5c09e18db361e3`. Como
JSON, las dos son iguales. El SHA `0b27…` depende de la plataforma. Lo encontró el árbitro del re-sellado del núcleo
(`docs/bitacora/2026-12-24-resellado-nucleo-nuc-e2.md`, rama `feature/nucleo-mypy`); comprobado aquí con `sha256sum`
de la copia de trabajo y de `git show HEAD:docs/resultados_asistente_controlado.json`, y comparando los dos JSON.
