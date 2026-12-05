# Fase 8 — Cierre: datos de demostración, recorridos completos y despliegue

**Rama:** `feature/global-release` · **Fecha:** 5 de diciembre de 2026

Esta fase no añade funciones: comprueba que lo construido en las siete
anteriores funciona junto, deja la aplicación lista para enseñarla y documenta
cómo se despliega.

---

## 1. `seed_demo`: las dos empresas de la documentación, de verdad

Un comando crea lo que [USUARIOS_DEMO.md](USUARIOS_DEMO.md) describía en papel:

```bash
docker compose exec web python manage.py seed_demo
```

Deja **AmbuGroup LLC** (Estados Unidos, plan `us-pro`) y **Construcciones
Andinas S.A.S.** (Colombia, plan `co-empresarial`), con sus usuarios, tres obras
cada una, 10 y 12 trabajadores, asistencia de diciembre y las nóminas ya
liquidadas: la semana de la FLSA en Estados Unidos y, en Colombia, noviembre en
informal, la primera quincena de diciembre en formal y la prima del semestre.

Tres decisiones:

- **Se niega a correr con `DJANGO_DEBUG=0`.** Las contraseñas están en el
  repositorio; en producción no pueden existir estas cuentas. Hay una prueba que
  lo fija.
- **Es idempotente.** Volver a correrlo actualiza en vez de duplicar, y no crea
  una suscripción nueva si la que hay ya es la misma.
- **Las cifras legales que carga para Colombia son de demostración.** El salario
  mínimo y el auxilio de transporte los fija un decreto cada año: el comando los
  pone para que la demo cuadre y lo dice en pantalla cada vez.

La suscripción colombiana **vence el 31 de diciembre de 2026 con tres días de
gracia**, a propósito: es lo que permite ver en la demo los avisos, la gracia y
el bloqueo con 402.

---

## 2. Los dos recorridos completos

`api/tests_e2e.py` recorre la aplicación entera por la API, como lo haría una
persona, sin atajos:

**Estados Unidos.** El Super Admin crea el plan y la empresa —la moneda, la zona
horaria y el idioma salen del país—, contrata, da de alta al primer
Administrador; este entra con su contraseña temporal, la cambia, carga los
parámetros legales, crea la obra y el trabajador, se registra la semana, se
liquida la nómina por hora (40 ordinarias y 5 extra a 1,5×), se cierra, el gasto
aparece en Finanzas, se descarga el desprendible y, al pasarse del tope de
obras, el servidor responde 409.

**Colombia.** Lo mismo hasta el alta, y después: Recursos Humanos carga las
cifras del año y registra una incapacidad, se liquida la quincena en nómina
formal con su desprendible concepto por concepto, se cierra y el costo —no el
neto— llega a Finanzas; se liquida la prima del semestre, que **no gasta cupo de
nóminas** y **no vuelve a cargar el costo**; vence la suscripción y toda la
empresa responde 402 salvo «Mi plan»; el Super Admin renueva y todo vuelve con
los datos intactos.

Si uno de los dos se rompe, la aplicación no sirve aunque el resto esté en
verde.

---

## 3. Lo que encontró la revisión

Cinco defectos reales, todos con su prueba:

**La zona horaria se perdía fuera de una petición.** El cálculo de la nómina
depende del reloj de la empresa, y quien lo activaba era el middleware. Un
comando o una tarea programada no pasan por ahí: al liquidar desde la consola,
un turno de día en Bogotá salía con horas nocturnas inventadas, porque se
clasificaba en UTC. Ahora `recalculate_period` fija la zona de la empresa él
mismo, lo pida quien lo pida.

**El middleware pisaba la zona horaria de quien lo llamó.** Al terminar la
petición hacía `timezone.deactivate()` en vez de devolver la que hubiera antes.
En producción apenas se nota —cada petición activa la suya—, pero bastaba para
que, entre medianoche y las cinco de la mañana UTC, una prueba viera un día y el
servidor otro. Ahora se restaura con `timezone.override`.

