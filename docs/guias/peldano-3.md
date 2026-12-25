# Peldaño 3: la corrida oficial con Gemini

**Para qué sirve.** Es la medición que va a la tesis. Sílice envía a Gemini las cotizaciones y los
libros **inventados** que armó Nicolaz (el banco de evaluación), guarda cada respuesta y, al final,
calcula las cifras. Ningún documento de la empresa sale del equipo.

**No cuesta nada**: se usa la misma clave **gratuita** del peldaño 1. Google deja enviar 20
peticiones por día, así que la corrida se reparte en varios días: **del 9 al 23 de enero**, una
orden por día.

**Tiempo:** unos 10 minutos el día del sello, más lo que tarde Nicolaz si hay algo que corregir, y
unos 5 minutos cada día de la corrida.

Todas las órdenes se escriben en **PowerShell**. Copie cada orden tal cual, en **una sola línea**.

**Palabras que salen en la pantalla:**

- **Tanda:** todo lo que se va a enviar. Son los dos bancos, con cada cotización y cada libro repetidos
  tres veces.
- **Sellar:** anotar la huella de cada archivo y la versión del programa, para que después nada pueda
  cambiar sin que se note.
- **En vuelo:** una petición que ya salió y todavía no tiene respuesta.
- **Fichas:** los trozos de palabra con que Google mide el tamaño de una petición.
- **Tope de tiempo:** los 90 segundos que el producto espera una respuesta. Si tarda más, cuenta como
  fallida.

---

## Paso 0. Preparar el equipo (una sola vez)

Abra PowerShell y entre en la carpeta de la corrida:

```powershell
cd C:\dev\TESIS\.worktrees\sf
uv sync --all-extras
```

**Todas las órdenes de esta guía salen de esa carpeta**, desde el sello hasta el final: cada vez que
abra PowerShell, empiece por ese `cd`. Claude la deja antes en la versión que se va a sellar. Desde el
sello nadie la toca, tampoco Claude: Sílice comprueba en cada orden que el programa sea el mismo.

La clave del peldaño 1 sigue guardada y sirve. Si la borró, guárdela otra vez (como en el paso 2
del peldaño 1):

```powershell
uv run python -m scripts.medicion_ia.peldano_3 guardar-clave
```

## Paso 1. Recibir los bancos de Nicolaz

Nicolaz entrega **tres archivos**: `catalogos.xlsx`, `banco_A.zip` y `banco_B.zip`. Aparte manda por
correo, al tutor y a usted, la **huella** de cada uno: 64 letras y números que cambian si cambia el
archivo.

**Antes de que saque las huellas**, mándele estos recordatorios. Son solo de formato; puede copiarlos
tal cual:

> Antes de sacar las huellas, revisa esto.
>
> **Clave A (cotizaciones):**
>
> - El insumo y la unidad van completos, como los escribe la cotización, con sus números y sus
>   espacios. Si dice «Tubo PVC sanitario 4 pulgadas», no basta «Tubo PVC».
> - Lo que la cotización dice una vez (el proveedor, la fecha, la tasa, la validez, el IVA, el flete)
>   va en todas sus líneas, no solo en la primera.
> - Si la cotización dice «tasa BCV 36,50», en «tasa_declarada» va la cifra. BCV va solo cuando no
>   escribe la cifra.
> - Si un insumo sale dos veces en la misma cotización, sus líneas van en el orden en que las trae.
> - En las fotos y los PDF escaneados, repasa otra vez cada línea: el insumo, el precio, la moneda y
>   la tasa. El programa que revisa la entrega no puede leerlas.
>
> **Clave B (libros):**
>
> - «fila_presupuesto» y «par» son el número de la fila de Excel en la hoja PRESUPUESTO, no el número
>   de la partida.
> - La unidad está escrita en dos sitios: en PRESUPUESTO y en la hoja del APU. Un error de unidad va
>   en los dos. El rendimiento se cambia en la hoja del APU.
>
> **La hoja de Google:**
>
> - Ponla en español de Venezuela: Archivo, Configuración, Configuración regional. Si no, «0,850» se
>   guarda como 850. Vuelve a mirar las cifras con tres decimales que ya escribiste.
>
> Mándame los tres archivos: `catalogos.xlsx`, `banco_A.zip` y `banco_B.zip`.

**1. Guarde los tres en `C:\SiliceCorridas\entrega`**, con sus nombres y sin descomprimirlos.

> **No abra ninguno.** Nadie ve los casos antes del sello. Además, si Excel vuelve a guardar un
> archivo, su huella deja de ser la del correo. Por eso `catalogos.xlsx` tiene que ser el archivo que
> le manda Nicolaz: si lo descarga usted de la hoja de Google, sale con otra huella.

