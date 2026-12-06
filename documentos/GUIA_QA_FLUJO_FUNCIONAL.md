# Guía de QA — revisión del flujo funcional

**Quinta vuelta.** La cuarta encontró doce cosas en el módulo nuevo, la más
grave que **el adjunto de la compra no existía**: la API estaba, la pantalla
no. Está hecha, y con ella las otras once. Esta vuelta es sobre todo
comprobarlas (sección 2A) y repasar el módulo por si algo se movió al
arreglarlas.

**Dos cosas que reportaste y que ya estaban bien:** la cabecera de «Marcar por
trabajador» y el `404` de `/notifications/`. Las dos se arreglaron en la vuelta
anterior y las volví a comprobar: el aviso vive en `/api/notifications/`, fuera
de la empresa, y devuelve 401 sin sesión, no 404. Lo que viste es el paquete
viejo en caché. **Abre con Ctrl+Shift+R o en una ventana nueva** antes de
empezar; si vuelve a pasar, dímelo con la dirección exacta que falla.

Esta guía sirve para tres cosas:

1. **Comprobar los doce arreglos de tu vuelta anterior** (sección 2). Es lo
   primero.
2. **Repasar el módulo** (secciones 3 a 7) por si algo se movió al arreglarlos.
3. **Lo de la tercera vuelta** (sección 8) y **el resto** (secciones 9 a 13),
   por si algo se rompió por el camino.

**Para quien revisa:** esto se recorre **desde el navegador**, sin tocar el
código ni la consola. No necesitas el repositorio. Tu trabajo es **usar la
aplicación como la usaría una persona** y anotar lo que no cuadre.

**Reglas:**

1. **No arregles nada.** Anota y sigue.
2. **No inventes cifras esperadas.** Donde esta guía dice un número,
   compáralo; donde no, juzga si lo que ves es coherente y explicable.
3. **Antes de reportar un fallo, lee la sección 14** («Lo que ya sabemos que no
   hace»). Lo que está ahí es una decisión, no un error. Creció otra vez:
   léela **antes** de empezar.
4. Usa el **formato de reporte de la sección 15**.
5. **Haz también los pasos que modifican datos.** Es una máquina local: se
   puede romper y se vuelve a crear con un comando.

---

## 1. Antes de empezar

El dueño del proyecto deja esto corriendo:

```bash
docker compose up -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --reset
cd frontend && npm start
```

Abre **http://localhost:4300**. Tiene que cargar el ingreso con el nombre
**ERP INFORMAL GLOBAL**.

- **El puerto 4300 es la aplicación.** El **9010** es el servidor: ahí solo
  verás una página mínima de Django. No sirve para esta revisión.
- **Vacía la caché o usa una ventana nueva.** Hay pantallas y menú nuevos: con
  la versión vieja en memoria no se ven.
- El `--reset` **borra y vuelve a crear** las dos empresas de demostración. Si
  no lo corres, pueden quedar compras duplicadas de pruebas anteriores y las
  cifras de esta guía no cuadrarán.

**Una advertencia sobre las fechas.** Dos avisos cuentan días contra *hoy*: el
vencimiento del SOAT (25/12/2026) y la dotación atrasada de Hernán Lozano
(entregada el 30/04/2026). Los días que veas dependen del día en que revises;
la **fecha** sí es fija. Compara fechas, no cuentas de días.

---

## 2. Lo que se arregló de tu vuelta anterior

