# Plan por fases — INFORMAL ERP GLOBAL

**Repositorio:** `https://github.com/JCARDONA1650/ERP_INFORMAL_GLOBAL`
**Ramas:** `main` (estable) · `dev` (integración) · `feature/*` (trabajo)
**Fecha del plan:** 3 de diciembre de 2026
**Documento vivo:** se actualiza al cerrar cada fase.

> **Regla del proyecto:** el repositorio `ERP_INFORMAL` original es de solo lectura.
> Todo el trabajo de la versión global ocurre únicamente en `ERP_INFORMAL_GLOBAL`.

---

## 1. Punto de partida (lo que ya existe)

El código importado viene de la rama `develop` de `ERP_INFORMAL` (56 commits, último del
10 de noviembre de 2026). **No es un esqueleto: es una aplicación funcional.**

| Capa | Estado |
|---|---|
| Backend | Django 5.2 + DRF + Simple JWT + PostgreSQL 16 |
| Apps | `accounts`, `workers`, `projects`, `attendance`, `payroll`, `finance`, `reports`, `api` |
| Frontend | Angular 22 standalone, señales, lazy loading, guards por rol |
| Infra | Docker Compose (dev y prod), nginx, GitHub Actions con pruebas y cobertura |
| Roles | Supervisor, Administrador, RRHH, Super Admin (superusuario Django) |
| Asistencia | QR firmado por día, foto, geocerca (Haversine), marcación asistida |
| Nómina | Periodos, cálculo por hora/día con historial de tarifas, ajustes con motivo, cierre inmutable |
| Finanzas | Ingresos/gastos por proyecto, el cierre de nómina genera el gasto |
| Reportes | Excel (openpyxl) y PDF (reportlab) |
| Idiomas | Traductor ES↔EN en tiempo de ejecución sobre el DOM (`core/i18n/`) |

**Lo que hoy NO existe y hay que construir:**

1. Multiempresa. Hoy la base de datos es de **un solo cliente**: `Project.name` es único
   global, `Employee.document_id` es único global, no hay columna de empresa en ninguna tabla.
2. Planes, tarifas, suscripciones, vencimientos y bloqueo por vencimiento.
3. Panel de Super Admin de negocio (hoy el Super Admin solo tiene el admin técnico de Django).
4. Nómina formal colombiana (seguridad social, parafiscales, prestaciones, recargos).
5. Localización real: `TIME_ZONE` está fijo en `America/New_York` para toda la aplicación.

---

## 2. Objetivo

Convertir INFORMAL ERP en una plataforma **SaaS multiempresa y multipaís**, donde:

- Una misma instancia atiende empresas de **Estados Unidos** y de **Colombia**.
- Cada empresa ve su información en **su moneda** (USD o COP), **su zona horaria** y **su idioma**.
- Colombia puede liquidar en **modo informal** (como hoy: horas × tarifa) o en
  **modo nómina legal colombiana** (EPS, pensión, ARL, parafiscales, prestaciones),
  y la empresa **elige el modo en cada periodo del mes**.
- Nosotros, como **Super Admin**, creamos planes con límites y tarifas en COP y USD,
  los asignamos a empresas, y el sistema **avisa antes del vencimiento** y **bloquea el
  acceso cuando la fecha pasa** si no se reactiva.

---

## 3. Decisiones de arquitectura

| # | Decisión | Justificación | Alternativa descartada |
|---|---|---|---|
| D1 | **Multitenencia por `slug` + columna `company_id`**, una sola base de datos | Simple de operar, barato, encaja con el monolito modular Django existente. Confirmada con el cliente del proyecto. | Esquema PostgreSQL por empresa (migraciones lentas); microservicios (ya descartado en el Objetivo 2 del documento académico por costo operativo) |
| D2 | **Monolito modular**: apps nuevas `tenants`, `billing`, `legal`, `notifications`, `superadmin` | Mantiene la arquitectura ya documentada y aprobada | Reescritura |
| D3 | **El régimen de nómina es un atributo del periodo, no de la empresa** | El usuario pidió poder cambiar de informal a formal mes a mes | Régimen fijo por empresa |
| D4 | **Patrón estrategia** para el cálculo: `payroll/regimes/{informal,usa,colombia}.py` | Aísla las reglas legales; añadir un país no toca el motor | `if pais == "CO"` dentro de `recalculate_period` |
| D5 | **Todo valor legal es un dato, no código**: modelo `LegalParameterSet` versionado por país y fecha | El SMMLV, el auxilio de transporte, el salario mínimo de Florida y los recargos cambian cada año. Si están en el código, cada enero hay que desplegar. | Constantes en `core/constants.py` |
| D6 | **El plan se valida en el servidor**, nunca solo en el frontend | El frontend solo oculta botones; el límite real lo aplica DRF | Validación en Angular |
| D7 | **Bloqueo por vencimiento con HTTP 402** y una pantalla dedicada | Respuesta inequívoca, distinta de 401 (sesión) y 403 (permisos) | Cerrar la sesión |
| D8 | **El aislamiento entre empresas se prueba, no se asume**: una prueba por endpoint que confirme que la empresa A no ve datos de la B | Es el único riesgo real de D1 | Confiar en el middleware |

---

## 4. Modelo de datos nuevo

### 4.1 App `tenants`

