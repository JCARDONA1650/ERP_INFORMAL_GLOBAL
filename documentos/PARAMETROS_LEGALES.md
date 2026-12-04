# Parámetros legales editables por el área de nómina

**Rama:** `feature/legal-parameters` · **Fecha:** 4 de diciembre de 2026
**Pruebas:** 538 en el backend y 205 en el frontend, todas en verde.

Las cifras con las que se liquida —salario mínimo, auxilio de transporte,
porcentajes de seguridad social, recargos— cambian cada año. Si viven en el
código, cada enero hay que desplegar una versión nueva, y quien de verdad las
conoce (el área de nómina) no puede tocarlas. Ahora son datos que mantiene RRHH
desde la aplicación.

---

## 1. Dos niveles, y por qué

| Nivel | Quién lo mantiene | Para qué |
|---|---|---|
| **Oficial del país** (`company` vacío) | La plataforma | Los valores de la ley, que heredan todas las empresas de ese país |
| **Propio de la empresa** | Su RRHH o Administrador | Lo que esa empresa necesita distinto, o lo que la plataforma aún no publicó |

Un solo nivel no servía. Si el RRHH de una empresa editara los valores del país,
se los cambiaría a todas las demás empresas colombianas; y si solo existieran los
oficiales, en enero el cliente se quedaría esperando a que nosotros carguemos el
salario mínimo nuevo.

**Se mezclan, no se reemplazan.** Quien solo quiera ajustar el salario mínimo no
tiene que volver a escribir los otros treinta valores, y lo que no toque se
seguirá actualizando solo cuando se publiquen los oficiales del año nuevo. La
pantalla dice de cada valor si es heredado o propio.

---

## 2. Por fecha de vigencia, no «el valor actual»

Cada juego de valores rige **desde una fecha**. En enero se crea el del año nuevo
y el anterior se queda donde estaba.

Eso no es un detalle de diseño: la nómina usa el juego vigente **en la fecha que
se liquida**, no el de hoy. Recalcular en marzo una quincena de diciembre tiene
que dar exactamente lo que daba en diciembre; si no, cualquier revisión tardía
cambiaría pagos ya hechos.

---

## 3. Qué se puede editar

El formulario se dibuja a partir de `legal/schema.py`: añadir un valor nuevo es
añadir una línea ahí, sin tocar la pantalla ni la API.

**Colombia** — ya está declarado todo lo que necesitará la nómina formal:

| Grupo | Valores |
|---|---|
| Bases del año | SMMLV, auxilio de transporte |
| Jornada | Jornada semanal, inicio y fin de la noche |
| Recargos y horas extra | Nocturno, extra diurna y nocturna, dominical y festivo, extras dominicales |
| Seguridad social | Salud y pensión (empleado y empleador), Fondo de Solidaridad Pensional |
| Riesgos laborales | ARL clases I a V |
| Parafiscales | SENA, ICBF, caja de compensación y la exoneración del art. 114-1 ET |
| Prestaciones | Prima, cesantías, intereses y vacaciones |
| Topes | IBC mínimo y máximo en SMMLV |

**Estados Unidos**: umbral e importe de la hora extra, día en que empieza la
semana laboral y salario mínimo federal y estatal.

### Dos decisiones sobre cómo se escriben

**Los porcentajes se guardan como se teclean** (8,5 y no 0,085). Quien los conoce
los conoce así, y un 0,085 mal puesto no salta a la vista mientras que un 850 sí.
La conversión a fracción se hace en un solo sitio, al calcular. Por eso un
porcentaje mayor que 100 se rechaza: casi siempre es una fracción mal escrita.

**Las cifras del año no traen valor por defecto.** Inventar un salario mínimo
plausible sería peor que dejarlo vacío: un número viejo no se nota hasta que
alguien cobra de menos. Lo que falta se marca en la pantalla y se lista en
`missing`.

---

## 4. La pantalla

`/<empresa>/parametros-legales`, para Administrador y RRHH. El supervisor no entra.

- Campos agrupados, con su unidad al lado y la norma que los respalda en la ayuda.
- Cada valor dice si es **heredado** del país o **propio de la empresa**, y los
  propios tienen un «volver al oficial».
- Un aviso arriba cuenta cuántos valores obligatorios faltan para poder liquidar.
- Se guarda solo lo que cambió. Si algo está mal escrito, **no se guarda nada** y
  el error aparece en su campo, con lo tecleado intacto para corregirlo.
- Cambiar la fecha muestra los valores de otro año.

Cada cambio queda en la bitácora de auditoría con quién y cuándo.

---

## 5. Un error que encontró una prueba

El campo JSON de los valores no admitía un objeto vacío —Django trata `{}` como
«vacío» si el campo no es `blank`—, así que **crear un juego de parámetros desde
cero fallaba siempre**. Es decir: la funcionalidad completa estaba rota para el
primer uso, que es justo el caso que importa.

---

## 6. Lo que queda para la Fase 6

Con esto, la nómina colombiana ya tiene de dónde leer las cifras. Falta:

1. Que el RRHH de Construcciones Andinas cargue los valores del año.
2. El régimen `co_formal`: IBC, deducciones, aportes patronales, provisiones,
   recargos sobre el calendario de festivos y novedades de incapacidad.
3. Validarlo con el área de nómina sobre tres periodos reales antes de producción.