Esto primero: es lo que reportaste.

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 0.1 | **Compras** → mira la tabla | Hay una columna **«Adjunto»** con un botón **«Adjuntar»** en cada fila |
| 0.2 | Pulsa «Adjuntar» en FE-2041 y elige un PDF o una foto | Mientras sube dice «Subiendo…»; al terminar la fila muestra **«Ver»** y **«Cambiar»** |
| 0.3 | Pulsa **«Ver»** | Se abre el archivo en otra pestaña |
| 0.4 | Entra como `co.sup1` y pide `/api/t/construandinas/purchases/1/attachment/` | **403**: el soporte es parte de la compra, y la compra es del Administrador |
| 0.5 | **Equipos** → Retroexcavadora → «Editar» → en **Depreciación anual (%)** escribe `siete coma cinco` y guarda | **No se pierde el 10,0.** El servidor responde que ahí va un número, y lo que escribiste **sigue en el campo** |
| 0.6 | Ahora escribe `7,5` y guarda | Entra. Con coma, que es como se escribe aquí |
| 0.7 | Retroexcavadora → «Historia» → anota un **SOAT** que venza el 01/12/2027 | En la tabla, **«Próximo vencimiento»** pasa a decir el del **01/12/2027**, no el del 25/12/2026 |
| 0.8 | **Proveedores** → crea uno con NIT `901555777-1`, y después otro con `901555777` | El segundo **no entra**, y el aviso **dice con quién choca**: «… ya está registrado con ese documento (901555777-1)» |
| 0.9 | En AmbuGroup, crea proveedores con EIN `59-1234567` y `59-1234568` | **Los dos entran**: el guion de un EIN no es un dígito de verificación |
| 0.10 | **Compras** → «Editar» en FE-2041 | La cantidad se lee **«20»**, no «20.000» |
| 0.11 | **Dotación** → «Entregar» junto a alguien de la lista de arriba | La página **se desplaza al formulario** |
| 0.12 | **Tablero** → «Con factura contra con recibo» | El **86,8 %** se ve en grande, no solo en el lector de pantalla |
| 0.13 | Tablero → los porcentajes por obra | Con **coma**: «0,6 %», no «0.6 %» |
| 0.14 | Tablero → «Proveedores que más pesan» | El número de la derecha dice **«2 compras»**, no un «2» suelto |
| 0.15 | Tablero → «Costo por obra» | Primero la obra que **más** pesa, no la primera del abecedario. Las que no tienen compras dicen **«Sin compras»** |
| 0.16 | Tablero de **AmbuGroup** → el eje de la gráfica | **«Nov 2026»**, no «Nov 26», que se leía como un día |
| 0.17 | **Equipos** → el horómetro | **«4.180 h»**, con separador de miles |
| 0.18 | Equipos → la **Torre grúa** (alquilada) | En «Costo» dice **«Se paga cada mes»**, no «COP 0» |
| 0.19 | Historia de la Retroexcavadora → anota una lectura **menor** que el horómetro actual | Se guarda en la historia **y lo dice**: el horómetro no baja |
| 0.20 | Historia → anota una **«Baja o venta»** | **Pregunta antes** y explica qué implica |
| 0.21 | `co.sup1` → Equipos → «Historia» de la Retroexcavadora | **No aparece ninguna «Cuota».** Sin importe seguía diciendo que hay un crédito |
| 0.22 | Lo mismo en F12 → Red → `events/` | Sin `cost` y **sin `expense_id`** |
| 0.23 | **Compras** y **Dotación** → guarda un formulario vacío | Dice **qué** falta («Falta el proveedor, la obra.»), y el aviso **desaparece** en cuanto lo llenas |
| 0.24 | **Proveedores** en Colombia y en AmbuGroup | La etiqueta dice **«NIT o cédula»** o **«EIN or SSN»** según el país |
| 0.25 | AmbuGroup en inglés → Equipment y Workwear | **«Taxes»**, **«Notes»**, **«Jobsite»**, **«All»** y **«Yes»** traducidos |

---

## 3. El módulo · Compras y proveedores

Entra como **`co.admin`**. En el menú lateral hay cinco entradas nuevas:
**Compras**, **Equipos**, **Dotación** y **Proveedores** (y el **Tablero**, al
que se llega desde Compras).

> **La idea del módulo:** una compra no es un gasto más; es la puerta por la
> que un gasto entra a Finanzas **con proveedor, soporte y clasificación**.
> Cada compra deja **un** gasto enlazado: ni cero ni dos.

### 2.1 El listado

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.1 | **Compras** | Cuatro compras, todas del **02/12/2026**, todas en Torre Chapinero |
| 1.2 | Los cuatro totales | **7.450.000**, **2.004.000**, **3.630.000** y **2.062.000** (de la más reciente a la más vieja; las cuatro son del mismo día) |
| 1.3 | «Total de lo que se ve», al pie | **15.146.000** |
| 1.4 | La compra de **Dotación y EPP** | No tiene número: se marca **«Sin número»** y **«Recibo»** |
| 1.5 | Filtra por **Clase → Maquinaria y equipo** | Queda una: Maquinaria del Oriente, FE-0912 |
| 1.6 | Filtra por **Desde = 2026-12-03** | No queda ninguna, y lo dice con una frase, no con una tabla vacía sin explicación |

### 2.2 La compra y su gasto