```python
class Company(models.Model):
    name       = CharField(max_length=140)
    slug       = SlugField(max_length=60, unique=True)   # acme → /acme/nomina
    country    = CharField(choices=[("CO","Colombia"),("US","Estados Unidos")])
    currency   = CharField(choices=CURRENCY_CHOICES)      # moneda operativa
    timezone   = CharField(default="America/Bogota")      # America/New_York para US
    language   = CharField(choices=[("es","Español"),("en","English")])
    nit_or_ein = CharField(blank=True)                    # NIT (CO) / EIN (US)
    address    = CharField(blank=True)
    logo       = ImageField(blank=True)
    # Régimen por defecto; cada periodo puede cambiarlo (ver D3)
    default_payroll_regime = CharField(choices=PAYROLL_REGIME_CHOICES)
    active     = BooleanField(default=True)
    created_at = DateTimeField(auto_now_add=True)

class Membership(models.Model):
    """Un usuario puede pertenecer a varias empresas con roles distintos."""
    user    = FK(User, related_name="memberships")
    company = FK(Company, related_name="memberships")
    role    = CharField(choices=[("Administrador",…),("RRHH",…),("Supervisor",…)])
    active  = BooleanField(default=True)
    class Meta:
        constraints = [UniqueConstraint(fields=["user","company","role"])]
```

### 4.2 App `billing` (planes y suscripciones)

```python
class Plan(models.Model):
    code        = SlugField(unique=True)         # co-basico, us-pro
    name        = CharField(max_length=120)
    country     = CharField(choices=[("CO",…),("US",…),("ALL","Ambos")])
    description = TextField(blank=True)
    # Límites duros (0 o null = ilimitado)
    max_projects              = PositiveIntegerField(null=True)
    max_supervisors           = PositiveIntegerField(null=True)
    max_admins                = PositiveIntegerField(null=True)
    max_hr_users              = PositiveIntegerField(null=True)
    max_employees_per_project = PositiveIntegerField(null=True)
    max_employees_total       = PositiveIntegerField(null=True)
    max_payrolls_per_month    = PositiveIntegerField(null=True)   # "1 nómina", "2 nóminas"
    # Funciones habilitadas
    allowed_regimes = JSONField(default=list)    # ["informal"] | ["informal","co_formal"]
    features        = JSONField(default=dict)    # {"finance":true,"reports_pdf":true,"api":false}
    trial_days      = PositiveIntegerField(default=0)
    active          = BooleanField(default=True)
    sort_order      = PositiveIntegerField(default=0)

class PlanPrice(models.Model):
    """Un plan puede cotizarse en COP y en USD a la vez."""
    plan     = FK(Plan, related_name="prices")
    currency = CharField(choices=CURRENCY_CHOICES)
    interval = CharField(choices=[("monthly","Mensual"),("yearly","Anual")])
    amount   = DecimalField(max_digits=14, decimal_places=2)
    class Meta:
        constraints = [UniqueConstraint(fields=["plan","currency","interval"])]

class Subscription(models.Model):
    company     = FK(Company, related_name="subscriptions")
    plan        = FK(Plan, on_delete=PROTECT)
    status      = CharField(choices=[("trial",…),("active",…),("grace",…),
                                     ("suspended",…),("cancelled",…)])
    start_date  = DateField()
    end_date    = DateField()                    # fecha de vencimiento
    grace_days  = PositiveIntegerField(default=0)  # 0 = bloqueo el día siguiente
    # Precio congelado al activar (si mañana sube el plan, esta empresa no cambia)
    price_amount   = DecimalField(max_digits=14, decimal_places=2)
    price_currency = CharField(choices=CURRENCY_CHOICES)
    interval       = CharField(choices=[("monthly",…),("yearly",…)])
    auto_renew  = BooleanField(default=False)
    notes       = TextField(blank=True)
    created_by  = FK(User, null=True, on_delete=SET_NULL)

class SubscriptionEvent(models.Model):
    """Bitácora: activación, renovación, cambio de plan, suspensión, reactivación."""
    subscription = FK(Subscription, related_name="events")
    action       = CharField(max_length=40)
    detail       = TextField(blank=True)
    user         = FK(User, null=True, on_delete=SET_NULL)
    created_at   = DateTimeField(auto_now_add=True)
```

> **Nota sobre cobros:** no se integra pasarela de pago en este plan. El Super Admin
> activa, renueva y suspende manualmente. La integración con pasarela (Wompi/PSE en
> Colombia, Stripe en EE. UU.) queda fuera de alcance y se evalúa después.

### 4.3 App `legal` (parámetros legales versionados)

```python
class LegalParameterSet(models.Model):
    country        = CharField(choices=[("CO",…),("US",…)])
    name           = CharField(max_length=80)        # "Colombia 2026"
    effective_from = DateField()
    values         = JSONField()                     # ver §6.3
    active         = BooleanField(default=True)
    class Meta:
        constraints = [UniqueConstraint(fields=["country","effective_from"])]
```

### 4.4 App `notifications`

```python
class Notification(models.Model):
    company   = FK(Company, null=True)   # null = aviso al Super Admin
    user      = FK(User, null=True)
    kind      = CharField(max_length=40) # plan_expiring, plan_expired, limit_reached
    title     = CharField(max_length=140)
    body      = TextField()
    level     = CharField(choices=[("info",…),("warning",…),("critical",…)])
    read_at   = DateTimeField(null=True)
    sent_email_at = DateTimeField(null=True)
    created_at    = DateTimeField(auto_now_add=True)
```

### 4.5 Nómina colombiana — modelos nuevos

