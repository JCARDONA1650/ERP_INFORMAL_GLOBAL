# Fase 9 — Compras, materiales y equipos

**Rama:** `feature/compras` · **Fecha:** 5 de diciembre de 2026 · **Terminada**

Todo lo que la empresa paga **fuera de la nómina**: materiales, dotación,
herramienta y maquinaria. Cada compra queda con su proveedor, su soporte y su
obra, y llega a Finanzas con categoría en vez de como un gasto suelto escrito a
mano.

---

## 1. Qué es y qué no es

Finanzas ya acepta gastos por proyecto. Compras **no lo reemplaza**: es la
puerta estructurada para que ese gasto entre con proveedor, documento y
clasificación, y para que una máquina quede además como **activo** con sus
datos legales y sus vencimientos.

**Dentro:** compras con líneas, proveedores, catálogo de categorías, ficha de
equipo con lo que pide cada país, entregas de dotación y las gráficas nuevas
del tablero.

**Fuera, y es deliberado:** inventario por bodega (cuánta pintura queda),
órdenes de compra con flujo de aprobación, y conciliación bancaria. La app
registra que se pagó; no paga.

---

## 2. Decisiones

Las cuatro preguntas abiertas de la propuesta, resueltas. Son decisiones de
diseño, no de ley: si el negocio quiere otra cosa, se cambian.

| Pregunta | Decisión | Por qué |
|---|---|---|
| ¿El Supervisor registra compras? | **No: solicita.** Crea una solicitud **sin importe** que el Administrador convierte en compra *(decidido, todavía sin construir)* | El Supervisor no ve dinero en ninguna pantalla. Dejarle teclear importes rompe esa línea, que hasta ahora se ha sostenido |
| ¿Hace falta inventario? | **No en esta fase** | Saber cuánta pintura queda exige consumos y conteos por obra: es otro módulo. El gasto por obra responde casi todo |
| ¿Y las máquinas alquiladas? | **Ficha de equipo sin activo ni depreciación**, con su contrato y su gasto recurrente | En construcción se alquila mucho. Como gasto suelto se pierde cuánto cuesta cada máquina |
| ¿Qué vida útil se usa? | **Parámetro por empresa**, con el valor por defecto del país | Igual que el salario mínimo: la app lo aplica, el contador lo fija |

Y dos que vienen de cómo está hecho el resto:

**La moneda no se elige.** Cada compra hereda la de su empresa, como las obras.
Si se pagó en otra, se guarda el monto original y la tasa, y los totales suman
siempre en la moneda de la empresa. Nunca se suman pesos con dólares.

**«Formal» o «informal» describe el soporte, no el régimen de nómina.** Una
empresa que liquida nómina informal puede comprar con factura, y al revés. El
tablero los separa para ver cuánto del gasto es deducible, pero registrar sin
factura nunca se bloquea: en obra se compra con recibo todos los días.

---

## 3. Modelo de datos

Siete tablas, todas con `company_id` y filtradas por el mismo middleware que ya
usan obras y nómina.

| Modelo | Campos | Relaciones |
|---|---|---|
| `Supplier` | `tax_id`, `name`, `contact`, `city`, `active` | Empresa; único (empresa, documento) |
| `PurchaseCategory` | `name`, `kind`, `active` | Empresa |
| `Purchase` | `date`, `doc_type`, `doc_number`, `subtotal`, `tax`, `total`, `original_currency`, `fx_rate`, `attachment`, `notes` | Empresa, proveedor, obra, categoría, **gasto (1:1)**; único (empresa, proveedor, número) |
| `PurchaseLine` | `description`, `qty`, `unit`, `unit_price`, `amount` | Compra |
| `PpeDelivery` | `item`, `size`, `quantity`, `delivered_on`, `signed`, `notes` | Empresa, trabajador, obra, línea de compra (opcional) |
| `Asset` | `kind`, `brand`, `model`, `year`, `serial`, `cost`, `in_service_on`, `status`, `hourmeter`, `country_data` | Empresa, compra, obra |
| `AssetEvent` | `type`, `date`, `due_on`, `cost`, `notes` | Activo; su costo crea un gasto |

**`country_data` es un JSON validado por esquema**, igual que los parámetros
legales: RUNT, GPS y SOAT en Colombia; condado, cuenta DR-405 y clase MACRS en
Estados Unidos. Así no hay veinte columnas vacías para el país que no es.

**La compra no duplica el gasto.** Crea **uno** en Finanzas y lo deja
enlazado: editarla lo actualiza, borrarla lo borra. El gasto sabe que viene de
una compra y la pantalla de Finanzas no deja editarlo a mano, igual que ya pasa
con el de la nómina.

