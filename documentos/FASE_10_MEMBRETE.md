# Fase 10 — Membrete de la empresa en los documentos

**Rama:** `feature/membrete` · **Fecha:** 6 de diciembre de 2026 · **Plan**

Hoy un desprendible de nómina sale con el nombre de la empresa en texto y nada
más. Esta fase hace que salga **con su logo, su firma y sus datos**, para que
lo que se le entrega a un trabajador o a un banco parezca lo que es: un
documento de la empresa, no una impresión de una prueba.

---

## 1. Qué es y qué no es

**Dentro:** una plantilla por empresa con logo, firma, datos de pie y color de
acento; una pantalla para configurarla; una previsualización que enseña **el
PDF de verdad**; y el membrete aplicado a los documentos que se descargan.

**Fuera, y es deliberado:**

- **Un editor de plantillas.** No se mueven cajas ni se eligen tipografías: se
  cargan unos datos y el membrete se arma solo. Un editor libre produce
  documentos rotos y soporte infinito.
- **Varias plantillas por empresa.** Una. Decidido con el dueño del proyecto.
- **Plantillas por obra o por tipo de documento.** La misma para todos.
- **Firma digital con validez jurídica** (certificado, estampado de tiempo).
  Esto es una **firma escaneada**, que es lo que hoy lleva un desprendible en
  papel. No se presenta como otra cosa.

---

## 2. Decisiones

| Pregunta | Decisión | Por qué |
|---|---|---|
| ¿Dónde va la firma? | **Solo en la nómina** | Decidido con el dueño del proyecto. Una firma escaneada en un desprendible es lo normal; en un informe de costos, sobra |
| ¿Cuántas plantillas? | **Una por empresa** | Decidido con el dueño del proyecto. Varias multiplican la pantalla sin que haga falta |
| ¿Cómo se previsualiza? | **Generando el PDF de verdad**, con datos **inventados** | Una maqueta en HTML se vería distinta del PDF y acabaríamos arreglando el preview en vez del documento. Y para mirar cómo queda un logo no hace falta enseñar los sueldos de nadie |
| ¿Quién la configura? | **Solo el Administrador** | Es la cara de la empresa. RRHH descarga documentos, no decide cómo se ven |
| ¿Y si no hay plantilla? | **Los documentos salen como hoy** | Nadie se queda sin poder descargar por no haber subido un logo |

Y dos que vienen de cómo está hecho el resto:

**El membrete lo arma un solo sitio.** `reports/letterhead.py` construye la
cabecera y el pie, y `to_pdf` y `to_letter_pdf` los reciben. Si cada reporte se
dibujara su propio encabezado, en tres meses habría cuatro membretes distintos.

**El archivo se sube aparte del formulario**, como el adjunto de una compra y
como la foto de una marcación: primero se guardan los datos, después se cargan
las imágenes.

---

## 3. Modelo de datos

Una tabla, con `company_id` y la misma multiempresa de siempre.

| Campo | Para qué |
|---|---|
| `company` | 1:1 con la empresa. Una plantilla, no más |
| `logo` | Imagen de la cabecera. PNG o JPG |
| `signature_image` | Firma escaneada. **Solo se usa en la nómina** |
| `signature_name` | Quién firma |
| `signature_title` | Su cargo |
| `accent_color` | Color de la línea de la cabecera y del encabezado de las tablas |
| `header_lines` | Lo que va bajo el nombre: NIT o EIN, dirección, teléfono, correo. Se propone con lo que ya tiene la empresa y se puede cambiar |
| `footer_text` | Texto libre del pie |
| `show_signature_in_payroll` | Para apagar la firma sin borrarla |

**Lo que no se guarda otra vez:** el nombre de la empresa, el NIT y la
dirección ya están en `Company`. `header_lines` nace de ellos; si alguien lo
deja vacío, se vuelven a leer de la empresa.

