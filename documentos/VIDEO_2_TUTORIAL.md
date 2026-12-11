# Video 2 — Tutorial (10 minutos, sin sonido)

Un recorrido de diez minutos por ERP INFORMAL GLOBAL, de principio a fin: los
planes, la política de datos, el ingreso, qué puede hacer cada rol y el ciclo
completo hasta la nómina y el tablero. Es el video que se le manda a un cliente
nuevo el día que entra. Se graba **sin audio**; la voz se monta después con el
texto del final.

**El panel de plataforma (`/_admin`) no aparece en ningún fotograma.** No es un
olvido: es el modelo de negocio. Quien contrata nos escribe, y somos nosotros
quienes damos de alta la empresa, creamos los usuarios y dejamos la vigencia
configurada. Si en el video se viera cómo se crean empresas, estaríamos
enseñando una pantalla que el cliente nunca va a tener. Los planes se enseñan
desde `/planes`, que es público y es la puerta pensada para eso.

---

## El prompt

Copia todo lo que hay dentro del recuadro y pásaselo a tu Claude de escritorio.

```
Vas a grabar un video tutorial de 10 minutos de una aplicación web, usando OBS
Studio. Haces todo tú: levantar la aplicación, preparar OBS, grabar y avisarme
dónde quedó el archivo.

REGLAS QUE NO SE ROMPEN
1. No entres NUNCA a la dirección /_admin ni a nada que diga "Plataforma" o
   "Super Admin". Si por error llegas ahí, para la grabación con F10 y
   avísame: hay que empezar de nuevo. Esa pantalla no puede salir en el video.
2. El video es SOLO imagen. Ninguna fuente de audio, ningún micrófono, ninguna
   música.
3. No aparece ningún precio en ningún momento.
4. Muévete despacio y con intención. Antes de cada clic, lleva el cursor hasta
   el sitio y párate medio segundo: quien mira necesita ver adónde vas.
5. Cuando una pantalla tenga una tabla, bájala despacio hasta el final y
   vuelve arriba. Un salto brusco no deja leer nada.
6. Respeta los tiempos. Si una acción termina antes de su hueco, quédate
   quieto en esa pantalla hasta que toque la siguiente: NO adelantes.

PASO 1 — LEVANTAR LA APLICACIÓN
Abre una terminal y ejecuta, en este orden:

  cd C:\Users\JC\Desktop\ERP_INFORMAL_GLOBAL\ERP_INFORMAL-GLOBAL
  docker compose up -d
  docker compose restart web
  docker compose exec web python manage.py migrate
  docker compose exec web python manage.py seed_demo --reset
  cd frontend
  npm start

El `restart web` y el `--reset` no son opcionales: sin el primero el servidor
puede quedarse con código viejo y el membrete falla a mitad de la toma; sin el
segundo las cifras que enseña el video no cuadran.

Espera a que http://localhost:4300 cargue. No sigas sin eso.

PASO 2 — PREPARAR LA APLICACIÓN PARA LA TOMA
- Entra como co.admin / Andinas.Demo-2026.
- Ve a Membrete y sube un logo (cualquier PNG). Dos bloques del video dependen
  de eso.
- Ve a Nómina y comprueba que hay dos periodos que vas a usar: el de
  NOVIEMBRE, liquidación informal, ABIERTO; y el del 1 AL 15 DE DICIEMBRE,
  nómina legal colombiana, CERRADO, con 8 trabajadores. Así salen del reset.
  El abierto sirve para enseñar cómo se liquida; el cerrado, cómo queda. No
  los mezcles.
- Cierra sesión y abre http://localhost:4300/planes.

PASO 3 — PREPARAR EL NAVEGADOR
- Ventana maximizada, zoom al 100 %, barra de marcadores oculta.
- Una sola pestaña abierta.
- Aplicación en español (el selector ES/EN, arriba a la derecha).
- Apaga las notificaciones del sistema y silencia el teléfono: son diez
  minutos seguidos sin que nada se cuele.

PASO 4 — ABRIR Y CONFIGURAR OBS STUDIO
- Abre OBS Studio.
- Crea una escena nueva y llámala "ERP tutorial".
- Añádele una fuente de tipo "Captura de ventana" (Window Capture) y elige la
  ventana del navegador donde está la aplicación. NO uses captura de pantalla
  completa: así no se cuela nada de lo que haya fuera de la aplicación.
- Ajusta la fuente para que ocupe el lienzo entero, sin bordes negros.
- En Ajustes → Vídeo: resolución base y de salida 1920 x 1080, 30 fps.
- En Ajustes → Salida: formato de grabación MP4, calidad alta.
- En Ajustes → Audio: desactiva TODAS las fuentes (escritorio y micrófono).
  El video tiene que quedar sin pista de audio.
- En Ajustes → Atajos: F9 para empezar a grabar, F10 para parar.
- Comprueba en la vista previa que se ve la aplicación entera y nítida.

PASO 5 — GRABAR
Vuelve el foco al navegador, en http://localhost:4300/planes.
Pulsa F9 y quédate 2 segundos quieto antes de la primera acción.
Después sigue esta tabla. El orden no se altera: cada bloque explica algo que
el siguiente da por sabido.

  0:00–0:45  Planes. Baja despacio por Colombia, enseñando los tres planes y
             sus topes. Sigue hasta Estados Unidos. Párate en las etiquetas
             "Factura en COP" y "Factura en USD". Termina en "Cómo se
             contrata".
  0:45–1:15  Clic en "Política de tratamiento de datos", abajo. Baja despacio
             por los apartados: a quién aplica, qué datos se tratan, la foto
             de la marcación, los derechos.
  1:15–1:45  Clic en "Volver al ingreso". Quédate en la pantalla de ingreso
             sin escribir 10 segundos. Después entra como co.admin.
  1:45–2:05  Inicio: el tablero de la empresa. Enseña también el menú lateral
             entero, bajando por él.
  2:05–2:30  Trabajadores. Abre la ficha de Paula Guzmán: salario, tipo de
             contrato, EPS, fondo de pensiones, fecha de ingreso.
  2:30–3:00  Proyectos: las obras con su contrato. Después QR de obra, y deja
             el código a la vista 8 segundos.
  3:00–3:25  Asistencia: la tabla de jornadas con entrada, salida, horas netas
             y obra. Baja hasta el final y vuelve.
  3:25–3:45  Novedades. Abre el formulario de crear una y NO la guardes:
             ciérralo.
  3:45–4:05  Parámetros legales: salario mínimo, auxilio, porcentajes de
             seguridad social. Enseña que se pueden sobrescribir por empresa.
  4:05–4:40  Membrete: el formulario a la izquierda y el PDF a la derecha.
             Cambia el color de acento, pulsa Guardar y deja ver cómo la
             muestra se rehace con el color nuevo.
  4:40–5:30  Nómina: abre el periodo de NOVIEMBRE (informal, abierto). Pulsa
             "Recalcular desde asistencia". Cuando cargue, clic en "Ver
             cálculo" de una línea y deja ver las partidas.
  5:30–6:10  En ese mismo periodo, clic en "Ajustar": monto 50000, motivo
             "Reconocimiento por trabajo en altura", guardar. Después "Cerrar
             periodo" y deja ver el diálogo de confirmación completo antes de
             confirmar.
  6:10–7:05  Ve al periodo del 1 AL 15 DE DICIEMBRE (cerrado). Pulsa "Nómina
             (PDF)" y ábrelo 10 segundos. Vuelve y pulsa "Desprendible" en la
             fila de Carlos Mejía; abre el PDF A PANTALLA COMPLETA 15
             segundos. Vuelve y enseña "Desprendibles (.zip)".
  7:05–7:30  Finanzas: el gasto de nómina que acaba de llegar del cierre, con
             el costo por obra.
  7:30–8:05  Compras (una factura con su adjunto), Proveedores, Equipos (la
             ficha de la Retroexcavadora con su vencimiento) y Dotación. Unos
             9 segundos en cada una.
  8:05–8:25  Desde Compras, el tablero: costo por obra, proveedores que más
             pesan, con factura contra con recibo.
  8:25–8:55  Reportes: descarga la certificación laboral de alguien y ábrela 8
             segundos. Usuarios: la lista con sus roles. Mi plan: los topes y
             lo usado.
  8:55–9:25  Cierra sesión. Entra como co.rrhh. Enseña el menú lateral: no
             están Compras, Proveedores, Finanzas, Usuarios ni Membrete. Entra
             a Nómina para enseñar que sí la tiene.
  9:25–9:50  Cierra sesión. Entra como co.sup1. Enseña el menú: solo lo suyo.
             Entra a "Marcar por trabajador" y después a Asistencia, donde
             solo ve su obra.
  9:50–10:00 Vuelve a http://localhost:4300/planes. Quieto en la pantalla.
             Dos segundos y F10.

Credenciales:
  Administrador     co.admin / Andinas.Demo-2026
  Recursos Humanos  co.rrhh  / Andinas.Demo-2026
  Supervisor        co.sup1  / Andinas.Demo-2026

Aviso: el bloque de 5:30 a 6:10 cierra un periodo de verdad. Está bien, es una
demostración. Pero si hay que repetir el video, vuelve a correr
`seed_demo --reset` antes, o ese periodo ya estará cerrado y el plano no se
podrá repetir.

PASO 6 — COMPROBAR ANTES DE DÁRMELO
- Dura entre 9:40 y 10:20.
- No tiene pista de audio.
- /_admin no aparece nunca, ni un instante en la barra de direcciones. Esto es
  motivo de repetir el video entero.
- Los tres roles se ven con su menú, y se nota que son distintos.
- El desprendible del minuto 6 lleva logo.
- No aparece ningún precio.
- No se cuela ninguna notificación del sistema.

Cuando termines, dime dónde quedó el archivo y cuánto dura. Si se desvía más
de 20 segundos de los 10 minutos, dímelo.
```

