# Guía de QA — revisión del flujo funcional

**Para quien revisa:** esta guía se recorre **desde el navegador**, sin tocar el
código ni la consola. No necesitas el repositorio. Tu trabajo es **usar la
aplicación como la usaría una persona** y anotar lo que no cuadre.

**Reglas:**

1. **No arregles nada.** Anota y sigue.
2. **No inventes cifras esperadas.** Donde esta guía dice un número, compáralo;
   donde no, juzga si lo que ves es coherente y explicable.
3. **Antes de reportar un fallo, lee la sección 10** («Lo que ya sabemos que no
   hace»). Lo que está ahí no es un fallo.
4. Usa el **formato de reporte de la sección 11**. Así se puede arreglar sin
   volver a preguntarte nada.

---

## 1. Qué es esto

Aplicación web para constructoras: controla la **asistencia** (los trabajadores
marcan con un código QR en la obra) y liquida la **nómina**. Una sola
instalación atiende a **varias empresas de dos países** (Colombia y Estados
Unidos), cada una con su moneda, su zona horaria, su idioma y sus reglas de
nómina.

Hay cinco tipos de usuario:

| Rol | Qué hace |
|---|---|
| **Super Admin** | Administra la plataforma: crea empresas, planes y suscripciones. **Puede entrar a cualquier empresa como soporte** —lo necesita para crear su primer Administrador— y la aplicación se lo avisa en pantalla. Lo que haga queda en la bitácora de esa empresa. |
| **Administrador** | Manda dentro de **su** empresa: todo, incluidas finanzas y el cierre de nómina. |
| **RRHH** | Trabajadores, novedades, parámetros legales y nómina. **Sin finanzas.** |
| **Supervisor** | Solo ve **las obras que tiene asignadas**. No ve dinero. |
| **Trabajador** | No tiene usuario. Marca escaneando el QR de la obra. |

---

## 2. Cómo entrar

| | Dirección |
|---|---|
| Aplicación | **http://localhost:4300** |
| Panel de la plataforma | http://localhost:4300/_admin |
| Empresa de Estados Unidos | http://localhost:4300/ambugroup/inicio |
| Empresa de Colombia | http://localhost:4300/construandinas/inicio |

La dirección de cada empresa lleva su identificador: `/<empresa>/<pantalla>`.

### Usuarios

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

> Son datos de demostración en una máquina local. Las contraseñas son públicas a
> propósito y estas cuentas no existen en producción.

**Consejo:** usa una ventana de incógnito por cada usuario, o cierra sesión
entre uno y otro. Si dos sesiones se mezclan, lo que veas no sirve.

---

## 3. Antes de empezar (lo hace el dueño del proyecto)

```bash
docker compose up -d
docker compose exec web python manage.py seed_demo
cd frontend && npm start
```

Comprueba que **http://localhost:4300** carga la pantalla de ingreso —con el
nombre **ERP INFORMAL GLOBAL**— antes de seguir.

Dos avisos para no perder el tiempo:

- **El puerto 4300 es la aplicación.** El **9010** es solo el servidor: si
  entras ahí verás una página mínima de Django que dice «Sesión iniciada
  como…» y nada más. No es la aplicación y no sirve para esta revisión.
- Si la pantalla de ingreso carga pero entrar falla sin mensaje, avísalo: lo
  más probable es que el frontend no esté alcanzando al servidor, y eso
  invalida toda la revisión.

---

## 4. Recorrido 1 — Estados Unidos (empresa `ambugroup`)

