# Guía de QA — revisión del flujo funcional

**Segunda vuelta.** La primera revisión encontró once cosas: todas están
arregladas o explicadas. Esta guía sirve para dos cosas: **comprobar que lo
arreglado quedó bien** (sección 2) y **recorrer lo que quedó pendiente**, que
es casi todo lo que modifica datos (secciones 8 y 9).

**Para quien revisa:** esto se recorre **desde el navegador**, sin tocar el
código ni la consola. No necesitas el repositorio. Tu trabajo es **usar la
aplicación como la usaría una persona** y anotar lo que no cuadre.

**Reglas:**

1. **No arregles nada.** Anota y sigue.
2. **No inventes cifras esperadas.** Donde esta guía dice un número, compáralo;
   donde no, juzga si lo que ves es coherente y explicable.
3. **Antes de reportar un fallo, lee la sección 11** («Lo que ya sabemos que no
   hace»). Lo que está ahí es una decisión, no un error.
4. Usa el **formato de reporte de la sección 12**.
5. **Sí, haz los pasos que modifican datos.** Es una máquina local con datos de
   demostración: se puede romper y se vuelve a crear con un comando.

---

## 1. Antes de empezar

El dueño del proyecto deja esto corriendo:

```bash
docker compose up -d
docker compose exec web python manage.py seed_demo
cd frontend && npm start
```

Abre **http://localhost:4300**. Tiene que cargar la pantalla de ingreso con el
nombre **ERP INFORMAL GLOBAL** y el lema «Asistencia y nómina para empresas de
construcción en todo el mundo».

Dos avisos para no perder el tiempo:

- **El puerto 4300 es la aplicación.** El **9010** es solo el servidor: ahí
  verás una página mínima de Django que dice «Sesión iniciada como…». No es la
  aplicación y no sirve para esta revisión.
- **Vacía la caché del navegador** o usa una ventana nueva. Varias correcciones
  son de la interfaz y con la versión vieja en memoria no se ven.

---

## 2. Lo que cambió desde tu revisión anterior

Empieza por aquí: son once comprobaciones cortas.

| # | Qué comprobar | Qué debería pasar |
|---|---|---|
| 0.1 | CO · quincena de diciembre · **Ricardo Salas (CO-007)**, salario integral | **Ya no tiene «Recargo dominical y festivo»**, ni horas extra. Sí provisión de vacaciones, y el aviso que lo explica |
| 0.2 | CO · quincena · **Laura Bernal (CO-008)**, aprendiz | **Ninguna provisión**: ni prima, ni cesantías, ni intereses, ni vacaciones. El aviso lo dice |
| 0.3 | CO · periodo de **prima** · Laura Bernal | Aparece **sin prima**, con el aviso de que el aprendizaje no causa prestaciones |
| 0.4 | CO · quincena · **Hernán Lozano (CO-005)**, 3 días de incapacidad | La incapacidad paga **142.350** (tres días al mínimo diario), con el aviso de que se ajustó al mínimo legal |
| 0.5 | CO · quincena de diciembre | Tiene **8 líneas**, no 12: los cuatro que cobran por hora ya no salen aquí. Se liquidan en el periodo de noviembre |
| 0.6 | Entrar como **`co.sup1`**, abrir Trabajadores, F12 → pestaña Red, recargar y mirar la respuesta de `employees/` | **No debe traer** `monthly_salary`, `hourly_rate` ni `daily_rate` |
| 0.7 | Menú lateral → **QR de obra**, en las dos empresas | Abre la pantalla. Ya no da «Página no encontrada» |
| 0.8 | Entrar a AmbuGroup (inglés), cambiar el idioma a español con el conmutador, y pasar a Construcciones Andinas | La colombiana abre **en español**. Al volver a AmbuGroup, recuerda el español que elegiste **allí** |
| 0.9 | CO · **Parámetros legales** | Junto a Guardar hay un campo **«Vigente desde»**. Cambia la fecha de arriba a `2026-03-01` y luego a `2026-12-01`: la jornada semanal pasa de **48 a 42** y el dominical de **75 % a 90 %** |
| 0.10 | CO · quincena · «Ver cálculo» de cualquiera | Los porcentajes se leen **«4 %», «6,96 %», «8,3333 %»**: sin ceros de relleno y con coma |
| 0.11 | Entrar como **`us.admin`** y escribir a mano `http://localhost:4300/construandinas/inicio` | Vuelve al selector de empresa **con un mensaje** que dice a qué empresa no tienes acceso |