---

## 4. Lo que pide cada país en una máquina

La app **registra y avisa**; no calcula impuestos. Los porcentajes y los topes
van como parámetros por país, igual que los de nómina, y los confirma el
contador.

**Común:** tipo, marca, modelo, año, serial o VIN, serial del motor, fecha de
compra y de puesta en servicio, costo, proveedor y factura, forma de pago
(contado, crédito o leasing), horómetro, obra, póliza, mantenimientos y estado.

**Colombia:** registro en el RUNT (RNMA) con su código, tarjeta de registro y
placa, GPS con su IMEI, SOAT con vencimiento si circula por vía pública,
declaración de importación, y el tope de depreciación del artículo 137 del ET.

**Estados Unidos:** la maquinaria de obra que no circula **no lleva título**;
la prueba de propiedad es el *bill of sale* y el serial. Lo que sí hay es la
declaración **DR-405** de bienes muebles ante el condado, cada año antes del
1.º de abril, con su número de cuenta; el *sales tax* pagado, que entra en el
costo; y la clase MACRS que decida el contador.

> Las fechas que la app vigila —SOAT, pólizas, DR-405— se avisan como ya se
> avisa el vencimiento de un plan. Lo que no hace es decidir si algo es
> deducible: eso lo dice el contador.

---

## 5. Permisos

| Acción | Administrador | RRHH | Supervisor |
|---|---|---|---|
| Ver compras y montos | Sí | No | No |
| Registrar una compra | Sí | No | **Solicitar**, sin importe *(sin construir)* |
| Proveedores | Crear y editar | No | No |
| Ver la ficha de un equipo | Sí | No | De su obra, **sin costo** |
| Ver el tablero de compras | Sí | No | No |
| Horómetro y mantenimiento | Sí | No | De su obra |
| Entregar dotación | Sí | Sí | En su obra, a la gente de su obra |

Todo queda en la bitácora, como los movimientos de Finanzas.

---

## 6. Las tres entregas

Cada una se puede usar sola.

**Entrega 1 — Compras y proveedores.** Proveedores, categorías, compras con
líneas y adjunto, y el gasto automático en Finanzas. Pantallas de Compras y
Proveedores.

**Entrega 2 — Equipos.** Ficha de activo con los datos de su país, eventos,
cuotas de crédito o leasing y avisos de vencimiento.

**Entrega 3 — Dotación y tablero.** Entregas por trabajador y las cinco
gráficas nuevas: gasto por mes y clase, costo por obra contra el contrato, top
de proveedores, formal contra informal, y activos con sus vencimientos.

---

## 6.1 Cómo quedó la entrega 2

**La máquina es una ficha, no un gasto.** Una retroexcavadora no se acaba
cuando se paga: tiene seriales que probar, un registro que mantener, pólizas
que vencen, mantenimientos que cuestan y un horómetro que dice cuánto ha
trabajado.

**Lo que cuesta entra el día que se paga.** Una máquina a crédito no entra de
golpe el día de la compra: entra cuota a cuota. Cada evento con costo deja
**un** gasto en Finanzas, con la fecha del evento y cargado a la obra donde
está la máquina. Si la máquina no está en ninguna obra, el costo no se guarda
a medias: se dice que no se sabe a cuál cargarlo.

**Lo que mueve la ficha lo mueve el evento.** Una lectura sube el horómetro
—nunca lo baja, que un horómetro no camina hacia atrás— y una baja deja la
máquina dada de baja. No lo repiten ni la pantalla ni la API.

**El aviso no es ruido.** De cada tipo y máquina se avisa solo del último: una
póliza renovada no sigue avisando por la vieja. Y de una máquina dada de baja
no se avisa nada.

| Qué | Dónde |
|---|---|
| Modelos `Asset` y `AssetEvent` | `purchases/assets.py` |
| Campos de cada país | `purchases/asset_schema.py` |
| Evento, su gasto y la ficha que mueve | `purchases/services.py` · `register_event` |
| Ficha a partir de la compra | `purchases/services.py` · `asset_from_purchase` |
| API, permisos y esquema del país | `api/assets.py` |
| Pantalla | `frontend/src/app/features/purchases/assets-page.ts` |

**Endpoints:** `GET/POST/PATCH /api/t/<empresa>/assets/`,
`GET /api/t/<empresa>/assets/schema/` (lo que pide el país),
`GET /api/t/<empresa>/assets/alerts/` (lo que vence),
`GET/POST /api/t/<empresa>/assets/<id>/events/`.

