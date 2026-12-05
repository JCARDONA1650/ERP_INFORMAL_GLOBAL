# Guía de QA — revisión del flujo funcional

**Tercera vuelta.** La segunda encontró una cifra que pagaba de menos y once
cosas más. Todas están arregladas, y además se rehízo la cabecera de todas las
pantallas. Esta guía sirve para tres cosas:

1. **Comprobar lo arreglado** (sección 2), que es lo más importante.
2. **Mirar la cabecera nueva**, que cambió en las quince pantallas (sección 3).
3. **Recorrer el resto** por si algo se rompió por el camino.

**Para quien revisa:** esto se recorre **desde el navegador**, sin tocar el
código ni la consola. No necesitas el repositorio. Tu trabajo es **usar la
aplicación como la usaría una persona** y anotar lo que no cuadre.

**Reglas:**

1. **No arregles nada.** Anota y sigue.
2. **No inventes cifras esperadas.** Donde esta guía dice un número, compáralo;
   donde no, juzga si lo que ves es coherente y explicable.
3. **Antes de reportar un fallo, lee la sección 12** («Lo que ya sabemos que no
   hace»). Lo que está ahí es una decisión, no un error.
4. Usa el **formato de reporte de la sección 13**.
5. **Haz también los pasos que modifican datos.** Es una máquina local: se
   puede romper y se vuelve a crear con un comando.

---

## 1. Antes de empezar

El dueño del proyecto deja esto corriendo:

```bash
docker compose up -d
docker compose exec web python manage.py seed_demo
cd frontend && npm start
```

Abre **http://localhost:4300**. Tiene que cargar el ingreso con el nombre
**ERP INFORMAL GLOBAL**.

- **El puerto 4300 es la aplicación.** El **9010** es el servidor: ahí solo
  verás una página mínima de Django. No sirve para esta revisión.
- **Vacía la caché o usa una ventana nueva.** Casi todo lo de esta vuelta es
  interfaz: con la versión vieja en memoria no se ve.

---

## 2. Lo que cambió desde tu revisión anterior

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 0.1 | CO · quincena de diciembre · **Carlos Mejía (CO-001)** → «Ver cálculo» | La **hora extra dominical diurna** sale a **14.574**, no a 13.557. Es la cifra que calculaste: 1 + 0,90 + 0,25 veces la hora |
| 0.2 | CO · **Parámetros legales**, fecha `2026-12-01` | **Ya no existen** los campos «Extra dominical diurna» ni «Extra dominical nocturna». Se componen del recargo dominical y del de la extra, para que no haya dos números que mantener |
| 0.3 | CO · quincena · **Hernán Lozano (CO-005)** | El detalle de la incapacidad dice **«al mínimo legal diario»**, no «al 66,67 %». El importe sigue siendo 142.350 |
| 0.4 | CO · periodo de **prima** → «Ver cálculo» | La base se lee **«1.646.999»**, con puntos de miles |
| 0.5 | CO · **Parámetros legales** con la fecha en `2026-12-01` | El campo **«Vigente desde»** propone **16/07/2026** (el tramo que rige ese día), no el 1 de enero. Cambia un porcentaje, guarda, y el valor **sí cambia** y pasa a decir que es propio de la empresa |
| 0.6 | Entra como **`us.admin`** y escribe `http://localhost:4300/construandinas/inicio` | Ahora **sí** sale el aviso de que no tienes acceso a esa empresa, aunque solo tengas una |
| 0.7 | Panel → suspende una empresa de prueba y entra a ella | La pantalla de bloqueo dice **«Suspendida»**, no «VENCIÓ EL …» con una fecha futura |
| 0.8 | CO · **Mi plan** | El precio se llama **«Precio contratado»** y explica que es el del día en que se contrató |
| 0.9 | Panel → **Planes** → poner precio | El formulario abre **con el precio que ya tiene**, no en cero |
| 0.10 | Panel → **Resumen** | La empresa desactivada `andinas` **ya no aparece** entre las que vencen |
| 0.11 | CO · **Novedades** → «Quitar» | La confirmación avisa de que una nómina cerrada que la incluya **no cambia sola** |
| 0.12 | CO · abrir el periodo de **prima** | Dentro del periodo, junto al título, el distintivo **«No carga el costo a Finanzas»** |
| 0.13 | Panel → **Nueva empresa** | El formulario **se desplaza a la vista** al abrirse y los campos se ven como campos, no como texto suelto |
| 0.14 | CO · **Proyectos**, sin supervisores asignados | El aviso manda a **«Usuarios»**, no al panel técnico de Django |

