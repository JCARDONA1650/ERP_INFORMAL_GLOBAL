# Guía de QA — revisión del flujo funcional

**Sexta vuelta.** Lo nuevo es la **Fase 10: el membrete de la empresa y el
desprendible de nómina**. No ha pasado por QA ni una vez.

Hasta ahora, un desprendible salía con el nombre de la empresa en texto y nada
más. Ahora la empresa carga su logo, sus datos, su color y su firma, y eso sale
en los documentos que se descargan. Y existe un documento que antes no existía:
**el desprendible de una sola persona**, que es el que se le entrega a un
trabajador o se le lleva a un banco.

**Por qué esta vuelta importa más que las anteriores.** Lo que se revisa aquí
son papeles que **salen de la empresa**: se imprimen, se entregan en mano y se
mandan a un banco. Un error en una pantalla se corrige y nadie se entera; un
error en un desprendible ya repartido, no.

Y hay un precedente de esta misma fase que conviene tener presente: **el logo
no se dibujó nunca** durante dos entregas. Había una prueba automática y estaba
en verde, porque comprobaba que el documento «se generaba» —y se generaba, sin
logo—. Lo encontró alguien abriendo un PDF y mirándolo. **Esta vuelta va de
abrir los PDF y mirarlos**, no de ver que el botón descarga algo.

Esta guía sirve para cuatro cosas:

1. **Comprobar los arreglos de tu vuelta anterior** (sección 2). Es lo primero.
2. **Revisar el membrete** (secciones 3 y 4): la pantalla y el documento.
3. **Revisar el desprendible y las descargas del periodo** (secciones 5 a 7).
4. **Repasar lo de antes** (sección 8), por si algo se rompió por el camino.

**Para quien revisa:** esto se recorre **desde el navegador**, sin tocar el
código ni la consola. No necesitas el repositorio. Tu trabajo es **usar la
aplicación como la usaría una persona** y anotar lo que no cuadre.

**Reglas:**

1. **No arregles nada.** Anota y sigue.
2. **Abre los PDF y míralos.** Que el botón descargue no es que el documento
   esté bien. Esta vuelta el documento *es* el producto.
3. **No inventes cifras esperadas.** Donde esta guía dice un número,
   compáralo; donde no, juzga si lo que ves es coherente y explicable.
4. **Antes de reportar un fallo, lee la sección 9** («Lo que ya sabemos que no
   hace»). Lo que está ahí es una decisión, no un error.
5. Usa el **formato de reporte de la sección 10**.
6. **Haz también los pasos que modifican datos.** Es una máquina local: se
   puede romper y se vuelve a crear con un comando.

---

## 1. Antes de empezar

El dueño del proyecto deja esto corriendo:

```bash
docker compose up -d
docker compose restart web          # ← no te lo saltes, lee el aviso de abajo
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --reset
cd frontend && npm start
```

Abre **http://localhost:4300**. Tiene que cargar el ingreso con el nombre
**ERP INFORMAL GLOBAL**.

- **El puerto 4300 es la aplicación.** El **9010** es el servidor: ahí solo
  verás una página mínima de Django. No sirve para esta revisión.
- **Vacía la caché o usa una ventana nueva** (Ctrl+Shift+R). Hay pantallas
  nuevas y una entrada nueva en el menú.
- El `--reset` **borra y vuelve a crear** las dos empresas de demostración. Sin
  él, las cifras de esta guía no cuadrarán.

> ### ⚠️ Si el membrete da «No se pudo generar la muestra»
>
> Eso **no es un fallo del membrete**: es que el servidor se quedó con una
> versión vieja del código en memoria. Pasó durante el desarrollo y cuesta una
> hora de confusión, porque la pantalla se ve bien y solo fallan las llamadas.
>
> **La señal:** en F12 → Red, las llamadas a `/letterhead/` responden **404**.
>
> **El arreglo:** `docker compose restart web`, espera diez segundos y recarga.
>
> Si después de reiniciar sigue dando 404, **eso sí es un fallo**: repórtalo.

