# Usuarios y datos demo — INFORMAL ERP GLOBAL

Dos empresas de prueba, una de **Estados Unidos** y una de **Colombia**, para validar
la multitenencia, los planes y los dos regímenes de nómina.

> ⚠️ **Solo para desarrollo y demostración.** Estas contraseñas son públicas (están en el
> repositorio). El comando que crea estos datos debe **negarse a ejecutarse** cuando
> `DJANGO_DEBUG=0`, y ninguna de estas cuentas puede existir en producción.

Se crean con:

```bash
docker compose exec web python manage.py seed_demo
```

El comando es idempotente: si los datos ya existen, los actualiza en lugar de duplicarlos.
Además de las empresas, deja **asistencia de noviembre y diciembre de 2026 y las nóminas
ya liquidadas**: la semana de la FLSA en la empresa de Estados Unidos y, en la colombiana,
noviembre en informal, la primera quincena de diciembre en formal y la prima del semestre.

---

## 1. Super Admin (nosotros — no pertenece a ninguna empresa)

| Campo | Valor |
|---|---|
| Usuario | `superadmin` |
| Contraseña | `SuperAdmin.Demo-2026` |
| Correo | `superadmin@informalerp.test` |
| Rol | Superusuario de Django + rol `SuperAdmin` |
| Entra por | `/_admin` (panel de negocio) y `/admin/` (panel técnico) |

**Qué puede hacer:** crear y editar empresas, planes y precios; activar, renovar y
suspender suscripciones; cargar los parámetros legales del año; ver los avisos de
vencimiento de todas las empresas.

Entra a cualquier empresa **como soporte** —sin eso no podría crear su primer
Administrador—, pero no es su sitio: la aplicación se lo advierte con un aviso en
pantalla y todo lo que haga queda en la bitácora de esa empresa.

---

## 2. Empresa A — Estados Unidos

### Datos de la empresa

| Campo | Valor |
|---|---|
| Nombre | AmbuGroup LLC |
| Slug | `ambugroup` |
| País | US — Estados Unidos |
| Moneda | USD |
| Zona horaria | `America/New_York` (Florida) |
| Idioma inicial | `en` (English) |
| EIN | `00-0000000` (ficticio) |
| Modos que incluye su plan | `informal` y `us_hourly` (el modo se elige en cada periodo) |
| URL | `http://localhost:4300/ambugroup/inicio` |

### Suscripción

| Campo | Valor |
|---|---|
| Plan | `us-pro` |
| Estado | `active` |
| Vigencia | 01/12/2026 → **15/03/2027** |
| Precio congelado | USD (valor definido por el negocio) / mensual |
| Días de gracia | 0 |

Límites del plan `us-pro`: 10 proyectos · 8 supervisores · 2 nóminas al mes ·
60 trabajadores por proyecto · 2 administradores · 2 de RRHH · regímenes
`informal` y `us_hourly`.

### Usuarios

| Usuario | Contraseña | Rol | Qué prueba |
|---|---|---|---|
| `us.admin` | `Ambu.Demo-2026` | Administrador | Control total, finanzas, cierre de nómina, pantalla «Mi plan» |
| `us.hr` | `Ambu.Demo-2026` | RRHH | Trabajadores, tarifas, ajustes y generación de nómina; sin finanzas |
| `us.sup1` | `Ambu.Demo-2026` | Supervisor | Solo ve *Montego Bay Residences* |
| `us.sup2` | `Ambu.Demo-2026` | Supervisor | Solo ve *Doral Warehouse* |

Las cuatro cuentas se crean con `must_change_password = False` para que la demo entre
directo. En producción el alta siempre es con contraseña temporal.

### Proyectos

| Proyecto | Slug | Zona de obra | Valor del contrato |
|---|---|---|---|
| Montego Bay Residences | `montego-bay-residences` | Miami, FL · radio 150 m | USD 480.000 |
| Doral Warehouse | `doral-warehouse` | Doral, FL · radio 200 m | USD 310.000 |
| Hialeah Remodel | `hialeah-remodel` | Hialeah, FL · radio 120 m | USD 95.000 |

### Trabajadores (sin usuario — marcan con el QR)

