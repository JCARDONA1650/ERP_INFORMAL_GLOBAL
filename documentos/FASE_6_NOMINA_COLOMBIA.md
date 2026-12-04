# Fase 6 — Nómina formal de Colombia (cerrada en desarrollo)

**Rama:** `feature/payroll-colombia` · **Fecha:** 4 de diciembre de 2026

> ## Antes de usarla en producción
>
> Esto decide pagos reales de personas. **No se despliega sin liquidar antes tres
> periodos en paralelo con el método actual de la empresa y que los revise quien
> hace la nómina.** Las pruebas garantizan que el motor calcula lo que se le dijo
> que calculara; no garantizan que lo que se le dijo sea lo que su contador
> espera ver.

---

## 1. Qué liquida

El modo `co_formal` calcula, en este orden:

| Paso | Qué sale |
|---|---|
| **Devengado** | Salario del periodo, auxilio de transporte, recargos y horas extra, incapacidades, licencias y vacaciones |
| **IBC** | La base de cotización: lo salarial, sin auxilio ni incapacidad, entre el mínimo y el máximo legales |
| **Deducciones** | Salud y pensión del trabajador, y el Fondo de Solidaridad Pensional cuando aplica |
| **Aportes de la empresa** | Salud, pensión, ARL según la clase de riesgo, SENA, ICBF y caja de compensación |
| **Provisiones** | Prima, cesantías, intereses de cesantías y vacaciones |

El **neto a pagar** es el devengado menos las deducciones. Lo que llega a
Finanzas no es eso: es **lo que le cuesta a la empresa** —devengado más aportes
más provisiones—, porque lo que sale de caja por un trabajador no es su neto.
En los modos sin aportes ambos coinciden, así que el gasto registrado no cambia
para ellos.

**Ninguna cifra está en el código.** Todas salen de los parámetros legales que
mantiene el área de nómina, y se toman los vigentes **en la fecha que se
liquida**.

---

## 2. Decisiones que conviene conocer

**El mes de nómina son 30 días.** El 31 no cuenta y el último día de febrero
vale por los que falten hasta 30. Así una quincena siempre son 15 días, caiga en
el mes que caiga, que es como se paga y como la gente espera ver su desprendible.

**Se paga el contrato, no las marcaciones.** Quien estuvo todo el mes
incapacitado no aparece en la asistencia y aun así cobra. La lista de a quién se
liquida sale de los trabajadores vinculados; la asistencia solo aporta los
recargos y las horas extra. Quien entra o sale a mitad de periodo cobra los días
que estuvo.

**Los recargos salen de la asistencia, hora por hora.** Cada turno se reparte
entre ocho franjas —diurna, nocturna, dominical y dominical nocturna, cada una
ordinaria o extra— usando el calendario de festivos de la Fase 2. Un turno que
cruza la medianoche hacia un festivo cambia de franja a partir de las doce, y hay
una prueba que lo fija.

Dos aproximaciones dentro de esa clasificación, que están documentadas en el
código y conviene tener presentes:

- **El descuento de almuerzo se reparte proporcionalmente** entre las franjas.
  Saber en qué franja cayó cada minuto de almuerzo exigiría registrarlo, y no se
  registra.
- **Las horas extra son las últimas del turno.** Pasada la jornada diaria, lo que
  sigue es extra y se cobra con el recargo de la franja en la que caiga.

**La hora ordinaria nocturna solo cobra el recargo**, porque el salario del mes
ya paga la hora. La hora extra cobra la hora completa más su recargo, porque esa
no está en el salario.

---

## 3. Novedades

Incapacidades, licencias, vacaciones, ausencias y suspensiones se registran en
`/<empresa>/novedades`. Cada tipo trae el porcentaje que marca la ley y se puede
ajustar caso por caso.

- Los días de novedad salen del salario ordinario y se pagan aparte, al
  porcentaje que corresponda.
- Durante la incapacidad y las vacaciones no se causa auxilio de transporte.
- Si dos novedades se solapan en una fecha, esa fecha cuenta **una sola vez**.
- Una novedad que empieza antes del periodo solo aporta los días que caen dentro.