Esto es lo más importante de la entrega: **la compra y su gasto van juntos o no
van**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.7 | **Finanzas** → busca los gastos del 02/12 | Están los cuatro, y cada uno dice **de quién** y **con qué papel**: «Pintura y acabados · Ferretería El Tornillo · FE-2041» |
| 1.8 | Vuelve a **Compras** → «Editar» en FE-2041 → cambia la cantidad de pintura de 20 a 25 → Guardar | El total pasa a **2.522.000** |
| 1.9 | **Finanzas** otra vez | El gasto de esa compra dice **2.522.000**. **Sigue habiendo un solo gasto**, no dos |
| 1.10 | Déjalo como estaba (vuelve a 20) | Vuelve a 2.062.000 en las dos pantallas |
| 1.11 | **Compras** → «Quitar» en una compra cualquiera | Avisa de que **su gasto en Finanzas se va con ella** |
| 1.12 | Acepta y mira Finanzas | Ni la compra ni su gasto |
| 1.13 | Vuelve a crearla con los mismos datos | Vuelve a entrar, con su gasto |

### 2.3 Lo que se valida

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.14 | **Nueva compra** y guardar sin tocar nada | Dice qué falta; **no** se manda nada al servidor |
| 1.15 | Nueva compra con proveedor **Ferretería El Tornillo** y número **FE-2041** | No deja: ese documento **ya está registrado para ese proveedor** |
| 1.16 | La misma compra con número vacío y soporte «Recibo» | **Sí entra.** En obra se compra con recibo todos los días |
| 1.17 | Una compra con 2 líneas: 3 × 28.333,33 y 1 × 100.000 | El subtotal sale en **pesos redondos**, sin céntimos arrastrados |
| 1.18 | Mira si hay un selector de moneda | **No lo hay.** Es la de la empresa |

### 2.4 El soporte (el papel)

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.19 | Mira la columna **«Adjunto»** de la tabla | El soporte se sube **desde la fila**, después de registrar la compra: primero se teclea lo que se pagó y luego se busca el papel |
| 1.20 | Sube un PDF o una foto cualquiera | La fila pasa a ofrecer «Ver» y «Cambiar», y «Ver» abre el archivo |

### 2.5 Proveedores

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.21 | **Proveedores** | Tres: Ferretería El Tornillo, Distribuciones Andinas, Maquinaria del Oriente |
| 1.22 | Crea uno con el NIT **900.123.456** (con puntos) | No deja: ya hay un proveedor con ese documento, aunque lo escribas con puntos |
| 1.23 | Crea uno nuevo y desactívalo | No se borra: se **desactiva**, como las obras |
| 1.24 | Mira la columna de compras | Dice cuántas compras tiene cada uno |

---

## 4. El módulo · Equipos

Sigue como **`co.admin`** → **Equipos**.

> **La idea:** una retroexcavadora no se acaba cuando se paga. Tiene seriales
> que probar, un registro que mantener, pólizas que vencen, mantenimientos que
> cuestan y un horómetro que dice cuánto ha trabajado.

### 3.1 Las tres máquinas

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.1 | **Equipos** | Tres: **Mezcladora de concreto**, **Retroexcavadora** y **Torre grúa 32 m** |
| 2.2 | La Mezcladora | Costo **7.450.000**, el mismo de la compra FE-0912: la ficha **nació de la compra** |
| 2.3 | La Retroexcavadora | **Crédito**, costo **320.000.000**, horómetro **4.180 h**, serial CAT420F-0099 |
| 2.4 | La Torre grúa | Marcada como **«Alquilada»**. No tiene costo: se paga cada mes |
| 2.5 | Arriba de la tabla | Un aviso: el **SOAT** de la Retroexcavadora vence el **25/12/2026** |

### 3.2 Lo que pide cada país

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.6 | «Editar» en la Retroexcavadora → baja hasta **«Lo que pide Colombia»** | Grupos **Registro**, **GPS**, **SOAT**, **Importación** e **Impuestos**, con el código del RUNT, la placa SKT123, el IMEI del GPS y la aseguradora |
| 2.7 | Busca campos de Estados Unidos (DR-405, MACRS, bill of sale) | **No están.** Una empresa colombiana no carga con las casillas de Florida |
| 2.8 | Entra como **`us.admin`** → **Equipos** → «Editar» el **Backhoe loader** | Dice **«Lo que pide Estados Unidos»**: bill of sale, si lleva título, condado y cuenta de la DR-405, sales tax, clase MACRS |
| 2.9 | Busca el RUNT o el SOAT ahí | **No están** |
| 2.10 | En Colombia, pon «siete coma cinco» en **Depreciación anual (%)** | No deja: pide un número. Con **7,5** sí entra |