Moneda **USD**, hora de Nueva York, idioma **inglés**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 1.1 | Entrar como `us.admin` | Llega a la pantalla de inicio de AmbuGroup |
| 1.2 | Mirar los importes de cualquier pantalla | Se ven como **USD 1,250.00**: dos decimales y coma de miles |
| 1.3 | Mirar el idioma | La empresa abre en **inglés**; el conmutador de idioma cambia la pantalla y **se mantiene** al navegar |
| 1.4 | Entrar a **Proyectos** | Tres obras: Montego Bay Residences, Doral Warehouse, Hialeah Remodel |
| 1.5 | Abrir una obra | Tiene zona de obra (mapa con un radio) y valor de contrato |
| 1.6 | Entrar a **Trabajadores** | Diez personas, con tarifa por hora o por día |
| 1.7 | Entrar a **Nómina** | Hay un periodo del **7 al 13 de diciembre de 2026**, modo «Estados Unidos por hora» |
| 1.8 | Abrir ese periodo | Cada línea explica su cálculo. **Maria Lopez (US-002)**: 40 horas ordinarias y **5 horas extra** |
| 1.9 | Mirar la hora extra de US-002 | Se paga a **1,5 veces** la tarifa: 5 h × 24,00 × 1,5 = **180,00** |
| 1.10 | Entrar a **Reportes** y descargar la nómina en Excel y en PDF | Se descargan y se abren; las cifras coinciden con la pantalla |
| 1.11 | Entrar a **Mi plan** | Plan «United States Pro», vigente hasta el 15/03/2027, con su uso y sus topes |
| 1.12 | En Proyectos, intentar crear una **cuarta obra** | El plan permite 10, así que **debe dejar**. Créala y bórrala o desactívala después |

---

## 5. Recorrido 2 — Colombia (empresa `construandinas`)

Moneda **COP**, hora de Bogotá, idioma **español**.

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 2.1 | Entrar como `co.admin` | Inicio de Construcciones Andinas |
| 2.2 | Mirar los importes | Se ven como **COP 1.250.000**: **sin decimales** y con punto de miles |
| 2.3 | Entrar a **Mi plan** | «Colombia Empresarial», **vence el 31/12/2026**, con aviso de que está cerca |
| 2.4 | Entrar a **Nómina** | Hay **tres** periodos: noviembre en «Informal», la quincena del 1 al 15 de diciembre en «Colombia nómina legal» y uno de «prima de servicios» del 1/07 al 31/12 |
| 2.5 | Abrir el de **noviembre (informal)** | Solo cuatro trabajadores (los que cobran por hora) y el pago es horas × tarifa, sin deducciones |
| 2.6 | Abrir la **quincena de diciembre (formal)** | El desprendible viene agrupado en **Devengado, Deducciones, Aportes de la empresa y Provisiones**, y cierra con **Neto a pagar** y **Costo para la empresa** |
| 2.7 | Buscar a **Carlos Mejía (CO-001)** | Tiene salario básico de 15 días, **auxilio de transporte** y un **recargo dominical y festivo** (el 8 de diciembre es festivo en Colombia) |
| 2.8 | Buscar a **Diana Restrepo (CO-002)** | Gana 2,5 salarios mínimos, así que **no tiene auxilio de transporte** (solo se paga hasta 2) |
| 2.9 | Buscar a **Marta Quintero (CO-004)** | Trabaja de noche: tiene **recargo nocturno** y **horas extra nocturnas** |
| 2.10 | Buscar a **Hernán Lozano (CO-005)** | Tiene 12 días de salario y 3 de **incapacidad al 66,67 %** |
| 2.11 | Buscar a **Paula Guzmán (CO-006)** | Gana 5 salarios mínimos: se le descuenta el **Fondo de Solidaridad Pensional** |
| 2.12 | Buscar a **Ricardo Salas (CO-007)** | Salario integral: **sin auxilio, sin prima, sin cesantías**, pero **sí provisión de vacaciones**, y avisa por qué |
| 2.13 | Buscar a **Laura Bernal (CO-008)** | Aprendiz: aparece un **aviso** de que sus aportes tienen reglas propias |
| 2.14 | Mirar a cualquiera de ellos | El **Costo para la empresa** es **mayor** que el Neto a pagar (incluye aportes y provisiones) |
| 2.15 | Abrir el periodo de **prima** | Paga **Prima de servicios** y dice, bajo el periodo, que **no carga el costo a Finanzas** |
| 2.16 | Entrar a **Novedades** | Está la incapacidad de Hernán Lozano del 2 al 4 de diciembre |
| 2.17 | Registrar una novedad nueva (vacaciones, tres días) y volver a **Recalcular** el periodo de diciembre | Los días de vacaciones aparecen en el desprendible de esa persona y bajan sus días de salario |
| 2.18 | Entrar a **Parámetros legales** | Se ven el salario mínimo, el auxilio, los recargos y los porcentajes, agrupados, y dice de dónde sale cada bloque |
| 2.19 | Cambiar un porcentaje, guardarlo y volver a **Recalcular** la nómina | La cifra cambia en el desprendible. **Déjalo como estaba después** |
| 2.20 | Entrar a **Reportes → Prestaciones** y descargar | Compara, por trabajador, lo provisionado con lo liquidado |
| 2.21 | Entrar a **Reportes → Certificación laboral**, elegir a alguien y descargar el PDF | Sale su nombre, documento, cargo y fecha de ingreso. **Sin marcar la casilla, no debe aparecer el salario** |
| 2.22 | Entrar a **Finanzas** | Hay un gasto de categoría «Nómina» por el cierre, y su importe es el **costo para la empresa**, no el neto |

