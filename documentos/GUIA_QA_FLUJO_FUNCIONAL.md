# Guía de QA — revisión del flujo funcional

**Séptima vuelta.** Esta vez **no hay módulo nuevo**: lo que hay son **los
arreglos de los fallos que reportaste** en la vuelta anterior, incluidos **los
dos graves que dejaban la aplicación fuera de producción**, más una decisión de
negocio que sí cambia una pantalla: **los planes ya tienen precio**.

Las vueltas anteriores revisaban cosas que se estrenaban. Esta revisa cosas que
**ya existían y estaban mal**, que es un trabajo distinto y en algún sentido más
difícil: un arreglo puede dejar el fallo a medio tapar, o puede arreglar el
fallo y romper lo que funcionaba al lado. Las dos cosas se ven usando la
aplicación, no leyendo el código.

**Lo que se tocó, en una línea cada uno:**

1. El Supervisor ya no recibe el valor del contrato de su obra.
2. Se puede crear el primer administrador de una empresa desde el panel.
3. El ingreso tiene tope de intentos y el usuario desactivado ya no entra.
4. La salida por QR ya no dice «registrada» cuando no registró nada.
5. La ficha del trabajador avisa si el salario queda por debajo del mínimo.
6. Los planes salen con su tarifa, mensual y anual, y con WhatsApp y correo.
7. El identificador de una empresa nueva ya no se recorta a dos palabras.

**Para quien revisa:** esto se recorre **desde el navegador**. No necesitas el
repositorio ni tocar la consola, salvo los comandos de la sección 1, que deja
corriendo el dueño del proyecto. Tu trabajo es **usar la aplicación como la
usaría una persona** y anotar lo que no cuadre.

**Reglas:**

1. **No arregles nada.** Anota y sigue.
2. **La sección 5 es la que decide esta vuelta.** Es la que se hace con F12
   abierto. Si algo va a bloquear producción otra vez, está ahí.
3. **No inventes cifras esperadas.** Donde esta guía dice un número,
   compáralo; donde no, juzga si lo que ves es coherente y explicable.
4. **Antes de reportar un fallo, lee la sección 10.** Ahí está lo que ya
   sabemos —incluido **lo que reportaste y todavía no se ha arreglado**—, para
   que no gastes la vuelta en escribirlo dos veces.
5. Usa el **formato de reporte de la sección 11**.
6. **Haz también los pasos que modifican datos.** Es una máquina local: se
   puede romper y se vuelve a crear con un comando.

---

## 1. Antes de empezar

El dueño del proyecto deja esto corriendo:

```bash
docker compose up -d
docker compose restart web
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --reset
cd frontend && npm start
```

Abre **http://localhost:4300**. Tiene que cargar el ingreso con el nombre
**ERP INFORMAL GLOBAL**.

- **El puerto 4300 es la aplicación.** El **9010** es el servidor: ahí solo
  verás una página mínima de Django. No sirve para esta revisión.
- **Vacía la caché o usa una ventana nueva** (Ctrl+Shift+R).
- El `--reset` **borra y vuelve a crear** las dos empresas de demostración. Sin
  él, las cifras de esta guía no cuadrarán. También **carga la tarifa de los
  planes**, que es nueva: sin el reset, los precios salen en cero y la
  sección 6 no se puede revisar.

**Los usuarios** son los nueve de siempre. Los tres que más vas a usar:

| Usuario | Contraseña | Quién es |
|---|---|---|
| `superadmin` | `SuperAdmin.Demo-2026` | La plataforma. Panel en `/_admin` |
| `co.admin` | `Andinas.Demo-2026` | Administrador de Construcciones Andinas (CO) |
| `co.sup1` | `Andinas.Demo-2026` | Supervisor de *Torre Chapinero*, y de nada más |

El resto está en `USUARIOS_DEMO.md`.

