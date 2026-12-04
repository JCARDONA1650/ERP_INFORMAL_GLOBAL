# Fase 7 — Prestaciones sociales de Colombia (cerrada en desarrollo)

**Rama:** `feature/payroll-prestaciones` · **Fecha:** 4 de diciembre de 2026

> ## Antes de usarla en producción
>
> Esto decide pagos reales de personas, y además pagos grandes: una prima o una
> liquidación definitiva no se corrige en la quincena siguiente. **No se
> despliega sin liquidar en paralelo con el método actual de la empresa y que lo
> revise quien hace la nómina.** Las pruebas garantizan que el motor calcula lo
> que se le dijo que calculara; no que lo que se le dijo sea lo que su contador
> espera ver.

---

## 1. Cinco liquidaciones, cinco periodos

Hasta ahora las prestaciones solo se **provisionaban** mes a mes. Ahora además
se **liquidan y se pagan**, y cada una es un periodo propio: se crea con su
rango, se recalcula, se revisa línea por línea y se cierra, igual que una
nómina.

| Modo | Qué paga | Rango habitual | Cuándo se paga |
|---|---|---|---|
| `co_prima` | Prima de servicios | semestre | 30 de junio y 20 de diciembre |
| `co_cesantias` | Cesantías del año | año | al fondo, antes del 14 de febrero |
| `co_intereses` | Intereses de cesantías | año | al trabajador, antes del 31 de enero |
| `co_vacaciones` | Vacaciones causadas y no disfrutadas | año | cuando se compensan en dinero |
| `co_liquidacion` | Liquidación definitiva | el mes de los retiros | al terminar el contrato |

Al elegir el modo, la pantalla **propone el rango**: el semestre que toca para
la prima, el año para las demás. Las fechas se siguen pudiendo cambiar.

---

## 2. De dónde sale cada cifra

**La base es lo que de verdad se ganó.** Salario del contrato **más el promedio
mensual de lo variable que ya se liquidó** en ese rango —recargos y horas
extra— **más el auxilio de transporte** cuando se cobra. Quien hizo muchas horas
extra tiene una prima mayor que su básico, que es como debe ser. El promedio se
lee de los periodos ya liquidados; si no hay ninguno, la base es el salario y no
se inventa nada.

**Las vacaciones llevan otra base.** El artículo 192 del CST deja fuera las
horas extra y el trabajo en días de descanso obligatorio, y el auxilio de
transporte tampoco entra. El recargo nocturno sí.

**Las fórmulas son las de la ley**, no porcentajes aproximados:

| Prestación | Fórmula |
|---|---|
| Prima | base × días ÷ 360 |
| Cesantías | base × días ÷ 360 |
| Intereses | cesantías × días × 12 % ÷ 360 |
| Vacaciones | base × días ÷ 720 |

Los divisores están en el código porque son la fórmula del CST y no cambian con
el año. El 12 % no: sale de los parámetros legales, como todo lo demás.

**Los días son los del mes de nómina de 30 días**, igual que en la Fase 6. Un
semestre completo son 180 y un año, 360. La incapacidad y las vacaciones cuentan
—el contrato sigue vivo—; la licencia no remunerada, la suspensión y la ausencia
injustificada, no.

---

## 3. Decisiones que conviene conocer

**Nadie cobra dos veces.** Quien ya no está vinculado al cerrar el rango no
entra en la prima ni en las cesantías: todo lo suyo se paga en su liquidación
definitiva. Y en la liquidación definitiva solo entra quien se va dentro del
rango del periodo.

**Cada prestación tiene su propio tiempo dentro de una liquidación final.** La
prima cuenta desde el inicio del semestre, las cesantías y sus intereses desde
el 1.º de enero, y las vacaciones desde la fecha de ingreso, descontando lo que
ya se cobró por ese concepto. La prima que sale de una liquidación definitiva y
la que sale de un periodo de prima son la misma línea de código: no hay dos
primas distintas, y hay una prueba que lo fija.

**El costo no se carga dos veces a la obra.** El de una prima ya entró mes a mes
como provisión, así que al cerrar el periodo **no se registra gasto en
Finanzas**. Quien empiece a usar el sistema a mitad de año y no haya provisionado
nada puede marcar «cargarlo igualmente» al crear el periodo, y entonces sí se
registra.

**El modo entra en la unicidad del periodo.** Las cesantías y sus intereses
comparten rango —el año— y son cosas distintas; antes habrían chocado.

**Una prestación no gasta cupo de nóminas del plan.** Con un plan de una nómina
al mes, pagar la prima en junio no puede dejar a la empresa sin poder pagar
junio.

