# Fase 5 — Motor de nómina por régimen y horas extra de Estados Unidos (cerrada)

**Rama:** `feature/payroll-regimes` · **Fecha:** 4 de diciembre de 2026

La nómina sabía hacer una sola cosa: horas por tarifa. Ahora el **cómo** se
liquida es una pieza aparte, elegible por periodo, y la primera regla legal de
verdad —las horas extra de la FLSA— ya está dentro.

Esta fase es el paso previo obligado a la nómina colombiana: si Colombia se
hubiera metido directamente en el cálculo existente, habría quedado un `if país`
creciendo dentro de una función que ya decide pagos.

---

## 1. El modo de liquidación es del periodo

`PayrollPeriod.regime` decide cómo se convierte el tiempo en dinero. Es del
**periodo**, no de la empresa, que es justo lo que pediste: una empresa
colombiana puede liquidar un mes informal y el siguiente formal, sin tocar nada
de su configuración.

| Modo | Qué hace | Estado |
|---|---|---|
| `informal` | Horas × tarifa, sin deducciones. Vale en los dos países; solo cambia la moneda. | Funciona |
| `us_hourly` | Informal + horas extra de la FLSA y aviso de salario mínimo. | Funciona |
| `co_formal` | Nómina legal colombiana. | Fase 6 |

Qué modos puede usar una empresa lo decide su plan (`allowed_regimes`). Pedir uno
que el plan no incluye responde **409** con `regime_not_allowed`. Sin plan
contratado, solo vale el informal.

```
payroll/regimes/
  base.py       el contrato y lo que comparten todos
  informal.py   el cálculo de siempre, movido tal cual
  usa.py        horas extra FLSA y salario mínimo
```

Añadir un país es añadir un archivo ahí. El motor —recoger la asistencia,
escribir las líneas, conservar los ajustes, cerrar el periodo y llevarlo a
Finanzas— no cambia.

---

## 2. Horas extra de Estados Unidos

La FLSA (29 U.S.C. §207) paga a 1.5 lo que pase de 40 horas **en la semana
laboral**, no en el periodo de pago. Dos detalles que suelen salir mal:

**Se cuenta por semana, no por quincena.** Dos semanas de 30 horas suman 60 en la
quincena y no generan ni una hora extra. Hay una prueba para eso.

**La tarifa ordinaria es el promedio ponderado de la semana**, como la define la
propia norma. Si a alguien le cambia la tarifa el jueves, la hora extra no se
paga ni a la vieja ni a la nueva: se paga sobre el promedio. Ejemplo que está en
las pruebas: 27 h a 20 y 18 h a 30 → promedio 24 → 40 × 24 + 5 × 36 = 1 140.

El umbral, el multiplicador y el día en que empieza la semana son **parámetros
legales**, no constantes del código.

### Lo que esto todavía no resuelve

Cuando la quincena parte una semana laboral por la mitad, el cálculo solo ve los
días de este lado del corte, y el total de esa semana podría pasar de 40 contando
los días del periodo anterior. **No se da por bueno en silencio:** la línea
afectada lleva un aviso que lo dice. La forma de evitarlo es alinear los periodos
de pago con las semanas laborales.

---

## 3. El pago se explica, no solo se calcula

Cada línea guarda ahora el detalle de cómo salió: `PayrollLineConcept` con
concepto, cantidad, tarifa e importe. El desprendible y el reporte se arman
leyendo eso, no recalculando: si el cálculo cambia el año que viene, lo ya
liquidado se sigue explicando igual.

**El detalle siempre suma el total de la línea.** El redondeo de cada partida se
ajusta en la mayor, porque un detalle que no cuadra con el total deja de explicar
nada. Hay una prueba con una tarifa de 19,99 justamente para eso.

En la pantalla, cada línea tiene «Ver cálculo» y, debajo, las partidas.

---

## 4. Avisos en lugar de bloqueos

El cálculo no se detiene por una irregularidad: la señala y sigue, porque quien
revisa la nómina sabe si hay una razón y el pago no puede quedarse esperando.

| Aviso | Cuándo |
|---|---|
| Tarifa por debajo del salario mínimo | La menor tarifa aplicada es inferior al mínimo vigente (Florida: 15,00) |
| Semana partida entre dos periodos | La quincena corta una semana laboral con horas |
| Pago por día sin horas extra | Un supervisor con valor fijo por día: la FLSA pide revisarlo a mano si no es exento |
| Sin parámetros legales cargados | No hay valores del país para esa fecha |

Ese último salió de una prueba: sin parámetros cargados, el aviso de salario
mínimo **nunca se emitía**, y su ausencia se leía como «todo en regla». Ahora se
liquida igual, con los valores de la norma, pero diciéndolo.

---

## 5. Los valores legales son datos

App `legal`, modelo `LegalParameterSet`: país, fecha de vigencia y un JSON con
los valores. La nómina usa **el juego vigente en la fecha que se liquida**, no el
de hoy: recalcular en marzo una quincena de diciembre tiene que dar lo mismo que
daba en diciembre.

```bash
docker compose exec web python manage.py seed_legal
```

Carga los de Estados Unidos (umbral de 40 h, multiplicador 1.5, mínimo federal
7,25 y de Florida 15,00). Los de Colombia llegan en la Fase 6, que es cuando
hacen falta. **Las cifras hay que confirmarlas contra la norma vigente del año
antes de liquidar en producción**; por eso son datos editables y no código.

---

## 6. Criterios de aceptación

- [x] Las pruebas de nómina que ya existían pasan **sin cambiar un solo resultado**
      con el modo informal.
- [x] 45 horas en la semana con `us_hourly`: 40 ordinarias + 5 a 1.5×.
- [x] Una tarifa por debajo del mínimo de Florida avisa, no bloquea.
- [x] El detalle de la línea lista cada concepto con cantidad, tarifa e importe,
      y suma exactamente el total.

---

## 7. Lo que esta fase no hace

- No retiene impuestos federales ni estatales: sigue fuera de alcance, como
  estaba en el proyecto original.
- Las horas extra no se calculan para quien cobra por día.
- Las semanas que la quincena parte se avisan, no se corrigen.
- `co_formal` está declarado pero todavía no calcula: es la Fase 6.