---

## 6. Permisos: lo que cada rol **no** puede

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 3.1 | Entrar como `co.sup1` | **Solo** ve la obra Torre Chapinero. No ve Vía Soacha ni Remodelación Kennedy |
| 3.2 | Con `co.sup1`, buscar Finanzas y Nómina en el menú | **No aparecen**. Si escribes la dirección a mano (`/construandinas/finanzas`), tampoco entra |
| 3.3 | Entrar como `co.rrhh` | Ve Trabajadores, Novedades, Nómina y Parámetros legales. **No** ve Finanzas |
| 3.4 | Con `co.rrhh`, abrir un periodo de nómina | Puede recalcular y ajustar, pero **cerrar el periodo** es solo del Administrador |
| 3.5 | Entrar como `us.admin` y escribir a mano `http://localhost:4300/construandinas/inicio` | **No debe dejarle entrar** a la empresa colombiana |
| 3.6 | Entrar como `us.admin` y abrir `/_admin/empresas` | **No debe dejarle entrar**: el panel de la plataforma es solo del Super Admin |
| 3.7 | Entrar como `co.admin` → **Usuarios** | Puede crear usuarios; al crear uno, muestra una **contraseña temporal una sola vez** |
| 3.8 | Entrar con ese usuario nuevo y su contraseña temporal | **Obliga a cambiar la contraseña** antes de dejar trabajar |

---

## 7. Marcación con QR (lo que usa el trabajador)

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 4.1 | Como `co.admin`, entrar a **Proyectos → QR** | Muestra el código QR de cada obra |
| 4.2 | Abrir el enlace del QR de **Torre Chapinero** en otra pestaña | Pantalla de marcación: lista de trabajadores de **esa** obra, nada más |
| 4.3 | Intentar entrar a esa misma dirección quitándole el código del final | **No debe dejar marcar** |
| 4.4 | Usar el enlace QR de Torre Chapinero cambiando el nombre de la empresa por `ambugroup` | **No debe funcionar**: el QR de una empresa no sirve en otra |
| 4.5 | Marcar entrada de alguien y luego salida | Queda la jornada con sus horas; marcar dos veces seguidas lo mismo **no duplica** |
| 4.6 | Entrar a **Asistencia** como `co.admin` | Se ve la jornada recién marcada, con la **fecha y la hora de Bogotá** |

---

## 8. Panel del Super Admin

| # | Qué hacer | Qué debería pasar |
|---|---|---|
| 5.1 | Entrar como `superadmin` y abrir `/_admin/resumen` | Cuántas empresas hay, cuáles vencen pronto y cuáles están bloqueadas. Construcciones Andinas debe aparecer entre las que vencen |
| 5.2 | Abrir `/_admin/planes` | Catálogo de planes con sus límites. **Los precios están en cero**: es a propósito, los carga el negocio |
| 5.3 | Ponerle precio a un plan en COP y en USD | Se guarda y se ve en «Mi plan» de la empresa que lo tenga |
| 5.4 | Abrir `/_admin/empresas` → **Nueva empresa**, país Colombia | **No debe pedir** moneda ni zona horaria: las pone el país. Al crearla queda en COP y hora de Bogotá |
| 5.5 | A esa empresa nueva, asignarle un plan | Queda con suscripción activa |
| 5.6 | Entrar a esa empresa nueva (`/<su-identificador>/inicio`) | Entra vacía, sin datos de otras empresas |
| 5.7 | Desde `/_admin/empresas`, **Suspender** Construcciones Andinas | Pide motivo. Después, **toda** la empresa deja de funcionar y muestra la pantalla de plan vencido |
| 5.8 | Con la empresa suspendida, intentar marcar con su QR | **Tampoco debe dejar** |
| 5.9 | **Reactivar** la empresa | Vuelve a funcionar **al instante y con todos sus datos intactos** |