**Una advertencia sobre las fechas.** Los documentos llevan al pie la fecha en
que se generan. Esa fecha es **la de hoy**, no la del periodo: no es un error
que un desprendible de la quincena de diciembre diga al pie la fecha en que lo
descargaste.

---

## 2. Lo que se arregló de tu vuelta anterior

Esto primero: es lo que reportaste.

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 0.1 | **Compras** → FE-2041 → «Ver» el adjunto | **Se abre el archivo.** Antes daba 404: el enlace no llevaba ni la empresa ni la sesión |
| 0.2 | **Nómina** → periodo de diciembre de Andinas → intenta cerrarlo | Si hay alguien bajo el mínimo, responde con **los nombres** y el diálogo **obliga a marcar** que lo revisaste. No se puede cerrar sin marcarlo |
| 0.3 | **Parámetros legales** de Colombia | **SMMLV 1.750.905** y **auxilio 249.095**, con la advertencia de que hay que confirmarlo con el contador |
| 0.4 | **Equipos** → el horómetro de la Retroexcavadora | **«4.180 h»**, con punto de miles. Y los porcentajes con **coma** |
| 0.5 | **Proveedores** de AmbuGroup → crea `59-1234567` y luego `591234567` | El segundo **no entra**: en Estados Unidos el guion es ortografía, no un dígito de verificación |
| 0.6 | **Equipos** → Historia → anota dos lecturas menores seguidas | El aviso cita **la lectura anterior de verdad**, no una vieja |
| 0.7 | **Proveedores** → escribe un NIT con letras y guarda | El mensaje **dice qué se espera y pone un ejemplo**; ya no es «No se pudo completar la operación» |
| 0.8 | AmbuGroup en inglés → recorre Compras, Equipos y Dotación | No quedan cadenas en español sueltas |

---

## 3. El módulo · La pantalla del membrete

Entra como **`co.admin`** (Construcciones Andinas). En el menú lateral hay una
entrada nueva: **Membrete**. La dirección es `/construandinas/membrete`.

> **La idea:** no es un editor de plantillas. No se mueven cajas ni se eligen
> tipografías: se cargan unos datos y el membrete se arma solo. Hay **una
> plantilla por empresa**, y a la derecha se enseña **el PDF de verdad**, no
> una imitación en HTML.

### 3.1 Quién entra

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.1 | Como `co.admin`, abre **Membrete** | Entra. El formulario a la izquierda, el documento a la derecha |
| 1.2 | Entra como **`co.rrhh`** y mira el menú | **No aparece «Membrete».** RRHH descarga documentos; no decide cómo se ven |
| 1.3 | Con `co.rrhh`, escribe a mano `/construandinas/membrete` | **No entra.** Si entra y deja cambiar algo, es **GRAVE** |
| 1.4 | Lo mismo con **`co.sup1`** | Tampoco |

### 3.2 La vista previa

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.1 | Abre Membrete y espera | A la derecha aparece **un PDF**, no una imagen ni una maqueta. Dice «Así queda» |
| 2.2 | Lee el documento de la muestra | Los nombres **son inventados** y lo dice en la cabecera: «DOCUMENTO DE MUESTRA» |
| 2.3 | Busca en la muestra a alguien de la empresa de verdad | **No está nadie.** Si ves a Carlos Mejía o a Paula Guzmán ahí, es **GRAVE**: la muestra no puede llevar sueldos reales |
| 2.4 | Pulsa **«Actualizar la muestra»** | Se vuelve a generar. No da error |
| 2.5 | Pulsa «Actualizar la muestra» **cinco veces seguidas** | Sigue funcionando. (Si a la segunda da «No se pudo completar la operación», lee el aviso de la sección 1 **antes** de reportarlo) |
| 2.6 | Baja la muestra **con el botón de descarga del propio visor** y ábrela aparte | Es un PDF legible, de una página, a tamaño real. (La pantalla no tiene botón propio de descarga: se usa el del visor) |