---

## Cómo montar el audio después

Graba la voz leyendo el texto del final **con el video delante**, de corrido.
Alinea el segundo cero de los dos y comprueba cinco puntos: el ingreso, el
membrete, el ajuste, las descargas y el cambio a Recursos Humanos. Si esos
cinco cuadran, el resto cuadra.

Si una parte te sale más larga que su hueco, **recórtala del texto** antes que
acelerar la voz: un tutorial que corre no se entiende. Y si algo se desvía más
de un par de segundos, vuelve a grabar esa parte en vez de mover el video.

---

## El texto para el audio

Unas 1.040 palabras. Leído con calma, a unas 145 palabras por minuto, y con
las pausas naturales donde hay punto y aparte, cabe en los diez minutos. La
imagen va por delante en varios momentos: donde el texto hace una pausa larga,
es porque la pantalla se lee sola.

---

Esto es ERP INFORMAL GLOBAL: asistencia, nómina y control de costos para
empresas de construcción.

Antes de entrar puedes ver qué planes hay: esta página no pide usuario. Los
planes van por país, porque el país decide la moneda y la ley. Colombia, en
pesos. Estados Unidos, en dólares. Cada plan dice cuántas obras, cuánto
personal y cuántas nóminas al mes incluye. Y qué sabe liquidar: desde horas por
tarifa hasta la nómina legal colombiana completa. No verás precios: la tarifa
se acuerda al contratar, y nosotros te damos de alta la empresa y los usuarios.