**Los límites del archivo se validan en el servidor:** tipo de imagen real (no
solo la extensión), 2 MB y 3000 px de lado como máximo. Un logo de 8 MB en la
cabecera de cada página hace un PDF que no se puede enviar por correo.

---

## 4. Cómo se ve el documento

```
┌──────────────────────────────────────────────────────────┐
│  [logo]   CONSTRUCCIONES ANDINAS S.A.S.                  │
│           NIT 901.234.567-8 · Calle 100 #15-20, Bogotá   │
│           (601) 555 0100 · nomina@andinas.co             │
│  ────────────────────────────────────── (color de acento)│
│                                                          │
│  Nómina 01/12/2026 – 15/12/2026                          │
│  Régimen: nómina formal de Colombia · Cerrado            │
│                                                          │
│  [ la tabla de siempre ]                                 │
│                                                          │
│                      ________________________            │
│                      Ana María Torres                    │
│                      Jefe de Nómina                      │
│                                                          │
│  ──────────────────────────────────────                  │
│  Documento generado el 06/12/2026 · ERP INFORMAL GLOBAL  │
└──────────────────────────────────────────────────────────┘
```

- La **cabecera** se repite en todas las páginas; la **firma**, solo en la
  última, y solo en la nómina.
- El pie lleva **la numeración de páginas** («1 de 3»), que hoy no existe y en
  un documento que se imprime hace falta.
- Sin plantilla: la cabecera es el título, como hoy.

---

## 5. Pantalla

**Administración → Membrete** (`/<empresa>/membrete`), solo Administrador.

A la izquierda el formulario; a la derecha, **el PDF**. Se genera con una
nómina inventada —nombres que no existen y cifras redondas— y se vuelve a
pedir cada vez que se guarda o se cambia una imagen. No se refresca en cada
tecla: generar un PDF por pulsación es gastar el servidor para nada.

| Acción | Qué hace |
|---|---|
| Subir logo / firma | Se suben aparte, cada una con su botón, y la vista previa se rehace |
| Quitar logo / firma | Borra el archivo; el documento vuelve a salir sin él |
| Guardar | Guarda los datos y rehace la vista previa |
| Descargar el ejemplo | Baja el PDF de muestra para verlo a tamaño real o imprimirlo |

---

## 6. Permisos

| Acción | Administrador | RRHH | Supervisor |
|---|---|---|---|
| Ver la pantalla de membrete | Sí | No | No |
| Cambiar la plantilla | Sí | No | No |
| Que sus descargas salgan con membrete | Sí | Sí | Sí |

Cambiar la plantilla **queda en la bitácora**: es la cara de la empresa.

---

## 7. Entregas

**Entrega 1 — La plantilla y el membrete.** Modelo, API, el módulo que arma
cabecera y pie, numeración de páginas y los cuatro documentos saliendo con
membrete. Sin pantalla todavía.

**Entrega 2 — La pantalla con previsualización.** El formulario, la carga de
imágenes y el PDF de ejemplo al lado.

**Entrega 3 — El desprendible de un trabajador.** La firma en la nómina se
adelantó en la entrega 1, así que esta entrega es lo que faltaba de verdad: el
documento de **una** persona, que es el que se le entrega.

**Entrega 4 — Las dos descargas del periodo.** La nómina entera y los
desprendibles en un ZIP, en la pantalla donde se está mirando el periodo. No
estaba en el plan: salió de usar lo de la entrega 3 y ver que repartir treinta
desprendibles a golpe de clic no es repartirlos.

---

## 8. Riesgos

**Un logo pesado o roto rompe el PDF.** Se valida en el servidor que la imagen
abra de verdad, su tamaño y sus dimensiones, y si falla al dibujarse el
documento sale **sin logo** en vez de no salir. Un reporte que no se descarga
es peor que uno sin logo.

