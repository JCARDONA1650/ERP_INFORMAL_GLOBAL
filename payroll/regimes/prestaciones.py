"""Prestaciones sociales de Colombia: prima, cesantías, intereses, vacaciones
y liquidación definitiva.

Cada una es un **periodo propio**: se crea con su rango, se recalcula, se revisa
y se cierra como cualquier nómina, y deja guardado su detalle. Lo que cambia
respecto del mes es de dónde sale el dinero. La nómina mensual mira la
asistencia; una prima mira el tiempo que la persona lleva vinculada y lo que ya
se le liquidó.

El costo ya entró mes a mes como provisión, así que **estos periodos no lo
vuelven a cargar a Finanzas** salvo que se diga lo contrario al crearlos: si lo
hicieran, la obra pagaría dos veces la misma prima.

Como en la nómina mensual, ninguna cifra del año está escrita aquí: el salario
mínimo, el auxilio y los porcentajes salen de los parámetros legales vigentes en
la fecha que se liquida. Los divisores sí —360 días el año de nómina, 720 las
vacaciones—, porque son la fórmula del Código Sustantivo del Trabajo y no
cambian con el año.

Advertencia que conviene no perder de vista: esto decide pagos reales. Antes de
usarlo en producción hay que liquidar en paralelo con el método actual de la
empresa y que lo revise quien hace la nómina.
"""
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Sum

from legal.services import parameters_for

from .base import EmployeeResult, PayrollRegime
from .colombia import (
    CERO,
    MES_NOMINA,
    Contexto,
    dias_nomina,
    pesos,
    peso_dia,
    porcentaje,
)

# El año de nómina son 360 días (12 meses de 30). Las vacaciones son 15 días
# hábiles por año, que en dinero se expresan como el salario por los días
# trabajados entre 720: 360 días trabajados dan medio mes de salario.
DIAS_ANUALES = Decimal(360)
DIVISOR_VACACIONES = Decimal(720)

SEMESTRE = 6
TOPE_DIAS_SEMESTRE = 180

# Lo variable que ya se liquidó y entra en la base de prima y cesantías.
VARIABLES = (
    "recargo_nocturno",
    "recargo_dominical",
    "hora_extra_diurna",
    "hora_extra_nocturna",
    "hora_extra_dominical_diurna",
    "hora_extra_dominical_nocturna",
)

# El artículo 192 del CST deja fuera de la base de vacaciones las horas extra y
# el trabajo en días de descanso obligatorio. El recargo nocturno sí entra.
VARIABLES_VACACIONES = ("recargo_nocturno",)

# Vacaciones que ya se pagaron, disfrutadas o compensadas en dinero.
VACACIONES_PAGADAS = ("vacaciones_disfrutadas", "vacaciones_compensadas")

AVISO_SIN_SALARIO = (
    "No tiene salario mensual configurado: no se puede liquidar su prestación. "
    "Revísalo en la ficha del trabajador."
)


# ───────────────── fórmulas ─────────────────
# Están sueltas a propósito: la prima de un semestre y la prima de una
# liquidación definitiva salen de la misma línea, no de dos copias parecidas.


def valor_prima(base: Decimal, dias: int) -> Decimal:
    """Artículo 306 del CST: 30 días de salario por año, proporcional."""
    return base * dias / DIAS_ANUALES


def valor_cesantias(base: Decimal, dias: int) -> Decimal:
    """Artículo 249 del CST: un mes de salario por año, proporcional."""
    return base * dias / DIAS_ANUALES


def valor_intereses(cesantias: Decimal, dias: int, tasa: Decimal) -> Decimal:
    """Ley 52 de 1975: el 12 % anual sobre la cesantía, por el tiempo que se tuvo.

    Un año completo paga el 12 % de la cesantía; medio año, la mitad de ese
    12 % sobre una cesantía que además es la mitad. Por eso los días entran dos
    veces: una en la cesantía y otra aquí.
    """
    return cesantias * Decimal(dias) * tasa / DIAS_ANUALES


def valor_vacaciones(base: Decimal, dias: int) -> Decimal:
    """Artículo 186 del CST: 15 días hábiles por año, en dinero."""
    return base * dias / DIVISOR_VACACIONES


def inicio_semestre(fecha: dt.date) -> dt.date:
    return fecha.replace(month=1 if fecha.month <= SEMESTRE else 7, day=1)


def inicio_anio(fecha: dt.date) -> dt.date:
    return fecha.replace(month=1, day=1)