> **Lo que desapareció con el reset.** La empresa «Constructora QA Global», el
> usuario `co.rrhh.qa` y la «Obra QA Global» que dejaste la vuelta pasada ya no
> están: el reset recrea solo las dos empresas de demostración. Si los
> necesitas, los vuelves a crear, que además es parte de lo que hay que probar.

**Una advertencia sobre las fechas.** La demo tiene asistencia de días futuros
(14 y 15 de diciembre): la quincena va del 1 al 15. No es un fallo.

---

## 2. Lo que se arregló de tu vuelta anterior

Esto primero: es lo que reportaste. Cada fila dice **qué pasaba antes**, porque
sin eso no se sabe qué se está mirando.

| # | Qué comprobar | Qué pasaba antes |
|---|---|---|
| 0.1 | El Supervisor y el valor del contrato — **sección 5** | Era el GRAVE 1 |
| 0.2 | Crear el administrador de una empresa nueva — **sección 3** | Era el GRAVE 2 |
| 0.3 | Marcar salida dos veces a quien ya la tenía — **sección 7** | Decía «Salida registrada … a las 08:10» y el registro seguía con las 16:00 |
| 0.4 | Doce contraseñas malas seguidas — **sección 4** | Doce veces 401 y nunca 429 |
| 0.5 | Un usuario desactivado intentando entrar — **sección 4** | Entraba, sin empresas y sin que nada le dijera por qué |
| 0.6 | Bajar el salario por debajo del mínimo — **sección 8** | Se guardaba en silencio; el error aparecía quince días después, al cerrar |
| 0.7 | **Nueva empresa** → escribe «Constructora QA Global» y mira el identificador | Proponía `constructora-qa`, que no es la empresa. Ahora propone `constructora-qa-global` |
| 0.8 | `/planes` sin entrar — **sección 6** | No tenía precios ni forma de contactarnos |

---

## 3. Dar de alta un cliente de cero — **el GRAVE 2**

Entra como **`superadmin`** y ve a **`/_admin/empresas`**.

> **La idea:** una empresa recién creada no tiene a nadie dentro. Su primer
> Administrador no se lo puede crear ella misma, porque no hay nadie que pueda
> entrar a crearlo. Lo crea la plataforma, y **de ahí en adelante esa persona
> crea al resto** desde «Usuarios», dentro de su empresa. Lo que se revisa aquí
> es que ese arranque exista y funcione de punta a punta.

### 3.1 La empresa nueva

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.1 | «Nueva empresa» → nombre «Constructora QA Global», país Colombia | El identificador propuesto es **`constructora-qa-global`** |
| 1.2 | Guarda y mira la fila en la tabla | Sale **«Sin administrador: nadie puede entrar»** en rojo, debajo del nombre |
| 1.3 | Mira los botones de esa fila | El primero dice **«Crear administrador»** y está resaltado. Compáralo con la fila de Construandinas: ahí dice **«Administradores»** y no está resaltado |
| 1.4 | «Asignar plan» → Colombia Básico, fechas por defecto | Queda con plan. **La fila sigue avisando** que no tiene administrador: tener plan no es tener a nadie dentro |

### 3.2 El primer administrador

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.1 | «Crear administrador» en esa fila | Se abre un panel que dice que la empresa no tiene ninguno y explica por qué importa |
| 2.2 | Usuario `qa.admin`, nombre, apellido y correo | Se crea |
| 2.3 | Mira la contraseña temporal | Sale **una sola vez**, en grande, con botón **«Copiar»** y **«Listo, ya la anoté»**. **Anótala**: la necesitas en 2.6 |
| 2.4 | Pulsa «Listo, ya la anoté» y vuelve a abrir «Administradores» | **No se vuelve a ver.** Si se vuelve a ver, es un fallo |
| 2.5 | Mira la fila de la empresa | Ya **no** avisa en rojo |
| 2.6 | **Cierra sesión.** Entra como `qa.admin` con la clave temporal | Entra, y **obliga a cambiar la contraseña** antes de dejarle hacer nada |
| 2.7 | Intenta poner `12345678` | La rechaza y dice por qué |
| 2.8 | Cambia la clave y entra | Llega a **su empresa**, vacía: sin obras, sin trabajadores. Y **solo la suya**: no puede abrir Construandinas |
| 2.9 | Como `qa.admin`, ve a **Usuarios** y crea un RRHH | Funciona. Esto es lo que tiene que pasar de aquí en adelante: los usuarios los crea él, no la plataforma |

