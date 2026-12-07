# Diagnóstico de producto: Sílice como SaaS con IA justificada

> **REEMPLAZADO el mismo 2026-11-29** por [docs/especificaciones/2026-11-29-cadena-ia-design.md](../especificaciones/2026-11-29-cadena-ia-design.md). Eugenio eligió quedarse dentro del anteproyecto v8 (auditar y anticipar costos de obras viales). Este documento se conserva solo como registro; el SaaS pasó a ser horizonte después de defender.

**Fecha:** 2026-11-29 · **Estado:** borrador para Eugenio, Nicolaz y el tutor · **Método:** `ecc:product-lens`, modo «diagnóstico de producto»
**Antecedentes:** el consejo del 2026-11-29 (lugar de la IA) y el estudio de competidores [investigacion-a-competidores-profundo-2026-10-22.md](../tesis/investigacion-a-competidores-profundo-2026-10-22.md)

> Este documento no contiene datos de la empresa. Las cifras de los libros reales se quedan en el equipo (NORMAS §1).

## 1. En una frase

**Sílice es un SaaS para revisar y armar presupuestos de obra en Venezuela: las reglas verifican la aritmética y la IA revisa el sentido.** El mismo motor que audita el presupuesto de otro revisa el propio mientras se arma, antes de entregarlo.

## 2. Para quién

| Papel | Quién es | Qué hace en Sílice |
|---|---|---|
| **Cliente principal** | Quien revisa presupuestos que no armó: economistas o jefes de costos de una constructora, un ingeniero de costos externo o el ente contratante que recibe ofertas (LCP) | Sube un libro Excel ajeno y recibe un dictamen |
| **El mismo cliente, en otro momento** | Quien arma el presupuesto propio | Compone los APU y recibe los avisos de sentido antes de entregar |

## 3. El dolor

- Revisar un libro toma **pocas horas** (dato de Eugenio). **El valor no está en ahorrar tiempo, sino en lo que se escapa en esas horas:**
  - errores de fórmula, de suma y de arrastre;
  - APU que no corresponden a su partida;
  - componentes olvidados;
  - la misma partida repetida con otro nombre.
- Un error que se escapa termina en una oferta mal cotizada o en un pago indebido, con un costo en Bs y USD.
- **Pendiente de medir:** cuántos errores encuentra el revisor en sus horas y cuántos encuentra Sílice en los mismos libros (la línea base humana del consejo del 2026-11-24).

## 4. Por qué ahora

- Los modelos de lenguaje ya leen tablas desordenadas y el lenguaje del oficio.
- La inflación obliga a reajustar y a revisar más seguido.
- Los competidores con IA (OPUS ai y PresconIA) se fueron a **armar** presupuestos desde el pliego. Ninguno de los hallados **audita** un presupuesto ajeno; PresconIA tiene un indicio sin verificar.

## 5. El lugar de la IA: lo que una regla no puede hacer

| # | Capacidad | Momento | Por qué una regla no alcanza | Cómo se mide | Prioridad |
|---|---|---|---|---|---|
| **R1** | **Revisión de sentido:** la descripción frente a su APU, rendimientos impropios del oficio, componentes que faltan, unidades que no corresponden | Revisar y armar | Habría que escribir una regla por cada tipo de partida y siempre faltaría alguna; las ~30 reglas de hoy revisan forma, no sentido | Errores de sentido sembrados con el inyector de fallas en libros construidos. Se comparan (a) las reglas de hoy, (b) una lista de reglas por palabras clave («si dice concreto, debe llevar cemento») y (c) las reglas más la IA. Métricas: detección, falsos avisos y kappa con un experto | **Central: es la tesis** |
| **R2** | **Leer el libro de cualquier empresa:** encontrar partidas, APU, cantidades y precios en un formato nunca visto | Revisar | Hoy `adapters/hoja_empresa` lee con reglas el formato de una sola empresa; cada cliente nuevo pediría un adaptador escrito a mano | Porcentaje de libros construidos con formatos variados que se interpretan bien, contra el adaptador por reglas | Alta: sin ella el SaaS no escala |
| **A1** | **Equivalencia de partidas:** reconocer la misma partida escrita distinto, para reutilizar los APU propios | Armar | Una regla por letras o palabras no ve la equivalencia de significado | Acierto en la primera propuesta y entre las tres primeras, contra TF-IDF, trigramas y Levenshtein, sobre pares marcados por un presupuestista | De apoyo |
| A2 | Proponer partidas desde el pliego | Armar | Leer texto libre | — | **Fuera del alcance inicial:** OPUS ai y PresconIA ya lo hacen |

**Lo que no es IA y se nombra así:** la «estimación por reglas» (hoy `ml/prediction`), la «detección estadística de atípicos» (hoy el Isolation Forest sobre una columna) y la narración del riesgo, que es presentación.

