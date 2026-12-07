# Video 2 — Tutorial (10 minutos, sin sonido)

**Qué es:** un recorrido de **10 minutos** por ERP INFORMAL GLOBAL, de
principio a fin: los planes, la política de datos, el ingreso, qué puede hacer
cada rol, y el ciclo completo hasta generar la nómina y ver el tablero.
**Sin audio**: el sonido se añade después, con el guion de la sección 5.

**Para quién:** alguien que ya decidió que le interesa y quiere saber cómo se
usa. Es el video que se le manda a un cliente nuevo el día que entra.

---

## ⚠️ Lo que no se enseña, y es lo más importante de este documento

**El panel de plataforma (`/_admin`) no aparece en ningún fotograma.** Ni el
resumen, ni las empresas, ni los planes de ahí dentro, ni el usuario Super
Admin.

No es un olvido: es el modelo de negocio. Quien contrata **nos escribe**, y
somos nosotros quienes damos de alta la empresa, creamos los usuarios de cada
rol y dejamos configurada la vigencia del plan pagado. El cliente recibe su
aplicación **ya montada** y entra a trabajar.

Si en el video se viera cómo se crean empresas, estaríamos enseñando una
pantalla que el cliente nunca va a tener, y generando la pregunta «¿y eso dónde
está?». Los planes se enseñan desde **`/planes`**, que es público y es la
puerta pensada para esto.

Tampoco sale: ningún dato de cliente real, y ningún precio.

---

## 1. Antes de grabar

### La aplicación

```bash
cd C:\Users\JC\Desktop\ERP_INFORMAL_GLOBAL\ERP_INFORMAL-GLOBAL
docker compose up -d
docker compose restart web
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --reset
cd frontend && npm start
```

El `--reset` es obligatorio: el video enseña cifras concretas y sin él no
cuadran.

> **Si el membrete da «No se pudo generar la muestra»**, el servidor se quedó
> con código viejo: `docker compose restart web` y recarga. Pasa, y arruina la
> toma a mitad.

### Dos pasos de preparación que el video da por hechos

1. Entra como **`co.admin`**, ve a **Membrete** y **sube un logo**. El bloque
   10 y el 13 dependen de eso.
2. Comprueba que el periodo **1 al 15 de diciembre** (nómina legal colombiana)
   está **cerrado** y el de **noviembre** (informal) está **abierto**. Así sale
   del `--reset`. El video usa los dos: el abierto para enseñar cómo se
   liquida, el cerrado para enseñar cómo queda.

### El navegador y OBS

Lo mismo que en el Video 1: ventana maximizada, zoom 100 %, barra de marcadores
oculta, aplicación en español, notificaciones apagadas. OBS a **1920 × 1080**,
**30 fps**, **MP4**, **sin ninguna fuente de audio**, con **F9** y **F10** como
atajos.

Diez minutos es mucho tiempo sin que te interrumpan. Pon el móvil en silencio.

---

## 2. El prompt para tu Claude de escritorio

```
Vas a grabar un video tutorial de 10 minutos de una aplicación web que ya está
abierta en mi navegador, usando OBS Studio, que también está abierto.

REGLAS QUE NO SE ROMPEN:
1. NUNCA entres a la dirección /_admin ni a nada que diga "Plataforma" o
   "Super Admin". Si por error llegas ahí, detén la grabación con F10 y avísame:
   hay que empezar de nuevo. Esa pantalla no puede salir en el video.
2. No escribas ni toques nada fuera del navegador y de OBS.
3. El video es SOLO imagen. No hables, no actives micrófono, no pongas música.
4. Muévete despacio y con intención. Antes de hacer clic en algo, lleva el
   cursor hasta ahí y párate medio segundo: quien mira necesita ver dónde vas.
5. Respeta las esperas al segundo. Después se le monta una voz encima.
6. Cuando una pantalla tenga una tabla, bájala despacio hasta el final y vuelve
   arriba. Un salto brusco no deja leer nada.

ANTES DE EMPEZAR:
- Abre http://localhost:4300/planes en el navegador, ventana maximizada.
- Vuelve a poner el foco en el navegador.

PARA GRABAR:
- Pulsa F9 para empezar. Espera 2 segundos quieto antes de la primera acción.
- Al terminar el último plano, espera 2 segundos quieto y pulsa F10.

EL PLAN DE RODAJE está en la tabla de abajo. Cada fila dice en qué minuto
empieza, qué hacer y cuánto durar. Si una acción termina antes de su tiempo,
quédate quieto en esa pantalla hasta que toque la siguiente: NO adelantes.

[PEGA AQUÍ LA TABLA DE LA SECCIÓN 3]

Credenciales:
- Administrador: co.admin / Andinas.Demo-2026
- Recursos Humanos: co.rrhh / Andinas.Demo-2026
- Supervisor: co.sup1 / Andinas.Demo-2026

Cuando termines, dime dónde quedó el archivo y cuánto dura. Si se desvía más de
20 segundos de los 10 minutos, dímelo.
```