---

## 4. El salario integral

El artículo 132 del CST deja las vacaciones **fuera** del pacto de salario
integral. Así que quien tiene salario integral no causa prima, ni cesantías, ni
intereses, ni auxilio de transporte —aparece en el periodo con el aviso que lo
explica, no desaparece sin más— pero **sí causa vacaciones**, y se le liquidan.
Esto corrige también la provisión mensual de la Fase 6, que las omitía.

---

## 5. Lo provisionado frente a lo liquidado

Hay un reporte nuevo en **Reportes → Prestaciones**, en Excel y PDF: por
trabajador y prestación, cuánto se provisionó en el rango y cuánto se liquidó.

Sirve para dos cosas. La primera, ver qué falta por pagar: mientras la prima no
se liquide, todo lo provisionado del semestre aparece como diferencia. La
segunda es menos evidente: **un porcentaje redondeado no cuadra con la fórmula
de la ley**. Provisionar el 8,33 % doce veces da el 99,96 % de un mes, no el
100 %; sobre una base de 1.350.000 son 540 pesos de menos al año. Si se quiere
que cuadre al peso, el valor que hay que cargar en los parámetros legales es
8,3333. El reporte lo hace visible en vez de dejarlo escondido.

---

## 6. Certificación laboral

También en Reportes: un PDF con el nombre, el documento, el cargo, el tipo de
contrato y las fechas de ingreso y retiro, y sitio para la firma. **El salario
solo sale si se marca la casilla**, porque no toda certificación lo lleva y esa
decisión es de quien la pide, no del sistema. Lo que no está en la ficha del
trabajador no se escribe: a quien no tiene documento registrado se le certifica
diciéndolo, no inventándolo. Cada expedición queda en la bitácora, con o sin
salario.

---

## 7. Qué comprueban las pruebas

42 pruebas con cifras calculadas a mano —salario 1.200.000, auxilio 150.000, así
que la base de prestaciones es 1.350.000 y la de vacaciones 1.200.000— más 15 de
API y 10 de los dos reportes:

| Liquidación | Días | Resultado |
|---|---|---|
| Prima del segundo semestre | 180 | 675.000 |
| Cesantías del año | 360 | 1.350.000 |
| Intereses de cesantías | 360 | 162.000 |
| Vacaciones del año | 360 | 600.000 |

Y una liquidación definitiva con retiro el 30 de septiembre, ingreso el 1.º de
enero:

| | Días | |
|---|---|---|
| Prima del semestre | 90 | 337.500 |
| Cesantías del año | 270 | 1.012.500 |
| Intereses | 270 | 91.125 |
| Vacaciones del contrato | 270 | 450.000 |
| **Total** | | **1.891.125** |

Se cubren además: el auxilio que no entra por encima de 2 SMMLV, el ingreso a
mitad de semestre, la licencia no remunerada que resta días y la incapacidad que
no, el promedio de lo variable, las horas extra que suben la prima pero no las
vacaciones, las vacaciones ya disfrutadas que se descuentan, el salario integral
en sus dos caras, el cupo del plan y el gasto que no llega a Finanzas.

---

## 8. Lo que no hace

- **La indemnización por despido sin justa causa no se calcula.** Depende de la
  causa de la terminación y del tipo de contrato, y ninguna de las dos cosas se
  registra hoy; un número automático aquí sería una cifra legal inventada. La
  liquidación lo avisa y se registra como **ajuste de la línea, con su motivo**,
  que queda en el desprendible y en la bitácora.
- **El certificado de ingresos y retenciones (formulario 220)** queda fuera:
  necesita la retención en la fuente sobre salarios, que el sistema no calcula.
  Un certificado que dijera «retenciones: 0» sin que nadie las haya calculado
  sería un documento falso.
- **La liquidación definitiva no incluye el salario del último periodo.** Eso se
  paga en la nómina ordinaria del mes; el aviso lo recuerda.
- **Las provisiones no se reparten por proyecto en el reporte.** Llegan a
  Finanzas dentro del gasto de la nómina mensual y separarlas exigiría volver a
  repartirlas; el reporte es por trabajador, que es la pregunta que se hace el
  área de nómina.
- **Las vacaciones se calculan en dinero, no en días hábiles.** Lo causado menos
  lo ya pagado. Convertir días hábiles a calendario exigiría registrar las
  vacaciones día a día, y eso hoy no se hace.
- **Los aportes sobre vacaciones compensadas no se liquidan.** Según el criterio
  de la UGPP pueden hacer parte del IBC; la liquidación lo avisa en vez de
  decidirlo.
