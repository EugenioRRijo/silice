# 2026-12-25: la recepción de los bancos de evaluación

Ramas `feature/recibir-bancos` y `feature/recepcion-bancos`, que la contiene. No usa datos reales, no abre la red y no toca
`core/` ni los archivos congelados.

## 1. Lo que faltaba

Quien arma los bancos de evaluación entrega tres archivos, como pide la carta del 2026-12-12: `catalogos.xlsx`,
`banco_A.zip` y `banco_B.zip`, con las claves en hojas de Excel. `peldano_3 sellar` pide otra cosa: dos carpetas, cada una
con su índice, la verdad de cada caso en JSON y una lista de huellas. Nada convertía lo uno en lo otro, y a mano no se
podía: quien lo hiciera vería los casos, y nadie los ve antes del sello
([protocolo](../tesis/2026-11-29-protocolo-evaluacion-ia.md), §3.3).

Había otro riesgo. Un descuido de la clave contaría como un error del sistema, y después del sello ya no se puede
corregir. En A, cada línea se empareja por el nombre de su insumo: una errata en la clave da por fallada la línea entera.
En B, cada aviso se busca en la fila que dice la clave: con otra fila, el sistema queda como que no vio el error y como
que dio una falsa alarma.

## 2. Lo que hay ahora

`scripts/medicion_ia/recibir_bancos.py`, con el paquete `scripts/medicion_ia/entrega/`:

| Orden | Qué hace |
|---|---|
| `comprobar` | Dice de una vez todo lo que hay que corregir, los avisos y las tres huellas. No guarda nada |
| `preparar` | Exige además las tres huellas que llegaron por correo, deja los bancos como los pide `sellar` y escribe la orden del sello |

- **Lo que `comprobar` da por bueno se puede sellar.** Las dos órdenes arman los bancos y hacen con ellos el ensayo del
  peldaño 3: abrirlos con sus comprobaciones y armar cada petición, sin enviar nada.
- **No muestran ningún caso.** Dicen el archivo, la hoja, la fila, la columna y los conteos. Una falla del programa sale
  sin su mensaje, que podría citar lo que trae el banco, y los avisos de openpyxl y de pdfminer se callan.
- **Repetir la orden no cambia nada.** De los mismos tres archivos salen los mismos bytes, y la carpeta aparece entera o no
  aparece. Si ya tiene otros bancos, no se tocan.

El paso a paso está en la [guía del peldaño 3](../guias/peldano-3.md). Se borró `docs/guias/huellas-del-banco.md`: pedía
dos carpetas y dos listas de huellas, y la carta pide tres archivos y tres huellas.

## 3. Lo que decidió el orquestador

Se puede cambiar hasta el sello.