**Nota sobre el paso 0.6 de la vuelta anterior:** tenías razón, estaba mal
redactado por mi parte. Un supervisor **no tiene pantalla de Trabajadores**: la
fuga era solo por API. Para comprobarla ahora, entra como `co.sup1`, abre
**Marcar por trabajador** —que sí carga la lista— y mira en F12 → Red la
respuesta de `employees/`: **no debe traer** `monthly_salary`, `hourly_rate` ni
`daily_rate`.

---

## 3. La cabecera nueva (sección nueva)

Las quince pantallas usan ahora una sola cabecera, con zonas fijas. Esto es lo
que hay que mirar:

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 1.1 | Recorre Inicio, Asistencia, Proyectos, Nómina, Finanzas, Reportes, Trabajadores, Usuarios, Novedades, Parámetros legales y Mi plan | **Todos los títulos del mismo tamaño**, con su línea debajo y el texto explicativo bajo el título |
| 1.2 | Compara el título con el menú lateral | **Dicen lo mismo**: «QR de obra», «Novedades» |
| 1.3 | Abre un periodo de nómina | Arriba, **«‹ Nómina»** en vez del botón con borde. El título son las fechas, y debajo los distintivos de **régimen** y **estado** |
| 1.4 | En ese periodo, mira dónde están «Recalcular» y «Cerrar periodo» | **En la cabecera, a la derecha, en la misma fila del título** |
| 1.5 | Desplázate hacia abajo en una pantalla larga (Nómina, Parámetros legales) | La cabecera **se queda arriba** y se sigue viendo el título y las acciones |
| 1.6 | Baja del todo en una pantalla y cambia a otra del menú | La nueva **empieza arriba**, no heredada a media página |
| 1.7 | Usa el botón **atrás** del navegador | Vuelve **donde estabas**, no al principio |
| 1.8 | Panel de plataforma (`/_admin`) | Misma cabecera y mismo tamaño de título que el resto |
| 1.9 | Ventana estrecha | Las acciones bajan a su propia línea sin salirse |

---

## 4. Textos y formatos (lo que reportaste como MENOR)

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 2.1 | AmbuGroup **en inglés** · Finanzas | «Income …» **y** «Expenses …», «Cumulative». Antes «Gastos» y «Acumulado» seguían en español |
| 2.2 | AmbuGroup en inglés · un periodo cerrado | «by us.admin on 05/12/2026», no «por us.admin el …» |
| 2.3 | AmbuGroup en inglés · desprendible de US-002 | «over 40 h/week (FLSA)» |
| 2.4 | AmbuGroup en inglés · **Mi plan** | Los regímenes se leen en inglés, no «Informal (horas × tarifa)» |
| 2.5 | **Cambia el idioma** y mira la pestaña del navegador | El título de la pestaña **cambia también** |
| 2.6 | CO · **Mi plan**, aviso de vencimiento | La fecha con formato, no `2026-12-31` |
| 2.7 | Panel · columna de vigencia | Fechas con formato |
| 2.8 | CO · **Novedades** | El porcentaje se lee «66,67 %» |
| 2.9 | Panel · **Suspender** | La pregunta abre con «¿», no repite el punto del «S.A.S.» y dice qué implica |
| 2.10 | **Proyectos** → «Desactivar» | **Pregunta antes**. Si cancelas, la obra sigue activa |
| 2.11 | Panel · el logo de arriba a la izquierda | Se ve como la marca, no como un enlace morado subrayado |
| 2.12 | Panel · **Empresas** | Dice «1 usuario» en singular |
| 2.13 | **Usuarios** de cualquier empresa | Los usuarios de la demo tienen nombre y apellido, no «—» |
| 2.14 | **Proyectos** → nueva obra | La moneda no se elige: es la de la empresa |

---

## 5. Cómo entrar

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