> **Si tu Claude de escritorio no puede controlar el ratón**, sigue tú la tabla
> de la sección 3 con un cronómetro. Está escrita para eso.

---

## 3. El plan de rodaje

**Duración total: 10:00.** El orden es el del guion y no se puede alterar: cada
bloque explica algo que el siguiente da por sabido.

| Desde | Hasta | Bloque | Qué hacer en pantalla |
|---|---|---|---|
| 0:00 | 0:45 | **Planes** | En `/planes`. Baja despacio por **Colombia**, enseñando los tres planes y sus topes. Sigue hasta **Estados Unidos**. Párate en las etiquetas «Factura en COP» y «Factura en USD». Termina en el bloque «Cómo se contrata» |
| 0:45 | 1:15 | **Política de datos** | Clic en **«Política de tratamiento de datos»** abajo. Baja despacio por los apartados: a quién aplica, qué datos se tratan, la foto de la marcación, los derechos |
| 1:15 | 1:45 | **Ingreso** | Clic en **«Volver al ingreso»**. Quédate en la pantalla de ingreso sin escribir 10 s. Después entra como **`co.admin`** |
| 1:45 | 2:05 | **Inicio** | El tablero de la empresa: trabajadores activos, nóminas abiertas, obras. Enseña también el **menú lateral entero**, bajando por él |
| 2:05 | 2:30 | **Trabajadores** | Abre la ficha de **Paula Guzmán**: salario, tipo de contrato, EPS, fondo de pensiones, fecha de ingreso |
| 2:30 | 3:00 | **Proyectos** y **QR de obra** | Proyectos: las obras con su contrato. Después **QR de obra** y deja el código a la vista 8 s |
| 3:00 | 3:25 | **Asistencia** | La tabla de jornadas: entrada, salida, horas netas, obra. Baja hasta el final y vuelve |
| 3:25 | 3:45 | **Novedades** | La lista de novedades de nómina. Abre el formulario de crear una y **no la guardes**: ciérralo |
| 3:45 | 4:05 | **Parámetros legales** | El salario mínimo, el auxilio, los porcentajes de seguridad social. Enseña que se pueden sobrescribir por empresa |
| 4:05 | 4:40 | **Membrete** | El formulario a la izquierda y el PDF a la derecha. Cambia el **color de acento**, pulsa **Guardar** y deja ver cómo **la muestra se rehace** con el color nuevo |
| 4:40 | 5:30 | **Nómina · el cálculo** | Nómina → abre el periodo de **noviembre (informal, abierto)**. Pulsa **«Recalcular desde asistencia»**. Cuando cargue, clic en **«Ver cálculo»** de una línea y deja ver las partidas |
| 5:30 | 6:10 | **Nómina · ajuste y cierre** | Clic en **«Ajustar»**: monto `50000`, motivo «Reconocimiento por trabajo en altura», guardar. Después **«Cerrar periodo»** y deja ver el diálogo de confirmación completo antes de confirmar |
| 6:10 | 7:05 | **Las descargas** | Ve al periodo **1 al 15 de diciembre** (cerrado). Pulsa **«Nómina (PDF)»** y ábrelo 10 s. Vuelve y pulsa **«Desprendible»** en la fila de **Carlos Mejía**; abre el PDF **a pantalla completa** 15 s. Vuelve y enseña **«Desprendibles (.zip)»** |
| 7:05 | 7:30 | **Finanzas** | El gasto de nómina que acaba de llegar del cierre, con el costo por obra |
| 7:30 | 8:05 | **Compras y lo demás** | **Compras** (una factura con su adjunto) → **Proveedores** → **Equipos** (la ficha de la Retroexcavadora con su vencimiento) → **Dotación**. Unos 9 s en cada una |
| 8:05 | 8:25 | **Tablero** | Desde Compras, el tablero: costo por obra, proveedores que más pesan, con factura contra con recibo |
| 8:25 | 8:55 | **Reportes, Usuarios, Mi plan** | **Reportes**: descarga la certificación laboral de alguien y ábrela 8 s. **Usuarios**: la lista con sus roles. **Mi plan**: los topes y lo usado |
| 8:55 | 9:25 | **Rol RRHH** | **Cierra sesión.** Entra como **`co.rrhh`**. Enseña el **menú lateral**: no están Compras, Proveedores, Finanzas, Usuarios ni Membrete. Entra a **Nómina** para enseñar que sí la tiene |
| 9:25 | 9:50 | **Rol Supervisor** | **Cierra sesión.** Entra como **`co.sup1`**. Enseña el menú: solo lo suyo. Entra a **Marcar por trabajador** y después a **Asistencia**, donde solo ve **su obra** |
| 9:50 | 10:00 | **Cierre** | Vuelve a `http://localhost:4300/planes`. Quieto en la pantalla |