### 3.3 La historia de la máquina

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.11 | CO · Retroexcavadora → **«Historia»** | Cuatro apuntes: dos **cuotas** de 8.500.000 (10/10 y 10/11), un **mantenimiento** de 1.240.000 (18/11) y el **SOAT** |
| 2.12 | **Finanzas** → busca esas fechas | Los tres con costo están ahí, **con la fecha del evento**, no con la de la compra |
| 2.13 | Busca los **320.000.000** de la máquina en Finanzas | **No están, y es correcto.** Se compró a crédito: entra cuota a cuota. Ver sección 13 |
| 2.14 | Anota un evento **«Lectura del horómetro»** con 4.500 | El horómetro de la ficha pasa a 4.500 |
| 2.15 | Anota otra lectura con **3.900** | El horómetro **sigue en 4.500**: un horómetro no camina hacia atrás |
| 2.16 | Anota una **cuota** de 1.000.000 con fecha de hoy | Aparece en Finanzas, cargada a Torre Chapinero |
| 2.17 | Anota un **SOAT** con fecha de hoy que venza el **01/12/2027** | El aviso de arriba **desaparece**: el que manda es el nuevo y vence dentro de un año. Renovar una póliza calla la anterior, en vez de avisar por las dos |
| 2.17b | Anota ahora un **mantenimiento** que venza dentro de 5 días | Aparece un aviso nuevo: el silencio es **por tipo**, no por máquina. Una póliza al día no tapa un taller pendiente |
| 2.17c | Para dejar la demostración como estaba, vuelve a correr `seed_demo --reset` | Las tres máquinas otra vez, con el SOAT del 25/12 |
| 2.18 | Anota una **«Baja o venta»** en la Torre grúa | Pasa a **«Dada de baja»** |
| 2.19 | Crea una ficha con el serial **CAT420F-0099** | No deja: ya hay un equipo con ese serial |
| 2.20 | Crea una ficha **alquilada** y ponle vida útil | No deja: una máquina alquilada no se deprecia |

---

## 5. El módulo · Dotación

Sigue como **`co.admin`** → **Dotación**.

> **La idea:** comprar cascos deja un gasto; entregarlos deja una
> responsabilidad. Son dos cosas, y por eso una caja de doce pares de botas es
> **una compra** y puede ser **doce entregas**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | **Dotación** | **Nueve** entregas: cuatro personas con botas y casco el 02/12, y Hernán Lozano con botas el **30/04/2026** |
| 3.2 | La columna «Cantidad» | Se lee **1**, no «1.00»: son pares de botas, no dinero |
| 3.3 | Arriba, **«A quién le toca»** | Ocho personas. Siete con **«Nunca ha recibido nada»** y **Hernán Lozano** con los días desde el 30/04 |
| 3.4 | Lee el texto explicativo del aviso | Dice que en Colombia es el artículo 230 del CST, tres veces al año, y que **quién tiene derecho lo decides tú** |
| 3.5 | Pulsa **«Entregar»** junto a Hernán Lozano | Abre el formulario **con él ya elegido** |
| 3.6 | Complétalo con «Botas con puntera», talla 41, hoy, y guarda | Desaparece de «A quién le toca» |
| 3.7 | Quita esa entrega | Avisa de que **se borra la prueba** de que se entregó, y Hernán vuelve a la lista |
| 3.8 | Nueva entrega sin trabajador o sin descripción | Dice qué falta |
| 3.9 | Nueva entrega con **fecha de mañana** | No deja: no se puede entregar algo mañana |
| 3.10 | Crea una entrega sin elegir obra | Hereda la **obra del trabajador** |
| 3.11 | Entra como **`us.admin`** → **Dotación** | Dos *hard hats* del 20/11 y los otros ocho en «A quién le toca», con el texto **sin** la referencia al CST colombiano |

---

## 6. El módulo · El tablero

**Compras** → botón **«Tablero»** (o `/construandinas/compras/tablero`).

