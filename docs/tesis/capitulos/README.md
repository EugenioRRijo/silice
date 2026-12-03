# Capítulos de la tesis — índice y estado de redacción

Este archivo es la **fuente única del estado de los capítulos**: se actualiza al cerrar cada
sesión de redacción, en el momento en que un capítulo avanza. El guión detallado de cada
capítulo, las cifras citables y las convenciones de redacción están en
[plan_redaccion.md](../plan_redaccion.md); la estructura y la matriz de trazabilidad, en
[esqueleto_tesis.md](../esqueleto_tesis.md). Aquí solo vive el tablero.

---

## 1. El proyecto en una página (para quien llega de nuevo)

Trabajo de grado (título vigente, [ficha de la v9](../2026-12-03-ficha-v9.md) §1): **Sistema de auditoría de los
presupuestos de obras viales y de anticipación del aumento de sus costos en una empresa productora de asfalto y
agregados del estado Miranda.** La ficha es la fuente única del título, las interrogantes, los objetivos y el método;
qué capítulo informa cada objetivo, en [esqueleto_tesis.md](../esqueleto_tesis.md) §2.

**Capítulos (DR1, seis), en este orden:** I El problema · II Marco teórico · III Marco metodológico · IV Desarrollo de
la propuesta · V Resultados · VI Conclusiones y recomendaciones; más la introducción, que se escribe al final.

Capítulos III en adelante: se trabajan en clase con la vicerrectora (Eugenio, 2026-12-03).

El resumen de septiembre que vivía aquí (BIM‑5D, aprendizaje automático, multidominio y el caso de la clínica como
evidencia) quedó retirado por la v9: ver [esqueleto_tesis.md](../esqueleto_tesis.md) §3. El tablero de abajo conserva
el estado y el orden de escritura de septiembre hasta que empiece la redacción de enero.

## 2. Tablero de estado

Estados: `pendiente` → `en redacción` → `borrador completo` → `revisado por tutor` → `final`.

| Orden de escritura | Capítulo | Archivo | Qué contiene | Estado | Última revisión | Bloqueado por |
|---|---|---|---|---|---|---|
| 1.º | IV. Desarrollo de la propuesta | `04-desarrollo.md` | requerimientos, modelo de datos, arquitectura, motor, verificación R1–R7, adaptadores, ML, UI/API | borrador completo, corregido tras el [acta R2](../revisiones/R2-capitulo-4.md) (aprobado en su segunda revisión) y puesto al día con la corrección de la interfaz y los scripts (§4.2, §4.5.1, §4.6 y §4.12) y con lo corregido en C4; aprobado en revisión ([acta C4](../revisiones/C4-capitulos-2-y-4.md)) | 2026-09-28 | figuras hasta regenerar arquitectura y modelo de datos (C4); decisiones G0, D1–D9, AACE e INV‑001/002/006 del tutor (declaradas como pendientes) |
| 2.º | V. Resultados y evaluación | `05-resultados.md` | los cinco indicadores con cifra y procedencia; ISO/IEC 25010; IEEE 829 | pendiente | — | juicio de expertos (parcial, declarable) |
| 3.º | III. Marco metodológico | `03-marco-metodologico.md` | tipo y diseño, fases, instrumentos, compuertas como decisión metodológica | pendiente | — | — |
| 4.º | II. Marco teórico | `02-marco-teorico.md` | antecedentes, BIM‑5D, sombra digital, estructura del APU, ML, NLP, verificación por reglas, bases normativas, términos | borrador completo (revisado con la lista de cotejo, [acta R1](../revisiones/R1-capitulo-2.md)); §2.3.2 alineada con D4 (factores de referencia del CIV y rangos publicados del FCAS); aprobado en revisión ([acta C4](../revisiones/C4-capitulos-2-y-4.md)) | 2026-09-28 | D4 (como nota); práctica AACE 18R‑97 o 56R‑08; referencias pendientes marcadas |
| 5.º | I. El problema | `01-el-problema.md` | planteamiento con los casos didácticos, formulación, objetivos, justificación, delimitación | borrador completo (revisado con la lista de cotejo, [acta R1](../revisiones/R1-capitulo-1.md)) | 2026-09-15 | D3 (objetivos en dos variantes); referencias pendientes marcadas |
| 6.º | Conclusiones y recomendaciones | `06-conclusiones.md` | respuesta a cada pregunta, limitaciones con nombre, recomendaciones con semilla en el repo | pendiente | — | capítulos IV y V |
| 7.º | Introducción | `00-introduccion.md` | contexto, problema, aporte y estructura del documento | pendiente | — | todo lo demás |

## 3. Protocolo de actualización

1. Al **empezar** a redactar un capítulo: su fila pasa a `en redacción` y se crea el archivo en
   esta carpeta, abriendo con la tabla `capítulo / estado / última revisión`
   ([plan_redaccion.md](../plan_redaccion.md), «Dónde se escribe»).
2. Al **cerrar cada sesión** de redacción: se actualizan `Estado` y `Última revisión`
   (fecha absoluta, AAAA‑MM‑DD) y se anota la bitácora del sprint en
   [docs/bitacora/](../../bitacora/).
3. Toda cifra que entre a un capítulo debe existir en la tabla de cifras citables
   ([plan_redaccion.md §5](../plan_redaccion.md#5-cifras-citables-y-cómo-regenerarlas)); si una
   medición cambia, se actualiza allí y se buscan sus usos en los capítulos.
