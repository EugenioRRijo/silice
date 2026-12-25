# Acta del sexto re-congelado del experimento: capacidades A y B (2026-12-17)

**Fecha:** 2026-12-17 · **Rama:** `feature/capacidad-a-carril`, sobre `3c9dd8b7` · **Autoriza:** Eugenio, decisión
«Uno solo al final» del 2026-12-12 (un único re-congelado con acta y árbitro para todo lo que A y B tocan de
`archivos_del_auditor`, antes del peldaño 1; anotada en la
[bitácora del carril](2026-12-12-carril-capacidad-a.md)) · **Procedimiento:** el de las actas anteriores
([2026-12-03](2026-12-03-recongelado-experimento-4.md), [2026-12-07](2026-12-07-recongelado-unico.md)): el acta en un
commit y el congelado aparte, con el árbol limpio.

Este re-congelado toca **solo** el congelado del experimento (`asistente/experimento/congelado.json`). Los sellos de
las reglas (`reglas-congeladas-2026-12-07`, `tests/unit/test_sellos_de_reglas.py`) y `medicion-v1` **no cambian**.

## Por qué ahora y no hacia el 2027-01-05

El borrador lo fechaba hacia el 2027-01-05, cuando se esperaba el peldaño 1. El guion del peldaño 1
(`scripts/medicion_ia/peldano_1.py`) quedó listo el 2026-12-17 y Eugenio puede correrlo desde hoy. La decisión pide
el re-congelado **antes** del peldaño 1, así que se adelanta.

Lo más probable que el peldaño 1 obligue a ajustar (las instrucciones y el adaptador de Gemini,
`asistente/proveedores/gemini.py`, `asistente/cotizaciones/` y `asistente/sentido/`) **no** está en
`archivos_del_auditor`. Tres cosas que también podría tocar **sí** están congeladas:

- la tarifa de Gemini, en `asistente/precios_ia.json`;
- la lista blanca de la vista de B (`vista_para_sentido`), en `asistente/privacidad.py`;
- la cota y los adjuntos del puerto, en `asistente/proveedores/base.py`.

Cualquier ajuste en ellas antes del peldaño 3 exige otra acta con su árbitro.

## Qué cambió desde el congelado vigente

En el carril falla a propósito una sola prueba,
`tests/unit/test_experimento_congelado_vigente.py::test_los_archivos_del_auditor_siguen_como_se_congelaron` («auditor
cambio desde el congelado»). Desde el commit declarado en el congelado vigente (`2e9cfc79`, quinto re-congelado,
`ae25da14`) cambiaron nueve rutas de `archivos_del_auditor`, todas por las capacidades A y B
([especificación A](../especificaciones/2026-12-02-capacidad-a-design.md),
[especificación B](../especificaciones/2026-12-02-capacidad-b-design.md)). Salida de
`git diff --numstat 2e9cfc79 3c9dd8b7 -- <archivos_del_auditor>` y `git log 2e9cfc79..3c9dd8b7 -- <archivo>`:

| Archivo | Líneas (+/−) | Commits | Qué cambia |
|---|---|---|---|
| `asistente/privacidad.py` | +42 −10 | `44140fcd`, `fc96f6d6`, `6451d73c`, `08da882d`, `defb8fec` | La preparación del envío según D2 (T6 de A); `contiene_secreto` con la tabla única de formatos, AQ. y claves partidas (H3 de T6); D2 la aplica la fábrica y los nombres en NFD se reemplazan (H1 y H2 de T6); la vista de B y su lista blanca (T4 de B) |
| `asistente/validacion.py` | +4 −0 | `3f05ad06` | Lo que reutiliza el validador puro de cotizaciones (RF-227, T5 de A) |
| `asistente/orquestador.py` | +5 −1 | `78ac4e12`, `08da882d`, `7362af21` | `CapacidadIA` (RF-231, T3 de A) y los dos motivos de fin de A, cuyos mensajes da su servicio |
| `asistente/propuestas.py` | +10 −2 | `78ac4e12`, `9c5a57f5`, `22a7c461` | `OBSERVACION_PRECIO` (A) y `TipoPropuesta.SENTIDO` (T1 de B); `aplicar` los salta (H1 a H7 de T3 de B) |
| `asistente/tarifas.py` | +77 −10 | `08da882d`, `7f062945`, `7c454777` | La forma nueva de `precios_ia.json` (`modelos`, con fecha y fuente por modelo); la validación (`TarifaInvalida`, la nube no puede costar cero); `fecha_de_los_precios(modelo)` pide el modelo. `Tarifa.costo` y la tarifa de Claude no cambian |
| `asistente/precios_ia.json` | +27 −11 | `08da882d`, `90bcb2c8` | Fecha y fuente por modelo; la tarifa de Gemini (T12 de A) |
| `asistente/proveedores/base.py` | +64 −0 | `44140fcd`, `08da882d`, `7f062945`, `d175ee89` | Adjuntos en el puerto (`admite_adjuntos`), `Uso` y la cota única de costo (`Tarifa.cota`: la entrada se cobra a max(entrada, escritura de caché)); en T10 de B solo la docstring de `fichas_de_entrada_cota` (G4) |
| `asistente/proveedores/claude.py` | +1 −0 | `44140fcd` | `admite_adjuntos` |
| `asistente/proveedores/ollama_local.py` | +37 −10 | `44140fcd`, `69f60b53` | Adjuntos; la conexión va a la IP de bucle local ya comprobada (H5 de T6) |

Comprobado el 2026-12-17:

- `main` no cambió ninguno de estos archivos desde `2e9cfc79` (`git diff --stat 2e9cfc79 origin/main --
  <archivos_del_auditor>` sale vacío): todo viene del carril.
- `git diff --stat 2e9cfc79 3c9dd8b7 -- core/ asistente/experimento/` lista solo `congelado.json`, del quinto
  re-congelado (`ae25da14`). No cambian `core/`, el banco, el protocolo ni el código del experimento.
- Ninguno de los cambios toca las reglas R1 a R15, los umbrales (`deteccion` 0,80 y `falsas_alarmas` 0,10), las
  hipótesis de detección ni el criterio de conteo de `protocolo.json`.
- **Límite heredado de la huella** (el mismo que anotó el [acta del 2026-12-07](2026-12-07-recongelado-unico.md)):
  la huella cubre los archivos de la lista, no lo que importan. `asistente/privacidad.py` ahora importa además
  `seguridad/formatos_de_clave.py`, `aplicacion/cifras.py` y `asistente/sentido/contrato.py`, que quedan sin huella.
  De ellos, `formatos_de_clave.py` cambia la conducta de `contiene_secreto`, que el orquestador de «armar» llama con
  las respuestas preparadas (`asistente/orquestador.py:316`). Dos comprobaciones del árbitro muestran que eso no
  cambia lo medido:
  - `medicion_controlada(protocolo)` da el **mismo JSON byte a byte** en `2e9cfc79` y en `3c9dd8b7` (árbol viejo
    extraído con `git archive`, el mismo entorno; `cmp` sin diferencias);
  - con el `contiene_secreto` nuevo, **ninguna** de las 24 respuestas preparadas de las 16 fichas cambia de veredicto.

## El experimento no tuvo ninguna corrida de evaluación

El congelado existe para que nadie ajuste reglas viendo resultados. Hasta esta acta no hubo corrida de evaluación:

- la corrida oficial es el peldaño 3 (2027-01-09 a 2027-01-23) y llega **después** de este re-congelado;
- el peldaño 1 usa solo tres casos ficticios del banco de desarrollo, y también llega después;
- el piloto pagado (peldaño 2) se descartó;
- con D2 = «No» (2026-12-12) ningún dato de la empresa salió a la nube.

No hay resultados que estos cambios pudieran favorecer.

## Huellas

`congelado.calcular()` sobre `3c9dd8b7`:

| Huella | Congelado anterior (commit declarado `2e9cfc79`) | Sexto re-congelado (2026-12-17) |
|---|---|---|
| `banco` | `29446b12…a3a0b2` | `29446b12…a3a0b2` (igual) |
| `protocolo` | `1f6569d0…0db8b9` | `1f6569d0…0db8b9` (igual) |
| `auditor` | `cc2abac5…494002` | `e5c7e884…ea515d` |

El commit declarado en el nuevo `congelado.json` es el de esta acta.

## Árbitro

Revisor de arquitectura independiente (`silice-rev-arquitectura`, solo lectura), con el encargo de comprobar que cada
cambio de la tabla viene de una tarea de A o B con su prueba, y que ninguno toca el criterio de evaluación del
experimento.

**Veredicto (2026-12-18): APROBADO CON OBSERVACIONES, nada bloqueante.** El árbitro comprobó por su cuenta la lista
de 9 archivos, sus líneas y sus commits; la prueba de cada cambio; que no cambian `core/`, `adapters/espacio/`, el
banco, el protocolo, el comparador, las métricas, las mutaciones ni `scripts/evaluar_asistente.py`; que
`herramientas.py` no cambió, así que «armar» no puede producir `SENTIDO` ni `OBSERVACION_PRECIO`; y las huellas.
Observaciones, todas atendidas en esta acta:

1. Faltaba la comprobación empírica y el límite heredado de la huella: añadidos en «Qué cambió».
2. El párrafo del peldaño 1 omitía tres cosas congeladas que podría tocar: nombradas arriba.
3. La fila de `tarifas.py` describía la cota, que vive en `base.py`: corregida.
4. De diseño, sin efecto en la medición: `MotivoFin` del orquestador tiene dos motivos de A sin entrada en `MENSAJES`
   (`asistente/orquestador.py:75-76` y `:355`). «Armar» no los produce, y lo vigila
   `tests/unit/test_asistente_orquestador.py:361`. Queda como deuda para después de la corrida oficial.

## Lo que este re-congelado NO arregla (decisión del 2026-12-17)

Hay deudas anotadas «hasta el próximo re-congelado» en `docs/ESTADO.md` §4 y §7:

- la complejidad de `adapters/espacio/` (`scripts/trinquete_complejidad.json`);
- el mypy estricto de los congelados de `aplicacion/composicion/` (`ayudas`, `tablas`, `guardado`);
- las tildes de `aplicacion/hoja/`;
- los mensajes del núcleo con punto decimal (`_num` de `core/verification/reglas.py`);
- la copia de `destino_fuera_del_repo`: `scripts/medir_auditoria_libro.py` está **sellado**, así que su regla de
  destino sigue duplicada en `scripts/destinos.py`, y `tests/unit/test_destinos.py` vigila que las dos copias
  coincidan.

**No entran aquí.** Varias tocan archivos sellados (necesitan además re-sellar las reglas) o archivos del auditor que A
y B no tocaron. Meterlas agrandaría el cambio que el árbitro tiene que juzgar, a tres semanas de la corrida oficial.
Esperan a que termine la corrida oficial (2027-01-23). Después, el congelado ya no protege una medición pendiente, y
se pueden juntar en un re-congelado y re-sellado con su acta.

## Cómo se hace y cómo se revierte

`congelar("<commit de esta acta>")` de `asistente/experimento/congelado.py`, con el árbol limpio y en un commit aparte:
`chore(experimento): sexto re-congelado con acta (2026-12-17)`. Después, `congelado.verificar()` debe dar `[]`.
Revertir: revertir el commit del congelado (el carril vuelve a tener una sola prueba en rojo).

## Comprobación

Antes de re-congelar: la suite completa del carril en `3c9dd8b7` tiene una sola prueba en rojo, la que esta acta
resuelve (corridas del 2026-12-17 sobre `f2b30821`, y pruebas afectadas de G7 a G10 sobre `64088932`). Después del
re-congelado, la suite completa debe quedar en verde. La salida se anota en la bitácora del carril.