**2. Compruebe la entrega:**

```powershell
uv run python -m scripts.medicion_ia.recibir_bancos comprobar --entrega C:\SiliceCorridas\entrega --bases C:\SiliceCorridas\bases
```

`--bases` es la carpeta de los siete libros sin errores que se le dieron a Nicolaz; Claude ya dejó allí
la copia. La orden no guarda nada ni envía nada a Google, y no muestra ningún caso: solo dice en qué
archivo, fila o columna hay algo. Puede repetirla cuantas veces quiera.

| Lo que dice | Qué hacer |
|---|---|
| «La entrega no está lista» | Mande a Nicolaz todo lo que salió en la pantalla. Lo que corrija cambia las huellas: tiene que sacarlas otra vez y mandarlas por correo, al tutor y a usted. Guarde los archivos nuevos y repita la orden. |
| «… avisos que no impiden preparar los bancos» | Mande a Nicolaz **solo esa lista** y espere su respuesta a cada punto antes de seguir. Lo que está bien se queda como está. Si corrige algo, también cambian las huellas. |
| «La entrega está lista», sin ningún aviso o con todos ya respondidos | Siga con el punto 3. |

**Un aviso sale siempre que haya fotos o PDF escaneados:** pide repasar sus líneas una por una, porque
este programa no puede leer su texto ni compararlo con la clave. Basta con que Nicolaz le responda que
las repasó.

Si Nicolaz le pasa los tres archivos **antes** de mandar las huellas, esta orden sirve igual: así, lo
que haya que corregir se corrige sin repetir el correo.

**3. Prepare los bancos.** Cambie `HUELLA-1`, `HUELLA-2` y `HUELLA-3` por las huellas de
`catalogos.xlsx`, `banco_A.zip` y `banco_B.zip`, copiadas **del correo** y no de la pantalla:

```powershell
uv run python -m scripts.medicion_ia.recibir_bancos preparar --entrega C:\SiliceCorridas\entrega --bases C:\SiliceCorridas\bases --carpeta C:\SiliceCorridas\bancos --huella-catalogos HUELLA-1 --huella-a HUELLA-2 --huella-b HUELLA-3
```

Debe decir «Los bancos quedaron en C:\SiliceCorridas\bancos. Las tres huellas son las del correo.» Al
final escribe la orden del paso 2, ya completa.

> **No abra ni cambie nada en `C:\SiliceCorridas\bancos`.** El sello compara cada archivo con el que
> quedó allí, y un libro abierto en Excel deja un archivo escondido (`~$…`) que sobra.

## Paso 2. Sellar la tanda (una sola vez, antes del primer envío)

Copie la orden que escribió el paso 1. Con las carpetas de esta guía es esta:

```powershell
uv run python -m scripts.medicion_ia.peldano_3 sellar --carpeta C:\SiliceCorridas\peldano-3 --banco-a C:\SiliceCorridas\bancos\cotizaciones --banco-b C:\SiliceCorridas\bancos\sentido --huellas-a C:\SiliceCorridas\bancos\huellas-cotizaciones.txt --huellas-b C:\SiliceCorridas\bancos\huellas-sentido.txt
```

- No envía nada a Google. Comprueba que cada archivo sea el que dejó el paso 1 y fija todo lo que
  la corrida usará (los bancos, las instrucciones al modelo, el programa).
- Debe decir «Tanda sellada…» y tres líneas: dos sellos (letras y números) y el commit. **Copie esas
  tres líneas y páseselas a Claude, con las tres huellas del correo**: van al acta del sello.
- Claude le devuelve, del acta, los **dos sellos** (el de la lectura de cotizaciones y el de la
  revisión de sentido). Desde aquí, cada orden los lleva: en las órdenes de abajo, cambie
  `SELLO-A` y `SELLO-B` por ellos (bastan los primeros 16 caracteres de cada uno). Así Sílice
  comprueba que la carpeta tiene la tanda sellada y no otra.
- La carpeta `C:\SiliceCorridas\peldano-3` se crea sola. Tiene que estar **fuera** de la carpeta de
  la tesis y **fuera de OneDrive** (OneDrive sube sus archivos a internet).
- El sello se hace **una sola vez**: si lo repite, dice que «ya está sellada» y no cambia nada. Una
  carpeta que ya envió algo no se vuelve a sellar nunca.

## Paso 3. Ensayo sin enviar nada

```powershell
uv run python -m scripts.medicion_ia.peldano_3 estado --carpeta C:\SiliceCorridas\peldano-3 --sello-a SELLO-A --sello-b SELLO-B
```

