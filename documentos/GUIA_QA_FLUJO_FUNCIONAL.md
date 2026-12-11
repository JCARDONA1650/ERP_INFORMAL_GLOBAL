# Guía de QA — revisión del flujo funcional

**Decimotercera vuelta.** La más grande en mucho tiempo, y es toda tuya: los
dos MEDIO y los dos MENOR que encontraste, **más el inventario completo de
inglés** que levantaste pantalla por pantalla.

Ese inventario era el trabajo que faltaba. Lo tienes aquí entero, hecho.

## Lo que se tocó

**Los dos MEDIO**

1. **«Marcar por trabajador» ya funciona para el Administrador.** La causa era
   fina: el selector guardaba el identificador interno de Angular («1: 3») y
   el código lo leía como si fuera el número de la obra. Salía `NaN`, el
   formulario se quedaba sin obra y la pantalla no pintaba nada más. Al
   Supervisor con una sola obra no le pasaba **porque su obra se elige sola,
   sin tocar el selector**: por eso llevaba vueltas escondido.
2. **Dos modos de nómina ya no cubren la misma semana.** Informal y «Estados
   Unidos por hora» calculan distinto pero pagan el mismo tiempo trabajado, así
   que ahora cuentan como un solo modo al comprobar que dos periodos no se
   pisen. Las prestaciones no: la prima y las cesantías del mismo semestre son
   dos pagos distintos y conviven.

**Los dos MENOR**

3. **El aviso de cruce ya no espera a que la otra tenga líneas.** Una
   liquidación recién creada no ha pagado nada, pero va a cubrir a la misma
   gente en cuanto alguien pulse «Recalcular»: eso es justo lo que hay que
   avisar antes, no después.
4. **Un evento de equipo vacío ya no se guarda**, y uno mal apuntado **se puede
   quitar**, con su gasto si lo tenía. El tuyo del Backhoe loader ya no está.

**El inglés**

5. **Las preguntas de confirmación se traducen.** No lo hacían *por diseño del
   traductor*: trabaja sobre lo que Angular pinta, y el cuadro del navegador no
   es parte del DOM. Ahora pasan por el diccionario antes de preguntarse, y son
   las que más importan: las que desactivan a alguien o se llevan un gasto.
6. **Unas cincuenta frases más** del inventario: parámetros legales casi
   entero, compras, dotación, equipos, proveedores, reportes, membrete, los
   mensajes del servidor que listaste y el pie de página.
7. **Los meses ya salen en el idioma de la pantalla.** «7 dic — 13 dic 2026»
   tomaba el idioma del navegador, no el de la aplicación.
8. **Los nombres de las descargas también.** `attendance_…xlsx`,
   `payroll_38.pdf`, `payslip_Maria Lopez.pdf`. El nombre de la persona no se
   traduce, claro.
9. **«Falta el proveedor, la categoría y la obra»** ya no sale a medias: las
   piezas se traducen una a una y la frase se arma después, porque depende de
   qué falte.

**Lo que no era idioma, sino país** — esto lo encontraste tú de paso y es lo
que más valor tenía de la lista:

10. **El SOAT ya no se ofrece fuera de Colombia**, ni por pantalla ni por la
    API. Allí ese trámite no existe.
11. **La certificación laboral dice EIN en Estados Unidos**, no NIT. Una
    certificación que diga «identificada con NIT» allí no la acepta nadie.
12. **El balance de prestaciones no se ofrece en Estados Unidos.** Prima,
    cesantías e intereses no existen allí: el reporte salía siempre vacío y su
    explicación hablaba de «la prima» y «el semestre».

**Y tres cosas de formato que listaste**

13. La hoja del Excel ya no se llama «Prestaciones  provisionado y li».
14. «Contrato: 310000.00 USD · Facturado: 0.0%» ahora es «Contrato: 310.000 USD
    · Facturado: 0 %».
15. Las cifras de la muestra del membrete salen formateadas, como en el
    documento de verdad.

> **Lo que sigue en español a propósito:** el **contenido** de los documentos
> (desprendible, nómina, asistencia, prestaciones, certificación, finanzas).
> Es la decisión de siempre y no ha cambiado. Lo que sí se arregló es el
> **nombre del archivo**, que no es contenido: se ve en la carpeta de
> descargas, no dentro del papel.

---

## 1. Antes de empezar

```bash
docker compose up -d
docker compose restart web
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --reset
cd frontend && npm start
```

**El entorno está como lo dejaste, y limpio:** Construandinas con 12
trabajadores y 3 periodos (la prima es ahora la id 58, la que volviste a
crear); AmbuGroup con 10 y su semana cerrada; **ningún evento vacío**. El
servidor está reiniciado con el código de hoy.

---

## 2. «Marcar por trabajador», con el Administrador

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.1 | Como **`us.admin`** (o `co.admin`), ir a **Marcar por trabajador** | Sale el selector de obra, vacío |
| 1.2 | Elegir una obra | **Aparece todo**: el buscador, la lista de trabajadores de esa obra, la acción y el botón |
| 1.3 | Mirar el selector | **Sigue mostrando la obra elegida**. Antes se quedaba en blanco |
| 1.4 | Elegir un trabajador y cambiar de obra | El trabajador **se olvida**: no se puede mandar a alguien de otra obra |
| 1.5 | Marcar de verdad a alguien, con foto si la obra la pide | Se registra, con su mensaje |
| 1.6 | Con **`us.sup1`** (una sola obra) | Como siempre: la obra viene elegida y el formulario está listo |