Cinco preguntas. La segunda es la que decide, y por eso está arriba.

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 4.1 | **Gasto por mes y clase** | Una sola barra, **diciembre de 2026**, de **15.146.000**, apilada en **tres** tramos —material 5.692.000, dotación 2.004.000 y maquinaria 7.450.000— con su leyenda |
| 4.2 | Pasa el ratón por un tramo | Un globo con el mes, la clase y el importe de ese tramo |
| 4.3 | **Costo por obra contra el contrato** | Torre Chapinero: **15.146.000**, **0,6 % de 2.400.000.000** |
| 4.4 | Las otras dos obras | En cero, con su contrato |
| 4.5 | **Proveedores que más pesan** | Maquinaria del Oriente **7.450.000**, El Tornillo **4.066.000**, Distribuciones Andinas **3.630.000**, en ese orden y con la barra más larga arriba |
| 4.6 | **Con factura contra con recibo** | Con factura **13.142.000** (**86,8 %**), con recibo **2.004.000** |
| 4.7 | **Equipos y lo que vence** | **3 en uso**, 2 propias, 1 alquilada, **327.450.000** de costo; y el SOAT del 25/12 |
| 4.8 | Pon **Desde = 2027-01-01** | Las gráficas de compras quedan vacías **con una frase**, no con barras de cero |
| 4.9 | Pon **Desde = 2026-12-10** y **Hasta = 2026-12-01** | Dice que la fecha inicial no puede ser mayor que la final |
| 4.10 | Entra como **`us.admin`** → Compras → Tablero | **Dos meses**: noviembre **3.118,00** y diciembre **1.026,00**. Con factura **90,9 %**. Gulf Building Supply **3.199,00** por encima de Miami Safety Depot **945,00** |
| 4.11 | US · obras | Montego Bay **2.929,00**, Hialeah **648,00**, Doral **567,00** |
| 4.12 | Cambia el idioma a inglés en AmbuGroup | Los títulos de las cinco secciones, las leyendas y los globos **en inglés** |

---

## 7. El módulo · Permisos

Esta es la parte donde más duele un fallo: **el Supervisor no ve dinero en
ninguna pantalla**, y aquí hay cuatro pantallas nuevas llenas de importes.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | Entra como **`co.sup1`** | En el menú **no hay** Compras, Proveedores ni Tablero. Sí hay **Equipos** y **Dotación** |
| 5.2 | Escribe `/construandinas/compras` | «Sin permisos» |
| 5.3 | Escribe `/construandinas/compras/tablero` | «Sin permisos» |
| 5.4 | **Equipos** | Solo las de **Torre Chapinero**. **No hay columna «Costo»** |
| 5.5 | Abre una ficha | Sin costo, sin proveedor con importe, y **sin botón de editar ni de crear** |
| 5.6 | F12 → Red → la respuesta de `assets/` | **No trae** el campo `cost`. No es que la pantalla lo esconda: el servidor no lo manda |
| 5.7 | Equipos → **«Historia»** → el desplegable «Qué pasó» | Solo **Mantenimiento** y **Lectura del horómetro**. Ni cuotas, ni pólizas, ni bajas |
| 5.8 | En ese formulario, busca el campo «Costo» | **No está** |
| 5.9 | Anota una lectura del horómetro | Entra, y el horómetro sube |
| 5.10 | **Dotación** | Solo las entregas de **su** obra. Puede crear |
| 5.11 | Dotación → nueva entrega → despliega «Trabajador» | Solo salen los de **Torre Chapinero**. Los de Vía Soacha **no están en la lista**: no puede entregarles ni por equivocación |
| 5.12 | «A quién le toca» como `co.sup1` | Solo gente de Torre Chapinero |
| 5.13 | Entra como **`co.rrhh`** | **Sí** tiene Dotación. **No** tiene Compras, Proveedores, Equipos ni Tablero |
| 5.14 | `co.rrhh` → escribe `/construandinas/equipos` | «Sin permisos»: las máquinas no son su trabajo |

---

## 8. Lo que se arregló en la tercera vuelta

