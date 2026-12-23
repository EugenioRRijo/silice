# 2026-12-21: el peldaño 1 encuentra que Gemini no sirve el esquema con topes

## Lo que pasó

Eugenio corrió el peldaño 1 con `gemini-helium` a las 21:10 (carpeta local
`C:\SiliceCorridas\peldano-1b`). La primera petición (una cotización de A) volvió con
**400 INVALID_ARGUMENT**:

> The specified schema produces a constraint that has too many states for serving. Typical causes
> of this error are schemas with lots of text (for example, very long property or enum names),
> schemas with long array length limits (especially when nested), or schemas using complex value
> matchers (for example, integers or numbers with minimum/maximum bounds or strings with complex
> formats like date-time)

Un 400 no se arregla esperando: la corrida se detuvo sola. Se gastó **una** petición del día; B no
se envió. Es lo que el peldaño 1 debía encontrar: el contrato con Google antes de la corrida
oficial.

## La causa

El esquema de `leer_cotizacion` (`asistente/cotizaciones/esquema.py`) sale de Pydantic con 12
`maxLength` (uno de 20.000 en la transcripción), 10 `minLength`, 2 `maxItems` de 60 (el de las
líneas, anidado), un `minimum`/`maximum` (validez de 1 a 365 días) y un `pattern` (la fecha). Son
justo las causas que nombra el mensaje. El de `avisar_sentido` (B) lleva un `maxLength`, un
`maxItems` y un `minItems`.

## La decisión

Gemini recibe el esquema **sin topes** (`esquema_para_gemini` en `asistente/proveedores/gemini.py`):
se quitan `maxLength`, `minLength`, `maxItems`, `minItems`, `minimum`, `maximum`,
`exclusiveMinimum`, `exclusiveMaximum`, `multipleOf`, `pattern` y `format`, en todos los
subesquemas, sin tocar los nombres de propiedad. Vale para la salida estructurada de A y para las
funciones de B.

- **No pasa nada que hoy se rechace:** Sílice sigue validando cada respuesta con los modelos de
  Pydantic completos (`asistente/cotizaciones/validacion.py:292` y `:338`,
  `asistente/sentido/validacion.py:162`). Una línea que excede un tope se descarta como antes.
- **El esquema de Sílice no cambia:** la huella de las herramientas del manifiesto (G6,
  `scripts/medicion_ia/manifiesto.py`) es la misma. Cambia el cuerpo de cada petición, que ya entra
  en su clave.
- `gemini.py` no está entre los archivos del auditor; `base.py` sí, y no se tocó.
- **Para el acta del 7.º re-congelado:** anotar que el modelo ya no ve los topes en el esquema (los
  de B siguen dichos en palabras en sus instrucciones). Si la exactitud de A cambia frente a lo
  esperado, esta es una causa por mirar.

Pruebas: `test_gemini_recibe_el_esquema_sin_topes_y_con_su_forma` (oráculo escrito a mano, con una
propiedad llamada `maximum`), `test_el_esquema_de_la_lectura_sale_sin_topes_y_el_de_silice_los_conserva`
y `test_las_funciones_de_b_tambien_salen_sin_topes`, en rojo antes del cambio.

## Lo siguiente

Repetir el peldaño 1 en una carpeta nueva (`C:\SiliceCorridas\peldano-1c`). Si Google vuelve a
rechazar el esquema, el paso siguiente es desplegar los `$defs` (sin `$ref`) y quitar los `anyOf`
con `null`.

## Enmienda del 2026-12-23

La suite completa marcó `test_ningun_modulo_pasa_del_tope`: con este cambio `gemini.py` llegó a
1.001 líneas (el tope es 1.000). La lista de topes se escribió en tres líneas y el módulo quedó en
988. No se sacó a un módulo propio porque todo archivo de `asistente/proveedores/` que no esté
exceptuado se trata como adaptador de nube (`test_arquitectura_asistente.py`). **El próximo
crecimiento de `gemini.py` debe partirlo** (por ejemplo, `ClienteUnoPorUno` en su propio módulo).