**La firma escaneada parece más de lo que es.** No tiene validez de firma
digital. La pantalla lo dice con todas las letras, y el documento no afirma
estar firmado electrónicamente.

**Quien suba la firma puede firmar por otro.** Por eso solo el Administrador, y
por eso queda en la bitácora.

**El PDF de ejemplo.** No lleva datos de nadie: la nómina de la muestra es
inventada y el documento lo dice en su cabecera. Así el archivo se puede
reenviar «para que lo veas» sin que viaje el sueldo de un trabajador.

---

## 9. Estado

- [x] **Entrega 1 — La plantilla y el membrete.** Hecha. Modelo, API, el módulo
      que arma cabecera, pie y firma, la numeración de páginas y los cuatro
      documentos saliendo con membrete.
- [x] **Entrega 2 — La pantalla con previsualización.** Hecha. El formulario,
      la carga de imágenes y el PDF de muestra al lado, en
      `/<empresa>/membrete`.
- [x] **Entrega 3 — El desprendible de un trabajador.** Hecha. El documento
      de una persona, con sus partidas, su neto y la firma; el botón en la
      pantalla del periodo. Y el arreglo del logo, que no se dibujaba.
- [x] **Entrega 4 — Las dos descargas del periodo.** Hecha. La nómina entera
      en PDF y los desprendibles en ZIP, con tope y sin pisarse los nombres.

**Fase cerrada.** Backend: 902 pruebas. Frontend: 263.

---

## 10. Cómo quedó la entrega 1

| Qué | Dónde |
|---|---|
| El modelo `Letterhead` | `reports/models.py` |
| Cómo se dibuja | `reports/letterhead.py` |
| Dónde se engancha | `reports/exports.py` · `to_pdf` y `to_letter_pdf` |
| API | `api/letterhead.py` · `GET/PATCH/POST/DELETE /api/t/<empresa>/letterhead/` |

**La firma salió del plan un poco distinta, y a mejor.** Iba a exigir la imagen
escaneada; al escribir las pruebas se vio que así el formulario era una trampa
—no dejaba subir la firma antes de teclear el nombre— y que en obra lo normal
es **imprimir y firmar a mano**. Ahora basta con cualquiera de las dos cosas:
con nombre sale el renglón con el nombre debajo, con imagen sale la imagen, y
con las dos, las dos.

**La numeración de páginas** entró con esta entrega porque hacía falta: una
hoja suelta de un documento impreso no decía de dónde venía ni cuántas
faltaban. Ahora el pie lleva «06/12/2026 · 2 de 3» y, si la empresa escribió un
texto de pie, lo lleva a la izquierda.

**Un defecto que cazaron las pruebas:** la vista aceptaba solo `multipart`, así
que guardar los datos en JSON devolvía 415. Lo habría encontrado la pantalla de
la entrega 2, pero más tarde y peor.

**Lo que no puede pasar:** que el membrete impida la descarga. Si el logo está
roto o el archivo ya no está en disco, se registra el aviso y el documento sale
**sin logo**. Hay una prueba que lo vigila con un archivo que no es una imagen.

---

## 11. Cómo quedó la entrega 2

**La pantalla** está en `/<empresa>/membrete`, solo para el Administrador: el
formulario a la izquierda y el PDF a la derecha, en un marco. El documento es
el de verdad; lo que es mentira son los datos.

| Qué | Dónde |
|---|---|
| La nómina inventada de la muestra | `reports/sample.py` |
| El endpoint | `api/letterhead.py` · `GET /api/t/<empresa>/letterhead/preview/` |
| La pantalla | `frontend/src/app/features/reports/letterhead-page.ts` |

**La muestra se inventa entera**, no sale de la base: no hace falta tener
nóminas hechas para configurar el membrete, y en pesos enseña gente con cédula
y en dólares gente con SSN enmascarado, para que se vea cómo queda cada
formato. Lleva la firma a propósito, porque es lo que más se quiere ver.

