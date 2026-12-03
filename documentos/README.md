# Documentos — INFORMAL ERP GLOBAL

Documentación de la versión multiempresa y multipaís (Colombia / Estados Unidos).

| Documento | Contenido |
|---|---|
| [PLAN_GLOBAL_POR_FASES.md](PLAN_GLOBAL_POR_FASES.md) | Punto de partida, decisiones de arquitectura, modelo de datos, regímenes de nómina, planes y suscripciones, y las 8 fases con criterios de aceptación |
| [USUARIOS_DEMO.md](USUARIOS_DEMO.md) | Dos empresas de prueba (una de EE. UU. y una de Colombia) con sus usuarios, proyectos, planes y casos de verificación |

## Origen del código

Este repositorio parte de la rama `develop` de `ERP_INFORMAL` (56 commits, 10 de
noviembre de 2026), importada con su historial completo el 3 de diciembre de 2026.

**`ERP_INFORMAL` es de solo lectura.** No se le hace `push`, no se le crean ramas y no
se le aplica ningún cambio. Todo el trabajo de la versión global ocurre aquí.

## Ramas

- `main` — versiones estables.
- `dev` — integración.
- `feature/*` — una por fase del plan; se integra a `dev` mediante pull request.