### 3.3 El logo

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | Sube un **PNG o JPG** como logo | Dice que está subiendo y, al terminar, **la vista previa se rehace con el logo dentro** |
| 3.2 | Mira el logo en el PDF, no solo en la pantalla | **Está ahí, y se ve.** Este es el punto importante de la vuelta: durante dos entregas el logo no se dibujaba y nadie se enteró |
| 3.3 | Súbelo **muy ancho** (por ejemplo 2000 × 200) | Cabe en la cabecera sin deformarse ni empujar la tabla a la página siguiente |
| 3.4 | Súbelo **muy alto** (200 × 2000) | Lo mismo: se encoge, no rompe la cabecera |
| 3.5 | Sube un archivo que **no sea imagen** (un `.txt` renombrado a `.png`) | **No entra**, y el mensaje lo dice con palabras («Eso no es una imagen que se pueda leer») |
| 3.6 | Sube una imagen de **más de 2 MB** | **No entra**, y el mensaje dice el máximo |
| 3.7 | Sube una imagen de **más de 3000 px** de lado | **No entra**, y el mensaje dice las medidas |
| 3.8 | **Cambia** el logo por otro | La vista previa enseña **el nuevo**, no el de antes |
| 3.9 | **Quita** el logo | Desaparece de la muestra y el documento sigue saliendo, solo que sin logo |

### 3.4 La firma

> **La firma sale solo en la nómina.** En un informe de costos o en un reporte
> de asistencia no pinta nada. Y es una **firma escaneada**: no tiene la
> validez de una firma digital, y la pantalla tiene que decirlo.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 4.1 | Lee la pantalla alrededor de la firma | Dice **dos cosas**: que sale **solo en la nómina**, y que es una firma escaneada **sin la validez de una firma digital**. Si no lo dice, es **MEDIO** |
| 4.2 | Escribe solo **«Quién firma»** y guarda, sin subir imagen | Entra. En el PDF sale **la raya** con el nombre debajo: es el sitio donde se firma a mano |
| 4.3 | Sube la imagen de la firma **sin haber escrito el nombre** | **Deja hacerlo.** Exigir el nombre primero convierte el formulario en una trampa |
| 4.4 | Pon nombre, cargo e imagen | Los tres salen en el documento |
| 4.5 | Quita la marca de **«Firmar los desprendibles de nómina»** y guarda | La firma **desaparece del documento** pero **no se borra** del formulario: al volver a marcarla, vuelve con su nombre y su cargo |
| 4.6 | Mira **dónde** cae la firma en el PDF | En la **última** página, y **entera**: la raya, el nombre y el cargo juntos. Si el cargo se va solo a una hoja siguiente, es **MEDIO** |

### 3.5 Los datos y el color

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | Mira las **líneas de la cabecera** sin tocar nada | Vienen propuestas con los datos de la empresa: **NIT 900.000.000-0**, Bogotá D.C., el correo |
| 5.2 | Escribe tus propias líneas y guarda | Salen las tuyas en el documento |
| 5.3 | Bórralas del todo y guarda | **Vuelven las de la empresa**: no se queda una cabecera sin datos |
| 5.4 | Cambia el **color de acento** a uno bien distinto (un rojo, por ejemplo) y guarda | Cambian **la raya de la cabecera** y el **fondo de los encabezados** de la tabla. El fondo es una versión muy aguada: el texto negro se tiene que seguir leyendo |
| 5.5 | Vuelve a abrir la pantalla | **El selector de color enseña el color que guardaste**, no negro. Si aparece negro y parece que no guardó, repórtalo |
| 5.6 | Escribe un color inválido (`rojo`, `#12345`) | **No entra**, y el mensaje dice el formato con un ejemplo |
| 5.7 | Escribe un **texto de pie** y guarda | Sale abajo a la izquierda en el documento |
| 5.8 | Mira el **pie** de cualquier PDF | Lleva la fecha y **«1 de 1»** (o «2 de 3»). En un papel impreso, una hoja suelta sin eso no dice de dónde viene |

