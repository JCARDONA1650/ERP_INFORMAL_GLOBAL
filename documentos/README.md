# Documentos — INFORMAL ERP GLOBAL

Documentación de la versión multiempresa y multipaís (Colombia / Estados Unidos).

| Documento | Contenido |
|---|---|
| [PLAN_GLOBAL_POR_FASES.md](PLAN_GLOBAL_POR_FASES.md) | Punto de partida, decisiones de arquitectura, modelo de datos, regímenes de nómina, planes y suscripciones, y las 8 fases con criterios de aceptación |
| [USUARIOS_DEMO.md](USUARIOS_DEMO.md) | Dos empresas de prueba (una de EE. UU. y una de Colombia) con sus usuarios, proyectos, planes y casos de verificación |
| [FASE_1_MULTIEMPRESA.md](FASE_1_MULTIEMPRESA.md) | Cierre de la Fase 1: qué se construyó, las decisiones tomadas y lo que cambia para quien ya usaba la aplicación |
| [FASE_2_LOCALIZACION.md](FASE_2_LOCALIZACION.md) | Cierre de la Fase 2: zona horaria, moneda, idioma y calendario de festivos por país |
| [FASE_3_PLANES.md](FASE_3_PLANES.md) | Cierre de la Fase 3: planes con límites y precios en dos monedas, suscripciones y panel de Super Admin |
| [FASE_4_VENCIMIENTO.md](FASE_4_VENCIMIENTO.md) | Cierre de la Fase 4: avisos antes del vencimiento, bloqueo del acceso y reactivación |
| [FASE_5_REGIMENES.md](FASE_5_REGIMENES.md) | Cierre de la Fase 5: modos de liquidación por periodo, horas extra de Estados Unidos y detalle auditable del pago |
| [PARAMETROS_LEGALES.md](PARAMETROS_LEGALES.md) | Las cifras legales como datos que mantiene el área de nómina, en dos niveles y por fecha de vigencia |
| [FASE_6_NOMINA_COLOMBIA.md](FASE_6_NOMINA_COLOMBIA.md) | Cierre de la Fase 6: nómina formal colombiana, novedades y costo real para la empresa |
| [FASE_7_PRESTACIONES.md](FASE_7_PRESTACIONES.md) | Cierre de la Fase 7: prima, cesantías, intereses, vacaciones y liquidación definitiva como periodos propios |
| [FASE_8_CIERRE.md](FASE_8_CIERRE.md) | Cierre de la Fase 8: datos de demostración, los dos recorridos completos, la revisión de seguridad y el despliegue |
| [MANUAL_SUPER_ADMIN.md](MANUAL_SUPER_ADMIN.md) | Manual de quien administra la plataforma: empresas, planes, vencimientos y bloqueo |
| [FASE_9_COMPRAS.md](FASE_9_COMPRAS.md) | Compras, materiales y equipos: plan, decisiones, lo que pide cada país en una máquina y las tres entregas |
| [GUIA_QA_FLUJO_FUNCIONAL.md](GUIA_QA_FLUJO_FUNCIONAL.md) | Guion de revisión funcional desde el navegador, para entregárselo a quien pruebe la aplicación |

## Origen del código

Este repositorio parte de la rama `develop` de `ERP_INFORMAL` (56 commits, 10 de
noviembre de 2026), importada con su historial completo el 3 de diciembre de 2026.

**`ERP_INFORMAL` es de solo lectura.** No se le hace `push`, no se le crean ramas y no
se le aplica ningún cambio. Todo el trabajo de la versión global ocurre aquí.

## Estado

- **Fase 1 — Multiempresa:** hecha.
- **Fase 2 — Localización:** hecha (zona horaria, moneda, idioma y festivos por país).
- **Fase 3 — Planes y suscripciones:** hecha (catálogo de planes, límites y panel de Super Admin).
- **Fase 4 — Vencimiento y bloqueo:** hecha (avisos, bloqueo con 402 y reactivación).
- **Fase 5 — Motor por régimen:** hecha (modo por periodo, horas extra FLSA y detalle del cálculo).
- **Parámetros legales:** hechos. Las cifras del año las mantiene el área de nómina desde la aplicación.
- **Fase 6 — Nómina formal de Colombia:** hecha en desarrollo. **No se despliega sin validarla
  con el área de nómina sobre tres periodos reales.**
- **Fase 7 — Prestaciones sociales:** hecha en desarrollo (prima, cesantías, intereses,
  vacaciones y liquidación definitiva como periodos propios, reporte de provisionado frente a
  liquidado y certificación laboral). **Misma advertencia: se valida antes de desplegarla.**
- **Fase 8 — Cierre:** hecha (comando `seed_demo`, los dos recorridos completos de extremo a
  extremo, revisión de aislamiento entre empresas y despliegue revisado).

Las ocho fases del plan están cerradas. **La nómina colombiana y sus prestaciones no se
despliegan sin validarlas con el área de nómina sobre periodos reales.**

## Ramas

- `main` — versiones estables.
- `dev` — integración.
- `feature/*` — una por fase del plan; se integra a `dev` mediante pull request.