def contrato_dentro(empleado, inicio: dt.date, fin: dt.date) -> tuple[dt.date, dt.date]:
    """El trozo del rango en que la persona estuvo vinculada."""
    desde = max(inicio, empleado.hire_date or inicio)
    hasta = min(fin, empleado.termination_date or fin)
    return desde, hasta


def dias_liquidables(inicio: dt.date, fin: dt.date, novedades) -> int:
    """Días que cuentan para la prestación, en el mes de nómina de 30 días.

    La incapacidad y las vacaciones cuentan: el contrato sigue vivo. La licencia
    no remunerada, la suspensión y la ausencia injustificada no, porque suspenden
    el contrato o no hubo servicio.
    """
    from payroll.novelties import AUSENCIA, LICENCIA_NO_REMUNERADA, SUSPENSION

    if fin < inicio:
        return 0
    no_cuentan = {LICENCIA_NO_REMUNERADA, SUSPENSION, AUSENCIA}
    descontadas: set[dt.date] = set()
    for novedad in novedades:
        if novedad.kind in no_cuentan:
            descontadas.update(novedad.dates_within(inicio, fin))
    perdidos = sum(peso_dia(fecha) for fecha in descontadas)
    return max(0, dias_nomina(inicio, fin) - perdidos)


# ───────────────── lo ya liquidado ─────────────────


class Historial:
    """Lo que la empresa ya liquidó, leído de una vez para todo el rango.

    Sirve para dos cosas: promediar lo variable —quien hace muchas horas extra
    tiene una prima mayor que su salario básico— y no pagar dos veces unas
    vacaciones que ya se cobraron.

    Un periodo entra en el promedio de un rango solo si cabe entero dentro de él.
    Las quincenas y los meses encajan con los semestres y los años; lo que se
    salga del rango se deja fuera antes que repartirlo a ojo.
    """

    def __init__(self, company, desde: dt.date, hasta: dt.date):
        from payroll.models import REGIME_CO_FORMAL, STATUS_OPEN, PayrollPeriod

        self.desde, self.hasta = desde, hasta
        self._variables = self._leer(company, desde, hasta, VARIABLES, REGIME_CO_FORMAL)
        self._vacaciones = self._leer(company, desde, hasta, VACACIONES_PAGADAS, None)
        self.sin_cerrar = PayrollPeriod.all_objects.filter(
            company=company,
            regime=REGIME_CO_FORMAL,
            status=STATUS_OPEN,
            start_date__gte=desde,
            end_date__lte=hasta,
        ).exists()

    @staticmethod
    def _leer(company, desde, hasta, codigos, regimen) -> dict:
        from payroll.models import PayrollLineConcept

        consulta = PayrollLineConcept.objects.filter(
            line__period__company=company,
            line__period__start_date__gte=desde,
            line__period__end_date__lte=hasta,
            concept__code__in=codigos,
        )
        if regimen:
            consulta = consulta.filter(line__period__regime=regimen)

        porEmpleado: dict[int, list] = defaultdict(list)
        filas = consulta.values(
            "line__employee_id",
            "line__period__start_date",
            "line__period__end_date",
            "concept__code",
        ).annotate(total=Sum("amount"))
        for fila in filas:
            porEmpleado[fila["line__employee_id"]].append(
                (
                    fila["line__period__start_date"],
                    fila["line__period__end_date"],
                    fila["concept__code"],
                    fila["total"],
                )
            )
        return porEmpleado

    @staticmethod
    def _sumar(origen, empleado_id, inicio, fin, codigos) -> Decimal:
        total = CERO
        for desde, hasta, codigo, valor in origen.get(empleado_id, ()):
            if desde >= inicio and hasta <= fin and codigo in codigos:
                total += valor
        return total

    def promedio_mensual(self, empleado_id, inicio, fin, codigos) -> Decimal:
        """Lo variable del rango, repartido entre los meses que tiene."""
        meses = Decimal(dias_nomina(inicio, fin)) / MES_NOMINA
        if meses <= 0:
            return CERO
        return self._sumar(self._variables, empleado_id, inicio, fin, codigos) / meses

    def vacaciones_pagadas(self, empleado_id, inicio, fin) -> Decimal:
        return self._sumar(self._vacaciones, empleado_id, inicio, fin, VACACIONES_PAGADAS)


# ───────────────── base común ─────────────────