### 3.6 La otra empresa

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 6.1 | Entra como **`us.admin`** (AmbuGroup) → Membrete | Tiene **su propio membrete**, vacío o distinto. Si ves el logo de Andinas, es **GRAVE** |
| 6.2 | Configura el de AmbuGroup con otro logo y otro color | Cambia solo el suyo |
| 6.3 | Vuelve a Andinas y mira su muestra | **No cambió.** Una plantilla por empresa, y no se tocan entre ellas |
| 6.4 | Mira la muestra de **AmbuGroup** | La gente de la muestra lleva **SSN enmascarado** (`***-**-4821`); la de Andinas, **cédula**. Cada país con su formato |

---

## 4. El membrete en los documentos de siempre

El membrete no es solo para la nómina: sale en todo lo que se descarga. Entra
como **`co.admin`** con el membrete ya configurado.

| # | Dónde | Qué comprobar |
|---|---|---|
| 7.1 | **Reportes** → Nómina por periodo → PDF | Cabecera con logo y datos, pie con fecha y numeración, **y la firma al final** |
| 7.2 | Reportes → **Asistencia** → PDF | Cabecera y pie **sí**; **firma no**. Una firma en un reporte de asistencia sobra |
| 7.3 | Reportes → **Finanzas** → PDF | Lo mismo: con membrete, sin firma |
| 7.4 | Reportes → **Certificación laboral** de un trabajador | Con membrete. **Sin** la firma escaneada: lleva su propia raya de «Firma autorizada» |
| 7.5 | Cualquiera de ellos en **Excel** | El Excel **no lleva membrete**: es una hoja de cálculo, no un documento |
| 7.6 | Quita el logo y la firma del membrete y repite 7.1 | Los documentos **siguen saliendo**, solo que sin logo. Nadie se queda sin descargar por no haber subido una imagen |

---

## 5. El módulo · El desprendible de un trabajador

Entra como **`co.admin`** → **Nómina** → el periodo **1 al 15 de diciembre**
(Colombia nómina legal, cerrado, 8 trabajadores).

> **La idea:** el reporte de nómina es una tabla con todos. Sirve para la
> oficina y para el archivo, pero **no se le puede entregar a nadie**, porque
> lleva el sueldo de todo el mundo. El desprendible es la hoja de **una**
> persona.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 8.1 | Mira la tabla de trabajadores | Cada fila tiene un botón **«Desprendible»** |
| 8.2 | Pulsa el de **Carlos Mejía** y abre el PDF | Sale **Carlos Mejía**, su documento y su neto (**1.090.665**) |
| 8.3 | Busca en ese PDF a cualquier otro trabajador | **No está ninguno.** Si aparece alguien más, es **GRAVE**: es justo lo que este documento viene a evitar |
| 8.4 | Mira el nombre del archivo descargado | Se reconoce de quién es. Treinta archivos llamados `desprendible.pdf` no sirven de nada |
| 8.5 | Baja el de **Ricardo Salas** (neto 11.484.187) | Es el suyo, con sus cifras |
| 8.6 | Baja tres seguidos sin esperar | No se mezclan ni se queda colgado |

### 5.1 Qué dice el documento

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 9.1 | La cabecera | El membrete de la empresa y el título **«Desprendible de nómina»** con el nombre de quien cobra |
| 9.2 | La ficha de datos | Documento, cargo, periodo, proyecto, modo de liquidación y estado |
| 9.3 | Las partidas | Agrupadas: primero **Devengado**, luego **Deducciones**, con cantidad, tarifa e importe |
| 9.4 | Debajo de un concepto porcentual | Sale el porcentaje: **«4 % del IBC»**. Es lo que convierte una cifra en una explicación |
| 9.5 | El **neto a pagar** | Destacado, al final de sus partidas, y **coincide con el de la pantalla** |
| 9.6 | Las cifras en pesos | **Sin centavos**: «1.090.665», no «1.090.665,00». El peso no se parte |
| 9.7 | La firma | En la última página, entera |
| 9.8 | El pie | Fecha y numeración de páginas |

