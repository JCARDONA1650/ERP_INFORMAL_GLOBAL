# Manual del Super Admin

Quien administra la plataforma —no una empresa— trabaja desde `/_admin`. Esto es
lo que puede hacer, en el orden en que suele hacerse.

> El Super Admin es un superusuario de Django. Entra a cualquier empresa como
> soporte técnico, pero **sigue viendo solo los datos de aquella cuya dirección
> pidió**: no hay una pantalla que mezcle empresas.

---

## 1. Las cuatro pantallas

| Dirección | Para qué |
|---|---|
| `/_admin/resumen` | Cuántas empresas hay, cuáles vencen en 30 días y cuáles están bloqueadas |
| `/_admin/empresas` | Crear empresas, asignarles plan, renovar, suspender y reactivar |
| `/_admin/planes` | Catálogo de planes, sus límites y sus precios en COP y USD |
| `/admin/` | El panel técnico de Django, para lo que no tiene pantalla propia |

---

## 2. Poner en marcha una empresa nueva

**Paso 1 — Crearla.** En *Empresas → Nueva empresa*: nombre, identificador para
la URL (el *slug*) y país. La moneda, la zona horaria y el idioma **salen del
país**; no hay que escribirlos y por eso no pueden quedar en contradicción.

El slug es la dirección de la empresa para siempre: `/<slug>/inicio` para la
gente y `/api/t/<slug>/…` para la API. Conviene que sea corto y reconocible.

**Paso 2 — Asignarle plan.** En la fila de la empresa, *Plan*: se elige el plan,
la fecha de inicio, la de vencimiento y los días de gracia. Desde ese momento
cuentan los límites.

**Paso 3 — Crear su primer Administrador.** Desde `/<slug>/usuarios`, con la
sesión de Super Admin. El alta devuelve una **contraseña temporal que se muestra
una sola vez** y que la persona tiene que cambiar al entrar. A partir de ahí la
empresa se administra sola: ese Administrador crea a los demás.

**Paso 4 — Las cifras legales del país.** Las carga el área de nómina de cada
empresa en `/<slug>/parametros-legales`. El Super Admin puede cargar las
oficiales del país para que todas las hereden; ver
[PARAMETROS_LEGALES.md](PARAMETROS_LEGALES.md).

---

## 3. Planes: qué se vende

Un plan tiene **límites** y **precios**.

| Límite | Qué cuenta |
|---|---|
| `max_projects` | Obras activas |
| `max_supervisors`, `max_admins`, `max_hr_users` | Usuarios de cada rol |
| `max_employees_total` | Trabajadores activos |
| `max_employees_per_project` | Trabajadores de la obra más cargada |
| `max_payrolls_per_month` | Nóminas del mes **sin contar** las liquidaciones de prestaciones |
| `allowed_regimes` | Qué modos de liquidación puede usar |

Vacío = sin tope. Los límites se aplican **en el servidor**: cuando una empresa
llega al suyo, la API responde `409` con el detalle de qué límite y cuánto lleva
usado, y la pantalla lo explica en vez de fallar sin más.

**Los precios van aparte del plan**, uno por moneda e intervalo. El catálogo
inicial se carga con `seed_plans` **sin precios**: los pone el negocio desde el
panel, no el código.

Los regímenes que puede incluir un plan:

| Código | Qué liquida |
|---|---|
| `informal` | Horas × tarifa, sin deducciones |
| `us_hourly` | Estados Unidos: horas extra de la FLSA |
| `co_formal` | Colombia: nómina legal completa |
| `co_prima`, `co_cesantias`, `co_intereses`, `co_vacaciones`, `co_liquidacion` | Prestaciones sociales de Colombia |

---

## 4. Vencimiento, bloqueo y reactivación

El ciclo es el mismo para todas:

1. **Avisos.** A 30, 15, 7, 3 y 1 día del vencimiento, y el día que vence, se
   avisa al Administrador de la empresa **y al Super Admin**. Los genera
   `notify_expirations`, que en producción corre una vez al día.
2. **Días de gracia.** Pasada la fecha, la empresa sigue trabajando los días de
   gracia que tenga el contrato.
3. **Bloqueo.** Agotada la gracia, **toda** la API de esa empresa responde `402`,
   incluida la marcación por QR: una empresa vencida no debe seguir registrando
   asistencia que después habría que liquidar. Lo único que sigue abierto es
   «Mi plan», que es lo que explica el bloqueo.
4. **Reactivación.** *Renovar* corre la fecha y devuelve el acceso al instante.
   **Los datos nunca se tocan**: al renovar, todo vuelve tal como estaba.

*Suspender* corta el acceso aunque la fecha lo permita; pide un motivo y queda en
la bitácora. *Reactivar* lo deshace.

---

## 5. Lo que el Super Admin **no** hace

- **No opera la empresa.** Puede entrar como soporte, y queda registrado, pero
  la nómina, la asistencia y las finanzas las lleva cada empresa.
- **No decide las cifras legales de nadie.** Puede cargar las oficiales del país;
  las del año las confirma quien hace la nómina.
- **No ve contraseñas.** Las temporales se muestran una vez y no se guardan en
  claro.

---

## 6. Comandos que acompañan al panel

```bash
# Catálogo de planes (sin precios: los pone el negocio).
docker compose exec web python manage.py seed_plans

# Valores legales estructurales de CO y US (sin las cifras del año).
docker compose exec web python manage.py seed_legal

# Avisos de vencimiento. En producción lo lanza el servicio «notifier» a diario.
docker compose exec web python manage.py notify_expirations

# Empresa y primer administrador desde la consola, si hiciera falta.
docker compose exec web python manage.py crear_empresa "AmbuGroup LLC" ambugroup --pais US --admin us.admin

# Datos de demostración. Solo en desarrollo: se niega con DJANGO_DEBUG=0.
docker compose exec web python manage.py seed_demo
```