### Dos avisos sobre el rodaje

**El bloque de 5:30 a 6:10 cambia datos.** Cierra un periodo de verdad. Está
bien: es una demostración y se rehace con `seed_demo --reset`. Pero si tienes
que repetir el video, **vuelve a correr el reset antes**, o el periodo ya
estará cerrado y el plano no se podrá repetir.

**Los dos periodos tienen papeles distintos.** El de noviembre (informal,
abierto) sirve para enseñar **cómo se liquida**: recalcular, ajustar, cerrar.
El de diciembre (nómina legal, cerrado, 8 trabajadores) sirve para enseñar
**cómo queda**: las partidas completas y los desprendibles. No los mezcles.

---

## 4. Comprobación antes de dar el video por bueno

- [ ] Dura entre **9:40 y 10:20**.
- [ ] **No tiene pista de audio.**
- [ ] **`/_admin` no aparece nunca**, ni siquiera un instante en la barra de
      direcciones. Esto es motivo de repetir el video entero.
- [ ] Los tres roles se ven con **su menú**, y se nota que son distintos.
- [ ] El desprendible del minuto 6 **lleva logo**.
- [ ] No aparece ningún precio.
- [ ] No se cuela ninguna notificación del sistema.

---

## 5. El guion — texto para el audio

**1.042 palabras · ritmo de lectura ~145 palabras por minuto · 10 minutos.**

Cada bloque está **medido para que quepa en su hueco** leyendo con calma, con
los silencios ya descontados. Los corchetes son indicaciones y **no se leen**.
Los silencios no son relleno: son los segundos en que la pantalla se lee sola,
y son los que hacen que el audio cuadre de principio a fin.

---

### [0:00 – 0:45] Los planes

> Esto es ERP INFORMAL GLOBAL: asistencia, nómina y control de costos para
> empresas de construcción.
>
> Antes de entrar puedes ver qué planes hay: esta página no pide usuario.
>
> Los planes van por país, porque el país decide la moneda y la ley. Colombia,
> en pesos. Estados Unidos, en dólares.
>
> Cada plan dice cuántas obras, cuánto personal y cuántas nóminas al mes
> incluye. Y qué sabe liquidar: desde horas por tarifa hasta la nómina legal
> colombiana completa.
>
> No verás precios: la tarifa se acuerda al contratar, y nosotros te damos de
> alta la empresa y los usuarios.