```python
# workers/models.py — campos nuevos en Employee (todos opcionales para EE. UU.)
contract_type     # indefinido | fijo | obra_labor | aprendiz
salary_mode       # hourly | daily | monthly  (CO formal usa monthly)
monthly_salary    # Decimal
integral_salary   # bool (≥ 13 SMMLV, sin prestaciones ni auxilio)
transport_allowance_applies  # bool, se calcula si salario ≤ 2 SMMLV
hire_date, termination_date
eps, afp, ccf     # entidades (texto o catálogo)
arl_risk_class    # I…V  (construcción = V)
bank_account, payment_method

class PayrollNovelty(models.Model):
    """Incapacidad, licencia, vacaciones, suspensión, ausencia."""
    employee   = FK(Employee)
    kind       = CharField(choices=NOVELTY_CHOICES)
    start_date, end_date = DateField(), DateField()
    days       = PositiveIntegerField()
    percentage = DecimalField()   # 66.67 incapacidad general, 100 ATEP…
    document   = FileField(blank=True)
    notes      = CharField(blank=True)

class PayrollConcept(models.Model):
    """Catálogo: salario, auxilio de transporte, HED, recargo nocturno,
    EPS empleado, pensión empleado, prima, cesantías, ARL patronal…"""
    code      = SlugField(unique=True)
    name      = CharField(max_length=120)
    kind      = CharField(choices=[("earning","Devengado"),
                                   ("deduction","Deducción"),
                                   ("employer","Aporte patronal"),
                                   ("provision","Provisión")])
    country   = CharField(choices=[("CO",…),("US",…),("ALL",…)])
    taxable_base = BooleanField(default=True)   # ¿entra a base de seguridad social?

class PayrollLineConcept(models.Model):
    """Detalle de cada línea de nómina. Es lo que hace auditable el cálculo."""
    line      = FK(PayrollLine, related_name="concepts")
    concept   = FK(PayrollConcept, on_delete=PROTECT)
    quantity  = DecimalField()       # horas, días
    rate      = DecimalField()       # tarifa o porcentaje aplicado
    amount    = DecimalField()
```

---

## 5. Cambios en el modelo existente (multitenencia)

`company` (FK a `tenants.Company`) se añade a:

`Project`, `ProjectSite`, `Employee`, `RateHistory`, `ProjectLunchRule`, `Attendance`,
`AttendanceScan`, `PayrollPeriod`, `PayrollLine`, `ProjectIncome`, `ProjectExpense`,
`AuditLog`, `UserProfile`.

**Restricciones de unicidad que deben cambiar de alcance** (si no se hacen, dos empresas
chocan entre sí):

| Hoy | Debe quedar |
|---|---|
| `Project.name` unique global | unique `(company, name)` |
| `Project.slug` unique global | unique `(company, slug)` |
| `Employee.document_id` unique global | unique `(company, document_id)` |
| `RateHistory` unique `(employee, effective_from)` | sin cambio (employee ya es de una empresa) |
| `PayrollPeriod` unique `(start, end, project)` | unique `(company, start, end, project)` |
| `PayrollPeriod` unique `(start, end)` si `project is null` | añadir `company` a la condición |
| `PayrollLine` unique `(period, employee)` | sin cambio |

**Estrategia de migración (3 pasos, sin perder datos):**

1. Migración que crea `Company` y añade `company = FK(null=True)` a todas las tablas.
2. Migración de datos: crea la empresa `ambugroup` (US/USD/America\_New\_York) y asigna
   **todas** las filas existentes a ella.
3. Migración que pone `null=False` y reemplaza las restricciones de unicidad.

**Aislamiento en consultas:**

```python
# tenants/context.py
_current = contextvars.ContextVar("company", default=None)

# tenants/managers.py
class TenantManager(models.Manager):
    def get_queryset(self):
        qs = super().get_queryset()
        company = current_company()
        return qs.filter(company=company) if company else qs.none()
    # .all_tenants() explícito para el Super Admin y los comandos de consola
```

`TenantMiddleware` resuelve la empresa en este orden: `slug` de la URL →
`company` del JWT → `Membership` único del usuario. Si el `slug` de la URL y el del token
no coinciden → **403**.

**Rutas:**

| Hoy | Global |
|---|---|
| `/api/employees/` | `/api/t/<empresa>/employees/` |
| `/api/scan/<proyecto>/` | `/api/t/<empresa>/scan/<proyecto>/` |
| — | `/api/admin/...` (Super Admin, sin empresa) |
| `/api/auth/login/` | sin cambio (global) |
| `/nomina` (Angular) | `/<empresa>/nomina` |
| `/marcar/<proyecto>` | `/<empresa>/marcar/<proyecto>` ← **cambia el contenido del QR** |

---

## 6. Regímenes de nómina

### 6.1 Matriz

| Régimen | Código | País | Qué calcula |
|---|---|---|---|
| Informal | `informal` | CO y US | Lo de hoy: horas netas × tarifa vigente, días × valor día. Sin deducciones. Vale en USD y en COP. |
| Estados Unidos por hora | `us_hourly` | US | Informal + **horas extra FLSA**: > 40 h/semana a 1.5×. Validación contra salario mínimo de Florida. Sin retención de impuestos (fuera de alcance, igual que hoy). |
| Colombia formal | `co_formal` | CO | Nómina legal completa: salario, auxilio de transporte, recargos y extras, deducciones de seguridad social, aportes patronales y provisiones de prestaciones. |

El régimen se guarda en `PayrollPeriod.regime`. La empresa colombiana lo elige al crear
cada periodo; el valor por defecto viene de `Company.default_payroll_regime`.
`Plan.allowed_regimes` decide qué opciones aparecen.