Si ya lo comprobaste, sáltatelo. Si no, son diez minutos.

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 6.1 | CO · quincena de diciembre · **Carlos Mejía (CO-001)** → «Ver cálculo» | La **hora extra dominical diurna** sale a **14.574**, no a 13.557 |
| 6.2 | CO · **Parámetros legales**, fecha `2026-12-01` | **Ya no existen** los campos «Extra dominical diurna» ni «Extra dominical nocturna»: se componen del recargo dominical y del de la extra |
| 6.3 | CO · quincena · **Hernán Lozano (CO-005)** | El detalle de la incapacidad dice **«al mínimo legal diario»**. El importe sigue siendo 142.350 |
| 6.4 | CO · periodo de **prima** → «Ver cálculo» | La base se lee **«1.646.999»**, con puntos de miles |
| 6.5 | CO · **Parámetros legales** con fecha `2026-12-01` | «Vigente desde» propone **16/07/2026**, no el 1 de enero |
| 6.6 | `us.admin` → escribe `/construandinas/inicio` | Sale el aviso de que no tienes acceso a esa empresa |
| 6.7 | Panel → suspende una empresa de prueba y entra | La pantalla de bloqueo dice **«Suspendida»**, no una fecha futura |
| 6.8 | CO · **Mi plan** | «Precio contratado», con su explicación |
| 6.9 | CO · **Novedades** → «Quitar» | Avisa de que una nómina cerrada que la incluya no cambia sola |
| 6.10 | CO · periodo de **prima** | Distintivo «No carga el costo a Finanzas» |
| 6.11 | **El menú lateral**: pulsa la flecha de plegar | Se queda **solo con los iconos**, y sigue así al recargar y al cambiar de pantalla |
| 6.12 | Con el menú plegado, pasa el ratón por un icono | Dice de qué pantalla es |
| 6.13 | La cabecera: recorre cinco pantallas cualesquiera | Mismo tamaño de título, el texto explicativo debajo y las acciones **a la derecha en la misma fila** |
| 6.14 | Desplázate hacia abajo en una pantalla larga | La cabecera **se queda arriba** |
| 6.15 | Botón **atrás** del navegador | Vuelve donde estabas |

---

## 9. Cómo entrar

| | Dirección |
|---|---|
| Aplicación | **http://localhost:4300** |
| Panel de la plataforma | http://localhost:4300/_admin |
| Empresa de Estados Unidos | http://localhost:4300/ambugroup/inicio |
| Empresa de Colombia | http://localhost:4300/construandinas/inicio |

| Empresa | Usuario | Contraseña | Rol |
|---|---|---|---|
| — | `superadmin` | `SuperAdmin.Demo-2026` | Super Admin |
| AmbuGroup LLC (EE. UU.) | `us.admin` | `Ambu.Demo-2026` | Administrador |
| AmbuGroup LLC | `us.hr` | `Ambu.Demo-2026` | RRHH |
| AmbuGroup LLC | `us.sup1` | `Ambu.Demo-2026` | Supervisor (Montego Bay) |
| AmbuGroup LLC | `us.sup2` | `Ambu.Demo-2026` | Supervisor (Doral) |
| Construcciones Andinas (CO) | `co.admin` | `Andinas.Demo-2026` | Administrador |
| Construcciones Andinas | `co.rrhh` | `Andinas.Demo-2026` | RRHH |
| Construcciones Andinas | `co.sup1` | `Andinas.Demo-2026` | Supervisor (Torre Chapinero) |
| Construcciones Andinas | `co.sup2` | `Andinas.Demo-2026` | Supervisor (Vía Soacha) |

Usa una ventana de incógnito por usuario, o cierra sesión entre uno y otro.

---

## 10. Repaso — Estados Unidos (`ambugroup`)

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 7.1 | Entrar como `us.admin` | Inicio de AmbuGroup, en **inglés** |
| 7.2 | Importes | **USD 1,250.00** |
| 7.3 | **Nómina** → periodo del 7 al 13 de diciembre, cerrado | 8 líneas |
| 7.4 | **Maria Lopez (US-002)** | 40 h ordinarias y 5 extra; total **1,140.00**; la extra a 1,5× = **180.00** |
| 7.5 | **Finanzas** | Los gastos de nómina del cierre **y** los cuatro de las compras nuevas |
| 7.6 | **Reportes** → nómina en Excel y PDF | Se descargan y cuadran con la pantalla |
| 7.7 | **Mi plan** | «United States Pro», hasta el **15/03/2027** |

---