8 trabajadores por hora entre USD 18 y USD 26, más los 2 supervisores por día
(USD 220/día). Uno de ellos, `US-004`, tiene **cambio de tarifa a mitad de quincena**
para probar `RateHistory`.

### Caso de prueba del régimen `us_hourly`

`US-002` trabaja 45 horas en la semana del 7 al 13 de diciembre de 2026:
debe liquidar **40 h a tarifa normal + 5 h a 1.5×** (FLSA, 29 U.S.C. §207).

---

## 3. Empresa B — Colombia

### Datos de la empresa

| Campo | Valor |
|---|---|
| Nombre | Construcciones Andinas S.A.S. |
| Slug | `construandinas` |
| País | CO — Colombia |
| Moneda | COP |
| Zona horaria | `America/Bogota` |
| Idioma inicial | `es` (Español) |
| NIT | `900.000.000-0` (ficticio) |
| Modos que incluye su plan | `informal`, `co_formal` y las prestaciones (el modo se elige en cada periodo) |
| URL | `http://localhost:4300/construandinas/inicio` |

### Suscripción

| Campo | Valor |
|---|---|
| Plan | `co-empresarial` |
| Estado | `active` |
| Vigencia | 01/12/2026 → **31/12/2026** ← *vence pronto a propósito* |
| Precio congelado | COP (valor definido por el negocio) / mensual |
| Días de gracia | 3 |

Esta fecha corta es intencional: sirve para ver en la demo los avisos D-30/D-15/D-7/D-3/D-1,
el periodo de gracia de 3 días y después el bloqueo con HTTP 402.

Límites del plan `co-empresarial`: 10 proyectos · 8 supervisores · 2 nóminas al mes ·
60 trabajadores por proyecto · 2 administradores · 2 de RRHH · regímenes
`informal` y `co_formal`.

### Usuarios

| Usuario | Contraseña | Rol | Qué prueba |
|---|---|---|---|
| `co.admin` | `Andinas.Demo-2026` | Administrador | Control total, finanzas en COP, cierre de nómina, «Mi plan» |
| `co.rrhh` | `Andinas.Demo-2026` | RRHH | Nómina formal colombiana, novedades, prestaciones |
| `co.sup1` | `Andinas.Demo-2026` | Supervisor | Solo ve *Torre Chapinero* |
| `co.sup2` | `Andinas.Demo-2026` | Supervisor | Solo ve *Vía Soacha* |

### Proyectos

| Proyecto | Slug | Zona de obra | Valor del contrato |
|---|---|---|---|
| Torre Chapinero | `torre-chapinero` | Bogotá · radio 150 m | COP 2.400.000.000 |
| Vía Soacha Tramo 2 | `via-soacha-tramo-2` | Soacha · radio 300 m | COP 1.150.000.000 |
| Remodelación Kennedy | `remodelacion-kennedy` | Bogotá · radio 120 m | COP 180.000.000 |

### Trabajadores

12 trabajadores, todos con los campos colombianos completos para poder liquidar formal:

| Código | Perfil | Para probar |
|---|---|---|
| `CO-001` | Salario mínimo, contrato indefinido | Auxilio de transporte, aportes completos |
| `CO-002` | 2,5 SMMLV, indefinido | **Sin** auxilio de transporte (supera 2 SMMLV) |
| `CO-003` | 1,2 SMMLV, obra o labor | Liquidación al terminar la obra |
| `CO-004` | Salario mínimo + horas extra nocturnas | Recargos nocturno 35 % y extra nocturna 75 % |
| `CO-005` | Salario mínimo, 3 días de incapacidad general | Novedad al 66,67 % |
| `CO-006` | 5 SMMLV | FSP (Fondo de Solidaridad Pensional) desde 4 SMMLV |
| `CO-007` | 14 SMMLV, salario integral | Sin auxilio, cotiza sobre el 70 %, sin prestaciones |
| `CO-008` | Aprendiz SENA | Aportes reducidos |
| `CO-009` a `CO-012` | Operativos por hora | Régimen `informal` en COP |

Todos con **clase de riesgo ARL V** (construcción, 6,960 %), EPS, AFP y caja de
compensación asignadas.