Muestra cuántas peticiones hay, cuántas faltan, cuántas salieron en las últimas 24 horas y cuántos
días quedan hasta el 23 de enero. No muestra el contenido de ningún caso. Puede usarla cuando
quiera.

## Paso 4. Correr (una vez por día, del 9 al 23 de enero)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 correr --carpeta C:\SiliceCorridas\peldano-3 --sello-a SELLO-A --sello-b SELLO-B
```

- Entre un envío y otro espera 13 segundos. Además, Sílice espera cada respuesta de Google hasta
  5 minutos en vez de cortarla: un día de 20 peticiones puede tardar media hora o más. No cierre la
  ventana mientras trabaja.
- Primero van las cotizaciones; cuando ya salieron todas, empiezan los libros de sentido.
- Al terminar escribe `progreso.md` en la carpeta y lo muestra en pantalla.

**Lo normal es que diga «EN PAUSA».** No es un error: ya salieron las 20 peticiones del día. La
pantalla dice **desde qué día y hora** puede volver a correr **la misma orden**. Al repetirla no se
reenvía nada de lo que ya contestó Google.

Si una petición tuvo una falla rápida de Google (por ejemplo, un error 503 a los pocos segundos),
Sílice la repite **una vez por día**, con la misma orden, hasta el 23 de enero; las demás peticiones
siguen saliendo. La que falla también gasta una de las 20 del día. **Siga corriendo la orden cada
día aunque solo falten esas.** Si Google no la contesta en ninguno de esos días, cuenta como fallida
y el informe la dice aparte, como falla del servicio de Google. Si la falla llegó con **90 segundos o
más** (o Google no respondió en 300 segundos), **no se repite**: el producto la habría cortado a los
90 segundos, y cuenta como fallida por el tope de tiempo. `progreso.md` dice cuántas hubo.

Si dice **«No hay conexión con Google desde este equipo»**, revise su internet y repita la orden. Eso
no cuenta como una falla de Google.

Si después del 23 de enero todavía faltan peticiones que nunca salieron, avise a Claude y siga
corriendo la orden cada día: salen igual, y el informe dice cuántas salieron después de esa fecha.

**No deje que el equipo se suspenda mientras corre la orden.** En Windows, en Configuración →
Sistema → Inicio/apagado y suspensión (o «Energía»), ponga «Suspender» en **Nunca** mientras dura la
corrida, con el cargador conectado. Tampoco cierre la ventana de PowerShell ni pulse Ctrl+C mientras
espera una respuesta. Si se apaga el equipo o se cierra la ventana a mitad de una petición, repita la
orden: Sílice guarda lo que ya había llegado y reenvía esa petición. No se sabe cuánto habría tardado
Google, así que `progreso.md` y el informe la cuentan entre las «reenviadas tras quedar en vuelo» (un
límite de la medición). Si el equipo se **suspende**, Sílice sigue esperando al despertar y cuenta todo ese
tiempo: la petición puede quedar como fallida por el tope de tiempo, y **no se repite**.

**Use siempre la misma carpeta.** Las 20 peticiones por día son de la clave, no de la carpeta:
Sílice anota en el equipo cada carpeta que usó la clave y suma lo que salió de todas, así que otra
carpeta no da más cupo.

Cuando diga «la corrida está completa», siga con el paso 5.

## Paso 5. Medir (al final, una vez)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 medir --carpeta C:\SiliceCorridas\peldano-3 --sello-a SELLO-A --sello-b SELLO-B
```

No envía nada a Google: compara lo que respondió Gemini con la clave que escribió Nicolaz y calcula
las cifras. Si dice que «un envío quedó a medias», corra «correr» una vez más y repita esta orden.

Los resultados quedan en `C:\SiliceCorridas\peldano-3\salida\medicion-…` (cuatro archivos `.json` y un
`informe.md`). El informe dice cuántas lecturas de cotizaciones pasaron el tope de 90 s: cuentan como
fallidas, igual que en Sílice. Si hubo un experto externo, Claude calcula después la cifra contra lo
que marcó esa persona, con las mismas respuestas. Escriba a Claude:

> Terminé el peldaño 3. La carpeta es `C:\SiliceCorridas\peldano-3`.

**No le mande la clave de Google.**

## Paso 6. Borrar la clave (solo cuando Claude lo diga)

```powershell
uv run python -m scripts.medicion_ia.peldano_3 borrar-clave
```

Después, en AI Studio, borre también la clave (el ícono de la papelera o «Delete»).

---

## Si dice…

### Al recibir los bancos y al sellar (pasos 1 y 2)