## 11. Repaso — Colombia (`construandinas`)

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 8.1 | Entrar como `co.admin` | Inicio, en **español**, importes **COP 1.250.000** |
| 8.2 | **Nómina** | Tres periodos: noviembre informal (abierto), quincena de diciembre formal (**cerrada**, 8 líneas) y la prima del semestre (abierta) |
| 8.3 | Quincena → **Carlos Mejía (CO-001)** | Neto **885.461**, costo **1.353.884** |
| 8.4 | **Marta Quintero (CO-004)** | Turno de noche: recargo nocturno y extras nocturnas. Neto **1.213.488** |
| 8.5 | **Hernán Lozano (CO-005)** | Incapacidad **142.350**, neto **876.849** |
| 8.6 | **Ricardo Salas (CO-007)**, integral | Sin auxilio, sin prima, sin cesantías y **sin recargos**; sí vacaciones |
| 8.7 | **Laura Bernal (CO-008)**, aprendiz | **Sin ninguna provisión**, con su aviso |
| 8.8 | **Diana Restrepo (CO-002)** | **Sin auxilio de transporte**: gana 2,5 mínimos |
| 8.9 | **Paula Guzmán (CO-006)** | Con **Fondo de Solidaridad Pensional** |
| 8.10 | **Finanzas** | Los tres gastos de nómina del cierre suman **29.436.325**, y además están los **ocho** de compras y equipos |
| 8.11 | Periodo de **prima** · CO-001 | **823.584** |
| 8.12 | Tabla de la quincena | **Sin** columnas «Horas» ni «Tarifa/h»; la base se llama **«Neto»** |
| 8.13 | Tabla de noviembre (informal) | **Sí** tiene «Horas» y «Tarifa/h» |

---

## 12. Permisos del resto de la aplicación

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 9.1 | `co.sup1` | Solo ve Torre Chapinero |
| 9.2 | `co.sup1` → escribir `/construandinas/finanzas` | «Sin permisos» |
| 9.3 | `co.rrhh` | Sin Finanzas; puede recalcular pero **no cerrar** |
| 9.4 | `us.admin` → `/_admin/empresas` | No entra |
| 9.5 | `co.sup1` → **Marcar por trabajador** → F12 → `employees/` | **Sin** tarifas ni salario |
| 9.6 | `superadmin` → `/construandinas/nomina` | Sale la **franja de soporte** |

---

## 13. Lo que modifica datos — **hazlo**

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 10.1 | `co.admin` → **Usuarios** → crear uno con rol RRHH | Contraseña temporal, una sola vez |
| 10.2 | Entrar con él | Obliga a cambiarla |
| 10.3 | `co.rrhh` → **Novedades** → vacaciones de 3 días para Carlos Mejía | Queda registrada |
| 10.4 | Quincena → **Reabrir** → **Recalcular** | Pierde 3 días de salario y aparecen las vacaciones. Al reabrir desaparecen los **gastos de nómina** de Finanzas — **los de compras y equipos se quedan**, que no tienen nada que ver |
| 10.5 | **Cerrar periodo** | Vuelven los gastos de nómina, con las cifras nuevas |
| 10.6 | Quitar la novedad, reabrir, recalcular y cerrar | Vuelve a **885.461** en CO-001 |
| 10.7 | `co.rrhh` → **Parámetros legales**, fecha 2026-12-01 → cambiar un porcentaje y guardar | Avisa de que se guardó y desde cuándo rige. Recalcula y compruébalo. **Déjalo como estaba** |
| 10.8 | **Proyectos** → crear una obra, y luego desactivarla | Pregunta antes de desactivar |
| 10.9 | **QR**: marcar entrada y salida de alguien | Queda la jornada, con hora de Bogotá, sin duplicar al repetir |
| 10.10 | **Panel** → `/_admin` → nueva empresa, plan, primer administrador, suspender y reactivar | Lo mismo que la vuelta pasada: pregunta con «¿», la pantalla de bloqueo dice «Suspendida» y al reactivar vuelve con sus datos |

> Suspende la empresa **nueva**, no Construcciones Andinas.

---

## 14. Lo que ya sabemos que no hace (no es un fallo)

### Del módulo nuevo

- **La ficha de un equipo no crea un segundo gasto.** La compra FE-0912 deja su
  gasto de 7.450.000 y de ella *nace* la ficha de la Mezcladora. Es un gasto,
  no dos.
- **Los 320.000.000 de la Retroexcavadora no están en Finanzas.** Se compró a
  crédito: entra **cuota a cuota**, el día que se paga cada una. Lo mismo la
  torre grúa alquilada, que entra con su mensualidad.
- **Dotación, herramienta y maquinaria se cargan a Finanzas como
  «Herramientas».** Finanzas tiene su propia lista de categorías, más corta, y
  no se toca desde Compras.