### 5.2 Lo que la empresa paga por encima — **míralo con cuidado**

> Los aportes de la empresa y las provisiones **no se le descuentan al
> trabajador**: son costo de la empresa. Si el documento da a entender lo
> contrario, alguien va a leer su desprendible y creer que le descontaron el
> triple de lo que le descontaron.

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 10.1 | Busca «Salud (empresa)» y «Provisión de prima» | Están **en un bloque aparte, debajo del neto**, no mezclados con las deducciones |
| 10.2 | Lee el encabezado de ese bloque | Dice **«Lo que la empresa paga por encima del salario»** |
| 10.3 | Lee la línea pequeña debajo | Dice que **no se descuenta** de lo que se le paga |
| 10.4 | Haz la cuenta: devengado − deducciones | Tiene que dar el **neto**. Si para que cuadre hay que restar también los aportes, es **GRAVE** |
| 10.5 | Enséñaselo a alguien que no conozca la aplicación y pregúntale **cuánto cobra esa persona** | Tiene que decir el neto sin dudar. Si duda, es **MEDIO** y quiero saber qué le confundió |

### 5.3 El ajuste

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 11.1 | **Nómina** → periodo **informal de noviembre** (abierto, 4 líneas) → «Ajustar» en alguien: `50000` y motivo «Reconocimiento por trabajo en altura» | Se guarda |
| 11.2 | Baja su desprendible | Sale una línea **«Ajuste 50.000»** y, **debajo del total**, el **motivo** |
| 11.3 | Baja el desprendible de alguien **sin ajuste** | **No se menciona el ajuste** en ninguna parte |
| 11.4 | Pon un ajuste **negativo** (`-30000`) con su motivo | Sale con el signo, y el neto baja en consecuencia |

### 5.4 Los otros regímenes

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 12.1 | Desprendible del periodo **informal** (noviembre) | Lleva **Horas trabajadas** y **Días trabajados** en la ficha: ahí el pago sale de las horas |
| 12.2 | Desprendible del periodo **co_formal** (diciembre) | **No** lleva horas: en una nómina mensual, «Horas: 00:00» confunde y no informa |
| 12.3 | Desprendible del periodo de **prima** (julio a diciembre) | Sale, y se entiende qué se está liquidando |
| 12.4 | En **AmbuGroup** (`us.admin`), desprendible del periodo semanal | En **dólares y con centavos**, y con el membrete de AmbuGroup |

---

## 6. Las dos descargas del periodo

En la cabecera del periodo hay dos botones. Son dos necesidades distintas.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 13.1 | Pulsa **«Nómina (PDF)»** | Baja **la tabla con todos**: quién, cuánto y el total. Es lo que casi siempre hace falta |
| 13.2 | Ábrelo | Lleva membrete y firma, y los totales **cuadran con la pantalla** |
| 13.3 | Pulsa **«Desprendibles (.zip)»** | Baja un ZIP |
| 13.4 | Ábrelo | Hay **un PDF por trabajador** (8 en el periodo de diciembre), cada uno con su nombre en el archivo |
| 13.5 | Abre dos o tres de dentro | Cada uno lleva **solo a su dueño** |
| 13.6 | Entra en un periodo **sin líneas** (crea uno nuevo y no lo recalcules) | El botón del ZIP **no aparece**: no hay nada que repartir |
| 13.7 | Entra como **`co.rrhh`** y repite 13.1 y 13.3 | **Puede con las dos.** Es quien reparte los desprendibles |
| 13.8 | Entra como **`co.sup1`** | **No ve el periodo ni las descargas.** Si consigue bajar un desprendible, es **GRAVE** |

---

## 7. Permisos — lo que no se le puede escapar a nadie