| Decisión | Por qué |
|---|---|
| Un **problema** impide preparar los bancos: lo que nadie podría leer, lo que no cuadra entre la clave y los archivos, y una foto que dice dónde se tomó, suelta o dentro de un PDF, porque se envía a Google | Son cosas que quien armó el banco tiene que corregir en cualquier caso |
| Lo que el sistema no acepta y una persona sí puede leer (un PDF de seis páginas, por ejemplo) no es un problema: solo se cuenta | Es parte de lo que se mide. Pedir que lo cambien haría el examen más fácil |
| Un **aviso** no impide nada. Señala lo que parece un descuido: un insumo o un precio que no aparece en el texto de su cotización, una moneda o una tasa que no son las que dice, dos precios cruzados, una fecha distinta en una sola línea, un error que no quedó en los datos de su partida, menos casos de los que pide la carta | Quien armó el banco mira y decide. La herramienta no corrige ninguna clave |
| La clave se compara con el texto de la cotización y con las reglas de la carta, nunca con lo que respondería la IA ni con la línea base por reglas | Quien arma los bancos no puede ver esas salidas antes del sello (protocolo, §2). Un aviso hecho con ellas le diría dónde falla el sistema |
| De una foto o de un PDF escaneado se pide repasar sus líneas, siempre | Sin la IA no hay texto con que comparar. Sin ese aviso parecería que también se comprobaron |
| El insumo de la clave se busca en su cotización palabra por palabra, con la misma función de la métrica | Se avisa justo de lo que la métrica daría por fallado: «15x20» donde la cotización dice «15 x 20». Por un «Nº» en vez de «N°» no se avisa, porque para la métrica son iguales ([ensayo](2026-12-25-ensayo-en-miniatura.md), §3) |
| Una cifra se reconoce en todas sus lecturas: «1,250» vale por 1,25 y por 1250 | Cómo se escribe una cifra es lo que se examina, y el aviso no puede empujar a cambiarla |
| `--bases` es obligatoria: cada libro se compara con el libro sin errores del que salió, y se avisa si la clave nombra una partida que no cambió o calla una que sí | La clave pide el número de la fila de Excel, y es fácil escribir el de la partida. El ejemplo de la plantilla (fila 12, hoja «APU 12») invita a confundirlos |
| La comparación va fila por fila | Según la carta, una duplicada reescribe una partida que ya estaba: no se insertan filas |
| En el renglón del PRESUPUESTO vale la misma fórmula **o** el mismo valor; en la hoja del APU, el valor | El peso de una partida cambia con cualquier otra y su fórmula no. Excel, LibreOffice y Google Sheets escriben la misma fórmula de formas distintas |
| Una cifra entera con separador de miles, en el precio o en la tasa, da un aviso | Ver §4: «0,850» puede haber quedado como 850 |
| La verdad admite celdas vacías y líneas ilegibles | La carta pide dejar vacío lo que la cotización no dice. Lo correcto ante una línea ilegible es no proponer nada (protocolo, §3.4) |
| Un tipo de error que agregue quien siembra se cuenta en lo sembrado, en su propia fila del informe | Los cuatro tipos del catálogo son un mínimo (protocolo, §4.3) y la detección es sobre todo lo sembrado (§4.5). Ni la IA ni las palabras clave pueden señalarlo: el protocolo lo declara |
| El formato del banco es texto, PDF o imagen; antes decía «png» | La carta admite fotos `.jpg`. Con «png» en el índice se sellaban y no se enviaban nunca: contaban como fallos de la IA |

**La carta y la herramienta.** La carta pide compartir «los dos .zip» el 8 de enero, y hace falta también
`catalogos.xlsx`: de él salen los tipos de error que se hayan agregado. Tiene que ser el mismo archivo cuya huella se
mandó, porque cada descarga de la hoja de Google tiene otra huella.

## 4. Lo que hace Google Sheets

Las plantillas están en Google Sheets, y los libros también pueden pasar por ahí. Se midió con tres hojas inventadas,
descargadas como `.xlsx`:

- **En la hoja de plantillas la coma separa los miles.** «12,50» y «1.250,00» quedan como texto y se leen bien. Pero
  «0,850» se guarda como 850 y «36,512» como 36512, que en la pantalla se sigue viendo «36,512». Ni la clave ni el texto de
  la cotización lo delatan. Lo que queda en el archivo es el formato de la celda, y con él se da el aviso. Se evita con un
  apóstrofo delante de la cifra, o poniendo la hoja en español de Venezuela (Archivo, Configuración).
- **Exporta `INDIRECT` como fórmula de matriz.** Así están escritos los renglones del PRESUPUESTO: antes de corregirlo,
  todas las partidas de un libro sin tocar salían distintas.