| Si dice… | Qué hacer |
|---|---|
| «su huella no es la del correo» (al preparar) | Guarde otra vez el archivo que le mandó Nicolaz y repita la orden. Si lo dice de nuevo, no siga y avise a Claude. |
| «la huella que escribió no está completa» (al preparar) | Cópiela otra vez del correo, entera, y repita la orden. |
| «No existe la carpeta de los libros base» | Copie otra vez la orden. Si lo dice de nuevo, avise a Claude: falta la copia de `C:\SiliceCorridas\bases`. |
| «sin comparar con su libro base» (al recibir los bancos) | No es cosa de Nicolaz. Revise que `C:\SiliceCorridas\bases` tenga los siete `BASE-L….xlsx` y repita la orden. |
| «Por sus límites, el sistema negaría …» (al recibir los bancos) | Nada, y no se lo diga a Nicolaz: es parte de lo que se mide. |
| «no son los de esta entrega, o algo cambió en ellos» (al preparar) | Repita la orden con otra carpeta (por ejemplo `--carpeta C:\SiliceCorridas\bancos-2`) y avise a Claude. |
| «El programa falló (…)» (al recibir los bancos) | No guardó nada. Copie el mensaje y páselo a Claude. |
| «no tiene la huella que dio Nicolaz», «sobra» o «falta» (al sellar) | Algo cambió en `C:\SiliceCorridas\bancos`. Prepare los bancos otra vez en una carpeta nueva (paso 1, punto 3, con `--carpeta C:\SiliceCorridas\bancos-2`) y selle con la orden que escriba. |
| «no trae la marca del banco de evaluación» | Avise a Claude: el banco no es el de evaluación. |
| «están uno dentro del otro» (al sellar) | La carpeta de la corrida y las de Nicolaz van por separado: use `C:\SiliceCorridas\peldano-3`. |
| «está dentro de OneDrive u otra nube» o «está dentro del repositorio» | Use las carpetas de las órdenes de esta guía: están fuera de los dos. |
| «ya tiene archivos que no son de esta prueba» | Use una carpeta nueva o vacía (`C:\SiliceCorridas\bancos-2` al preparar, `C:\SiliceCorridas\peldano-3b` al sellar) y repita la orden. |
| «ya envió peticiones» (al sellar) | Esa carpeta ya se usó. Avise a Claude antes de sellar otra. |

### Al correr y al medir (pasos 3 a 5), o en cualquier paso

| Si dice… | Qué hacer |
|---|---|
| «EN PAUSA» y «Vuelva a correr la misma orden desde el …» | Espere a ese día y hora y repita la orden del paso 4. |
| «Google pidió esperar un minuto» | Espere 2 minutos y repita la orden del paso 4. |
| «Google dice que se acabó el cupo del día» | Repita la orden mañana, después de las 4:00 a. m. |
| «… se repite sola desde el …» o «… se repiten solas desde el …» | Corra la orden del paso 4 ese día, desde esa hora: lo que falló sale solo. |
| «algo cambió desde el sello» | Compruebe que está en la carpeta del paso 0. Si lo está, no siga y avise a Claude con el mensaje completo (dice qué cambió). |
| «el sello de la … no es el del acta» o «no tiene la forma de un sello» | Revise que copió bien los dos sellos del acta. Si están bien, no siga y avise a Claude. |
| «Sílice tiene cambios sin commit» | Compruebe que está en la carpeta del paso 0. Si lo está, no siga y avise a Claude: el programa tiene cambios sin guardar. |
| «respuestas que hoy no son de ninguna petición de esta tanda» | No siga. Avise a Claude. |
| «pasan del tope de … fichas por minuto» | No siga. Avise a Claude: hay un caso demasiado grande para la capa gratuita. |
| «la corrida se detuvo» | No la repita. Avise a Claude con el archivo `progreso.md`. (Una falla rápida de Google no la detiene; la clave o el formato de una petición, sí.) |
| «no hay una tanda sellada» | Haga el paso 2. |
| «la corrida no está completa» (al medir) | Siga con el paso 4 cada día hasta que diga «completa». |
| «Hay otra corrida abierta en esta carpeta (corrida.lock)» | Cierre las otras ventanas de PowerShell. Si no hay ninguna corriendo, borre `C:\SiliceCorridas\peldano-3\corrida.lock` y repita la orden. |
| «No hay una clave guardada» | Haga el paso 0 (guardar la clave). |
| «Falta el componente que guarda la clave», «falta el componente pdf» o «No module named …» | Corra `uv sync --all-extras` y repita la orden. |
| «Falla inesperada» | Copie todo el texto de la pantalla y páseselo a Claude (la clave sale tapada). |
