# Fase 4 — Avisos de vencimiento y bloqueo (cerrada)

**Rama:** `feature/subscription-guard` · **Fecha:** 3 de diciembre de 2026

La Fase 3 dejó el plan con fecha de vencimiento, pero esa fecha no hacía nada.
Ahora sí: se avisa antes, se bloquea cuando llega, y se desbloquea al renovar.

---

## 1. Avisos

Un comando diario, `notify_expirations`, recorre las suscripciones vivas y avisa
en hitos fijos:

| Momento | Nivel | Qué dice |
|---|---|---|
| 30 y 15 días antes | informativo | «El plan de X vence en 15 días» |
| 7, 3 y 1 día antes | atención | lo mismo, con más urgencia |
| el mismo día | urgente | «El plan de X vence hoy» |
| el día en que se cierra el acceso | urgente | «El acceso de X está bloqueado» (y que los datos siguen ahí) |

**A quién.** Al Administrador de la empresa y a nosotros como Super Admin. No a
RRHH ni a los supervisores: no es su decisión y no podrían hacer nada. Quien es
Administrador y Super Admin a la vez recibe un solo aviso, no dos.

**Una sola vez por hito.** Cada aviso lleva una clave que identifica el hecho
—«a esta suscripción le quedan 7 días»— y no el momento del envío. Por eso el
comando se puede correr a diario, o dos veces el mismo día, sin repetir nada.

**El correo va después de guardar el aviso.** Si el servidor de correo está
caído, la persona lo ve igual en la campana de la aplicación. Al revés —mandar
primero y guardar después— se perdería justo cuando más falta hace.

Probar sin mandar nada:

```bash
docker compose exec web python manage.py notify_expirations --date 2026-12-28 --dry-run
```

En producción corre solo: el servicio `notifier` del Compose lo ejecuta cada día
a la hora que diga `NOTIFY_HOUR` (8 por defecto). No se usa cron del sistema para
no meter otro demonio en la imagen; como el comando es idempotente, un reinicio
del contenedor no causa ningún daño.

---

## 2. Bloqueo

`SubscriptionGuardMiddleware` responde **402** a toda la empresa mientras el plan
no esté vigente.

**402 y no 403.** No es un problema de permisos de la persona —puede ser el mismo
Administrador de siempre—, es que la empresa no tiene plan vigente. Son cosas
distintas y la pantalla tiene que poder decirlas distinto: con 403 el usuario
leería «no tienes permisos», que es falso y además no le dice qué hacer.

| | Bloqueado |
|---|---|
| Toda la API de la empresa (`/api/t/<empresa>/…`) | Sí |
| La marcación pública por QR | **Sí** — una empresa vencida no debe seguir registrando asistencia que luego habría que liquidar |
| `GET /api/t/<empresa>/billing/status/` | No — es lo que permite explicar el bloqueo |
| Inicio de sesión, perfil, cambio de contraseña, estado del servicio | No |
| Los avisos (`/api/notifications/`) | No — la campana no puede quedarse muda justo cuando hay que avisar del bloqueo |
| Las demás empresas | No, cada una va por su cuenta |

**Cuándo se bloquea exactamente.** Vencer «hoy» significa que hoy todavía se
trabaja; el corte es al día siguiente, más los días de gracia que tenga la
suscripción. Suspender corta de inmediato, aunque la fecha todavía dé.

**Nada se borra.** El bloqueo es una puerta cerrada, no un borrado: al reactivar,
todo vuelve tal como estaba. Hay una prueba que lo comprueba leyendo los mismos
proyectos después de reactivar.

Una empresa **sin plan asignado no se bloquea**: recién creada, antes de que el
Super Admin le ponga plan, tiene que poder trabajar.

---

## 3. En la pantalla

- **Campana de avisos** en el encabezado, con el número de no leídos y «marcar
  todo como leído». Los avisos son de la persona, no de la empresa: quien trabaja
  en dos empresas los ve todos juntos, sin cambiar de una a otra.
- **Pantalla de plan vencido** (`/<empresa>/plan-vencido`). Lo importante ahí no
  es el aviso sino la tranquilidad: quien la ve casi nunca puede resolverlo por su
  cuenta, así que lo que necesita saber es que no ha perdido nada y a quién acudir.
  Muestra el plan, la fecha en que venció y el estado.
- Un interceptor lleva a esa pantalla en cuanto el servidor responde 402.

---

## 4. Un error que encontró una prueba

El interceptor del frontend llamaba a `inject()` **dentro** del `catchError`, que
se ejecuta más tarde, ya fuera del contexto de inyección de Angular. El efecto
habría sido silencioso en producción: el 402 llegaba, pero la pantalla de bloqueo
nunca se abría y el usuario se quedaba mirando una lista vacía sin explicación.
Ahora los servicios se resuelven al entrar al interceptor.

---

## 5. Criterios de aceptación

- [x] Una suscripción vencida ayer con 0 días de gracia: toda la API devuelve 402
      y el frontend muestra la pantalla de plan vencido.
- [x] Correr el comando dos veces el mismo día no genera avisos duplicados.
- [x] Reactivar devuelve el acceso sin reiniciar el servidor y sin perder datos.
- [x] El aviso D-7 llega al Administrador de la empresa **y** al Super Admin.
- [x] El último día de vigencia todavía se trabaja; los días de gracia aguantan.

---

## 6. Lo que esta fase no hace

- No cobra. La renovación sigue siendo manual desde el panel de Super Admin.
- Los avisos son por correo y en la aplicación; no hay SMS ni WhatsApp.
- El comando corre con un bucle diario dentro de un contenedor. Si más adelante
  hacen falta tareas programadas de verdad (reintentos, colas, horarios por
  empresa), el paso natural es Celery con beat.