Los datos. La aplicación guarda nombres, documentos, salarios y fotos de
marcación, así que la política de tratamiento también es pública. Dice qué se
guarda, para qué, cuánto tiempo y qué derechos tiene cada persona. Enséñasela a
tu gente antes de ponerles a marcar.

Hay tres tipos de usuario. El Administrador lo ve todo: el dinero, las compras,
los usuarios. Recursos Humanos lleva la gente y la nómina, pero no ve las
finanzas. El Supervisor es el de la obra: marca asistencia y no ve un solo
salario. Empezamos por el Administrador.

Esta es la pantalla de inicio: trabajadores activos, nóminas abiertas, obras en
marcha. A la izquierda, el menú. Lo que ves aquí depende de tu rol, y ahora lo
comprobamos.

Trabajadores. Cada persona con su ficha: cómo se le paga, su documento, su
cargo. Y si liquidas nómina legal colombiana, su EPS, su fondo de pensiones y
su fecha de ingreso. Eso es lo que la aplicación usa para calcular sola.

Las obras, cada una con su contrato y su gente. Y aquí está el corazón de la
asistencia: el código QR de la obra. Se imprime, se pega en la entrada y el
trabajador lo marca con el teléfono. No necesita usuario ni contraseña.

Esto es lo que queda: cada jornada con su entrada, su salida, las horas netas y
la obra. Ya no es un cuaderno. Y como la hora la pone el servidor con el reloj
de la empresa, no hay discusión.