**La pantalla dice dos cosas que el usuario necesita saber** y que no se
deducen mirando: que la firma sale **solo en la nómina**, y que es una firma
escaneada y **no tiene la validez de una firma digital**.

**El color llega en minúsculas.** El selector de color del navegador compara
el texto tal cual: con `#2F6FB0` se queda en negro y parece que no guardó.

**Cada muestra es un archivo en memoria**, y se suelta al pedir la siguiente.
Sin eso, configurar el membrete diez minutos deja diez PDF colgando del
navegador.


---

## 12. Cómo quedó la entrega 3

**La entrega 3 del plan ya estaba hecha.** La firma en la nómina, con su nombre,
su cargo y el interruptor para apagarla, entró con la entrega 1: el módulo del
membrete la trajo entera y `payroll_table` ya salía firmada. Lo que faltaba no
era la firma: era **el documento**.

El reporte de nómina es una tabla con todos. Sirve para la oficina, para el
banco y para el archivo, pero **no se le puede entregar a nadie**, porque lleva
el sueldo de todo el mundo. La frase con la que abre esta fase —«lo que se le
entrega a un trabajador»— no tenía todavía un documento que la cumpliera.

| Qué | Dónde |
|---|---|
| El documento | `reports/payslip.py` |
| El endpoint | `api/reports.py` · `GET /api/t/<empresa>/reports/payslip/<línea>/` |
| El botón | `frontend/.../payroll/period-detail.html`, uno por trabajador |

**Va por línea de nómina**, que ya es la pareja de periodo y trabajador, y el
filtro de empresa la alcanza igual: el número se adivina en un segundo, y lo
que impide ver el desprendible de otra empresa es el filtro, no que la URL sea
difícil. Lo bajan el Administrador y RRHH —que es quien los reparte—, nunca el
Supervisor, y cada descarga queda en la bitácora con el nombre de quien cobra.

**Lo que la empresa paga por encima del salario va aparte, debajo del neto**, y
con una línea que dice que no se descuenta de lo que se paga. Mezclar los
aportes y las provisiones con las deducciones hace que alguien lea su
desprendible y crea que le descontaron el triple: es la pregunta que después
llega por teléfono.

**También con el periodo abierto.** El documento dice si lo está, y antes de
cerrar es justo cuando se revisa que las cifras cuadren.

**Se lee de lo guardado, no se recalcula**, igual que la pantalla: un
desprendible impreso en diciembre tiene que seguir explicándose igual el año
que viene, aunque el cálculo haya cambiado.

**El defecto que destapó mirar el documento:** el logo **nunca se dibujaba**.
`Image` quiere una ruta o un archivo y se le estaba pasando el `ImageReader`;
reventaba, el `except` que protege la descarga se lo tragaba y el PDF salía sin
logo. Lo mismo la firma escaneada. La prueba que había comprobaba que el
documento «se generaba», y se generaba: por eso no saltó. Ahora se comprueba
que la imagen **está dentro** del PDF, y que con un logo roto no está. Dos
lecciones: generar un PDF no es lo mismo que mirarlo, y una prueba que afirma
«no se rompió» no afirma casi nada.

**Y la firma se partía en dos páginas**: la raya en una hoja y el cargo en la
siguiente. Va de una pieza, y el desprendible se apretó para que una quincena
normal —diez partidas, aportes y provisiones— quepa en una sola hoja.

Backend: 893 pruebas. Frontend: 261.

---

## 13. Las dos descargas del periodo

En la pantalla del periodo hay ahora **dos botones**, porque son dos
necesidades distintas y casi siempre hace falta la primera:

| Botón | Qué baja | Cuándo |
|---|---|---|
| **Nómina (PDF)** | La tabla de siempre: quién, cuánto y el total | Casi siempre. Es lo que se archiva, se imprime y se le pasa al banco |
| **Desprendibles (.zip)** | Un PDF por trabajador, cada uno en su archivo | Cuando hay que repartirlos |