- **Exporta el error de una fórmula como un texto** («#REF!»): se habría leído como el nombre de un insumo.

## 5. Cómo se comprobó

- **Pruebas antes del código**, en `tests/unit/test_recibir_bancos.py`, `test_recibir_bancos_avisos.py` y
  `test_recibir_bancos_preparar.py`. La entrega de mentira la arma `tests/fixtures/entrega_de_nicolaz.py`, y una prueba la
  arma del tamaño que pide la carta (60 cotizaciones y 7 libros con 30 errores): da un solo aviso, el que pide repasar las
  fotos.
- **Ninguna prueba deja pasar un valor.** La mesa de pruebas mira que la pantalla no diga nada de lo que traen los bancos.
- **Libros guardados por Excel y por LibreOffice.** Un libro base vuelto a guardar no da ninguna partida distinta, y con
  una partida cambiada en Excel solo sale esa.
- **Un ensayo de punta a punta con programas de verdad.** Otra entrega inventada, también del tamaño que pide la carta: la
  plantilla llena y los libros sembrados en Excel, diez PDF exportados por Excel, diez fotos y los `.zip` de Windows. Se
  corrieron las órdenes de la guía en PowerShell, hasta sellar en una carpeta de prueba: 60 cotizaciones, 7 libros y 31
  errores (uno más que la de la prueba), y de los libros solo salieron distintas las partidas de la clave.

## 6. Dos límites de la comprobación de la conexión

Los dejó anotados la segunda revisión de la cadena (#261) y no estaban escritos en ningún sitio. Cuando una petición falla
antes de los 90 s y sin código, Sílice comprueba si la dirección de Google contesta desde el equipo.

- **Un corte de internet muy breve cuenta como una falla de Google.** Si la conexión vuelve antes de la comprobación, la
  dirección contesta y la falla se le anota al servicio. La petición se repite al día siguiente, como cualquier falla
  rápida.
- **Si la dirección de Google no contesta, nunca cuenta como falla.** La pantalla dice «No hay conexión con Google desde
  este equipo» aunque el problema sea de Google. La petición sigue por enviar, y mientras falte una la medición no se
  puede cerrar.

## 7. Lo que corrigieron las revisiones

Tres revisores independientes leyeron la recepción sin tocar nada: uno de seguridad, uno de hechos y uno de la validez de
la medición. Los dos primeros la aprobaron con observaciones. El de validez **la rechazó**, y en lo principal tenía razón.
Con las correcciones hechas volvió a mirarla, y otro revisor comprobó los textos nuevos: los dos la aprobaron con
observaciones.

| Revisión | Qué encontró | Qué se hizo |
|---|---|---|
| Validez | La recepción no miraba la moneda ni la tasa de la clave. Una cotización que dice «tasa BCV 36,50» con la clave en «BCV» cuenta un error peligroso en cada línea, y con más de dos en todo el banco A no cumple el A4 propuesto (Anexo P) | Las compara con el texto de la cotización y con las reglas de la carta |
| Validez | Dos precios cruzados en la clave están los dos en el texto, y no salía ningún aviso | Avisa si el precio está en el renglón de otro insumo |
| Validez | Un error de unidad puesto solo en la hoja del APU, o un rendimiento escrito sobre la fórmula del PRESUPUESTO, no le llega a ningún sistema y contaría como no detectado | Avisa si la partida cambió y su descripción, su unidad, su rendimiento y sus insumos son los del libro base |
| Quien la construye | Si el día de medir un PDF no se podía leer como el día en que se envió, `medir` dejaba fuera respuestas buenas, las contaba como fallos de la IA y escribía el informe | Hace la misma comprobación que `correr`, y no mide |
| Validez | El protocolo no decía contra qué verdad sale cada cifra, ni cómo cuenta un error que ningún sistema puede señalar | Dos precisiones en el [protocolo](../tesis/2026-11-29-protocolo-evaluacion-ia.md), §3.4 y §4.5 |
| Validez, segunda vuelta | Con la clave bien, pedía revisar la moneda si el texto habla de «divisas», y la tasa si en su renglón hay un porcentaje, una hora o una fecha | Calla con las formas corrientes («2,5 %», «9.30 a. m.», «25 de diciembre»). Una fecha escrita «25.12» todavía da un aviso de más |
| Hechos, segunda vuelta | El protocolo decía que B no recibe la fila de la partida, y no decía que la IA lee los textos sin nombres ni precios | Corregido en la §4.5 |
| Seguridad | Una pieza de un `.zip` podía inflarse más de lo que declara; una foto con ubicación pasaba dentro de un PDF | Se lee como mucho lo que declara, y la ubicación se busca también dentro de un PDF y en los textos de una PNG |
| Seguridad | Si al equipo de la corrida le faltaba el lector de PDF, la tanda se sellaba sin un aviso y cada PDF contaba como un fallo de la IA | Ni la recepción ni el sello siguen sin él; antes daban el PDF por dañado |
| Seguridad | La guardia de los libros del producto cree el tamaño que declara cada pieza | No afecta la corrida. Queda anotado en los [hallazgos abiertos](2026-12-24-hallazgos-abiertos.md), §3 |

Quedaban dos cambios de código posteriores a esas lecturas, y los miró otro revisor. También aprobó con
observaciones, y encontró otro aviso de más: si el nombre del insumo trae una medida igual a su precio («saco 42,5 kg»,
«Bs 42,50» en el renglón siguiente), se tomaba la moneda de otra parte del texto. Está corregido, con sus pruebas.

Al volver a mirar el código de la tasa aparecieron dos defectos más: una cifra de más de 28 dígitos en ese renglón paraba
el programa, y un renglón larguísimo lo dejaba minutos trabajando (60.000 dígitos seguidos: 142 s; ahora, 0,7 s).

**Cuánto ve la comparación de la clave A.** La midió quien la construyó, con dos bancos inventados de clave exacta:

- **El que ya había**, de 360 cotizaciones hechas con plantillas. 45 son fotos y no se comparan. En las otras 315 no salió
  ningún aviso de más por la moneda, la tasa o el precio. (Por la unidad salieron 171, porque ese banco la guarda ya
  normalizada; la carta pide copiarla como está escrita.)
- **Uno nuevo**, de 30 cotizaciones y 125 líneas, escrito por un agente que solo tenía las reglas de la carta y no conocía
  el programa. Salió un aviso de más: «4,10» leído sin la coma es también 410, el precio de otro renglón en la otra moneda.
  Se corrigió; los dos que quedan son ciertos.

Después se estropeó la clave a propósito, y se contó en cuántas cotizaciones avisaba:

| Descuido en la clave | Banco de plantillas | Banco nuevo |
|---|---|---|
| La otra moneda en todas las líneas | 315 de 315 | 24 de 30 |
| La tasa vacía | 224 de 225 | 14 de 17 |
| «BCV» cuando la cotización escribe la cifra | 180 de 180 | 10 de 10 |
| Otra cifra en la tasa | 90 de 90 | 10 de 10 |
| Una errata en el precio | 313 de 315 | 30 de 30 |
| Dos precios cruzados | 314 de 314 | 22 de 29 |
| El insumo abreviado («Tubo PVC» por «Tubo PVC sanitario») | 0 de 238 | no se probó |

El banco nuevo se parece más a lo que llega de verdad. **La recepción no sustituye el repaso de quien escribe la clave.**
Los casos conocidos en que calla:

- el renglón del precio trae las dos monedas, o no trae ninguna y el texto trae las dos o habla de divisas;
- la cotización escribe la tasa sin nombrarla («calculado a 36,50»), o con la fecha pegada a la cifra («36,50 de diciembre»);
- los precios están cruzados y van en otro renglón que su insumo, o todo está en un solo párrafo;
- el nombre va abreviado: sí está en el texto, aunque la métrica exige el nombre entero.

Para eso están los recordatorios de la [guía](../guias/peldano-3.md), paso 1.

**Avisos de más que se conocen y se dejan**, con la clave bien. Son raros y no impiden preparar los bancos: basta con que
quien escribió la clave responda que la revisó.

- De la tasa: una fecha escrita «25.12» y «2,5 por 100», en el renglón que nombra la tasa.
- De la moneda, solo si el precio va en otro renglón que su insumo: el nombre trae una medida igual al precio y su renglón
  marca otra moneda («Cabilla 12 mm, flete $ 3» y debajo «Bs 12,00»), o el nombre está dentro del de otro insumo que
  cuesta cien veces menos.