### 6.2 Refactor del motor

```
payroll/
  services.py              # orquestación: recalculate_period() elige la estrategia
  regimes/
    __init__.py            # registro {codigo: estrategia}
    base.py                # PayrollRegimeStrategy (interfaz)
    informal.py            # el código actual, movido tal cual
    usa.py                 # informal + overtime FLSA
    colombia.py            # nómina legal CO
```

`recalculate_period()` conserva su firma. El cierre, los ajustes, la auditoría y el
registro del gasto en Finanzas no cambian: siguen siendo transversales.

### 6.3 Parámetros legales de Colombia (`LegalParameterSet.values`)

> **Importante:** los porcentajes de abajo son los vigentes conocidos; los **valores en
> pesos (SMMLV, auxilio de transporte) y el escalonamiento del recargo dominical cambian
> cada año**. Por eso son datos editables por el Super Admin, no constantes del código.
> Antes de liquidar en producción hay que **confirmar cada cifra contra la norma vigente**
> (Código Sustantivo del Trabajo, Ley 2101 de 2021, Ley 2466 de 2025 y el decreto de
> salario mínimo del año).

```jsonc
{
  "smmlv": "0",                     // valor del año — cargar cada enero
  "auxilio_transporte": "0",        // valor del año; aplica si salario <= 2 SMMLV
  "jornada_semanal_horas": 42,      // Ley 2101/2021: 44 h desde jul-2025, 42 h desde jul-2026
  "hora_nocturna_desde": "19:00",   // Ley 2466/2025
  "hora_nocturna_hasta": "06:00",

  "recargos": {
    "nocturno": 0.35,
    "extra_diurna": 0.25,
    "extra_nocturna": 0.75,
    "dominical_festivo": 0.90,      // escalonado: 80% jul-2025, 90% jul-2026, 100% jul-2027
    "extra_dominical_diurna": 1.15,
    "extra_dominical_nocturna": 1.65
  },

  "seguridad_social": {
    "salud":   { "empleado": 0.04, "empleador": 0.085 },
    "pension": { "empleado": 0.04, "empleador": 0.12  },
    "fsp": [                         // Fondo de Solidaridad Pensional
      { "desde_smmlv": 4,  "hasta_smmlv": 16, "tasa": 0.01 },
      { "desde_smmlv": 16, "hasta_smmlv": 17, "tasa": 0.012 }
    ],
    "arl": { "I": 0.00522, "II": 0.01044, "III": 0.02436,
             "IV": 0.04350, "V": 0.06960 }   // construcción = clase V
  },

  "parafiscales": { "sena": 0.02, "icbf": 0.03, "caja_compensacion": 0.04 },
  // Art. 114-1 ET: exoneración de SENA, ICBF y salud patronal
  // para trabajadores que devenguen menos de 10 SMMLV
  "exoneracion_114_1": { "aplica": true, "tope_smmlv": 10 },

  "prestaciones": {
    "prima": 0.0833,                 // 30 días de salario al año
    "cesantias": 0.0833,
    "intereses_cesantias": 0.12,     // 12% anual sobre las cesantías
    "vacaciones": 0.0417             // 15 días hábiles al año
  },

  "topes": { "ibc_maximo_smmlv": 25, "ibc_minimo_smmlv": 1 }
}
```

Para Estados Unidos:

```jsonc
{
  "federal_minimum_wage": "7.25",
  "state_minimum_wage": { "FL": "15.00" },   // Enmienda 2, Florida
  "overtime": { "weekly_threshold_hours": 40, "multiplier": 1.5 },  // FLSA 29 U.S.C. §207
  "record_retention_years": 3                                        // 29 CFR Part 516
}
```

### 6.4 Orden de cálculo del régimen `co_formal`

1. **Devengado**: salario del periodo (mensual proporcional o horas × tarifa),
   auxilio de transporte si aplica, recargos nocturnos, extras, dominicales y festivos
   (calendario de festivos colombianos), bonificaciones.
2. **Novedades**: descuenta días de incapacidad / licencia / ausencia y liquida la
   incapacidad al porcentaje correspondiente.
3. **IBC** (ingreso base de cotización): devengado salarial sin auxilio de transporte,
   acotado entre 1 y 25 SMMLV.
4. **Deducciones del empleado**: salud 4 %, pensión 4 %, FSP si aplica,
   préstamos y embargos, retención en la fuente *(fase posterior)*.
5. **Aportes del empleador**: salud 8,5 % (salvo exoneración), pensión 12 %,
   ARL según clase de riesgo, SENA 2 %, ICBF 3 %, CCF 4 %.
6. **Provisiones**: prima, cesantías, intereses de cesantías, vacaciones.
7. **Neto a pagar** = devengado − deducciones. El **costo real para la empresa**
   = devengado + aportes + provisiones (es el valor que va a Finanzas).

Cada paso escribe un `PayrollLineConcept`, de modo que el desprendible de pago
y el reporte se construyen leyendo la base, no recalculando.

### 6.5 Prima, cesantías, vacaciones (Fase 7)

Liquidaciones que no son mensuales y necesitan su propio periodo:

| Concepto | Corte | Pago |
|---|---|---|
| Prima de servicios | ene–jun / jul–dic | 30 de junio y 20 de diciembre |
| Cesantías | año calendario | consignación al fondo antes del 14 de febrero |
| Intereses de cesantías | año calendario | al trabajador antes del 31 de enero |
| Vacaciones | por solicitud | 15 días hábiles por año trabajado |
| Liquidación final | al terminar el contrato | todo lo anterior + indemnización si aplica |