Esta sección es la más importante. Todo lo de arriba son papeles con sueldos.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 14.1 | Como `co.sup1`, escribe `/construandinas/membrete` | No entra |
| 14.2 | Como `co.rrhh`, escribe `/construandinas/membrete` | No entra |
| 14.3 | Como `us.admin`, escribe `/construandinas/membrete` | **No entra**: es otra empresa |
| 14.4 | Como `co.rrhh`, baja un desprendible | **Sí puede** |
| 14.5 | Como `co.sup1`, intenta llegar a cualquier desprendible | **No puede** |
| 14.6 | Con sesión de `us.admin`, en F12 → Red, pide `/api/t/construandinas/letterhead/` | **403 o 404**, nunca el membrete de Andinas |
| 14.7 | **Cierra sesión** y pide la dirección de un desprendible que hayas visto antes | **No lo da.** Si lo da sin sesión, es **GRAVE** |

---

## 8. Repaso de lo de antes

Corto, por si algo se rompió al añadir el membrete. Documentos y nómina sobre
todo, que es lo que se tocó.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 15.1 | **Nómina** → recalcular el periodo de noviembre | Vuelve a calcular y la tabla cuadra |
| 15.2 | Cerrar un periodo y mirar **Finanzas** | Llega **un** gasto de nómina por obra: ni cero ni dos |
| 15.3 | Reabrir ese periodo | Desaparecen los gastos que creó el cierre |
| 15.4 | **Compras** → crear una compra | Deja **un** gasto enlazado en Finanzas |
| 15.5 | **Equipos**, **Dotación**, **Tablero** | Se abren y las cifras son coherentes |
| 15.6 | **Asistencia** → marcar con QR | Queda la jornada, con hora de Bogotá |
| 15.7 | Toda la aplicación de AmbuGroup **en inglés** | Incluido **Membrete** y el botón **«Payslip»** |
| 15.8 | **Panel** `/_admin` → crear empresa, suspender, reactivar | Como la vuelta pasada |

---

## 9. Lo que ya sabemos que no hace (no es un fallo)

### Del módulo nuevo

- **No es un editor de plantillas.** No se mueven cajas, no se eligen
  tipografías, no se cambia el orden. Se cargan unos datos y el membrete se
  arma solo. Un editor libre produce documentos rotos y soporte infinito.
- **Una sola plantilla por empresa.** Ni por obra, ni por tipo de documento.
  Decidido con el dueño del proyecto.
- **La firma es una firma escaneada**, no una firma digital con validez
  jurídica: no hay certificado ni estampado de tiempo. La pantalla lo dice con
  todas las letras y el documento no afirma estar firmado electrónicamente.
- **La firma sale solo en la nómina.** En asistencia, finanzas o la
  certificación laboral no sale, a propósito.
- **El cargo del trabajador sale como «—» en la demo.** Los trabajadores de
  demostración no tienen cargo cargado; el campo existe y funciona. Si lo
  rellenas en la ficha de un trabajador, sale.
- **Los avisos del cálculo no salen en el desprendible.** Están en la pantalla
  y en el reporte de nómina, que es donde los mira quien liquida. El
  desprendible dice lo que se pagó.
- **El desprendible se baja y se reparte a mano.** No se le manda solo al
  trabajador por correo ni por WhatsApp, y un trabajador no puede consultar el
  suyo: en este sistema el trabajador **no tiene usuario**, marca con QR. Las
  dos cosas son fases futuras, no remiendos.
- **Los desprendibles van en un ZIP, no en un PDF de treinta hojas.** Un
  documento único se imprimiría de una vez, pero volvería a ser un archivo con
  el sueldo de todos, que es lo que esto viene a evitar.
- **Hay un tope de 200 desprendibles por lote.** Cada PDF lleva el logo dentro;
  quinientos no son una descarga, son una petición que se cae a la mitad.
- **El Excel no lleva membrete.** Es una hoja de cálculo, no un documento.
- **El documento se lee de lo que quedó guardado, no se recalcula.** Un
  desprendible impreso en diciembre tiene que seguir explicándose igual el año
  que viene, aunque el cálculo haya cambiado.
- **Los textos de los documentos salen en español** también con la interfaz en
  inglés: los escribe el servidor. Pendiente y decidido.

### De antes