> El paso 5.7 corta la empresa de la demo. Hazlo al final del recorrido, o
> reactívala enseguida (5.9) antes de seguir con el resto.

---

## 9. Detalles que suelen fallar y conviene mirar

| # | Qué mirar | Qué debería pasar |
|---|---|---|
| 6.1 | Recargar la página (F5) en cualquier pantalla interna | Sigue en la misma pantalla y con la sesión puesta; no te saca al login |
| 6.2 | Usar el botón **atrás** del navegador | Se comporta como esperas, sin pantallas rotas |
| 6.3 | Dejar un formulario incompleto y guardar | Dice **qué falta**, en español claro; no se queda mudo ni muestra un error técnico |
| 6.4 | Cambiar el idioma a inglés en la empresa colombiana | La pantalla cambia; los **importes siguen en pesos** |
| 6.5 | Abrir la aplicación en una ventana estrecha (móvil) | Se puede usar: nada se sale de la pantalla ni queda tapado |
| 6.6 | Cualquier tabla larga | Se puede paginar o desplazar sin perder los encabezados |
| 6.7 | Textos: tildes, eñes y el símbolo de moneda | Se ven bien, sin caracteres raros |
| 6.8 | Cualquier botón que tarde | Se desactiva o avisa mientras trabaja; no se puede pulsar dos veces y duplicar |

---

## 10. Lo que ya sabemos que no hace (no es un fallo)

- **No calcula retención en la fuente** ni emite el certificado de ingresos y
  retenciones (formulario 220).
- **No genera nómina electrónica de la DIAN ni archivos PILA.**
- **No calcula la indemnización** por despido sin justa causa: se registra a
  mano como ajuste, con su motivo.
- Los trabajadores **por hora no causan prima ni cesantías** en las
  liquidaciones de prestaciones: aparecen con un aviso en vez de una cifra.
- Los **aportes durante una incapacidad** y los del **contrato de aprendizaje**
  no se modelan: la liquidación lo avisa para que se revisen a mano.
- Las **vacaciones** se calculan en dinero, no en días hábiles.
- Los **precios de los planes están en cero** hasta que el negocio los cargue.
- Las **cifras legales colombianas de la demo son de demostración**: están
  puestas para que cuadre, y la pantalla lo dice. Comprueba que el sistema
  las **use** bien; que sean las del año lo confirma el área de nómina.
- **El Super Admin puede operar dentro de una empresa.** Es soporte técnico:
  sin eso no podría crear al primer Administrador. Queda registrado y la
  pantalla se lo advierte con una franja.
- Un periodo de **prestaciones no carga su costo a Finanzas**: ya entró mes a
  mes como provisión. Es deliberado.
- Los avisos de vencimiento se envían por correo; en esta máquina **se imprimen
  en la consola** en vez de enviarse.

---

## 11. Cómo reportar lo que encuentres

Un hallazgo por bloque, y **ordénalos de más grave a menos**. Sin esto no se
puede arreglar sin volver a preguntarte.

```
### [GRAVE | MEDIO | MENOR] Título corto de una línea

**Dónde:** empresa / pantalla / dirección exacta
**Usuario:** con cuál habías entrado
**Pasos:**
1.
2.
3.
**Qué esperaba:**
**Qué pasó:**
**¿Se repite?:** sí / no / a veces
**Captura:** (si la tienes)
```

Cómo clasificar:

| Gravedad | Cuándo |
|---|---|
| **GRAVE** | Paga mal, deja ver datos de otra empresa, deja hacer algo que el rol no debería, o impide terminar un flujo |
| **MEDIO** | Funciona pero da un resultado confuso, un mensaje incomprensible o obliga a un rodeo |
| **MENOR** | Estética, redacción, alineación, un texto sin traducir |

Y al final, **una frase de conclusión**: ¿se puede enseñar esto a un cliente tal
como está, sí o no, y por qué?

> **Lo más importante de toda la revisión:** cualquier cosa que haga que una
> persona cobre de más o de menos es GRAVE, aunque se vea bonita. Si una cifra
> no te cuadra, repórtala aunque no estés seguro: es mejor una falsa alarma que
> un pago mal hecho.