Y uno que **no** es un fallo, aunque lo parezca: el **Super Admin sí puede
entrar y operar dentro de una empresa**. Es soporte técnico, y sin eso no
podría crear al primer Administrador de una empresa nueva. Ahora la aplicación
lo advierte con una franja amarilla arriba. Compruébalo: entra como
`superadmin` a `/construandinas/inicio` y mira que la franja esté.

---

## 3. Qué es esto

Aplicación web para constructoras: controla la **asistencia** (los trabajadores
marcan con un código QR en la obra) y liquida la **nómina**. Una sola
instalación atiende a **varias empresas de dos países** (Colombia y Estados
Unidos), cada una con su moneda, su zona horaria, su idioma y sus reglas.

| Rol | Qué hace |
|---|---|
| **Super Admin** | Administra la plataforma: empresas, planes y suscripciones. Entra a cualquier empresa **como soporte**, con aviso en pantalla, y queda en su bitácora |
| **Administrador** | Manda dentro de **su** empresa: todo, incluidas finanzas y el cierre de nómina |
| **RRHH** | Trabajadores, novedades, parámetros legales y nómina. **Sin finanzas** |
| **Supervisor** | Solo ve **las obras que tiene asignadas**. No ve dinero |
| **Trabajador** | No tiene usuario. Marca escaneando el QR de la obra |

---

## 4. Cómo entrar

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

> Datos de demostración en una máquina local. Las contraseñas son públicas a
> propósito y estas cuentas no existen en producción.

Usa una ventana de incógnito por cada usuario, o cierra sesión entre uno y
otro. Si dos sesiones se mezclan, lo que veas no sirve.

---

## 5. Recorrido 1 — Estados Unidos (`ambugroup`)

Moneda **USD**, hora de Nueva York, idioma **inglés**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.1 | Entrar como `us.admin` | Inicio de AmbuGroup |
| 1.2 | Mirar los importes | **USD 1,250.00**: dos decimales, coma de miles |
| 1.3 | Mirar el idioma | Abre en **inglés**; el conmutador cambia la pantalla y se mantiene al navegar y al recargar |
| 1.4 | **Proyectos** | Tres obras: Montego Bay Residences, Doral Warehouse, Hialeah Remodel |
| 1.5 | Abrir una obra | Zona de obra en el mapa con su radio y valor de contrato. **La moneda no se elige**: es la de la empresa |
| 1.6 | **Trabajadores** | Diez personas |
| 1.7 | **Nómina** | Un periodo del 7 al 13 de diciembre de 2026, «Estados Unidos por hora», **cerrado** |
| 1.8 | Abrir ese periodo · **Maria Lopez (US-002)** | 40 horas ordinarias y **5 horas extra**; total de la línea **1.140,00** |
| 1.9 | Mirar su hora extra | A **1,5 veces** la tarifa: 5 h × 24,00 × 1,5 = **180,00** |
| 1.10 | **Finanzas** | Gastos de categoría «Nómina» del cierre, uno por obra |
| 1.11 | **Reportes** → nómina en Excel y PDF | Se descargan y las cifras coinciden con la pantalla |
| 1.12 | **Mi plan** | «United States Pro», vigente hasta el **15/03/2027** (con formato de fecha, no `2027-03-15`), con uso y topes. Los regímenes se leen con su nombre, no como `us_hourly` |

---

## 6. Recorrido 2 — Colombia (`construandinas`)

