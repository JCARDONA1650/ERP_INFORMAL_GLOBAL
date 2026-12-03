# Fase 2 — Localización: país, moneda, zona horaria e idioma (cerrada)

**Rama:** `feature/localization` · **Fecha:** 3 de diciembre de 2026

Cada empresa ya tenía país, moneda, zona horaria e idioma guardados desde la Fase 1,
pero eran **datos sin efecto**: la aplicación seguía calculando todo en hora de Florida
y con centavos de dólar. Esta fase los pone a funcionar.

---

## 1. Zona horaria: el cambio que más dolía

`TenantMiddleware` ahora activa la zona horaria de la empresa durante toda la petición.

De ahí cuelga más de lo que parece. `timezone.localdate()` es quien decide **a qué día
pertenece una marcación**, y la aplicación lo usa en la fecha por defecto de la jornada,
en la validez del QR diario, en la tarifa vigente y en el tablero.

Con la zona fija en `America/New_York`, una entrada a las **23:30 en Bogotá** del 1 de
julio se habría guardado como **2 de julio**: la jornada se iba al día siguiente y, si
caía en fin de quincena, **a la quincena siguiente**. Cubierto por
`api/tests_localization.ZonaHorariaPorEmpresaTests`.

`TIME_ZONE` pasa a ser **UTC** como base neutra (ajustable con `DJANGO_TIME_ZONE`). Solo
aplica fuera de una petición —consola, comandos, panel de Django—; dentro de la
aplicación siempre manda la zona de la empresa.

---

## 2. Moneda

### Se hereda de la empresa

`Employee.currency` y `Project.contract_currency` tenían `default="USD"`. Una empresa
colombiana habría creado trabajadores y contratos en dólares sin que nadie lo notara.
Ahora se heredan de la empresa, igual que ya se corrigió con la zona horaria en la
Fase 1. Lo mismo para la moneda de cada línea de nómina y de cada movimiento de finanzas.

### El peso no se parte

`core/money.py` centraliza el redondeo:

| Moneda | Decimales | Unidad mínima |
|---|---|---|
| COP | 0 | 1 peso |
| USD | 2 | 1 centavo |
| cualquier otra | 2 | 1 centavo |

Se aplica en el cálculo de nómina, en los ajustes, en el reparto del gasto entre
proyectos al cerrar un periodo, en los totales de finanzas y en el formato de las celdas
de Excel. El reparto proporcional reparte **pesos enteros** en COP y centavos en USD, y
sigue cuadrando al céntimo: lo comprueba
`api/tests_localization.RedondeoEnPesosTests.test_el_gasto_que_genera_el_cierre_cuadra_con_la_nomina`.

### En pantalla

`formatMoney` usa la convención de cada país:

| | Antes | Ahora |
|---|---|---|
| USD | `USD 1.234,50` | `USD 1,234.50` |
| COP | `COP 1.250.000,00` | `COP 1.250.000` |

---

## 3. Idioma

Una empresa colombiana abre en español y una de Estados Unidos en inglés. Es una
propuesta, no una imposición: si la persona ya eligió idioma con el conmutador, su
elección manda aunque entre a una empresa del otro país.

---

## 4. Calendario de festivos

App nueva `legal`, con `holidays.py`. Todavía no se usa en la nómina —eso llega en la
Fase 6—, pero es su cimiento: en Colombia el trabajo en domingo o festivo tiene recargo,
así que el calendario deja de ser un adorno y pasa a formar parte del cálculo del pago.

- **Colombia** (Ley 51 de 1983, «ley Emiliani»): 6 festivos de fecha fija, 7 que se
  corren al lunes siguiente y 5 ligados a la Pascua, que se calcula con el algoritmo de
  Gauss y está anclada a fechas conocidas en las pruebas.
- **Estados Unidos**: los 11 festivos federales; los de fecha fija que caen en fin de
  semana se observan el viernes o el lunes contiguo (5 U.S.C. § 6103).

Se calculan, no se listan año por año: una tabla escrita a mano se queda corta en cuanto
pasa el año y nadie la actualiza.

### Un detalle que las pruebas obligaron a mirar

El plan daba por hecho que Colombia tiene 18 festivos al año. **No siempre.** En 2025 y
en 2030, San Pedro y San Pablo —trasladado al lunes— cae el **mismo lunes** que el
Sagrado Corazón: son **17 días de descanso**, no 18. El modelo los guarda como un solo
día con los dos nombres. Contarlos por separado habría pagado un recargo de más.

| Año | Días festivos en Colombia |
|---|---|
| 2024, 2026, 2027, 2028, 2029, 2031 | 18 |
| 2025, 2030 | 17 (coinciden San Pedro y Sagrado Corazón) |

---

## 5. Criterios de aceptación

- [x] Una marcación a las 23:30 en Bogotá queda con la fecha de Bogotá, no la de Nueva York.
- [x] Un reporte de empresa colombiana muestra `COP 1.250.000` y uno de EE. UU. `USD 1,250.00`.
- [x] El calendario colombiano traslada al lunes los festivos que corresponde, y la
      Semana Santa cuadra con la Pascua de cada año.
- [x] Una empresa colombiana crea trabajadores y proyectos en pesos sin tener que indicarlo.
- [x] La nómina en pesos no deja centavos y el gasto que genera el cierre cuadra con ella.

---

## 6. Una fragilidad corregida en las pruebas

La base `TenantTestCase` activaba la zona horaria solo en `setUp`. Una subclase que
sobrescribiera `setUp` sin llamar a `super()` se quedaba sin zona y sus horas salían en
UTC, **sin fallar de forma evidente**: simplemente daban otro resultado. Ahora se activa
también a nivel de clase, de modo que olvidar el `super()` ya no cambia los resultados en
silencio.

---

## 7. Lo que esta fase no hace

- No convierte entre monedas: los totales siguen agrupándose por moneda, sin tasa de cambio.
- El calendario de festivos existe pero **todavía no afecta a ningún cálculo de nómina**
  (Fase 6).
- No hay planes, límites ni vencimientos (Fases 3 y 4).