La indemnización **no se calcula**: depende de la causa de la terminación, que no se
registra. Se añade como ajuste de la línea, con su motivo. Ver
[FASE_7_PRESTACIONES.md](FASE_7_PRESTACIONES.md).

---

## 7. Planes, límites y bloqueo

### 7.1 Ejemplo de catálogo inicial

| Plan | País | Proyectos | Supervisores | Nóminas/mes | Empleados por proyecto | Admin | RRHH | Precio mensual |
|---|---|---|---|---|---|---|---|---|
| `co-basico` | CO | 3 | 3 | 1 | 25 | 1 | 1 | COP 0 / USD 0 *(definir)* |
| `co-empresarial` | CO | 10 | 8 | 2 | 60 | 2 | 2 | COP 0 / USD 0 *(definir)* |
| `co-corporativo` | CO | ilimitado | ilimitado | 4 | ilimitado | 5 | 5 | COP 0 / USD 0 *(definir)* |
| `us-basic` | US | 3 | 3 | 1 | 25 | 1 | 1 | USD 0 *(definir)* |
| `us-pro` | US | 10 | 8 | 2 | 60 | 2 | 2 | USD 0 *(definir)* |

> Los precios quedan en 0 a propósito: los define el negocio y se cargan desde el panel
> de Super Admin, no desde el código. La estructura de límites sí es la que pediste
> (proyectos / supervisores / nóminas / empleados por proyecto / administradores).

### 7.2 Dónde se aplica cada límite

| Límite | Punto de control |
|---|---|
| `max_projects` | `POST /api/t/<empresa>/projects/` |
| `max_supervisors`, `max_admins`, `max_hr_users` | `POST /api/t/<empresa>/users/` y cambio de rol |
| `max_employees_total` | `POST /api/t/<empresa>/employees/` |
| `max_employees_per_project` | asignar trabajador a proyecto |
| `max_payrolls_per_month` | `POST /api/t/<empresa>/payroll/periods/` |
| `allowed_regimes` | al crear el periodo, valida `regime` |
| `features` | permiso por vista (`finance`, `reports_pdf`, …) |

Respuesta al exceder un límite: **HTTP 409** con
`{"code":"plan_limit","limit":"max_projects","allowed":3,"current":3,"plan":"co-basico"}`.
El frontend lo traduce a «Tu plan permite 3 proyectos. Contacta al administrador para ampliarlo.»

### 7.3 Avisos de vencimiento

Comando `python manage.py notify_expirations`, programado a diario (cron del contenedor;
Celery beat queda para después).

| Momento | Destinatario | Canal |
|---|---|---|
| D-30, D-15, D-7, D-3, D-1 | Administrador de la empresa + Super Admin | correo + campana en la app |
| D-0 (vence hoy) | Administrador + Super Admin | correo + banner permanente |
| D+1 (vencido) | Administrador + Super Admin | correo + bloqueo |

El comando es **idempotente**: `Notification` lleva `(subscription, kind, fecha)` único,
así que si el cron corre dos veces no se duplica el aviso.

### 7.4 Bloqueo

`SubscriptionGuardMiddleware`, después de `TenantMiddleware`:

```
estado = suscripción de la empresa
si estado in (active, trial)                     → pasa
si estado == grace y hoy <= end_date + grace_days → pasa, con cabecera de aviso
en cualquier otro caso                            → 402 Payment Required
```

Rutas exentas del bloqueo: `auth/login`, `auth/refresh`, `auth/me`, `auth/logout`,
`health`, `billing/status`. Todo lo demás, incluida la marcación pública por QR, queda
bloqueado — una empresa vencida no sigue registrando asistencia.

El frontend intercepta el 402 y muestra la pantalla «Plan vencido» con el detalle del
plan, la fecha de vencimiento y el contacto. El Super Admin reactiva desde su panel y el
acceso vuelve de inmediato, sin tocar datos.

---

## 8. Fases

Cada fase es una rama `feature/*` que se integra a `dev` por pull request y no se cierra
sin pruebas en verde en GitHub Actions.

---

### Fase 0 — Preparación del repositorio ✅ *(hecha)*

- [x] Importar la rama `develop` de `ERP_INFORMAL` a `ERP_INFORMAL_GLOBAL` con historial.
- [x] Ramas `main` y `dev` publicadas.
- [x] Carpeta `documentos/` con este plan y los usuarios demo.

---

### Fase 1 — Multitenencia ✅ *(hecha)*

**Rama:** `feature/multitenancy` · detalle en [FASE_1_MULTIEMPRESA.md](FASE_1_MULTIEMPRESA.md)

| Tarea | Archivos |
|---|---|
| App `tenants` con `Company` y `Membership` | `tenants/models.py`, `tenants/admin.py` |
| Contexto, manager y middleware de empresa | `tenants/context.py`, `tenants/managers.py`, `tenants/middleware.py` |
| `company` en todos los modelos de dominio | `workers/`, `projects/`, `attendance/`, `payroll/`, `finance/`, `accounts/` |
| Migraciones en 3 pasos (§5) | `*/migrations/` |
| Reemplazo de restricciones de unicidad | idem |
| `company` dentro del JWT y en `auth/me` | `api/views.py`, `accounts/authentication.py` |
| Rutas `/api/t/<empresa>/…` | `core/urls.py`, `api/urls.py` |
| Selector de empresa y prefijo de ruta en Angular | `app.routes.ts`, `core/auth/`, `layout/shell/` |
| QR regenerado con la URL de la empresa | `attendance/qr.py`, `features/projects/project-qr` |