---

## 3. Dos modos de nómina en la misma semana

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.1 | En **AmbuGroup**, con la semana 07–13/12 cerrada en «United States hourly», crear una **Informal** de esas mismas fechas | **No la crea**: «It overlaps the «United States hourly» settlement from 07/12/2026 to 13/12/2026 for all projects…» |
| 2.2 | Leer el final del mensaje | Como está cerrada: «**It is closed: if it has to be redone, reopen it.**» |
| 2.3 | En **Construandinas**, con la prima del semestre creada, crear unas **cesantías** del mismo rango | **Sí la crea**: son dos pagos distintos |
| 2.4 | Y la quincena de nómina conviviendo con la prima | Como siempre |
| 2.5 | **Borra las cesantías de prueba** | — |

---

## 4. El aviso de cruce, sin recalcular la otra

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | En Construandinas, mete a alguien en dos obras. Borra la prima de todos los proyectos y crea una por obra, las dos del 01/07 al 31/12 | Las crea |
| 3.2 | Recalcula **solo la primera** | Esa persona sale con su prima |
| 3.3 | Ábrela y mira su línea | **Ya avisa**, aunque la otra esté vacía y nunca se haya recalculado. Esto es lo que antes no pasaba |
| 3.4 | Recalcula también la segunda y ábrela | También avisa, nombrando la otra obra |
| 3.5 | Borra una de las dos y abre la que queda | El aviso **desaparece** |
| 3.6 | **Deja todo como estaba** | — |

---

## 5. Los eventos de un equipo

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 4.1 | **Equipment** → History → «Record» sin llenar nada | «Escribe al menos el detalle, el costo o la lectura: el tipo y la fecha solos no dicen qué pasó.» (en inglés, si la empresa lo es) |
| 4.2 | Un evento de **horómetro** sin lectura | Pide la lectura |
| 4.3 | Una **cuota** sin costo | Pide el costo |
| 4.4 | Una **póliza** sin fecha de vencimiento | Pide hasta cuándo cubre |
| 4.5 | Un **mantenimiento con detalle** | Se guarda |
| 4.6 | En la tabla de History, un evento cualquiera | Tiene «**Quitar**» (solo el Administrador) |
| 4.7 | Quitar uno **con costo** | Avisa de que su gasto en Finanzas se va con él, y al aceptar **desaparecen los dos** |
| 4.8 | Como **Supervisor**, mirar History | **No ve «Quitar»** |

---

## 6. El país, no el idioma

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | **AmbuGroup** → Equipment → History → tipos de evento | **No está «SOAT»**. Sí «Maintenance», «Hour meter reading», «Instalment»… |
| 5.2 | **Construandinas** → lo mismo | **Sí está el SOAT**: allí existe |
| 5.3 | AmbuGroup → **Reports** | **No está el balance de prestaciones.** Sí la certificación laboral, que existe en los dos países |
| 5.4 | Construandinas → Reportes | El balance de prestaciones sigue ahí |
| 5.5 | AmbuGroup → bajar una **certificación laboral** y abrirla | Dice «**EIN** 00-0000000», no NIT |
| 5.6 | Construandinas → lo mismo | Dice «NIT …» |

---

## 7. El inglés, otra vez entero

Este es el recorrido que hiciste tú. **Repítelo igual**, porque lo que se
tradujo es largo y pudo quedar algo a medias o traducido de forma rara. El
texto que te sobre, cópialo tal cual.

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 6.1 | **Las preguntas de confirmación**: desactivar una obra, un trabajador, un usuario, un proveedor; quitar una compra, una entrega, un evento, una novedad; borrar un periodo; dar de baja un equipo | **Todas en inglés**, pregunta y consecuencia |
| 6.2 | **Parámetros legales** entero | En inglés: títulos, ayudas, «In force from» y la explicación larga del final |
| 6.3 | **Compras**: el filtro «Kind», el distintivo «Receipt», «Choose…», las categorías, el placeholder de unidad | En inglés |
| 6.4 | Guardar una compra vacía | «Missing the supplier, the category and the jobsite.» **entera** en inglés, sin mezclar |
| 6.5 | **Dotación**: «Choose…», el placeholder, la validación | En inglés |
| 6.6 | **Equipos**: «Details», el placeholder del nombre | En inglés |
| 6.7 | **Finanzas**: el título del formulario al editar un gasto | «Edit expense» |
| 6.8 | **Nómina**: la cabecera del periodo | «Dec 7 — Dec 13, 2026», con los meses en inglés |
| 6.9 | El paginador de cualquier lista | «Page 1 of 2» |
| 6.10 | **Mi plan** | «USD 449.00 / month» |
| 6.11 | El **pie de página** en el ingreso y en «Change password» | «Systems Engineer» |
| 6.12 | Los **nombres de las descargas** | `attendance_…`, `payroll_38.pdf`, `payslip_Maria Lopez.pdf`, `benefits_…`, `certificate_…`, `finance_global.xlsx`, `ledger_…` |
| 6.13 | Los **mensajes del servidor** que listaste: ajuste sin motivo, fechas al revés, compra sin líneas, proveedor sin documento, reporte sin fechas, usuario repetido | En inglés |
| 6.14 | Recorre **todo** AmbuGroup otra vez | Lo que siga en español, cópialo. Lo de **dentro** de los documentos no cuenta: eso sigue en español a propósito |