**Lo que el Supervisor no ve ni puede.** Los importes no se ocultan en la
pantalla: el servidor no los manda. Tampoco crea ni edita fichas, solo ve las
de **sus** obras, y de los eventos únicamente puede anotar el horómetro y el
mantenimiento. Si un importe llega por la API y no por la pantalla, se ignora.

**Dos errores que encontraron las pruebas con datos reales.**

1. `AssetEvent` no lleva `company_id` —lo lleva su máquina—, así que el aviso
   de vencimientos devolvía los de **todas** las empresas. Se filtra por
   `Asset.objects`, que sí es del inquilino.
2. El aviso recortaba por plazo **antes** de quedarse con el último de cada
   tipo. Con eso, renovar el SOAT hasta el año que viene no callaba el aviso
   del que estaba venciendo: el nuevo quedaba fuera del plazo y el viejo
   seguía siendo el único candidato. Ahora se elige el último y **después** se
   mira el plazo.

Las dos tienen su prueba, y las dos se comprobaron quitando el arreglo.

**Lo que no hace:** no calcula depreciación ni decide si algo es deducible.
Guarda el porcentaje y la clase que diga el contador, y avisa de las fechas.

---

## 6.2 Cómo quedó la entrega 3

### Dotación

**Comprar cascos deja un gasto; entregarlos deja una responsabilidad.** Son dos
cosas y por eso son dos tablas: una caja de seis pares de botas comprada el
lunes se reparte entre seis personas el jueves. La entrega guarda quién, qué,
qué talla, cuándo, en qué obra y si firmó —que es la prueba—, y puede quedar
enlazada a la línea de la compra de la que salió.

**El enlace con la compra es opcional a propósito.** En obra se entrega lo que
había en la bodega; exigir la factura para poder registrar la entrega haría que
no se registre ninguna.

**A quién le toca.** En Colombia la dotación es obligación: el artículo 230 del
CST la manda tres veces al año —30 de abril, 31 de agosto y 20 de diciembre—
para quien gana hasta dos salarios mínimos. La aplicación **cuenta los días
desde la última entrega** y nombra a quien lleva más de cuatro meses, o a quien
nunca ha recibido nada. **Quién tiene derecho lo decide quien entrega**, que es
el que conoce el contrato: la app no mira sueldos para esto.

**El Supervisor entrega.** Es el que está delante de la caja de botas. Entrega
en sus obras y a la gente de sus obras, y ve solo eso. No hay importes que
esconder: una entrega no los tiene.

### El tablero

Cinco preguntas con respuesta, en una sola petición
(`GET /api/t/<empresa>/purchases/overview/`), siempre en la moneda de la
empresa:

| # | Pregunta | Cómo se ve |
|---|---|---|
| 1 | ¿En qué se va la plata y cuándo? | Barras apiladas por mes y clase |
| 2 | **¿Esta obra todavía deja algo?** | Lo comprado contra lo contratado, por obra |
| 3 | ¿A quién le compro? | Los proveedores que más pesan |
| 4 | ¿Cuánto de esto es deducible? | Con factura contra con recibo |
| 5 | ¿Qué máquina me va a costar dinero? | Equipos en uso y lo que vence |

**La segunda es la que decide**, y por eso está arriba del todo: es la única
que compara con un número que no sale de las compras. Son **solo compras**: la
nómina tiene su propia pantalla y mezclarlas daría un porcentaje que no se
parece a ninguno de los dos.

**Lo que el tablero no inventa.** Un mes sin compras no sale como un cero, sale
como que no está: no se compró. Una obra sin contrato no tiene porcentaje, y
no un 0 %, que se leería como «no se ha gastado nada». Y si no hay compras en
el rango, no se dibuja una gráfica vacía.

Las gráficas son SVG y barras de CSS escritas a mano, sin librerías, como la de
Finanzas.

| Qué | Dónde |
|---|---|
| Modelo `PpeDelivery` y «a quién le toca» | `purchases/ppe.py` |
| Las cinco consultas del tablero | `purchases/overview.py` |
| API de dotación y permisos | `api/ppe.py` |
| Endpoint del tablero | `api/purchases.py` · `PurchaseOverviewView` |
| Pantallas | `frontend/src/app/features/purchases/ppe-page.ts` · `purchases-dashboard.ts` |

---

## 6.3 Lo que encontró la cuarta vuelta de QA

Doce hallazgos. El grave y tres medios eran fallos de verdad; el resto,
redacción y formato. Lo que se arregló:

**El adjunto de la compra no existía.** La API y el método del servicio
estaban desde la entrega 1, y la pantalla no: no había dónde pulsar. Peor, la
guía de QA decía que sí. Ahora la tabla tiene su columna, con «Adjuntar»,
«Cambiar» y «Ver», y el soporte se sube después de registrar la compra, que es
el orden en que ocurre.