## 6. Recorrido — Estados Unidos (`ambugroup`)

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | Entrar como `us.admin` | Inicio de AmbuGroup, en **inglés** |
| 3.2 | Importes | **USD 1,250.00** |
| 3.3 | **Proyectos** | Montego Bay Residences, Doral Warehouse, Hialeah Remodel |
| 3.4 | **Nómina** → periodo del 7 al 13 de diciembre, cerrado | 8 líneas |
| 3.5 | **Maria Lopez (US-002)** | 40 h ordinarias y 5 extra; total **1.140,00**; la extra a 1,5× = **180,00** |
| 3.6 | **Finanzas** | Gastos de «Nómina» del cierre, uno por obra |
| 3.7 | **Reportes** → nómina en Excel y PDF | Se descargan y cuadran con la pantalla |
| 3.8 | **Mi plan** | «United States Pro», hasta el **15/03/2027** |

---

## 7. Recorrido — Colombia (`construandinas`)

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 4.1 | Entrar como `co.admin` | Inicio, en **español**, importes **COP 1.250.000** |
| 4.2 | **Nómina** | Tres periodos: noviembre informal (abierto), quincena de diciembre formal (**cerrada**, 8 líneas) y la prima del semestre (abierta) |
| 4.3 | Quincena → **Carlos Mejía (CO-001)** | Neto **885.461**, costo **1.353.884** |
| 4.4 | **Marta Quintero (CO-004)** | Turno de noche: recargo nocturno y extras nocturnas. Neto **1.213.488** |
| 4.5 | **Hernán Lozano (CO-005)** | Incapacidad **142.350**, neto **876.849** |
| 4.6 | **Ricardo Salas (CO-007)**, integral | Sin auxilio, sin prima, sin cesantías y **sin recargos**; sí vacaciones |
| 4.7 | **Laura Bernal (CO-008)**, aprendiz | **Sin ninguna provisión**, con su aviso |
| 4.8 | **Diana Restrepo (CO-002)** | **Sin auxilio de transporte**: gana 2,5 mínimos |
| 4.9 | **Paula Guzmán (CO-006)** | Con **Fondo de Solidaridad Pensional** |
| 4.10 | Cualquiera | El **costo para la empresa** es mayor que el neto |
| 4.11 | **Finanzas** | El gasto del cierre suma **29.436.325**, que es la suma de los costos de las 8 líneas |
| 4.12 | Periodo de **prima** · CO-001 | **823.584** |
| 4.13 | Tabla de la quincena | **Sin** columnas «Horas» ni «Tarifa/h»; la base se llama **«Neto»** |
| 4.14 | Tabla de noviembre (informal) | **Sí** tiene «Horas» y «Tarifa/h» |

---

## 8. Permisos

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | `co.sup1` | Solo ve Torre Chapinero |
| 5.2 | `co.sup1` → escribir `/construandinas/finanzas` | «Sin permisos» |
| 5.3 | `co.rrhh` | Sin Finanzas; puede recalcular pero **no cerrar** |
| 5.4 | `us.admin` → `/construandinas/inicio` | Aviso de que no tiene acceso |
| 5.5 | `us.admin` → `/_admin/empresas` | No entra |
| 5.6 | `co.sup1` → **Marcar por trabajador** → F12 → `employees/` | **Sin** tarifas ni salario |
| 5.7 | `superadmin` → `/construandinas/nomina` | Sale la **franja de soporte** |

---

## 9. Lo que modifica datos — **hazlo**

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 6.1 | `co.admin` → **Usuarios** → crear uno con rol RRHH | Contraseña temporal, una sola vez |
| 6.2 | Entrar con él | Obliga a cambiarla |
| 6.3 | `co.rrhh` → **Novedades** → vacaciones de 3 días para Carlos Mejía | Queda registrada |
| 6.4 | Quincena → **Reabrir** → **Recalcular** | Pierde 3 días de salario y aparecen las vacaciones. Al reabrir desaparecen los gastos de Finanzas |
| 6.5 | **Cerrar periodo** | Vuelven los gastos, con las cifras nuevas |
| 6.6 | Quitar la novedad, reabrir, recalcular y cerrar | Vuelve a **885.461** en CO-001 |
| 6.7 | `co.rrhh` → **Parámetros legales**, fecha 2026-12-01 → cambiar un porcentaje y guardar | Avisa de que se guardó y **desde cuándo rige**; el valor cambia y pasa a ser propio de la empresa. Recalcula la nómina y compruébalo. **Déjalo como estaba** |
| 6.8 | **Proyectos** → crear una obra, y luego desactivarla | Pregunta antes de desactivar |
| 6.9 | **QR**: marcar entrada y salida de alguien | Queda la jornada, con hora de Bogotá, sin duplicar al repetir |

---