### [0:45 – 1:15] La política de datos

> Los datos. La aplicación guarda nombres, documentos, salarios y fotos de
> marcación, así que la política de tratamiento también es pública.
>
> **[silencio 4 s]**
>
> Dice qué se guarda, para qué, cuánto tiempo y qué derechos tiene cada
> persona. Enséñasela a tu gente antes de ponerles a marcar.

### [1:15 – 1:45] El ingreso y los tres roles

> Hay tres tipos de usuario. El **Administrador** lo ve todo: el dinero, las
> compras, los usuarios. **Recursos Humanos** lleva la gente y la nómina, pero
> no ve las finanzas. El **Supervisor** es el de la obra: marca asistencia y no
> ve un solo salario.
>
> **[silencio 5 s]**
>
> Empezamos por el Administrador.

### [1:45 – 2:05] Inicio

> Esta es la pantalla de inicio: trabajadores activos, nóminas abiertas, obras
> en marcha.
>
> A la izquierda, el menú. Lo que ves aquí depende de tu rol, y ahora lo
> comprobamos.

### [2:05 – 2:30] Trabajadores

> Trabajadores. Cada persona con su ficha: cómo se le paga, su documento, su
> cargo.
>
> **[silencio 3 s]**
>
> Y si liquidas nómina legal colombiana, su EPS, su fondo de pensiones y su
> fecha de ingreso. Eso es lo que la aplicación usa para calcular sola.

### [2:30 – 3:00] Proyectos y QR

> Las obras, cada una con su contrato y su gente. Y aquí está el corazón de la
> asistencia: el código QR de la obra. Se imprime, se pega en la entrada y el
> trabajador lo marca con el teléfono.
>
> **[silencio 5 s]**
>
> No necesita usuario ni contraseña.

### [3:00 – 3:25] Asistencia

> Esto es lo que queda: cada jornada con su entrada, su salida, las horas netas
> y la obra.
>
> Ya no es un cuaderno. Y como la hora la pone el servidor con el reloj de la
> empresa, no hay discusión.

### [3:25 – 3:45] Novedades

> Las novedades son lo que se sale de lo normal: una incapacidad, una licencia,
> unas vacaciones. Se registran aquí y la nómina las recoge sola. No hay que
> acordarse de restarlas a mano.

### [3:45 – 4:05] Parámetros legales

> Aquí están las cifras que manda la ley: salario mínimo, auxilio de transporte,
> porcentajes de seguridad social. Vienen cargadas y cada empresa puede
> sobrescribirlas. Cuando la ley cambia, se cambia aquí.

### [4:05 – 4:40] Membrete

> El membrete es la cara de tu empresa en los documentos: tu logo, tus datos, tu
> color y la firma de quien autoriza la nómina. A la derecha ves el documento de
> verdad, no un dibujo.
>
> **[silencio 3 s]**
>
> Cambio el color, guardo,
>
> **[silencio 4 s]**
>
> y la muestra se rehace.

### [4:40 – 5:30] La nómina: el cálculo

> Y llegamos a la nómina. Un periodo es un rango de fechas; este es una quincena
> de liquidación informal: horas por tarifa. Pulso recalcular desde asistencia y
> la aplicación convierte las marcaciones en dinero.
>
> **[silencio 6 s]**
>
> Y no es una caja negra: abro el cálculo de una persona y veo de dónde sale
> cada peso.
>
> **[silencio 5 s]**
>
> Si alguien pregunta por qué cobró eso, la respuesta está en pantalla.

### [5:30 – 6:10] Ajuste y cierre

> ¿Y si hay que pagar algo que no sale de las horas? Se ajusta. Pero el ajuste
> exige un motivo: no se mueve un peso sin decir por qué.
>
> **[silencio 5 s]**
>
> Y cuando está revisado, se cierra. Cerrar es firmar el papel que dice lo que
> se pagó, así que avisa antes.
>
> **[silencio 5 s]**
>
> Si alguien quedó bajo el mínimo, te lo dice con nombre y apellido.

