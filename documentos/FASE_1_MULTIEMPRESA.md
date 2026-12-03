# Fase 1 — Multiempresa (cerrada)

**Rama:** `feature/multitenancy` · **Fecha:** 3 de diciembre de 2026
**Pruebas:** 325 en el backend y 162 en el frontend, todas en verde.

Resumen de lo construido, de las decisiones que hubo que tomar sobre la marcha y de
lo que cambia para quien ya usaba la aplicación.

---

## 1. Qué hay ahora

Una misma instancia atiende a varias empresas. Cada una tiene su slug, y ese slug
manda tanto en la API como en la aplicación:

| | Antes | Ahora |
|---|---|---|
| API de negocio | `/api/employees/` | `/api/t/<empresa>/employees/` |
| API sin empresa | — | `/api/auth/…` y `/api/health/` siguen globales |
| Pantallas | `/nomina` | `/<empresa>/nomina` |
| Marcación por QR | `/marcar/<obra>` | `/<empresa>/marcar/<obra>` |
| Rol del usuario | grupo de Django (global) | membresía **por empresa** |

### Backend

```
tenants/
  models.py       Company, Membership, TenantModel (base de todo modelo con empresa)
  context.py      empresa activa de la petición (ContextVar) y `tenant_context(...)`
  managers.py     TenantManager: filtra por la empresa activa; `all_tenants()` para saltárselo
  middleware.py   resuelve el slug de la URL y limpia el contexto siempre
  services.py     membresías: is_member, role_in, companies_for, set_role
  testing.py      TenantTestCase y utilidades de prueba
  management/commands/crear_empresa.py
```

`company` es obligatorio en `Employee`, `RateHistory`, `Project`, `ProjectSite`,
`ProjectLunchRule`, `Attendance`, `AttendanceScan`, `PayrollPeriod`, `PayrollLine`,
`ProjectIncome` y `ProjectExpense`; opcional en `AuditLog` (las acciones del Super
Admin no ocurren dentro de una empresa).

### Frontend

```
core/tenant/
  company.service.ts      empresa activa, empresas disponibles, rol y `link(...)`
  tenant.interceptor.ts   pone /api/t/<empresa>/ en toda llamada de negocio
core/testing/tenant-spec.ts   `signInAs(rol)` para las pruebas
features/companies/company-picker.ts   elección de empresa tras iniciar sesión
```

---

## 2. Las tres capas que impiden que una empresa vea datos de otra

1. **Middleware**: toda ruta `/api/t/<empresa>/` resuelve la empresa antes de llegar a
   la vista. Un slug inexistente —o una empresa desactivada— devuelve 404 sin llegar al código.
2. **Permisos**: el rol se busca en la membresía *de esa empresa*. Tener el rol implica
   pertenecer, así que una sola consulta cubre ambas cosas.
3. **Manager**: con empresa activa, `Modelo.objects` solo devuelve sus filas. Para
   salirse hay que escribir `all_tenants()`, que se ve en la revisión del código.

Y encima, `api/tests_isolation.py`: **13 pruebas** que recorren los 25 endpoints
comprobando que un usuario de Alfa no alcanza nada de Beta por la URL (403), por
identificador dentro de su propia URL (404) ni colando un identificador ajeno en el
cuerpo de un POST (400).

**Comprobado también contra la aplicación real**, no solo en pruebas:

```
GET /api/t/ambugroup/projects/  →  200   (su empresa)
GET /api/t/andinas/projects/    →  403   (empresa ajena)
GET /api/t/fantasma/projects/   →  404   (no existe)
```

---

## 3. Decisiones tomadas durante la fase