**Criterios de aceptación** — todos cumplidos

- [x] Con dos empresas cargadas, el usuario de la A recibe 403 en la URL de la B y 404 en sus objetos.
- [x] Prueba de aislamiento por endpoint (`api/tests_isolation.py`, 13 pruebas sobre 25 rutas).
- [x] Las pruebas que ya existían siguen pasando, adaptadas al prefijo de empresa.
- [x] El QR de un proyecto de la empresa A no sirve para marcar en la B.
- [x] 325 pruebas de backend y 162 de frontend en verde.
- [x] Comprobado además contra la aplicación levantada, no solo en pruebas.

**Riesgo principal:** un `objects.filter()` que se olvide del tenant. Mitigación: el
manager por defecto ya filtra; se exige `all_tenants()` explícito y la revisión del PR lo busca.

---

### Fase 2 — Localización: país, moneda, zona horaria e idioma ✅ *(hecha)*

**Rama:** `feature/localization` · detalle en [FASE_2_LOCALIZACION.md](FASE_2_LOCALIZACION.md)

| Tarea | Detalle |
|---|---|
| Zona horaria por empresa | Middleware que llama a `timezone.activate(company.timezone)`. **Hoy `TIME_ZONE` es `America/New_York` para todos**: sin esto, una marcación a las 8:00 p.m. en Bogotá se guarda con la fecha del día siguiente. |
| Moneda por empresa | La moneda deja de elegirse por proyecto/trabajador y se hereda de la empresa (el campo queda, pero con valor por defecto de la empresa). |
| Redondeo por moneda | COP se redondea al peso (0 decimales), USD a centavos. `core/money.py` con `quantize_for(currency)`. |
| Formato en el frontend | `formatMoney` usa `es-CO` + 0 decimales para COP y `en-US` + 2 para USD. |
| Idioma inicial por país | CO → `es`, US → `en`, con cambio manual. El traductor del DOM ya existente se conserva. |
| Calendario de festivos | Festivos de Colombia (Ley 51 de 1983, traslado al lunes) y festivos federales de EE. UU. `legal/holidays.py`. Lo necesita el recargo dominical/festivo. |

**Criterios de aceptación** — todos cumplidos

- [x] Una marcación a las 23:30 en Bogotá queda con la fecha de Bogotá, no la de Nueva York.
- [x] Un reporte de empresa colombiana muestra `COP 1.250.000` (sin decimales) y uno de
      empresa de EE. UU. `USD 1,250.00`.
- [x] Calendario: los festivos trasladables caen en lunes y la Semana Santa cuadra con la
      Pascua. Ojo: Colombia tiene 18 festivos **salvo** en los años en que dos coinciden
      en el mismo lunes (2025 y 2030, con 17). El plan daba por hecho que siempre eran 18.

---

### Fase 3 — Planes y suscripciones ✅ *(hecha)*

**Rama:** `feature/billing` · detalle en [FASE_3_PLANES.md](FASE_3_PLANES.md)

| Tarea | Detalle |
|---|---|
| App `billing` con `Plan`, `PlanPrice`, `Subscription`, `SubscriptionEvent` | §4.2 |
| Servicio de límites | `billing/services.py` → `assert_within_limit(company, "max_projects")` |
| Aplicación de límites en los endpoints de creación | §7.2 |
| API de Super Admin `/api/admin/plans/`, `/companies/`, `/subscriptions/` | app `superadmin` |
| Permiso `IsSuperAdmin` | `api/permissions.py` |
| Endpoint `GET /api/t/<empresa>/billing/status/` | plan, límites, uso actual, fecha de vencimiento |
| Pantalla «Mi plan» para el Administrador | `features/billing/plan-page` |
| Panel de Super Admin en Angular (`/_admin`) | empresas, planes, precios, suscripciones |
| Semilla de los 5 planes de §7.1 | `billing/management/commands/seed_plans.py` |

**Criterios de aceptación** — todos cumplidos

- [x] Crear el proyecto n.º 4 con el plan `co-basico` devuelve 409 con el detalle del límite.
- [x] La pantalla «Mi plan» muestra el uso frente al tope y los días que faltan para vencer.
- [x] Cambiar de plan a una empresa no altera su precio histórico (`price_amount` congelado).
- [x] El Super Admin crea un plan con precio en COP **y** en USD y ambos se muestran.
- [x] Un Administrador de empresa no entra al panel de la plataforma (403).

---

### Fase 4 — Vencimiento, avisos y bloqueo ✅ *(hecha)*

**Rama:** `feature/subscription-guard` · detalle en [FASE_4_VENCIMIENTO.md](FASE_4_VENCIMIENTO.md)

| Tarea | Detalle |
|---|---|
| App `notifications` con `Notification` | §4.4 |
| Comando `notify_expirations` idempotente | §7.3 |
| Plantillas de correo (ES/EN) | `notifications/templates/` |
| `SubscriptionGuardMiddleware` → 402 | §7.4 |
| Interceptor del 402 y pantalla «Plan vencido» | `core/auth/auth.interceptor.ts`, `features/billing/expired` |
| Campana de avisos en el shell | `layout/shell/` |
| Cron diario en `docker-compose` y en producción | `deploy/` |
| Reactivación en un clic desde el panel de Super Admin | `superadmin` |