@dataclass
class Caso:
    """Todo lo que hace falta para liquidarle a una persona, ya reunido."""

    empleado: object
    ctx: Contexto
    historial: Historial
    novedades: list
    inicio: dt.date
    fin: dt.date
    salario: Decimal
    dias: int

    def base_prestacional(self, inicio=None, fin=None) -> Decimal:
        """Salario más el promedio de lo variable, más el auxilio si lo cobra.

        Es la base de la prima y de las cesantías: el auxilio de transporte entra
        aunque no sea salario, porque la ley lo manda para estas dos.
        """
        promedio = self.historial.promedio_mensual(
            self.empleado.pk, inicio or self.inicio, fin or self.fin, VARIABLES
        )
        auxilio = (
            self.ctx.auxilio if self.ctx.auxilio_aplica(self.empleado, self.salario) else CERO
        )
        return self.salario + promedio + auxilio

    def base_vacaciones(self, inicio=None, fin=None) -> Decimal:
        """Sin auxilio de transporte, sin horas extra y sin dominicales."""
        promedio = self.historial.promedio_mensual(
            self.empleado.pk, inicio or self.inicio, fin or self.fin, VARIABLES_VACACIONES
        )
        return self.salario + promedio

    def vacaciones_pagadas(self, inicio=None, fin=None) -> Decimal:
        return self.historial.vacaciones_pagadas(
            self.empleado.pk, inicio or self.inicio, fin or self.fin
        )


class PrestacionRegime(PayrollRegime):
    """Lo que comparten las cinco liquidaciones.

    Quien hereda dice a quién se le liquida, sobre qué rango y qué partidas
    salen; el resto —parámetros, días, bases y avisos— es igual para todas.
    """

    uses_attendance = False
    # El salario integral ya incluye la prestación, salvo las vacaciones.
    causa_con_salario_integral = False

    def compute(self, period, attendances=()) -> dict[int, EmployeeResult]:
        ctx = Contexto(parameters_for("CO", period.end_date, period.company), period)
        empleados = self._empleados(period)
        if not empleados:
            return {}

        desde = min(self._desde_historial(empleado, period) for empleado in empleados)
        historial = Historial(period.company, desde, period.end_date)
        novedades = self._novedades(period, desde)

        resultados: dict[int, EmployeeResult] = {}
        for empleado in empleados:
            resultado = self._liquidar(
                empleado, period, ctx, historial, novedades.get(empleado.pk, [])
            )
            if resultado is not None:
                resultados[empleado.pk] = resultado
        return resultados

    # ── a quién ──

    def _empleados(self, period) -> list:
        """Quien sigue vinculado al cerrar el rango.

        Quien se fue antes no entra: todo lo suyo se paga en su liquidación
        definitiva, y cobrarlo dos veces sería peor que no cobrarlo.
        """
        from workers.models import Employee

        base = Employee.all_objects.filter(company=period.company, active=True)
        if period.project_id:
            base = base.filter(projects=period.project)
        return [
            empleado
            for empleado in base.distinct()
            if (empleado.hire_date or period.start_date) <= period.end_date
            and (empleado.termination_date is None or empleado.termination_date > period.end_date)
        ]

    @staticmethod
    def _novedades(period, desde) -> dict[int, list]:
        from payroll.novelties import PayrollNovelty

        porEmpleado = defaultdict(list)
        novedades = PayrollNovelty.all_objects.filter(
            company=period.company, start_date__lte=period.end_date, end_date__gte=desde
        )
        for novedad in novedades:
            porEmpleado[novedad.employee_id].append(novedad)
        return porEmpleado

    # ── sobre qué tiempo ──

    def _rango(self, empleado, period) -> tuple[dt.date, dt.date]:
        """El tramo que se liquida. Por defecto, el del periodo."""
        return contrato_dentro(empleado, period.start_date, period.end_date)

    def _desde_historial(self, empleado, period) -> dt.date:
        return self._rango(empleado, period)[0]

    # ── cómo ──

    def _liquidar(self, empleado, period, ctx, historial, novedades) -> EmployeeResult | None:
        inicio, fin = self._rango(empleado, period)
        if fin < inicio:
            return None  # no estuvo vinculado en este tramo

        resultado = EmployeeResult(employee=empleado)
        ctx.avisar_parametros(resultado)
        if historial.sin_cerrar:
            resultado.warnings.append(
                "Hay nóminas sin cerrar dentro del rango: el promedio de lo variable "
                "puede cambiar cuando se cierren."
            )

        salario = empleado.monthly_salary or CERO
        if salario <= 0:
            resultado.warnings.append(AVISO_SIN_SALARIO)
            return resultado

        from workers.models import CONTRACT_APRENDIZ

        if empleado.contract_type == CONTRACT_APRENDIZ:
            resultado.warnings.append(
                "Contrato de aprendizaje: no causa prestaciones sociales. Lo que "
                "le corresponda tiene reglas propias y se liquida aparte."
            )
            return resultado

        # «Marcado como integral» no es lo mismo que «se liquida como integral»:
        # por debajo de su piso legal el pacto no vale y la prestación sí se
        # causa. Decidirlo con la casilla dejaba a esa persona sin prima ni
        # cesantías, que es exactamente lo que el piso existe para evitar.
        if ctx.integral_efectivo(empleado) and not self.causa_con_salario_integral:
            resultado.warnings.append(
                "Salario integral: esta prestación ya está incluida en su salario y "
                "no se liquida aparte (artículo 132 del CST)."
            )
            return resultado
        if empleado.integral_salary and not ctx.integral_efectivo(empleado):
            resultado.warnings.append(
                "Este contrato está marcado como salario integral pero no llega a su "
                "mínimo legal: el pacto no es válido, así que esta prestación sí se "
                "causa y se liquida como en un contrato ordinario."
            )

        caso = Caso(
            empleado=empleado, ctx=ctx, historial=historial, novedades=novedades,
            inicio=inicio, fin=fin, salario=salario,
            dias=dias_liquidables(inicio, fin, novedades),
        )
        resultado.days = caso.dias
        self._partidas(resultado, caso)
        resultado.amount = sum((partida.amount for partida in resultado.concepts), CERO)
        return resultado

    def _partidas(self, resultado, caso: Caso) -> None:
        raise NotImplementedError