| # | Decisión | Por qué |
|---|---|---|
| D9 | **El objeto nace en la empresa activa**: `TenantModel` rellena `company` solo, desde el contexto de la petición | Las vistas y los serializadores siguen escribiendo `Modelo.objects.create(...)`. Pedir que cada punto del código recuerde la empresa es justo donde se cuelan los errores. **Excepción:** `bulk_create` no pasa por `save()`; ahí hay que indicarla a mano |
| D10 | **El slug se quita de los argumentos de la vista** en el middleware | Si no, cada vista y cada acción de un ViewSet tendría que aceptar un parámetro `company` que no usa |
| D11 | **Los roles pasan de grupos de Django a `Membership`** | Un grupo es global: diría que alguien es Administrador en todas las empresas. La misma persona puede ser Administrador en una y Supervisor en otra |
| D12 | **El nombre de usuario es único en toda la plataforma** | El inicio de sesión es global y ocurre antes de saber a qué empresa se entra. Por eso los usuarios demo van con prefijo (`us.admin`, `co.admin`) |
| D13 | **Desactivar a alguien suspende su membresía, no su cuenta** | El Administrador de una empresa no puede dejar a una persona fuera de otra empresa de la plataforma. Quien queda suspendido sigue pudiendo iniciar sesión, pero esa empresa desaparece de su lista y su API le responde 403 |
| D14 | **Un interceptor pone la empresa en el frontend**, en vez de prefijar cada servicio | Mismo argumento que el manager del servidor: un servicio nuevo que olvide el prefijo no puede acabar apuntando a otra empresa |
| D15 | **El token JWT ya no lleva los roles** | El token es global y el rol depende de la empresa. El rol se comprueba en el servidor en cada petición, contra la membresía |
| D16 | **`UserProfile` no lleva empresa** (el plan lo preveía) | Solo guarda `must_change_password`, que es de la cuenta y no de una empresa |

### Unicidades que cambiaron de alcance

| Antes (global) | Ahora (por empresa) |
|---|---|
| `Project.name`, `Project.slug` | `(company, name)` y `(company, slug)` |
| `Employee.document_id` | `(company, document_id)` |
| `PayrollPeriod (start, end, project)` | `(company, start, end, project)` |

Dos empresas pueden tener una obra llamada igual y al mismo trabajador con el mismo
documento. Hay pruebas para ambos casos.

---

## 4. Coste y migración

- **Una consulta más por petición** (buscar la empresa del slug). Es constante: no
  crece con los datos. Las pruebas que vigilan el N+1 se actualizaron de 5→6, 18→19,
  11→12, 4→5 y 7→8 consultas.
- **Migración en tres pasos** para que una base con datos no pierda nada:
  1. `company` nulo en todas las tablas,
  2. `tenants.0002_backfill_company` crea la empresa inicial y le asigna todo lo
     existente, convirtiendo además los grupos de Django en membresías,
  3. `company` pasa a obligatorio y se cambian las unicidades.

  El nombre de esa empresa inicial se puede fijar por entorno antes de migrar:
  `INITIAL_COMPANY_NAME`, `INITIAL_COMPANY_SLUG`, `INITIAL_COMPANY_COUNTRY`.

---

## 5. Un error que encontraron las pruebas

`Company.timezone` y `Company.language` tenían valor por defecto en el modelo
(`America/Bogota`, `es`). Con eso, **una empresa de Estados Unidos se habría creado
con la hora de Bogotá**, y las marcaciones de asistencia habrían quedado con la fecha
equivocada. Los campos ya no tienen valor por defecto: los rellena `save()` a partir
del país. Queda cubierto por `tenants.tests.CompanyModelTests`.

---

## 6. Entorno de desarrollo

El proyecto original ya ocupaba los nombres `erp_informal_web` / `erp_informal_db` y
los puertos 9000 y 9001. Este repositorio usa su propio espacio para no tocarlo:

| | Original | Global |
|---|---|---|
| Proyecto Compose | (sin nombre) | `erp_global` |
| Contenedores | `erp_informal_*` | `erp_global_*` |
| Puerto web | 9001 | **9010** |
| Volumen | `pgdata` | `erp_global_pgdata` |

Puesta en marcha:

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py crear_empresa "AmbuGroup LLC" ambugroup --pais US --admin us.admin
docker compose exec web python manage.py crear_empresa "Construcciones Andinas S.A.S." andinas --pais CO --admin co.admin
```

El comando imprime una contraseña temporal por administrador, que hay que cambiar al
primer ingreso.

---

## 7. Lo que esta fase **no** hace

Queda para las fases siguientes, tal como está en el plan:

- La zona horaria de la empresa todavía **no se aplica** a las fechas: `TIME_ZONE`
  sigue siendo global. Es la Fase 2, y hasta entonces una empresa colombiana puede
  registrar mal la fecha de una marcación nocturna.
- El formato de moneda sigue siendo el mismo para COP y USD (Fase 2).
- No hay panel de Super Admin de negocio: las empresas se crean por consola (Fase 3).
- No hay planes, límites ni vencimientos (Fases 3 y 4).