Las novedades son lo que se sale de lo normal: una incapacidad, una licencia,
unas vacaciones. Se registran aquí y la nómina las recoge sola. No hay que
acordarse de restarlas a mano.

Aquí están las cifras que manda la ley: salario mínimo, auxilio de transporte,
porcentajes de seguridad social. Vienen cargadas y cada empresa puede
sobrescribirlas. Cuando la ley cambia, se cambia aquí.

El membrete es la cara de tu empresa en los documentos: tu logo, tus datos, tu
color y la firma de quien autoriza la nómina. A la derecha ves el documento de
verdad, no un dibujo. Cambio el color, guardo, y la muestra se rehace.

Y llegamos a la nómina. Un periodo es un rango de fechas; este es el mes de
noviembre, de liquidación informal: horas por tarifa. Pulso recalcular desde
asistencia y la aplicación convierte las marcaciones en dinero. Y no es una
caja negra: abro el cálculo de una persona y veo de dónde sale cada peso. Si
alguien pregunta por qué cobró eso, la respuesta está en pantalla.

¿Y si hay que pagar algo que no sale de las horas? Se ajusta. Pero el ajuste
exige un motivo: no se mueve un peso sin decir por qué. Y cuando está revisado,
se cierra. Cerrar es firmar el papel que dice lo que se pagó, así que avisa
antes. Si alguien quedó bajo el mínimo, te lo dice con nombre y apellido.

De un periodo cerrado salen dos cosas. Una, la nómina entera: la tabla con
todos, quién cobra cuánto y el total. Es lo que va al archivo y al banco. Y
dos, el desprendible de cada trabajador: lleva solo lo suyo, con el logo, lo
devengado, lo descontado, el neto y la firma. Fíjate: lo que la empresa paga
por encima del salario va aparte, y dice que no se le descuenta a él. Así nadie
lee mal su propio desprendible. Y si tienes treinta trabajadores, hay un ZIP
con todos.

Al cerrar la nómina, su costo llega solo a Finanzas como gasto de la obra. No
hay que pasarlo a mano. Y aquí ves lo que de verdad importa: cuánto lleva
gastado cada obra y en qué.

La nómina no es lo único que cuesta. Compras registra las facturas de material
con su proveedor, su obra y su soporte. Proveedores. Equipos: tus máquinas, con
su horómetro y los vencimientos, que te avisa antes de que pasen. Y Dotación:
qué se le entregó a cada trabajador.

Todo eso junto da este tablero: qué obra pesa más, qué proveedores se llevan
más dinero, y cuánto de lo que compras tiene factura de verdad.

Todo se descarga en PDF o en Excel, incluida la certificación laboral de un
trabajador. Desde Usuarios creas las cuentas de tu equipo y les das su rol. Y
en Mi plan ves qué tienes contratado y cuánto llevas usado.

Ahora salgo y entro como Recursos Humanos. El menú es otro. No están Compras,
ni Proveedores, ni Finanzas, ni Usuarios, ni el Membrete. Recursos Humanos
lleva la gente y la nómina entera, pero no ve el dinero de la empresa.

Y este es el Supervisor, el de la obra. Marca por un trabajador que no trae el
teléfono y lleva los equipos de su obra. Y solo ve su obra. Ni las demás, ni un
salario.

Del QR en la obra al desprendible en la mano del trabajador. Escríbenos y te lo
dejamos montado.