---

## 4. El cálculo se explica

Cada línea guarda sus partidas con concepto, cantidad, tarifa e importe, y la
pantalla las agrupa en devengado, deducciones, aportes y provisiones, cerrando
con el neto y el costo para la empresa. **Los totales se arman sumando el detalle
ya redondeado**, no al revés: lo que se guarda como total es exactamente lo que
suman las partidas que lo explican.

---

## 5. Avisos en lugar de bloqueos

| Aviso | Cuándo |
|---|---|
| Sin parámetros legales | No hay valores de Colombia para esa fecha |
| Faltan valores por cargar | Hay juego, pero incompleto |
| Sin salario mensual | El trabajador no está configurado para nómina formal |
| Sin clase de riesgo | No se liquidó el aporte de ARL |
| El IBC subió al mínimo legal | El devengado quedó por debajo del piso |
| Reglas propias de la incapacidad | Hay días de incapacidad: sus aportes no se modelan |
| Contrato de aprendizaje | Sus aportes tienen reglas propias |
| Exoneración del art. 114-1 | No se liquidaron SENA, ICBF ni salud de la empresa |
| Salario integral | No causa prestaciones ni auxilio |

---

## 6. Qué comprueban las pruebas

49 pruebas con cifras calculadas a mano —SMMLV 1.000.000, auxilio 150.000,
jornada 48/8— para que cualquiera pueda rehacerlas con una calculadora. Ejemplo
completo de una quincena con salario de 1.200.000:

| | |
|---|---|
| Salario (15 días × 40.000) | 600.000 |
| Auxilio de transporte | 75.000 |
| **Devengado** | **675.000** |
| Salud y pensión del trabajador (4 % + 4 % del IBC) | −48.000 |
| **Neto a pagar** | **627.000** |
| Aportes de la empresa | 218.760 |
| Provisiones | 144.223 |
| **Costo para la empresa** | **1.037.983** |

Se cubren además: el tope de 2 SMMLV del auxilio, el salario integral, el piso y
el techo del IBC, el Fondo de Solidaridad desde 4 SMMLV, la exoneración del
114-1, ingreso y retiro a mitad de periodo, los siete tipos de novedad, los
recargos de las ocho franjas y el gasto que llega a Finanzas.

---

## 7. Un error que encontraron las pruebas

La asistencia se guarda en UTC, y la clasificación de franjas usaba esa marca
**sin convertir a la hora de la obra**. Un turno de 20:00 a medianoche en Bogotá
se clasificaba con la hora de Greenwich: las horas nocturnas salían donde no era
y el recargo se pagaba mal. Ahora se convierte antes de clasificar, y
`classify_shift` deja dicho en su documentación que espera horas locales.

También se corrigió el piso del IBC: se aplicaba sobre los días del periodo y no
sobre los que de verdad cotizan, de modo que quien estuvo media quincena
incapacitado cotizaba como si hubiera trabajado la quincena entera.

Y un tercero, que salió de revisar a mano una liquidación de verdad: **los
intereses de cesantías salían doce veces más pequeños**. El 12 % anual se estaba
prorrateando otra vez por los días del periodo, cuando la parte del año ya venía
dentro de la cesantía provisionada. La regla correcta es directa —intereses = 12 %
de las cesantías del periodo—, y así las doce provisiones mensuales suman el 12 %
de la cesantía anual, que es lo que se paga en enero. Hay una prueba que fija esa
proporción.

---

## 8. Lo que no hace

- **Prima, cesantías y liquidación final** se provisionan, pero todavía no se
  liquidan como periodos propios: es la Fase 7.
- **Retención en la fuente** sobre salarios: fuera de alcance.
- **Nómina electrónica DIAN y archivos PILA**: fuera de alcance; requieren
  habilitación y un operador tecnológico.
- Los **aportes durante la incapacidad** siguen reglas propias que no se modelan;
  la liquidación lo avisa.
- El **contrato de aprendizaje** se señala para revisar a mano.
- La distribución de la jornada por turnos no se modela: las horas extra se
  cuentan contra una jornada diaria fija, configurable.