### 3.3 La contraseña perdida

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | Como `superadmin`, «Administradores» de Constructora QA Global | Aparece `qa.admin` en la lista |
| 3.2 | «Restablecer contraseña» | Pregunta antes. Da una clave temporal nueva, también una sola vez |
| 3.3 | Entra con `qa.admin` y la clave **vieja** | **No entra** |
| 3.4 | Entra con la nueva | Entra, y vuelve a obligar a cambiarla |

### 3.4 Lo que no debería dejar hacer

**Todo esto, sobre «Constructora QA Global»**, que es la empresa de prueba que
acabas de crear. **No lo hagas sobre Construandinas**: es la empresa con datos,
y el resto de la guía liquida nómina sobre ella.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 4.1 | En Constructora QA Global, crea un administrador con el usuario `co.admin`, que ya existe en la plataforma | Lo rechaza y **dice por qué**. La empresa no queda a medias y `co.admin` **sigue siendo solo de Construandinas** |
| 4.2 | En Constructora QA Global, crea un **segundo** administrador | El plan Colombia Básico admite **uno**, y `qa.admin` ya lo ocupa. Avisa del tope, **no crea el usuario** y no enseña ninguna contraseña |
| 4.3 | Cámbiale el plan a Colombia Empresarial y vuelve a intentarlo | Ahora **sí** lo crea: ese plan admite 2. El tope es del plan, no del panel |
| 4.4 | Entra como `co.admin` y escribe a mano `/_admin/empresas` | **No entra**: el panel es solo de la plataforma |

---

## 4. La puerta de entrada

Todo esto es en la pantalla de ingreso, **sin sesión**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | Entra con `co.sup1` y una contraseña mala, **seis veces seguidas** | Las cinco primeras dicen que las credenciales no son válidas. **De la sexta en adelante deja de intentarlo y pide que esperes**. En F12 → Red, el `login/` responde **429** |
| 5.2 | Sin esperar, intenta entrar con `co.sup1` y **la contraseña buena** | **Tampoco entra**: el tope no se esquiva acertando |
| 5.3 | Sin esperar, entra con **`co.admin`** y su contraseña buena | **Sí entra.** El tope es del usuario que se está aporreando, no de todos |
| 5.4 | Espera un minuto y vuelve con `co.sup1` | Entra normal |
| 5.5 | Como `co.admin` → **Usuarios** → desactiva a `co.rrhh` | Queda desactivado |
| 5.6 | Cierra sesión e intenta entrar como `co.rrhh` | **No entra**, y el mensaje dice que está desactivado o no pertenece a ninguna empresa activa |
| 5.7 | Vuelve a activarlo como `co.admin` y entra como `co.rrhh` | Entra con normalidad, con su empresa |
| 5.8 | Entra como `superadmin` | **Entra**, aunque no sea miembro de ninguna empresa: es el acceso de soporte |

> **Si 5.1 no da 429 nunca**, repórtalo como GRAVE: significa que se pueden
> probar contraseñas sin freno, que es justo lo que había que cerrar.

---

## 5. El Supervisor y el dinero — **el GRAVE 1, con F12**

**Esta es la sección que decide la vuelta.** La anterior se perdió por aquí: la
pantalla estaba bien y la respuesta del servidor traía de más.

Entra como **`co.sup1`**, abre **F12 → Red**, filtra por `projects` y recarga
una pantalla que cargue obras («QR de obra» sirve).

