# Fase 3 — Planes y suscripciones (cerrada)

**Rama:** `feature/billing` · **Fecha:** 3 de diciembre de 2026
**Pruebas:** 417 en el backend y 186 en el frontend, todas en verde.

Ya se puede armar el catálogo de planes, ponerles precio en pesos y en dólares,
asignárselos a cada empresa con una fecha de vencimiento, y la aplicación respeta
los topes de cada plan.

---

## 1. Qué hay ahora

### Para nosotros (Super Admin) — `/_admin`

Un panel aparte, fuera de cualquier empresa, con tres pantallas:

| Pantalla | Qué permite |
|---|---|
| **Resumen** | Empresas por país, suscripciones vigentes, lo que vence en 30 días y lo que ya está bloqueado |
| **Empresas** | Crear una empresa, asignarle o cambiarle el plan, renovar, suspender y reactivar |
| **Planes** | Crear planes con sus límites, activarlos o desactivarlos y ponerles precio en COP y en USD |

### Para el cliente — `/<empresa>/mi-plan`

El Administrador ve su plan, cuánto lleva usado de cada tope, cuánto le queda y
cuándo vence. El aviso cambia de tono según la cercanía: informativo a 30 días,
urgente al llegar al vencimiento, y explícito cuando ya está vencido o suspendido.
El Supervisor ve la vigencia pero **no el precio**: eso es del contrato, no de la
operación diaria.

---

## 2. Qué limita un plan

| Límite | Dónde se aplica |
|---|---|
| `max_projects` | Crear un proyecto **y reactivar uno desactivado** |
| `max_employees_total` | Dar de alta un trabajador y reactivar uno inactivo |
| `max_employees_per_project` | Asignar trabajadores a una obra |
| `max_supervisors` / `max_admins` / `max_hr_users` | Crear un usuario, cambiarle el rol o reactivarlo |
| `max_payrolls_per_month` | Crear un periodo de nómina |
| `allowed_regimes` | Qué modos de liquidación habilita el plan (lo usará la fase 5) |

Un límite vacío es **sin tope**. Se usa «vacío» y no 0 a propósito: 0 sería
«ninguno», y confundirlos dejaría a un cliente sin poder crear ni un proyecto.

**Los topes se aplican en el servidor.** El frontend puede ocultar un botón, pero
quien decide es la API: si solo estuviera en la pantalla, bastaría con llamar a la
API a mano para pasarse del plan. Hay una prueba por cada límite que lo comprueba
llamando a la API como lo haría cualquiera con el token en la mano.

Al llegar al tope, la respuesta es **409** con todo lo necesario para explicarlo:

```json
{
  "code": "plan_limit",
  "detail": "Tu plan «Colombia Básico» permite 3 proyectos. Para ampliarlo, contacta al administrador de la plataforma.",
  "limit": "max_projects", "label": "proyectos",
  "allowed": 3, "current": 3, "plan": "co-basico"
}
```

409 y no 403: no es falta de permisos, es que el plan llegó a su tope. Son cosas
distintas y la pantalla tiene que poder decirlas distinto.

---

## 3. Precios en dos monedas

Un mismo plan se cotiza en COP y en USD, y la empresa paga en la moneda de su país.
Al contratar, **el precio se congela**: si mañana sube la tarifa del plan, esa
empresa sigue con la que aceptó. Hay una prueba que sube la tarifa y comprueba que
la suscripción no se mueve.

El catálogo inicial se carga con `manage.py seed_plans`: cinco planes con sus
límites y **sin precio**, porque los precios los define el negocio, no el código.

| Plan | País | Obras | Superv. | Nóm./mes | Trab. por obra | Regímenes |
|---|---|---|---|---|---|---|
| `co-basico` | CO | 3 | 3 | 1 | 25 | informal |
| `co-empresarial` | CO | 10 | 8 | 2 | 60 | informal + Colombia legal |
| `co-corporativo` | CO | ∞ | ∞ | 4 | ∞ | informal + Colombia legal |
| `us-basic` | US | 3 | 3 | 1 | 25 | informal + EE. UU. por hora |
| `us-pro` | US | 10 | 8 | 2 | 60 | informal + EE. UU. por hora |

---

## 4. Vigencia

Cada suscripción tiene fecha de vencimiento y **días de gracia** (0 por defecto:
se bloquea al día siguiente). El modelo ya sabe responder si una empresa puede
trabajar hoy, si está en gracia y cuántos días le faltan; la pantalla «Mi plan» y
el resumen del panel lo usan.

**El bloqueo efectivo del acceso y los correos de aviso son la Fase 4.** Lo que
hay hoy es la información y los avisos en pantalla.

Cada movimiento —activar, renovar, suspender, reactivar, reemplazar— queda en la
bitácora de la suscripción y en la auditoría general, con quién y cuándo.

---

## 5. Dos errores que encontraron las pruebas

1. **El tope de nóminas contaba el mes equivocado.** Contaba las nóminas del mes
   *en curso*, no las del mes al que pertenece el periodo que se está creando. Con
   eso, en diciembre no se podía dejar preparada la primera quincena de enero, y al
   revés, en enero se habría podido colar una tercera nómina de diciembre. Ahora se
   cuenta por el mes del propio periodo.
2. **«Trabajadores por proyecto» no se medía.** La pantalla mostraba siempre 0 de
   60. Ahora informa la obra más cargada, que es justamente la que choca con el tope.

Y un tercero, encontrado al probar contra la aplicación real: el listado del panel
viene paginado como el resto de la API, y el frontend lo trataba como un array. Se
corrigió y se añadió una prueba que fija la forma de la respuesta.

---

## 6. Criterios de aceptación

- [x] Crear el proyecto n.º 4 con `co-basico` devuelve 409 con el detalle del límite.
- [x] «Mi plan» muestra el uso frente al tope y los días que faltan para vencer.
- [x] Cambiar de plan no altera el precio histórico de la empresa.
- [x] El Super Admin crea un plan con precio en COP **y** en USD y ambos se muestran.
- [x] Un Administrador de empresa no entra al panel de la plataforma (403).
- [x] Probado también contra la aplicación levantada, no solo en pruebas.

---

## 7. Lo que esta fase no hace

- **No bloquea el acceso al vencer** ni manda correos: es la Fase 4.
- No hay pasarela de pago. La activación y la renovación las hace el Super Admin a
  mano; `Subscription` guarda el precio acordado, no cobra.
- Los regímenes de nómina se declaran en el plan pero todavía no existen como
  cálculo (Fase 5 y Fase 6).
