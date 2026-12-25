# 2026-12-24: la repetición diaria en la corrida oficial y la excepción de Pillow

Rama `fix/revisiones-cadena` (#261). Dos decisiones de Eugenio del 2026-12-24 («apruebo todo»), tomadas antes del sello
del 2027-01-08 y de la primera corrida de evaluación. Ninguna usa datos reales ni abre la red.

## 1. La falla rápida se repite una vez por día y no detiene la corrida

### Lo que pasaba

La revisión final de #261 encontró que dos fallas rápidas (un 503, por ejemplo) de una misma petición en días distintos
detenían toda la corrida oficial. No se podía reanudar: `Corrida` releía las fallas del diario en cada orden y se
detenía otra vez sin enviar nada. La regla venía del diseño del 2026-12-02 («con un tope de 2 rondas por clave»),
pensada para trabajos por lotes.

Los 503 no son raros en la capa gratuita: 6 de 6 peticiones a Hydrogen el 2026-12-21 y 1 de 5 a Helium en el peldaño 1d.
Con un 5 % de fallas rápidas independientes y 200 peticiones, la probabilidad de que alguna falle dos veces es
1 − (1 − 0,05²)²⁰⁰ ≈ 39 %. Es una cuenta de orden de magnitud: la tasa real no se conoce.

### La decisión

Eugenio aprobó esta regla, que ratifica la enmienda de la §3.6 del
[protocolo](../tesis/2026-11-29-protocolo-evaluacion-ia.md):

- lo que el producto habría cortado a los 90 s cuenta como fallida y no se repite (sin cambios);
- la falla rápida se repite una vez por día hasta el final de la ventana, sin detener la corrida;
- la que Google nunca contestó cuenta como fallida y se informa aparte, como falla del servicio;
- un 400, 401 o 403 sigue deteniendo la corrida, y ese caso sí se reanuda.

**Por qué no favorece la cifra.** La que nunca contestó queda en el denominador con todas sus líneas omitidas. Repetir no
elige entre respuestas: una petición con respuesta no se repite nunca.

### Lo que decidió el orquestador al construirla

| Decisión | Por qué |
|---|---|
| Una lectura de A que falla no frena a B, y un turno 1 de B no frena los turnos 2 de otros libros | Antes B esperaba a que A estuviera completa. Con la regla nueva, una sola cotización sin respuesta habría bloqueado B hasta el 23 de enero. El orden de envío no cambia lo que se mide: cada petición es independiente |
| Una petición se cierra cuando la repetición, 24 horas después de su última falla, caería después del 23, o cuando la ventana ya terminó | Así la corrida puede quedar completa el mismo 23, y la que falló el 22 conserva su intento del 23 |
| La que nunca se envió, o solo recibió un 429 rápido, no se cierra: `medir` se niega | No es una falla de Google sino cupo que faltó. Contarla como fallida mediría el calendario y no el modelo |
| La espera que se anuncia es la de la última falla del día, no la de la primera | A esa hora salen todas con una sola orden |
| Los trabajos por lotes y el peldaño 1 conservan el tope de 2 rondas | La decisión es sobre la corrida oficial (`una_falla_por_dia`) |

### Lo que cambió

| Archivo | Cambio |
|---|---|
| `scripts/medicion_ia/corrida.py` | Con `una_falla_por_dia` no hay tope de rondas; estado nuevo `FALLAS_POR_REPETIR`; `ProveedorGrabado` reproduce la que nunca contestó como `FallaDelServicio`. Se quitó `_dias_con_falla`, que ya no tenía uso |
| `scripts/medicion_ia/peldano_3.py` | `ya_no_se_repite` (la frontera de la ventana) y `Llevado`: lo que la carpeta dice de cada clave, leído en un solo sitio por `correr`, `estado` y `medir` |
| `scripts/medicion_ia/sentido_ia.py`, `scripts/medicion_ia/extractor_ia.py` | La revisión y la lectura sin respuesta de Google quedan marcadas (`sin_servicio`) |
| `scripts/medir_cotizaciones.py`, `scripts/medir_sentido.py` | `fallas_del_servicio` (por corrida y total) en el JSON y una línea en el resumen. Cambia `sha256_metrica`, antes del sello |

Con TDD: 24 pruebas en rojo antes del código. Las que fijan la regla están en `tests/unit/test_peldano_3.py` (los 15 días
de la ventana, las fronteras al segundo, A y B) y `tests/unit/test_medicion_corrida_un_dia.py`.

## 2. PIL-1: la excepción de Pillow

`pip-audit` hace fallar el instalador por `GHSA-rr9w-vmjp-9cg9` (CVE-2026-137940) en `pillow 13.0.0`, la última versión.
PyPI y OSV no dan versión corregida (consultados el 2026-12-24).

- **La falla.** `ImageMath` divide `INT32_MIN` entre −1 y el programa se cierra. Hace falta que el programa use
  `ImageMath` con una imagen manipulada.
- **Por qué no alcanza a Sílice.** Ningún módulo de Sílice usa `ImageMath`, y una búsqueda en las dependencias instaladas
  tampoco encontró quien lo use.
- **La excepción.** Aprobada por Eugenio, en `docs/pip-audit-aceptadas.toml`, y **vence el 2027-01-31**: desde el 1 de
  febrero el instalador vuelve a fallar si no se actualizó Pillow.
- **Lo que la fija.** `tests/unit/test_auditar.py`: es la única excepción, vence ese día y ningún `.py` de Sílice nombra
  `ImageMath`.