Moneda **COP**, hora de Bogotá, idioma **español**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.1 | Entrar como `co.admin` | Inicio de Construcciones Andinas |
| 2.2 | Mirar los importes | **COP 1.250.000**: sin decimales, punto de miles |
| 2.3 | **Mi plan** | «Colombia Empresarial», vence el **31/12/2026**, con aviso de que está cerca |
| 2.4 | **Nómina** | Tres periodos: noviembre «Informal» (abierto), la quincena del 1 al 15 de diciembre «Colombia nómina legal» (**cerrada**) y la prima del 1/07 al 31/12 (abierta) |
| 2.5 | Abrir **noviembre (informal)** | Cuatro trabajadores, los que cobran por hora; pago = horas × tarifa, sin deducciones. La tabla muestra **Horas** y **Tarifa/h** |
| 2.6 | Abrir la **quincena (formal)** | Ocho líneas. La tabla **ya no muestra** «Horas» ni «Tarifa/h» —el pago no sale de horas— y la columna de la base se llama **«Neto»** |
| 2.7 | «Ver cálculo» de cualquiera | Agrupado en **Devengado, Deducciones, Aportes de la empresa y Provisiones**, cerrando con **Neto a pagar** y **Costo para la empresa** |
| 2.8 | **Carlos Mejía (CO-001)** | Salario de 15 días, **auxilio de transporte**, recargo del festivo del 8 de diciembre y horas extra. Neto **884.524**, costo **1.352.410** |
| 2.9 | **Diana Restrepo (CO-002)** | Gana 2,5 mínimos: **sin auxilio de transporte** |
| 2.10 | **Marta Quintero (CO-004)** | Turno de noche: **recargo nocturno** y **horas extra nocturnas**. 99 horas |
| 2.11 | **Hernán Lozano (CO-005)** | 12 días de salario y 3 de incapacidad por **142.350** |
| 2.12 | **Paula Guzmán (CO-006)** | Gana 5 mínimos: se le descuenta el **Fondo de Solidaridad Pensional**, con su porcentaje en el detalle |
| 2.13 | **Ricardo Salas (CO-007)** | Salario integral: sin auxilio, sin prima, sin cesantías y **sin recargos**; sí vacaciones |
| 2.14 | **Laura Bernal (CO-008)** | Aprendiz: sin provisiones, con su aviso |
| 2.15 | Cualquiera de ellos | El **costo para la empresa** es mayor que el neto |
| 2.16 | Abrir el periodo de **prima** | Paga «Prima de servicios» y avisa de que **no carga el costo a Finanzas** |
| 2.17 | **Finanzas** | El gasto de «Nómina» del cierre es el **costo**, no el neto |
| 2.18 | **Novedades** | La incapacidad de Hernán Lozano, del 2 al 4 de diciembre, con las fechas en dd/mm/aaaa |
| 2.19 | **Parámetros legales** | Valores agrupados, diciendo de dónde sale cada bloque (oficial del país o propio de la empresa) |

---

## 7. Permisos

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | `co.sup1` | Solo ve Torre Chapinero |
| 3.2 | `co.sup1` → escribir `/construandinas/finanzas` | «Sin permisos» |
| 3.3 | `co.rrhh` | Ve Trabajadores, Novedades, Nómina y Parámetros legales; **no** Finanzas |
| 3.4 | `co.rrhh` → abrir un periodo abierto | Puede recalcular y ajustar; **cerrar es solo del Administrador** |
| 3.5 | `us.admin` → `/construandinas/inicio` | Al selector, **con mensaje** |
| 3.6 | `us.admin` → `/_admin/empresas` | No entra |
| 3.7 | `co.sup1` → F12 → respuesta de `employees/` | **Sin** tarifas ni salario |

---

## 8. Lo que modifica datos — **hazlo**

Es lo que quedó pendiente la vez pasada. Va al final a propósito. Hazlo en este
orden y revierte lo que se indique.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 4.1 | `co.admin` → **Usuarios** → crear uno con rol RRHH | Muestra una **contraseña temporal, una sola vez** |
| 4.2 | Entrar con ese usuario y su contraseña temporal | **Obliga a cambiarla** antes de dejar trabajar |
| 4.3 | `co.rrhh` → **Novedades** → unas vacaciones de 3 días de diciembre para Carlos Mejía | Queda registrada con sus días |
| 4.4 | `co.admin` → quincena de diciembre → **Reabrir periodo** → **Recalcular** | Carlos Mejía pierde 3 días de salario y aparecen las vacaciones. Al reabrir, los gastos del cierre anterior **desaparecen** de Finanzas |
| 4.5 | Volver a **Cerrar periodo** | Vuelven los gastos, con las cifras nuevas |
| 4.6 | Quitar esa novedad, reabrir, recalcular y cerrar | Vuelve a como estaba |
| 4.7 | `co.rrhh` → **Parámetros legales** → cambiar un porcentaje y guardar | Dice desde cuándo rige. Recalcula la nómina y mira que cambie. **Déjalo como estaba** |
| 4.8 | `co.admin` → **Proyectos** → crear una obra | Entra (el plan permite 10). Desactívala después |
| 4.9 | **QR**: abrir el enlace del QR de Torre Chapinero, marcar entrada de alguien y luego salida | Queda la jornada con sus horas |
| 4.10 | Marcar dos veces seguidas lo mismo | **No duplica** |
| 4.11 | `co.admin` → **Asistencia** | Se ve la jornada, con **fecha y hora de Bogotá** |

---