# ───────────────── las cinco liquidaciones ─────────────────


class PrimaRegime(PrestacionRegime):
    """Prima de servicios. Se paga por semestre: en junio y antes del 20 de diciembre."""

    code = "co_prima"
    name = "Colombia · prima de servicios"

    def _partidas(self, resultado, caso: Caso) -> None:
        if dias_nomina(caso.inicio, caso.fin) > TOPE_DIAS_SEMESTRE:
            resultado.warnings.append(
                "El rango pasa de un semestre: la prima se liquida por semestres "
                "(enero–junio y julio–diciembre). Revisa las fechas."
            )
        base = caso.base_prestacional()
        resultado.add(
            "prima_servicios", caso.dias, base, valor_prima(base, caso.dias),
            f"{caso.dias} días sobre una base de {pesos(base)}",
        )


class CesantiasRegime(PrestacionRegime):
    """Cesantías del año. Se consignan al fondo antes del 14 de febrero."""

    code = "co_cesantias"
    name = "Colombia · cesantías"

    def _partidas(self, resultado, caso: Caso) -> None:
        base = caso.base_prestacional()
        resultado.add(
            "cesantias", caso.dias, base, valor_cesantias(base, caso.dias),
            f"{caso.dias} días sobre una base de {pesos(base)}",
        )
        resultado.warnings.append(
            "Las cesantías del año se consignan al fondo del trabajador, no se le "
            "pagan directamente: este periodo dice cuánto, no a quién."
        )


class InteresesCesantiasRegime(PrestacionRegime):
    """Intereses sobre las cesantías. Se pagan al trabajador antes del 31 de enero."""

    code = "co_intereses"
    name = "Colombia · intereses de cesantías"

    def _partidas(self, resultado, caso: Caso) -> None:
        if caso.ctx.intereses is None:
            resultado.warnings.append(
                "Falta el porcentaje de intereses de cesantías en los parámetros "
                "legales: no se liquidó nada."
            )
            return
        base = caso.base_prestacional()
        cesantias = valor_cesantias(base, caso.dias)
        resultado.add(
            "intereses_cesantias", caso.dias, cesantias,
            valor_intereses(cesantias, caso.dias, caso.ctx.intereses),
            f"{porcentaje(caso.ctx.intereses)} % anual sobre {pesos(cesantias)} por {caso.dias} días",
        )


class VacacionesRegime(PrestacionRegime):
    """Vacaciones causadas y no disfrutadas, compensadas en dinero."""

    code = "co_vacaciones"
    name = "Colombia · vacaciones"
    # El artículo 132 del CST deja las vacaciones fuera del salario integral.
    causa_con_salario_integral = True

    def _partidas(self, resultado, caso: Caso) -> None:
        base = caso.base_vacaciones()
        causado = valor_vacaciones(base, caso.dias)
        pagado = caso.vacaciones_pagadas()
        pendiente = causado - pagado

        if pendiente < 0:
            resultado.warnings.append(
                f"Ya cobró {pesos(pagado)} en vacaciones y solo lleva causados "
                f"{pesos(causado)}: no queda nada por compensar. Revísalo."
            )
            pendiente = CERO

        detalle = f"{caso.dias} días causados sobre una base de {pesos(base)}"
        if pagado:
            detalle += f", menos {pesos(pagado)} ya pagados"
        resultado.add("vacaciones_compensadas", caso.dias, base, pendiente, detalle)
        resultado.warnings.append(
            "Compensar vacaciones en dinero con el contrato vigente solo procede "
            "hasta la mitad de las causadas y por acuerdo escrito. Y según el "
            "criterio de la UGPP pueden hacer parte del IBC: esta liquidación no "
            "calcula aportes sobre ellas."
        )