El reporte de nómina ya existía, pero vivía solo en la pantalla de Reportes, y
había que ir allí y volver a elegir el periodo que se estaba mirando. En Excel
sigue estando donde estaba.

**Un ZIP y no un PDF con las treinta hojas.** Un documento único se imprimiría
de una vez, sí, pero volvería a ser el archivo que el desprendible viene a
evitar: uno que lleva el sueldo de todos y que no se le puede reenviar a nadie.
Separados, a cada quien se le manda el suyo. Y el pie seguiría contando las
páginas del documento entero: el desprendible de Ana saldría con «7 de 30», que
ni es cierto para su hoja ni es asunto suyo cuántos son.

**Hay un tope** (`MAX_DESPRENDIBLES`, 200). Cada PDF vuelve a llevar el logo
dentro: quinientos no son una descarga, son una petición que se cae a la mitad.
Y una sola entrada en la bitácora por el lote, no treinta: la bitácora se lee.

**Dos trabajadores que se llaman igual** darían el mismo nombre de archivo y
uno se comería al otro dentro del ZIP sin avisar. Hay una prueba que lo vigila.

**Un defecto de la entrega 3 que salió aquí:** el botón de la fila se llama
«Desprendible» y el de la cabecera «Desprendibles (.zip)». El ayudante de las
pruebas busca por `includes`, así que la prueba del desprendible individual
estaba pulsando el del lote. Peor que el fallo fue cómo se manifestó: la
petición quedaba sin atender, el `afterEach` reventaba y, como el TestBed se
comparte entre archivos, caían en cascada pruebas de módulos que no tenían nada
que ver. Si un día vuelven a fallar treinta pruebas de golpe en sitios
distintos, el culpable es una sola que dejó algo a medias.

Backend: 902 pruebas. Frontend: 263.


---

## 14. Cierre de la fase

Un desprendible de nómina salía con el nombre de la empresa en texto y nada
más. Ahora sale con su logo, sus datos, su color y su firma; hay una pantalla
para configurarlo que enseña el PDF de verdad al lado; y existe el documento
que no existía: el de **una** persona, que es el que se le entrega a un
trabajador o a un banco.

**Las dos decisiones del dueño del proyecto se mantuvieron** tal como se
escribieron: la firma va solo en la nómina, y hay una sola plantilla por
empresa. Nada de lo que se dejó fuera a propósito —el editor de plantillas, las
plantillas por obra, llamar firma digital a una firma escaneada— se coló por la
puerta de atrás.

**Lo que la fase enseñó, y no estaba en el plan:**

1. **La entrega 3 del plan ya estaba hecha** cuando llegó su turno: la firma se
   había adelantado en la entrega 1. Lo que faltaba no era la firma, era el
   documento. Partir una fase en entregas antes de empezarla acierta en el
   orden, no siempre en el contenido.

2. **El logo no se dibujó nunca** hasta que alguien miró un PDF. `Image` recibía
   el `ImageReader`, reventaba, y el `except` que protege la descarga se lo
   tragaba. Había una prueba y pasaba: comprobaba que el documento «se
   generaba», y se generaba. **Generar un PDF no es mirarlo**, y una prueba que
   solo afirma «no se rompió» no afirma casi nada.

3. **La vista previa de la entrega 2 no habría encontrado el fallo**, aunque se
   hizo precisamente para mirar el documento: enseña el PDF dentro de un marco,
   y un membrete sin logo se ve como un membrete al que todavía no le han
   subido el logo.

**Lo que queda fuera y se sabe:** el desprendible no se le manda solo al
trabajador por correo ni por WhatsApp —se baja y se reparte—, y no hay forma de
que un trabajador consulte el suyo, porque en este sistema el trabajador no
tiene usuario: marca con QR. Las dos cosas son fases, no remiendos.