> ### Cómo pedir una dirección «a mano»
>
> La sesión va en una cabecera, no en una cookie: **pegar la dirección en la
> barra del navegador no sirve**, siempre da 401. Se hace desde **F12 →
> Consola**, con la sesión que ya tienes abierta. Pega esto y cambia la última
> línea por la dirección que quieras probar:
>
> ```js
> const s = await (await fetch('/api/auth/refresh/', {
>   method: 'POST',
>   headers: { 'Content-Type': 'application/json' },
>   body: JSON.stringify({ refresh: localStorage.getItem('informal.refresh') }),
> })).json();
> const pedir = (url) =>
>   fetch(url, { headers: { Authorization: 'Bearer ' + s.access } })
>     .then(async (r) => console.log(r.status, await r.text()));
>
> pedir('/api/t/construandinas/projects/');
> ```
>
> Imprime **el código** (200, 403, 401…) y **el texto completo** de la
> respuesta, que es lo que hay que mirar y lo que hay que pegar si reportas.
> No te cierra la sesión.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 6.1 | Abre la respuesta de `projects/` y busca `contract_value` | **No está.** Tampoco `contract_currency`. Antes traía `2400000000.00` |
| 6.2 | Busca en esa misma respuesta `2400000000`, `2.400` o cualquier importe | **No aparece nada** |
| 6.3 | Con la receta de arriba, pide `/api/t/construandinas/projects/` | **200** y su obra **sin importes** |
| 6.4 | Lo mismo con `/api/t/construandinas/employees/` | Sin `hourly_rate`, `daily_rate` ni `monthly_salary` |
| 6.5 | Lo mismo con `/api/t/construandinas/assets/` | Sin `cost` |
| 6.6 | Ahora entra como **`co.admin`** y repite 6.1 | **Sí trae** `contract_value` y `contract_currency`. Quitarlo de más también sería un fallo |
| 6.7 | Como **`co.rrhh`**, repite 6.1 | **También los trae**: RRHH tiene la pantalla de Proyectos |
| 6.8 | Como `co.sup1`, intenta abrir `/construandinas/proyectos` escribiéndolo a mano | No entra |
| 6.9 | Entra como **`us.admin`** y, con la misma receta, pide `/api/t/construandinas/projects/` | **403**, nunca los proyectos de Andinas |
| 6.10 | **Cierra sesión** y pide esa misma dirección sin la cabecera | **401** |

> **La regla que se está comprobando** es una sola: **el Supervisor no ve
> dinero**. Ni tarifas, ni salarios, ni el costo de una máquina, ni el valor del
> contrato de su obra. Si encuentras **cualquier otro** importe en **cualquier**
> respuesta que reciba un Supervisor, es GRAVE aunque la pantalla no lo pinte.

---

## 6. Los planes, con precio

Es lo único que cambia de cara al público. **Sin entrar**, desde el enlace
debajo del botón «Ingresar», o directo en `/planes`.