**Criterios de aceptación** — todos cumplidos

- [x] Una suscripción con `end_date` de ayer y `grace_days = 0`: cualquier llamada a la API
      devuelve 402 y el frontend muestra la pantalla de plan vencido.
- [x] Correr el comando dos veces el mismo día no genera avisos duplicados.
- [x] Reactivar la suscripción devuelve el acceso sin reiniciar el servidor y sin perder datos.
- [x] El aviso D-7 llega al Administrador de la empresa **y** al Super Admin.
- [x] El último día de vigencia todavía se trabaja; los días de gracia aguantan.

---

### Fase 5 — Motor de nómina por régimen + régimen Estados Unidos ✅ *(hecha)*

**Rama:** `feature/payroll-regimes` · detalle en [FASE_5_REGIMENES.md](FASE_5_REGIMENES.md)

| Tarea | Detalle |
|---|---|
| `PayrollPeriod.regime` + validación contra `Plan.allowed_regimes` | `payroll/models.py` |
| Refactor a estrategias (§6.2) | `payroll/regimes/` |
| `informal.py`: el cálculo actual, movido sin cambiar su comportamiento | — |
| `usa.py`: horas extra FLSA (> 40 h/semana a 1.5×), alerta de salario mínimo | — |
| `PayrollConcept` + `PayrollLineConcept` | detalle auditable de cada línea |
| App `legal` con `LegalParameterSet` y carga de parámetros de EE. UU. | §4.3, §6.3 |
| Selector de régimen al crear el periodo | `features/payroll/period-list` |

**Criterios de aceptación** — todos cumplidos

- [x] Las pruebas de nómina que ya existen pasan **sin cambios de resultado** con `informal`.
- [x] Un trabajador con 45 h en una semana en régimen `us_hourly` cobra 40 h normales + 5 h a 1.5×.
- [x] Una tarifa por debajo del mínimo de Florida muestra advertencia, no bloquea.
- [x] El detalle de la línea lista cada concepto con cantidad, tarifa e importe, y suma el total.
- [x] La tarifa de la hora extra es el promedio ponderado de la semana, como pide la FLSA.

---

### Fase 6 — Nómina formal de Colombia ✅ *(hecha en desarrollo)*

**Rama:** `feature/payroll-colombia` · detalle en [FASE_6_NOMINA_COLOMBIA.md](FASE_6_NOMINA_COLOMBIA.md)

| Tarea | Detalle |
|---|---|
| Campos colombianos en `Employee` | §4.5 |
| `PayrollNovelty` (incapacidades, licencias, vacaciones, ausencias) + pantalla | — |
| `LegalParameterSet` «Colombia 2026/2027» cargado por el Super Admin | §6.3 |
| `regimes/colombia.py` con el orden de cálculo de §6.4 | — |
| Recargos: nocturno, dominical, festivo, extras (usa el calendario de la Fase 2) | — |
| IBC con topes, FSP, exoneración del art. 114-1 ET | — |
| Desprendible de pago en PDF (ES) | `reports/` |
| Reporte de costo real del empleador → Finanzas | `payroll/services.py` |
| Pantalla de nómina colombiana con devengados / deducciones / aportes | `features/payroll/` |

**Criterios de aceptación**

- Un caso de prueba completo documentado: trabajador con salario mínimo, auxilio de
  transporte, 10 horas extra diurnas y 3 días de incapacidad, con el resultado esperado
  concepto por concepto, **validado por la persona de nómina** antes de darlo por bueno.
- Un salario integral no genera auxilio de transporte y cotiza sobre el 70 %.
- Cambiar el `LegalParameterSet` del año recalcula correctamente un periodo abierto.
- La misma empresa liquida enero en `co_formal` y febrero en `informal` sin conflicto.

> **Advertencia:** esta fase decide pagos reales de personas. No se despliega a producción
> sin una revisión de un contador o del área de nómina sobre al menos tres periodos reales
> liquidados en paralelo con el método actual de la empresa.

---

### Fase 7 — Prima, cesantías, vacaciones y liquidación final ✅ *(hecha en desarrollo)*

**Rama:** `feature/payroll-prestaciones` · cierre en
[FASE_7_PRESTACIONES.md](FASE_7_PRESTACIONES.md)

| Tarea | Cómo quedó |
|---|---|
| Un modo de liquidación por prestación | `co_prima`, `co_cesantias`, `co_intereses`, `co_vacaciones`, `co_liquidacion` en `payroll/regimes/prestaciones.py`. No hizo falta un campo nuevo: el régimen del periodo ya decía qué se liquida, y ahora entra en su unicidad |
| Cálculo de cada liquidación según §6.5 | Fórmulas del CST (días ÷ 360 y ÷ 720), base con el promedio de lo variable ya liquidado |
| Liquidación final de contrato | Prima del semestre, cesantías e intereses del año y vacaciones de todo el contrato, en un periodo por mes de retiros |
| Certificado laboral | `reports/exports.py` + `GET reports/certificate/<id>/`, con el salario solo si se pide |
| Reporte de provisionado frente a liquidado | `GET reports/benefits/<fmt>/`, por trabajador y prestación |

**Criterios de aceptación**

- ✅ La prima del semestre de un trabajador con salario variable usa el promedio correcto
  (prueba: 300.000 de extras en el semestre suben la base de 1.350.000 a 1.400.000).