**Un domingo de noche sin recargos cargados tiraba la nómina entera.** Se
sumaban dos tasas nulas. Ahora esa hora se deja sin liquidar y lo dice el aviso
de parámetros incompletos, que es lo que ya hacían los demás.

**El recargo del 150 % no se podía escribir.** Los porcentajes estaban topados
en 100, lo cual está bien para una deducción y está mal para un recargo: la hora
extra dominical nocturna colombiana es del 150 % y el formulario la rechazaba.
Ahora cada campo puede declarar su tope y los recargos tienen el suyo.

**Crear una empresa pedía escribir la moneda y la zona horaria.** El modelo ya
las deduce del país; el panel las exigía igual, lo que daba trabajo de más y
permitía una empresa de Florida con la hora de Bogotá. Ahora se dejan en blanco
y las pone el país.

A eso se suma algo que no era un defecto pero lo parecía: **19 clases de prueba
no llamaban a `super().setUp()`** y se quedaban sin la zona horaria de la
empresa. Con las dos correcciones de arriba ya no importaba tanto, pero se
arregló: una prueba que depende de la hora a la que se ejecuta no sirve de
guardia.

---

## 4. Aislamiento entre empresas

La barrida que prueba endpoint por endpoint que cambiar el slug de la URL no
abre nada ahora incluye lo que llegó en las fases 6 y 7: parámetros legales,
novedades, estado del plan, el balance de prestaciones y la certificación
laboral. Son 30 rutas de lectura y 8 de escritura, todas con 403.

---

## 5. Despliegue

Ya estaba montado desde fases anteriores y se revisó entero:

- `docker-compose.prod.yml` levanta `db`, `web` (Django con waitress),
  `notifier` (los avisos de vencimiento, una vez al día) y `nginx`, que solo
  escucha en `127.0.0.1` y espera un proxy delante que termine el HTTPS.
- El `Dockerfile` trae su `HEALTHCHECK`; nginx no arranca hasta que `web`
  responde.
- La integración continua corre, en cada *push* a `dev` y a `main`: que no
  falten migraciones, `check --deploy`, las pruebas del backend con cobertura y
  las del frontend más la compilación de producción.

Los pasos concretos están en el [README](../README.md#despliegue-en-producción-servidor-propio--vps).

---

## 6. Dónde queda todo

| | |
|---|---|
| Pruebas del backend | **681** |
| Pruebas del frontend | **211** |
| Recorridos completos | 2 (Colombia y Estados Unidos) |
| Apps | 12 · `tenants`, `billing`, `legal`, `notifications`, `superadmin` nacieron en estas fases |

---

## 7. Lo que sigue fuera de alcance

- **Retención en la fuente** sobre salarios, y con ella el certificado de
  ingresos y retenciones (formulario 220).
- **Nómina electrónica DIAN y archivos PILA**: requieren habilitación ante la
  DIAN y un operador tecnológico.
- **Indemnización por despido sin justa causa**: depende de la causa de la
  terminación, que no se registra. Se añade como ajuste con su motivo.
- **Más países.** La arquitectura los admite —añadir uno es añadir una
  estrategia de régimen y un esquema de parámetros—; el contenido legal no está.
- **El documento académico** del proyecto aplicado vive fuera de este
  repositorio y hay que actualizarlo con el alcance multipaís.

---

> ## Lo que no puede faltar antes de producción
>
> La nómina colombiana y sus prestaciones deciden pagos reales. **No se
> despliegan sin liquidar en paralelo con el método actual de la empresa y que
> lo revise quien hace la nómina**, y sin cargar las cifras del decreto del año
> en «Parámetros legales». Las pruebas garantizan que el motor calcula lo que se
> le dijo que calculara; no que lo que se le dijo sea lo que su contador espera
> ver.