- **No hay inventario por bodega.** Saber cuánta pintura queda exige consumos y
  conteos: es otro módulo. Esto responde cuánto se gastó y en qué.
- **No hay órdenes de compra con aprobación ni conciliación bancaria.** La
  aplicación registra que se pagó; no paga.
- **El Supervisor no puede crear una solicitud de compra.** Está decidido —una
  solicitud **sin importe** que el Administrador convierte en compra— y
  **todavía no construido**. No lo reportes como fallo.
- **El aviso de dotación cuenta días, no mira sueldos.** En Colombia la
  obligación es para quien gana hasta dos mínimos; quién tiene derecho lo
  decide quien entrega.
- **El adjunto de la compra se sube después**, no dentro del formulario: es el
  orden en que ocurre —se teclea lo que se pagó y luego se busca el papel—, y
  es el mismo patrón que la foto de una marcación.
- **El tablero no suma la nómina.** Son solo compras; mezclarlas daría un
  porcentaje que no se parece a ninguno de los dos.
- **Un mes sin compras no sale como cero: no sale.** Y una obra sin contrato no
  tiene porcentaje, porque un 0 % se leería como «no se ha gastado nada».
- **Los dos avisos de vencimiento no miran la misma ventana.** La pantalla de **Equipos** avisa de lo que vence en **30 días**; el **tablero**, en **60**. El tablero es la vista de lejos. Por eso la DR-405 del *backhoe* (01/04/2027) no sale en ninguno de los dos
  todavía.
- **Las descripciones de los gastos en Finanzas se guardan en español.** «Recibo
  o cuenta de cobro», «Nómina 07/12/2026 – 13/12/2026»: las escribe el servidor
  el día que se crea el movimiento y quedan guardadas, como los avisos del
  cálculo de la nómina. Traducirlas exige guardar un código por movimiento en
  vez de una frase. Está pendiente y decidido.
- **La app no calcula depreciación** ni decide si algo es deducible. Guarda el
  porcentaje y la clase que diga el contador, y avisa de las fechas.
- **Las referencias legales de la ficha** (RUNT, SOAT, artículo 137, DR-405,
  MACRS) son las que se documentaron al diseñar el módulo. **Hay que
  confirmarlas con el contador** antes de usarlas para declarar.

### De antes

- **Los avisos del cálculo salen siempre en español**, también en la interfaz
  en inglés: los escribe el motor al liquidar y quedan guardados en el
  desprendible. Pendiente y decidido.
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
  ahora sean las de 2026 (SMMLV 1.750.905, auxilio 249.095). El salario mínimo
  de 2026 viene del Decreto 1469 de 2025, estuvo suspendido, lo sostuvo el
  Decreto 0159 de 2026 de forma transitoria y la nulidad sigue en trámite:
  **hay que confirmarlo con el contador antes de liquidar de verdad.**
- **El Super Admin puede operar dentro de una empresa**: es soporte, queda
  registrado y la pantalla lo advierte con una franja.
- Un periodo de **prestaciones no carga su costo a Finanzas**.
- Los avisos de vencimiento **se imprimen en la consola** del contenedor en vez
  de enviarse por correo.

---

## 15. Cómo reportar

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

| Gravedad | Cuándo |
|---|---|
| **GRAVE** | Paga mal, **deja ver un importe a quien no debe verlo**, deja ver datos de otra empresa, deja hacer algo que el rol no debería, o impide terminar un flujo |
| **MEDIO** | Funciona pero confunde, da un mensaje incomprensible u obliga a un rodeo |
| **MENOR** | Estética, redacción, alineación, un texto sin traducir |

Al final, **di qué dejaste creado** (empresas, usuarios, obras, compras,
equipos, entregas) para poder limpiarlo, y cierra con **una frase**: ¿se puede
enseñar esto a un cliente tal como está, sí o no, y por qué?

> **Lo más importante de esta vuelta son dos cosas.** Una, que **ninguna cifra
> de dinero se le escape a un Supervisor**: el módulo nuevo está lleno de
> importes y él entra a dos de sus pantallas. Y dos, que **una compra deje
> exactamente un gasto en Finanzas**: ni cero ni dos. Si encuentras un gasto
> duplicado o uno que se quedó huérfano después de borrar la compra, eso es
> GRAVE aunque la pantalla se vea bien.