> **La idea:** no hay pasarela de pago. La pantalla existe para que alguien
> decida si le sirve **antes** de escribirnos, así que tiene que terminar en una
> conversación: WhatsApp o correo.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 7.1 | Abre `/planes` sin sesión | Carga. Agrupa por país y dice en qué moneda factura cada uno |
| 7.2 | Mira los tres planes de Colombia | **$139.000**, **$399.000** y **$840.000** al mes. Con punto de miles y **sin centavos** |
| 7.3 | Mira los dos de Estados Unidos | **US$199** y **US$449** al mes, estos **con** centavos |
| 7.4 | Debajo de cada precio mensual | Dice el del año y que son **dos meses de regalo** |
| 7.5 | Pulsa **«Pago anual»** | Los precios cambian al del año (**$1.390.000**, **$3.990.000**, **$8.400.000**) **sin recargar la página** |
| 7.6 | Con el anual puesto, mira la línea de debajo | Dice a cuánto sale el mes y **cuánto te ahorras**. Para el Básico: equivale a **$115.833** al mes y te ahorras **$278.000** |
| 7.7 | Haz la cuenta tú | El anual tiene que ser **exactamente diez veces** el mensual. Si no lo es, es un fallo |
| 7.8 | «Escribir por WhatsApp» | Abre WhatsApp al **320 282 8836** con un mensaje ya escrito |
| 7.9 | «Escribir un correo» | Abre el correo a **admin@rolia.co**, con asunto y un cuerpo con los datos que nos interesa que nos cuenten |
| 7.10 | Cambia el idioma a **EN** arriba a la derecha | La pantalla queda en inglés: «Pay monthly», «Pay yearly», «2 months free», «per month», «How to sign up». **Los precios no cambian de moneda**: cada país cobra en la suya |
| 7.11 | Entra como `co.admin` → **Mi plan** | Enseña el plan Empresarial con su precio, **$399.000 al mes**. Antes salía en cero |

> **Si ves un precio en cero** o un plan que dice «Consultar», lo más probable
> es que falte el `seed_demo --reset` de la sección 1. Compruébalo antes de
> reportarlo.

---

## 7. La marcación repetida

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 8.1 | Como `co.sup1`, **QR de obra** → copia el enlace del día | Se copia |
| 8.2 | Ábrelo en una pestaña nueva, simula estar en la obra y marca **ingreso** de alguien que no haya marcado | «Ingreso registrado: *nombre* a las HH:MM» |
| 8.3 | Marca **ingreso otra vez** al mismo | «*Nombre* **ya tenía ingreso registrado a las HH:MM**», con la hora de la primera |
| 8.4 | Marca **salida** | «Salida registrada: … Tiempo neto trabajado: HH:MM» |
| 8.5 | Marca **salida otra vez** | «*Nombre* **ya tenía salida registrada a las HH:MM**», con **la hora de la primera salida**, no la de ahora |
| 8.6 | Ve a **Asistencia** y mira esa jornada | La salida es **la primera**. Si cambió, es GRAVE: la marcación repetida no puede pisar la buena |
| 8.7 | Repite 8.5 con **Diana Restrepo**, que viene con la jornada del día cerrada de 07:00 a 16:00 | Dice **16:00**. Esto es exactamente el fallo que reportaste |
| 8.8 | En AmbuGroup, en inglés, repite 8.3 y 8.5 | Los dos mensajes salen **en inglés** |

---

## 8. La ficha del trabajador y el salario mínimo

Como **`co.admin`** o **`co.rrhh`**, en **Trabajadores** de Construandinas.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 9.1 | Edita a **Carlos Mejía** y mira el salario | Está en el mínimo: **1.750.905**. Sin aviso |
| 9.2 | Bájalo a **1.500.000** | Aparece **un aviso ámbar** debajo del campo: por debajo del mínimo, solo vale si es de tiempo parcial, y que se puede guardar pero la nómina no se podrá cerrar sin confirmarlo |
| 9.3 | Con el aviso puesto, mira el botón «Guardar» | **Sigue activo.** Avisa, no bloquea: el tiempo parcial es legal |
| 9.4 | Sube el salario a 1.750.905 | El aviso **desaparece** |
| 9.5 | Bájalo otra vez y cambia el contrato a **«Aprendizaje (SENA)»** | El aviso **desaparece sin tocar el salario**: el aprendiz tiene su propia tabla |
| 9.6 | Vuelve a «Término indefinido» | El aviso **vuelve** |
| 9.7 | Marca **«Salario integral»** con un salario bajo | No avisa: el integral va muy por encima del mínimo y no se compara |
| 9.8 | Guarda con 1.500.000, ve a **Nómina**, recalcula la quincena e intenta **cerrar** | Sigue frenando al cerrar, con los nombres, como la vuelta pasada. **Las dos cosas tienen que convivir**: el aviso en la ficha no reemplaza el freno al cerrar |
| 9.9 | **Deja a Carlos como estaba**: 1.750.905, término indefinido | Para no arrastrar el cambio al resto de la revisión |