**La regla que no cambia:** la IA lee, propone y avisa; nunca escribe una cifra. Las cifras salen de `core/`, que es determinista, y cada aviso trae su cita (`asistente/validacion.py`).

## 6. La versión ideal

Se sube cualquier presupuesto (Excel, PDF o foto) de cualquier empresa. En minutos sale:
- la estructura entendida (R2);
- la aritmética verificada por reglas;
- el sentido revisado por la IA (R1);
- los precios contrastados con el mercado;
- un dictamen firmado.

Mientras se arma, los mismos avisos aparecen partida por partida.

## 7. Producto mínimo = la tesis

- **Ya existe:**
  - importación y auditoría por reglas, con causas raíz;
  - el inyector de fallas, el oráculo con LibreOffice y la medición con kappa;
  - la Hoja para armar;
  - la verificación de citas del asistente.
- **Se agrega:** R1, medida.
- **R2 y A1:** entran si el tiempo alcanza, cada una con su propia medición.
- **SaaS mínimo:** un piloto con la empresa del caso en un servidor, con los datos separados por empresa.

## 8. Lo que no se construye

- Armar presupuestos desde cero con IA (A2).
- Que la IA escriba cifras.
- Control de obra tipo ERP.
- Un catálogo compartido entre constructoras (consejo del 2026-11-29: confianza y competencia).

## 9. Cómo se sabe que funciona

- **En la tesis:** los umbrales de éxito y de fracaso de R1 se firman con el tutor **antes** de medir.
  - Éxito: las reglas más la IA detectan claramente más errores de sentido que las dos alternativas por reglas, con falsos avisos acotados y un kappa aceptable con el experto.
  - Fracaso: si no los supera, se reporta como hallazgo y R1 no se presenta como aporte.
- **En el SaaS:** libros revisados por cliente al mes, errores que encuentra Sílice y no el revisor, y si los clientes renuevan.

## 10. La arquitectura como SaaS

- Sigue siendo un **monolito modular**, ahora desplegado en un servidor.
- Pasa de SQLite a **PostgreSQL**, con un esquema por empresa. `DecimalExacto` ya prevé `Numeric(18, 6)` ([arquitectura.md](../arquitectura.md), decisión 7).
- `seguridad/` ya tiene cuentas, sesiones y permisos; falta la separación por empresa en cada consulta.
- La IA va como un módulo detrás de `aplicacion/`. Se envía solo lo que permite la lista blanca de `asistente/privacidad.py`: nunca precios, montos, APU ni nombres.
- **Decisión que falta:** qué se envía al modelo en R1. Probablemente la descripción, la unidad y los nombres de los insumos del APU, sin precios.

## 11. Riesgos

| Riesgo | Qué hacer |
|---|---|
| El tutor no acepta «la tesis es el SaaS» (cambia el alcance del anteproyecto v8) | Hablarlo con él y con Nicolaz antes de escribir código |
| La empresa no autoriza guardar sus libros en la nube | Permiso por escrito; mientras tanto, el piloto usa libros construidos |
| PresconIA ya audita | Abrir su página a mano (`ecc:competitive-platform-analysis`) |
| Falsos avisos de la IA que Eugenio no puede juzgar | Un experto marca la verdad de referencia y se mide el kappa |
| El costo de la API por libro | Calcularlo antes de fijar el precio (`ecc:cost-aware-llm-pipeline`) |
| El trabajo de volverlo multiempresa en 12 meses | Monolito modular y un solo piloto; nada de microservicios |
| El código está congelado hasta el 2026-12-16 | Hasta esa fecha, solo documentos y protocolos |

## 12. ¿Se construye?

**Sí, con condiciones:** el aval del tutor para el nuevo enfoque, el permiso escrito de la empresa y los umbrales de R1 firmados antes de medir.

## 13. Siguientes pasos y skills

1. Confirmar la competencia (PresconIA, OPUS ai y Plomada): `ecc:competitive-platform-analysis`.
2. Pasar este diagnóstico a requisitos para la ERS: `ecc:product-capability`.
3. Escribir las decisiones de arquitectura (de local a SaaS, PostgreSQL, datos por empresa, qué se envía en R1): `ecc:architecture-decision-records`.
4. Escribir el protocolo de medición de R1 y de A1: `ecc:eval-harness`.
5. Calcular el costo por libro y el precio: `ecc:cost-aware-llm-pipeline`.
6. Diseñar las pantallas: `disenar-desde-la-tarea` e `interfaz-silice`.

## 14. Lo que falta saber de Eugenio

- ¿Cuántos libros revisa la empresa al mes?
- ¿Quién paga la suscripción: la constructora, el revisor externo o el ente contratante?
- ¿El tutor y Nicolaz están de acuerdo con el enfoque SaaS?