---

## 8. Repaso corto

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 7.1 | Construandinas: recalcular y cerrar la quincena 01–15/12 | Carlos **1.090.665** · 3 gastos · **36.215.151** |
| 7.2 | El integral inválido en quincena, prima y cesantías | Como en las dos vueltas anteriores |
| 7.3 | Los bloqueos de cruce de la vuelta pasada | Siguen |
| 7.4 | Borrar un periodo abierto; el cerrado sin botón | Sigue |
| 7.5 | El Excel de prestaciones: el nombre de la hoja | «Prestaciones provisionado y», sin cortar una palabra a la mitad |
| 7.6 | El **Resumen financiero** en PDF | «Contrato: 310.000 USD · Facturado: 0 %» |
| 7.7 | La **muestra del membrete** | Las cifras con separador de miles, como el documento de verdad |

---

## 9. Lo que ya sabemos (no lo reportes otra vez)

### Pendiente, para después del piloto

- **La campana de «Avisos» está siempre vacía.** Es el pendiente con más
  sustancia que queda.
- **Las fechas en inglés salen dd/mm/aaaa** en vez de mm/dd/aaaa. Los **meses
  abreviados** ya se arreglaron; el orden de las cifras, no.
- **«Guardado: 1 valor(es), vigentes desde 2026-07-16.»**
- **«Volver al oficial» se aplica sin pulsar «Guardar».**
- **El salario en la ficha se ve como «1750905.00»**, sin formato.
- **«My plan» enseña claves crudas**: «projects», «human resources users».
- **En móvil (390 px), Finanzas se desborda.**
- **La página pública de marcación lista los nombres** de los trabajadores.
- **`PATCH` de `active` en un trabajador responde 200 y no cambia nada.**

### Para el montaje del servidor (no lo reportes)

- **Dominio con HTTPS**, **copias de seguridad probadas** y **el tope de
  intentos en Redis**.

### Decisiones, no fallos

- **El contenido de los documentos sale en español** también con la interfaz en
  inglés. El nombre del archivo, no: ese ya va en inglés.
- **El precio que ves es la tarifa de lista**, y no hay pasarela de pago.
- **Un plan sin tarifa dice «Consultar».**
- **El trabajador no tiene usuario**: marca con QR.
- **El desprendible se baja y se reparte a mano.**
- **Los avisos del cálculo salen siempre en español** y quedan guardados.
- **Hay asistencia de días futuros** (14 y 15 de diciembre).
- **El tope de nóminas al mes es del plan.**
- **No calcula retención en la fuente**, ni nómina electrónica, ni PILA, ni la
  indemnización por despido.
- Los **trabajadores por hora** salen en prestaciones con un aviso y sin cifra.
- Las **vacaciones** se calculan en dinero, no en días hábiles.
- Un periodo de **prestaciones no carga su costo a Finanzas**.
- **No calcula depreciación** ni decide si algo es deducible.
- Las **cifras legales colombianas son de demostración** (SMMLV **1.750.905**,
  auxilio **249.095**, integral **13 SMMLV**): confirmarlas con el contador.
- **El Super Admin puede operar dentro de una empresa**: es soporte y queda
  registrado.
- **El Supervisor no puede crear una solicitud de compra**, ni tiene la
  pantalla de Trabajadores.
- Los avisos de vencimiento **se imprimen en la consola**.

---

## 10. Cómo reportar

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
| **GRAVE** | Paga mal, deja ver dinero a quien no le corresponde, deja ver datos de otra empresa, deja hacer algo que el rol no debería, o deja una empresa en la que no puede entrar nadie |
| **MEDIO** | Funciona pero confunde, da un mensaje incomprensible u obliga a un rodeo |
| **MENOR** | Estética, redacción, alineación, un texto sin traducir |

Al final, **di qué dejaste creado** y cierra con **una frase**.

> **Dos cosas más, por si te sobra tiempo.** Una: el inventario de inglés que
> hiciste es el tipo de trabajo que más ha rendido en trece vueltas —una lista
> completa en vez de un hallazgo suelto por vuelta—. Si al terminar esta te
> queda hueco, **haz lo mismo con la campana de «Avisos»**: qué debería avisar
> y cuándo, según lo que ya existe en la aplicación (vencimientos de equipos,
> plan por vencer, marcaciones fuera de zona, salarios bajo el mínimo). Dos: si
> algo de lo traducido suena raro en inglés, dilo aunque esté «traducido»; que
> esté en el idioma no quiere decir que esté bien escrito.