---

## 9. Repaso de lo de antes

Corto, para ver si algo se rompió por el camino. Lo de abajo ya funcionaba.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 10.1 | **Nómina** → recalcular la quincena del 1 al 15 de diciembre | Carlos Mejía vuelve a quedar en **1.090.665** de neto |
| 10.2 | Cerrar el periodo y mirar **Finanzas** | Llega **un** gasto de nómina por obra, y el total de nómina queda en **36.215.151** |
| 10.3 | Reabrir ese periodo | Desaparecen los gastos que creó el cierre y **se quedan los de compras** |
| 10.4 | Crear una **novedad de vacaciones** de 3 días a alguien y recalcular | Paga los días de salario y los de vacaciones, y **sin auxilio de transporte** esos días |
| 10.5 | **Quitar** la novedad y recalcular | Vuelve **exactamente** a la cifra de 10.1 |
| 10.6 | Como **`co.rrhh`**, mira el periodo | Puede recalcular. **No ve «Cerrar»** |
| 10.7 | **Membrete** → sube un logo y baja un desprendible | El logo **sale dibujado** en el PDF |
| 10.8 | Un **desprendible** de un trabajador | Lleva a **ese** trabajador y a nadie más |
| 10.9 | **Compras** → FE-2041 → «Ver» el adjunto | Abre el archivo |
| 10.10 | **Parámetros legales** → recargo nocturno a 36 y «volver al oficial» | Guarda, y vuelve a «heredado 35» |
| 10.11 | **Equipos**, **Dotación**, **Tablero** | Se abren y las cifras son coherentes |
| 10.12 | **Panel** → suspender Construandinas y reactivarla | Toda la empresa se bloquea y vuelve, con sus datos intactos |
| 10.13 | Toda AmbuGroup **en inglés** | Como la vuelta pasada, con lo que ya sabemos que falta (sección 10) |
| 10.14 | **Móvil, 390 px** | Las mismas pantallas que ya iban bien siguen yendo bien |

---

## 10. Lo que ya sabemos (no lo reportes otra vez)

### Lo que reportaste y **todavía no se ha arreglado**

Está en la lista y entra después del piloto. **No lo vuelvas a escribir**; si
acaso, dime si alguno te parece más grave de lo que pensamos.

- **La campana de «Avisos» está siempre vacía**, aunque Equipos avise del SOAT
  y el plan esté por vencer. La campana existe y nada la alimenta.
- **Idioma mezclado en Estados Unidos**: Finanzas dice «Nómina 07/12/2026 –
  13/12/2026» y «Recibo o cuenta de cobro»; el Excel se descarga como
  `nomina_33.xlsx`; varios mensajes del servidor salen en español aunque se
  pida inglés; los `confirm()` de desactivar también.
- **Las fechas en inglés salen dd/mm/aaaa.**
- **«Guardado: 1 valor(es), vigentes desde 2026-07-16.»**
- **«Volver al oficial» se aplica sin pulsar «Guardar»**, a diferencia del
  resto de esa pantalla.
- **El salario en la ficha se ve como «1750905.00»**, sin formato.
- **«My plan» enseña claves crudas**: «projects», «human resources users».
- **En móvil (390 px), Finanzas se desborda** y la barra superior tiene scroll
  horizontal.
- **La página pública de marcación lista los nombres** de los trabajadores de
  la obra a quien tenga el enlace del día.
- **El aviso de lectura menor del horómetro** y el **mensaje de la depreciación
  con texto**, que no volviste a probar la vuelta pasada: si te queda tiempo,
  míralos; si no, quedan para la siguiente.

### Lo que es una decisión, no un fallo