**Un dato de país mal tecleado borraba el que había.** El campo numérico del
navegador tira lo que no sabe leer, así que «siete coma cinco» dejaba la
casilla vacía y al guardar se perdía el 10,0 sin que nadie lo dijera. Los
campos numéricos del país son ahora de texto con teclado decimal: lo escrito
se queda a la vista y el servidor responde si no es un número —que ya sabía
hacerlo, pero nunca llegaba a ejecutarse—.

**«Próximo vencimiento» usaba otra regla que el aviso.** La ficha tomaba el
`due_on` menor, así que un SOAT ya renovado seguía saliendo como el próximo
hasta que pasara su fecha. Ahora, como el aviso: el último de cada tipo y
después el más cercano. Es la misma lección de la entrega 2, en otro sitio.

**El mismo NIT con y sin dígito de verificación eran dos proveedores**, y con
eso la misma factura se podía registrar dos veces. Se compara por una clave
—«901555777-1» y «901555777» son el mismo NIT—, cuidando que el guion de un
EIN estadounidense no se confunda con un dígito de verificación.

**El Supervisor veía que hay cuotas.** Sin importes, pero una «Cuota» en la
historia sigue diciendo que hay un crédito y cada cuánto se paga. La línea
quedó en lo que la máquina **hace** frente a lo que **cuesta**: el Supervisor
no ve los eventos financieros ni el identificador del gasto.

Lo demás: la cantidad «20.000» que se leía como veinte mil, el formulario de
dotación que se abría fuera de la pantalla, el porcentaje del tablero que solo
estaba en el `aria-label`, los decimales con punto, el horómetro sin separador
de miles, «Nov 26» que parecía un día, «COP 0» en una máquina alquilada, la
lectura menor del horómetro que se guardaba sin decir nada, la baja sin
confirmar, las obras del tablero ordenadas por nombre en vez de por peso, los
mensajes de «falta algo» que no decían qué, y nueve textos que seguían en
español en la vista en inglés.

**Dos cosas reportadas que ya estaban bien:** la cabecera de «Marcar por
trabajador» y el `404` de `/notifications/`. Las dos se arreglaron en la vuelta
anterior; lo que se vio fue el paquete viejo en caché.

**Y una lección de las pruebas:** dos clases nuevas heredaban de una clase que
*es* una prueba, con lo que volvían a correr toda la suite de la madre con otro
montaje. Separadas en una base sin pruebas, como ya hacía `purchases/tests.py`.

---

## 7. Riesgos

**Doble registro.** Alguien carga la compra aquí y otra vez como gasto suelto.
Se marca en Finanzas el gasto que viene de una compra y no se deja editar allí;
al crear uno manual parecido —mismo proveedor, monto y fecha— se avisa.

**Datos legales que cambian.** SOAT, GPS y topes de depreciación son
parámetros por país, no constantes en el código. Misma lección que la nómina.

**Datos sensibles.** El SSN de un proveedor persona natural en Estados Unidos
se guarda cifrado y se muestra enmascarado. Los datos bancarios del proveedor
**no se guardan**: la app registra que se pagó, no ejecuta el pago.

---

## 8. Estado

- [x] **Entrega 1 — Compras y proveedores.** Hecha. Modelos, API, las dos
      pantallas y la demostración comprando. El adjunto se sube aparte del
      formulario, como la foto de una marcación: primero se registra lo que se
      pagó y después se busca el papel.
- [x] **Entrega 2 — Equipos.** Hecha. Ficha de activo con los datos de su
      país, historia de la máquina, cuotas de crédito o alquiler que entran a
      Finanzas el día que se pagan, y avisos de vencimiento. Es la única
      pantalla de Compras en la que entra el Supervisor: ve la máquina de su
      obra y apunta el horómetro y el mantenimiento, **sin importes**.
- [x] **Entrega 3 — Dotación y tablero.** Hecha. Entregas por trabajador con
      talla, firma y aviso de a quién le toca, y las cinco gráficas del tablero.

Fuentes de los requisitos legales: Resolución 12335 de 2012 y Resolución 1068
de 2015 (RUNT/RNMA), Decreto 723 de 2014 (GPS), artículo 137 del Estatuto
Tributario y Oficio DIAN 2217 de 2019, Decreto 1089 de 2020 (IVA en activos
fijos), FLHSMV RS-66, Florida DOR DR-405, tabla de clases MACRS e IRS
Publication 946. **Hay que confirmarlas con el contador antes de usarlas para
declarar.**