- **Los avisos del cálculo salen siempre en español**, también en la interfaz
  en inglés: los escribe el motor al liquidar y quedan guardados.
- **Los archivos de reporte se llaman `nomina_13.xlsx`** aunque la interfaz
  esté en inglés: el nombre lo arma el servidor.
- **Hay asistencia de días futuros** (14 y 15 de diciembre): la quincena de la
  demo va del 1 al 15.
- **No calcula retención en la fuente** ni el formulario 220.
- **No genera nómina electrónica de la DIAN ni archivos PILA.**
- **No calcula la indemnización** por despido sin justa causa: va como ajuste.
- Los **trabajadores por hora salen en el periodo de prestaciones con un aviso
  y sin cifra**: la prima se calcula sobre un salario mensual y ellos no lo
  tienen.
- Los **aportes durante una incapacidad** y los del **contrato de aprendizaje**
  no se modelan: la liquidación lo avisa.
- Las **vacaciones** se calculan en dinero, no en días hábiles.
- Los **precios de los planes están en cero** hasta que el negocio los cargue.
- Las **cifras legales colombianas de la demo son de demostración**, aunque
  ahora sean las de 2026 (SMMLV 1.750.905, auxilio 249.095). Ese mínimo viene
  del Decreto 1469 de 2025, estuvo suspendido, lo sostuvo el Decreto 0159 de
  2026 de forma transitoria y la nulidad sigue en trámite: **hay que
  confirmarlo con el contador antes de liquidar de verdad.**
- **El Super Admin puede operar dentro de una empresa**: es soporte, queda
  registrado y la pantalla lo advierte con una franja.
- Un periodo de **prestaciones no carga su costo a Finanzas**.
- **La app no calcula depreciación** ni decide si algo es deducible.
- **Las referencias legales de la ficha de equipos** (RUNT, SOAT, artículo 137,
  DR-405, MACRS) hay que confirmarlas con el contador.
- Los avisos de vencimiento **se imprimen en la consola** del contenedor en vez
  de enviarse por correo.
- **El Supervisor no puede crear una solicitud de compra.** Decidido y todavía
  no construido.

---

## 10. Cómo reportar

Un hallazgo por bloque, de más grave a menos.

```
### [GRAVE | MEDIO | MENOR] Título corto de una línea

**Dónde:** empresa / pantalla / dirección exacta
**Usuario:** con cuál habías entrado
**Pasos:**
1.
2.
**Qué esperaba:**
**Qué pasó:**
**¿Se repite?:** sí / no / a veces
```

**Si el fallo está en un PDF, adjunta el PDF.** Un documento mal hecho no se
describe bien con palabras, y es lo que se revisa esta vuelta.

| Gravedad | Cuándo |
|---|---|
| **GRAVE** | Paga mal, **deja ver el sueldo de alguien a quien no le corresponde**, deja ver datos de otra empresa, deja hacer algo que el rol no debería, o impide terminar un flujo |
| **MEDIO** | Funciona pero confunde, da un mensaje incomprensible u obliga a un rodeo |
| **MENOR** | Estética, redacción, alineación, un texto sin traducir |

Al final, **di qué dejaste creado** (logos subidos, ajustes, periodos,
empresas) para poder limpiarlo, y cierra con **una frase**: ¿se le puede
entregar uno de estos desprendibles a un trabajador tal como está, sí o no, y
por qué?

> **Lo más importante de esta vuelta son tres cosas.**
>
> **Una:** que **un desprendible no lleve a nadie más que a su dueño**. Es la
> razón de existir del documento.
>
> **Dos:** que **lo que la empresa paga por encima no se lea como un
> descuento**. Si alguien puede entender que le quitaron los aportes del
> sueldo, el documento está mal aunque las cifras estén bien.
>
> **Tres:** que **el logo y la firma salgan de verdad en el PDF**. Estuvieron
> dos entregas sin dibujarse, con la prueba automática en verde. Abre los
> documentos y míralos: ahí es donde esta vuelta gana o pierde.