- **El tope de intentos de ingreso se cuenta en la memoria del servidor.** En
  local funciona porque hay un solo proceso. En producción hay que apuntarlo a
  Redis, o cada proceso llevaría su propia cuenta. Está anotado para el montaje
  del servidor.
- **El precio que ves es la tarifa de lista.** El de un cliente concreto se
  fija al contratar, desde el panel, y puede ser otro.
- **No hay pasarela de pago**, y no va a haberla por ahora: se contrata
  escribiendo por WhatsApp o por correo, y el alta la hacemos nosotros.
- **Un plan sin tarifa cargada dice «Consultar».** No inventa un número.
- **El trabajador no tiene usuario**: marca con QR. No consulta su desprendible
  ni le llega solo.
- **El desprendible se baja y se reparte a mano.** Los lotes van en ZIP, con un
  tope de 200.
- **Los textos de los documentos salen en español** también con la interfaz en
  inglés: los escribe el servidor.
- **Los avisos del cálculo salen siempre en español** y quedan guardados.
- **Hay asistencia de días futuros** (14 y 15 de diciembre).
- **No calcula retención en la fuente**, ni nómina electrónica de la DIAN, ni
  archivos PILA, ni la indemnización por despido.
- Los **trabajadores por hora** salen en prestaciones con un aviso y sin cifra.
- Las **vacaciones** se calculan en dinero, no en días hábiles.
- Un periodo de **prestaciones no carga su costo a Finanzas**.
- **No calcula depreciación** ni decide si algo es deducible.
- Las **referencias legales de equipos** (RUNT, SOAT, artículo 137, DR-405,
  MACRS) hay que confirmarlas con el contador.
- Las **cifras legales colombianas son de demostración**, aunque sean las de
  2026 (SMMLV **1.750.905**, auxilio **249.095**). Ese mínimo viene del Decreto
  1469 de 2025, estuvo suspendido, lo sostuvo el Decreto 0159 de 2026 de forma
  transitoria y la nulidad **sigue en trámite**: hay que confirmarlo con el
  contador antes de liquidar de verdad.
- **El Super Admin puede operar dentro de una empresa**: es soporte, queda
  registrado y la pantalla lo advierte con una franja.
- **El Supervisor no puede crear una solicitud de compra.**
- Los avisos de vencimiento **se imprimen en la consola** en vez de enviarse.

---

## 11. Cómo reportar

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

**Si el hallazgo es de la sección 5, pega la respuesta de F12.** El texto
completo, no una descripción: ahí lo que importa es qué campos venían.

| Gravedad | Cuándo |
|---|---|
| **GRAVE** | Paga mal, deja ver dinero a quien no le corresponde, deja ver datos de otra empresa, deja hacer algo que el rol no debería, o **deja una empresa en la que no puede entrar nadie** |
| **MEDIO** | Funciona pero confunde, da un mensaje incomprensible u obliga a un rodeo |
| **MENOR** | Estética, redacción, alineación, un texto sin traducir |

Al final, **di qué dejaste creado** (empresas, usuarios, obras, periodos
reabiertos) para poder limpiarlo, y cierra con **una frase**: con lo que viste
hoy, ¿se le puede entregar esta aplicación a una constructora de verdad, sí o
no, y por qué.

> **Lo más importante de esta vuelta son tres cosas.**
>
> **Una:** que **al Supervisor no le llegue un solo peso** en ninguna respuesta
> (sección 5). Es el fallo que dejó la aplicación fuera de producción, y es el
> que hay que dar por cerrado con F12 abierto, no con la pantalla.
>
> **Dos:** que **una empresa nueva se pueda poner a funcionar de cero** sin que
> nadie toque la consola (sección 3). Si en algún punto de esos pasos hace falta
> un comando, no está arreglado.
>
> **Tres:** que **ningún mensaje diga que pasó algo que no pasó** (sección 7).
> Un mensaje que miente es peor que un error: el error se corrige, y la mentira
> se cree.