## 9. Panel del Super Admin — **hazlo**

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | `/_admin/resumen` | Cuántas empresas hay, cuáles vencen pronto y cuáles están bloqueadas. Construcciones Andinas debe salir entre las que vencen |
| 5.2 | `/_admin/planes` | Planes con sus límites. Los **precios están en cero** a propósito. Los regímenes se leen con su nombre, no como `co_prima` |
| 5.3 | Ponerle precio a `co-empresarial` en COP y en USD | Se guarda y se ve en «Mi plan» de Construcciones Andinas |
| 5.4 | `/_admin/empresas` → **Nueva empresa**, país Colombia | **No pide** moneda ni zona horaria. Queda en COP y hora de Bogotá |
| 5.5 | Asignarle un plan | Suscripción activa |
| 5.6 | Entrar a esa empresa nueva | Entra vacía, sin datos de las otras |
| 5.7 | En esa **empresa nueva**, crear su primer Administrador desde `/<slug>/usuarios` | Contraseña temporal, una sola vez |
| 5.8 | **Suspender** esa empresa nueva | Pide motivo. Después, toda ella muestra la pantalla de plan vencido |
| 5.9 | Con ella suspendida, intentar marcar con su QR | Tampoco deja |
| 5.10 | **Reactivarla** | Vuelve a funcionar al instante, con sus datos intactos |
| 5.11 | Entrar como `superadmin` a `/construandinas/nomina` | Sale la **franja amarilla** de soporte |

> Suspende la empresa **nueva**, no Construcciones Andinas: así la demo sigue
> servible para la próxima vuelta.

---

## 10. Detalles de interfaz

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 6.1 | Recargar (F5) en cualquier pantalla interna | Sigue donde estaba, con la sesión puesta |
| 6.2 | Botón **atrás** del navegador | Sin pantallas rotas |
| 6.3 | Dejar un formulario incompleto y guardar | Dice **qué falta**, en español claro |
| 6.4 | Cambiar a inglés en la empresa colombiana | Cambia el texto; **los importes siguen en pesos** |
| 6.5 | Ventana estrecha (móvil) | Se puede usar; nada se sale ni queda tapado |
| 6.6 | Tablas largas | Se desplazan, y las filas se distinguen por franjas y realce al pasar |
| 6.7 | Títulos y espacios | Las cabeceras se ven iguales en todas las pantallas, con su línea de separación |
| 6.8 | Tildes, eñes y símbolos de moneda | Sin caracteres raros |
| 6.9 | Botones que tardan | Se desactivan mientras trabajan; no se pueden pulsar dos veces |
| 6.10 | Textos en inglés | Si ves español suelto en la empresa en inglés, anótalo con la frase exacta |

---

## 11. Lo que ya sabemos que no hace (no es un fallo)

- **No calcula retención en la fuente** ni emite el certificado de ingresos y
  retenciones (formulario 220).
- **No genera nómina electrónica de la DIAN ni archivos PILA.**
- **No calcula la indemnización** por despido sin justa causa: se registra como
  ajuste, con su motivo.
- Los **trabajadores por hora salen en el periodo de prestaciones con un aviso
  y sin cifra**. Es a propósito: la prima se calcula sobre un salario mensual y
  ellos no lo tienen. Antes que omitirlos en silencio, se avisa.
- Los **aportes durante una incapacidad** y los del **contrato de aprendizaje**
  no se modelan: la liquidación lo avisa para revisarlos a mano.
- Las **vacaciones** se calculan en dinero, no en días hábiles.
- Los **precios de los planes están en cero** hasta que el negocio los cargue.
- Las **cifras legales colombianas de la demo son de demostración**, las de
  enero y las de julio. Comprueba que el sistema las **use** bien; que sean las
  del año lo confirma el área de nómina.
- **El Super Admin puede operar dentro de una empresa**: es soporte, queda
  registrado y la pantalla lo advierte.
- Un periodo de **prestaciones no carga su costo a Finanzas**: ya entró mes a
  mes como provisión.
- Los avisos de vencimiento se envían por correo; en esta máquina **se imprimen
  en la consola** del contenedor.

---

## 12. Cómo reportar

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

Cierra con **una frase**: ¿se puede enseñar esto a un cliente tal como está, sí
o no, y por qué?

> **Lo más importante:** cualquier cosa que haga que una persona cobre de más o
> de menos es GRAVE, aunque se vea bonita. Si una cifra no te cuadra,
> repórtala aunque no estés seguro: mejor una falsa alarma que un pago mal
> hecho.