## 10. Panel del Super Admin — **hazlo**

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 7.1 | `/_admin/resumen` | Sin `andinas` entre las que vencen |
| 7.2 | `/_admin/planes` → poner precio a `co-empresarial` | El formulario abre con el precio actual; se guarda y se ve en «Mi plan» |
| 7.3 | **Nueva empresa**, país Colombia | Se desplaza a la vista; no pide moneda ni zona horaria |
| 7.4 | Asignarle plan y entrar | Entra vacía |
| 7.5 | Crear su primer Administrador desde `/<slug>/usuarios` | Contraseña temporal |
| 7.6 | **Suspender esa empresa nueva** | Pregunta con «¿» y dice qué implica. Después, la pantalla de bloqueo dice **«Suspendida»** |
| 7.7 | Intentar marcar con su QR | Tampoco deja |
| 7.8 | **Reactivarla** | Vuelve al instante, con sus datos |

> Suspende la empresa **nueva**, no Construcciones Andinas.

---

## 11. Detalles de interfaz

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 8.1 | Recargar (F5) en cualquier pantalla | Sigue donde estaba, con la sesión |
| 8.2 | Formulario incompleto | Dice qué falta, en español claro |
| 8.3 | Inglés en la empresa colombiana | Cambia el texto; **los importes siguen en pesos** |
| 8.4 | Ventana estrecha | Se puede usar; nada se sale |
| 8.5 | Tablas largas | Franjas y realce al pasar; se distinguen las filas |
| 8.6 | Botones que tardan | Se desactivan mientras trabajan |
| 8.7 | Tildes, eñes y monedas | Sin caracteres raros |

---

## 12. Lo que ya sabemos que no hace (no es un fallo)

- **Los avisos del cálculo salen siempre en español**, también en la interfaz
  en inglés. No son etiquetas: los escribe el motor al liquidar y quedan
  guardados en el desprendible. Traducirlos exige guardar un código por aviso.
  Está pendiente y decidido.
- **Los archivos de reporte se llaman `nomina_13.xlsx`** aunque la interfaz
  esté en inglés: el nombre lo arma el servidor. Mismo caso.
- **Hay asistencia de días futuros** (14 y 15 de diciembre). La quincena de la
  demo va del 1 al 15 y hoy es 5: recortarla haría que las cifras de esta guía
  cambiaran según el día en que se corra.
- **No calcula retención en la fuente** ni el certificado de ingresos y
  retenciones (formulario 220).
- **No genera nómina electrónica de la DIAN ni archivos PILA.**
- **No calcula la indemnización** por despido sin justa causa: va como ajuste.
- Los **trabajadores por hora salen en el periodo de prestaciones con un aviso
  y sin cifra**. A propósito: la prima se calcula sobre un salario mensual y
  ellos no lo tienen. Antes que omitirlos en silencio, se avisa.
- Los **aportes durante una incapacidad** y los del **contrato de aprendizaje**
  no se modelan: la liquidación lo avisa.
- Las **vacaciones** se calculan en dinero, no en días hábiles.
- Los **precios de los planes están en cero** hasta que el negocio los cargue.
- Las **cifras legales colombianas de la demo son de demostración**, las de
  enero y las de julio. Comprueba que el sistema las **use** bien; que sean las
  del año lo confirma el área de nómina.
- **El Super Admin puede operar dentro de una empresa**: es soporte, queda
  registrado y la pantalla lo advierte con una franja.
- Un periodo de **prestaciones no carga su costo a Finanzas**.
- Los avisos de vencimiento **se imprimen en la consola** del contenedor en vez
  de enviarse por correo.

---

## 13. Cómo reportar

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
| **GRAVE** | Paga mal, deja ver datos de otra empresa, deja hacer algo que el rol no debería, o impide terminar un flujo |
| **MEDIO** | Funciona pero confunde, da un mensaje incomprensible u obliga a un rodeo |
| **MENOR** | Estética, redacción, alineación, un texto sin traducir |

Al final, **di qué dejaste creado** (empresas, usuarios, obras) para poder
limpiarlo, y cierra con **una frase**: ¿se puede enseñar esto a un cliente tal
como está, sí o no, y por qué?

> **Lo más importante:** cualquier cosa que haga que una persona cobre de más o
> de menos es GRAVE, aunque se vea bonita. Si una cifra no te cuadra,
> repórtala aunque no estés seguro: mejor una falsa alarma que un pago mal
> hecho.