### Caso de prueba del régimen `co_formal`

`CO-001`, diciembre de 2026, 30 días trabajados, 10 horas extra diurnas y 3 días de
incapacidad general. El desprendible debe mostrar, concepto por concepto:

- **Devengado:** salario proporcional, auxilio de transporte, horas extra diurnas (25 %),
  incapacidad al 66,67 %.
- **Deducciones:** salud 4 %, pensión 4 %.
- **Aportes del empleador:** salud 8,5 % *(o exonerado por art. 114-1 ET)*, pensión 12 %,
  ARL 6,960 %, SENA 2 %, ICBF 3 %, caja de compensación 4 %.
- **Provisiones:** prima 8,33 %, cesantías 8,33 %, intereses 12 % anual, vacaciones 4,17 %.
- **Neto a pagar** y **costo real para la empresa** (que es el valor que llega a Finanzas).

Los resultados esperados en pesos se calculan con el `LegalParameterSet` del año cargado
y **deben validarse con el área de nómina** antes de aceptar la Fase 6.

### Caso de prueba del cambio de régimen

La misma empresa liquida:

- **Noviembre de 2026** en régimen `informal` (horas × tarifa, sin deducciones).
- **Diciembre de 2026** en régimen `co_formal`.

Ambos periodos conviven sin conflicto y cada uno aparece etiquetado con su régimen en la
lista de nómina.

---

## 4. Lo que estos datos permiten verificar

| # | Verificación | Cómo |
|---|---|---|
| 1 | Aislamiento entre empresas | Con sesión de `us.admin`, pedir `/api/t/construandinas/employees/` → **403** |
| 2 | Alcance del supervisor | `co.sup1` no ve *Vía Soacha* |
| 3 | Moneda y formato | La misma pantalla muestra `USD 1,250.00` en A y `COP 1.250.000` en B |
| 4 | Zona horaria | Marcar a las 23:30 hora de Bogotá queda con fecha de Bogotá, no de Nueva York |
| 5 | Idioma | A abre en inglés, B en español, y el conmutador funciona en ambas |
| 6 | Límite del plan | Crear el proyecto n.º 11 en cualquiera de las dos → **409** con el detalle del límite |
| 7 | Límite de nóminas | Crear un tercer periodo del mismo mes → **409** |
| 8 | Avisos de vencimiento | `manage.py notify_expirations` genera el aviso a `co.admin` y a `superadmin` |
| 9 | Bloqueo | Mover el reloj más allá del 31/12/2026 + 3 días → toda la API de B devuelve **402** |
| 10 | Reactivación | `superadmin` renueva y B vuelve a funcionar al instante, con sus datos intactos |
| 11 | QR por empresa | El QR de *Torre Chapinero* no sirve para marcar en *Montego Bay* |
| 12 | Dos regímenes | Noviembre informal y diciembre formal en la misma empresa |

---

## 5. Credenciales en una sola tabla

| Empresa | Usuario | Contraseña | Rol |
|---|---|---|---|
| — | `superadmin` | `SuperAdmin.Demo-2026` | Super Admin |
| AmbuGroup LLC (US) | `us.admin` | `Ambu.Demo-2026` | Administrador |
| AmbuGroup LLC (US) | `us.hr` | `Ambu.Demo-2026` | RRHH |
| AmbuGroup LLC (US) | `us.sup1` | `Ambu.Demo-2026` | Supervisor |
| AmbuGroup LLC (US) | `us.sup2` | `Ambu.Demo-2026` | Supervisor |
| Construcciones Andinas S.A.S. (CO) | `co.admin` | `Andinas.Demo-2026` | Administrador |
| Construcciones Andinas S.A.S. (CO) | `co.rrhh` | `Andinas.Demo-2026` | RRHH |
| Construcciones Andinas S.A.S. (CO) | `co.sup1` | `Andinas.Demo-2026` | Supervisor |
| Construcciones Andinas S.A.S. (CO) | `co.sup2` | `Andinas.Demo-2026` | Supervisor |

Los **trabajadores no tienen usuario**: se identifican con su código interno y marcan
escaneando el QR del proyecto, como en la versión actual.