- ⚠️ **Las provisiones acumuladas no cuadran al peso con la liquidación si el porcentaje
  cargado es 8,33**: doce provisiones dan el 99,96 % de un mes. Es el parámetro, no el motor
  —con 8,3333 cuadra—, y el reporte de prestaciones lo hace visible en vez de esconderlo.
- ❌ **La indemnización no se calcula.** Depende de la causa de la terminación, que no se
  registra; un número automático sería una cifra legal inventada. La liquidación lo avisa y se
  registra como ajuste con su motivo. Queda pendiente decidir si se modela la causa.
- ❌ **El certificado de ingresos y retenciones (formulario 220) queda fuera**: necesita la
  retención en la fuente sobre salarios, que sigue fuera de alcance.

*(Fuera de esta fase, a evaluar después: nómina electrónica DIAN — Resolución 000013 de 2021 —
y archivos PILA. Ambos requieren habilitación ante la DIAN y un operador tecnológico.)*

---

### Fase 8 — Cierre: datos demo, pruebas de extremo a extremo y despliegue ✅ *(hecha)*

**Rama:** `feature/global-release` · cierre en [FASE_8_CIERRE.md](FASE_8_CIERRE.md)

| Tarea | Cómo quedó |
|---|---|
| Comando `seed_demo` que crea las dos empresas de `USUARIOS_DEMO.md` | `tenants/management/commands/seed_demo.py`, idempotente y **bloqueado con `DJANGO_DEBUG=0`** |
| Pruebas de extremo a extremo de los dos recorridos (CO y US) | `api/tests_e2e.py`: de crear la empresa a pagar la nómina, por la API y sin atajos |
| Revisión de seguridad: fuga entre empresas, 402, límites | La barrida de aislamiento cubre 30 rutas de lectura y 8 de escritura; cinco defectos encontrados y corregidos |
| Cobertura ≥ la actual, CI en verde | 681 pruebas de backend y 211 de frontend; CI sin cambios |
| `docker-compose.prod.yml` con el cron de vencimientos | Ya existía desde la Fase 4 (servicio `notifier`); revisado entero |
| README global y manual de Super Admin | [README](../README.md) y [MANUAL_SUPER_ADMIN.md](MANUAL_SUPER_ADMIN.md) |
| Actualización del documento académico con el alcance multipaís | **Pendiente**: vive fuera de este repositorio |

**Defectos que encontró la revisión** (todos con prueba de regresión)

- La zona horaria de la empresa se perdía al liquidar fuera de una petición: un turno diurno
  de Bogotá salía con horas nocturnas inventadas.
- El middleware desactivaba la zona horaria al terminar en vez de devolver la anterior.
- Un domingo de noche sin recargos cargados tumbaba la liquidación entera.
- Los porcentajes estaban topados en 100 y el recargo dominical nocturno del 150 % no se
  podía escribir.
- Crear una empresa exigía teclear la moneda y la zona horaria que ya decide el país.

---

## 9. Resumen de esfuerzo

| Fase | Alcance | Riesgo |
|---|---|---|
| 1 — Multitenencia ✅ | Toca todos los modelos y todos los endpoints | **Alto** (fuga de datos entre empresas) — cubierto con pruebas de aislamiento |
| 2 — Localización ✅ | Transversal pero acotado | Medio (zona horaria afecta la asistencia histórica) |
| 3 — Planes ✅ | Apps nuevas, poco acoplamiento | Bajo |
| 4 — Vencimiento y bloqueo ✅ | Middleware + cron + frontend | Medio (bloquear de más deja a un cliente fuera) |
| 5 — Motor por régimen ✅ | Refactor del cálculo existente | Medio (no debe cambiar resultados actuales) |
| 6 — Nómina Colombia ✅ | La fase más grande y la más delicada | **Alto** (afecta pagos reales) — pendiente la validación con nómina |
| 7 — Prestaciones | Depende de la 6 | Alto |
| 8 — Cierre | Integración | Bajo |

**Orden obligatorio:** 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8.
Las fases 3 y 4 pueden adelantarse en paralelo a la 2 si hacen falta dos personas.

---

## 10. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Una consulta sin filtro de empresa expone datos de otro cliente | Manager con filtro por defecto + prueba de aislamiento por endpoint + revisión obligatoria en el PR |
| Las cifras legales colombianas cambian cada año | Nada en el código: `LegalParameterSet` versionado por fecha, editable por el Super Admin |
| Un cálculo de nómina colombiana mal hecho genera un problema laboral real | Validación con el área de nómina sobre tres periodos reales antes de producción; cada concepto queda auditado en `PayrollLineConcept` |
| El bloqueo por vencimiento deja fuera a un cliente que sí pagó | `grace_days` configurable, reactivación inmediata por el Super Admin, avisos desde D-30 |
| La zona horaria global rompe fechas de asistencia ya guardadas | La migración de la Fase 2 recalcula solo las empresas nuevas; la empresa de EE. UU. conserva `America/New_York` |
| El traductor ES↔EN del DOM no cubre los textos nuevos de Colombia | Los textos nuevos se escriben en español y se añaden al diccionario `en.ts` en el mismo PR |

---

## 11. Fuera de alcance de este plan

- Pasarela de pagos y facturación electrónica de las suscripciones.
- Nómina electrónica DIAN y archivos PILA.
- Retención en la fuente sobre salarios (Colombia) y retención de impuestos federales/estatales (EE. UU.).
- Aplicación móvil nativa (se mantiene la web adaptable).
- Reconocimiento biométrico.
- Más países además de Colombia y Estados Unidos (la arquitectura los permite; el contenido legal no está).