### [6:10 – 7:05] Las descargas

> De un periodo cerrado salen dos cosas. Una, la nómina entera: la tabla con
> todos, quién cobra cuánto y el total. Es lo que va al archivo y al banco.
>
> **[silencio 6 s]**
>
> Y dos, el desprendible de cada trabajador: lleva solo lo suyo, con el logo, lo
> devengado, lo descontado, el neto y la firma.
>
> **[silencio 6 s]**
>
> Fíjate: lo que la empresa paga por encima del salario va aparte, y dice que no
> se le descuenta a él. Así nadie lee mal su propio desprendible. Y si tienes
> treinta trabajadores, hay un ZIP con todos.

### [7:05 – 7:30] Finanzas

> Al cerrar la nómina, su costo llega solo a Finanzas como gasto de la obra. No
> hay que pasarlo a mano. Y aquí ves lo que de verdad importa: cuánto lleva
> gastado cada obra y en qué.

### [7:30 – 8:05] Compras y lo demás

> La nómina no es lo único que cuesta. Compras registra las facturas de material
> con su proveedor, su obra y su soporte.
>
> **[silencio 4 s]**
>
> Proveedores. Equipos: tus máquinas, con su horómetro y los vencimientos, que
> te avisa antes de que pasen.
>
> **[silencio 6 s]**
>
> Y Dotación: qué se le entregó a cada trabajador.

### [8:05 – 8:25] El tablero

> Todo eso junto da este tablero: qué obra pesa más, qué proveedores se llevan
> más dinero, y cuánto de lo que compras tiene factura de verdad.

### [8:25 – 8:55] Reportes, usuarios y plan

> Todo se descarga en PDF o en Excel, incluida la certificación laboral de un
> trabajador.
>
> **[silencio 5 s]**
>
> Desde Usuarios creas las cuentas de tu equipo y les das su rol. Y en Mi plan
> ves qué tienes contratado y cuánto llevas usado.

### [8:55 – 9:25] El rol de Recursos Humanos

> Ahora salgo y entro como Recursos Humanos. El menú es otro.
>
> **[silencio 4 s]**
>
> No están Compras, ni Proveedores, ni Finanzas, ni Usuarios, ni el Membrete.
> Recursos Humanos lleva la gente y la nómina entera, pero no ve el dinero de la
> empresa.

### [9:25 – 9:50] El rol de Supervisor

> Y este es el Supervisor, el de la obra. Marca por un trabajador que no trae el
> teléfono y lleva los equipos de su obra.
>
> **[silencio 4 s]**
>
> Y solo ve su obra. Ni las demás, ni un salario.

### [9:50 – 10:00] Cierre

> Del QR en la obra al desprendible en la mano del trabajador. Escríbenos y te
> lo dejamos montado.

---

## 6. Cómo montar el audio con el video

1. Graba el audio **bloque a bloque**, no de una tirada. Son veinte bloques y
   cada uno tiene su segundo de entrada: así puedes colocarlos uno a uno y
   corregir solo el que se desvíe.
2. Alinea el **segundo 0** de la voz con el segundo 0 del video.
3. Coloca cada bloque en el segundo que dice su título.
4. Comprueba cinco puntos de control: **1:15** (el ingreso), **4:05** (el
   membrete), **5:30** (el ajuste), **6:10** (las descargas) y **8:55** (el
   cambio a RRHH). Si esos cinco cuadran, el resto cuadra.
5. Si un bloque te sale más largo que su hueco, **recórtalo del texto** antes
   que acelerar la voz. Un tutorial que corre no se entiende.

> **Si usas voz sintética**, genera un archivo por bloque y nómbralo con su
> tiempo (`00-45_planes.mp3`, `04-05_membrete.mp3`…). Montarlo después es
> cuestión de arrastrar, y si hay que rehacer un bloque no se toca el resto.