class LiquidacionFinalRegime(PrestacionRegime):
    """Liquidación definitiva de quien termina su contrato dentro del rango.

    Paga de una vez lo que quedó pendiente: prima del semestre en curso,
    cesantías e intereses del año, y las vacaciones causadas en todo el contrato
    que no se disfrutaron.
    """

    code = "co_liquidacion"
    name = "Colombia · liquidación definitiva"
    causa_con_salario_integral = True

    def _empleados(self, period) -> list:
        """Solo quien se va dentro del rango. Aquí sí entra quien ya está inactivo."""
        from workers.models import Employee

        base = Employee.all_objects.filter(
            company=period.company,
            termination_date__gte=period.start_date,
            termination_date__lte=period.end_date,
        )
        if period.project_id:
            base = base.filter(projects=period.project)
        return list(base.distinct())

    def _rango(self, empleado, period) -> tuple[dt.date, dt.date]:
        """Todo el contrato hasta el retiro: las vacaciones vienen de atrás."""
        fin = empleado.termination_date
        inicio = empleado.hire_date or inicio_anio(fin)
        return inicio, fin

    def _partidas(self, resultado, caso: Caso) -> None:
        # Cada prestación tiene su propio tiempo: la prima el semestre, las
        # cesantías el año y las vacaciones todo el contrato.
        fin = caso.fin
        semestre = max(caso.inicio, inicio_semestre(fin))
        anio = max(caso.inicio, inicio_anio(fin))

        diasSemestre = dias_liquidables(semestre, fin, caso.novedades)
        diasAnio = dias_liquidables(anio, fin, caso.novedades)

        if not caso.ctx.integral_efectivo(caso.empleado):
            basePrima = caso.base_prestacional(semestre, fin)
            resultado.add(
                "prima_servicios", diasSemestre, basePrima,
                valor_prima(basePrima, diasSemestre),
                f"{diasSemestre} días del semestre sobre {pesos(basePrima)}",
            )

            baseAnio = caso.base_prestacional(anio, fin)
            cesantias = valor_cesantias(baseAnio, diasAnio)
            resultado.add(
                "cesantias", diasAnio, baseAnio, cesantias,
                f"{diasAnio} días del año sobre {pesos(baseAnio)}, se pagan al trabajador",
            )
            if caso.ctx.intereses is not None:
                resultado.add(
                    "intereses_cesantias", diasAnio, cesantias,
                    valor_intereses(cesantias, diasAnio, caso.ctx.intereses),
                    f"{porcentaje(caso.ctx.intereses)} % anual sobre {pesos(cesantias)} "
                    f"por {diasAnio} días",
                )
        else:
            resultado.warnings.append(
                "Salario integral: no se liquidan prima ni cesantías, que ya van "
                "dentro del salario. Las vacaciones sí."
            )

        # Vacaciones: lo causado en todo el contrato menos lo que ya cobró. La
        # base es el promedio del último año, que es el que manda la ley.
        desdePromedio = max(caso.inicio, fin - dt.timedelta(days=365))
        baseVacaciones = caso.base_vacaciones(desdePromedio, fin)
        causado = valor_vacaciones(baseVacaciones, caso.dias)
        pagado = caso.vacaciones_pagadas()
        pendiente = max(causado - pagado, CERO)
        detalle = f"{caso.dias} días de contrato sobre una base de {pesos(baseVacaciones)}"
        if pagado:
            detalle += f", menos {pesos(pagado)} ya pagados"
        resultado.add("vacaciones_compensadas", caso.dias, baseVacaciones, pendiente, detalle)

        resultado.warnings.append(
            "No incluye el salario del último periodo: eso se paga en la nómina "
            "ordinaria. Y si la terminación fue sin justa causa, la indemnización "
            "no se calcula aquí —depende de la causa y del contrato—: regístrala "
            "como ajuste de la línea, con su motivo."
        )
