"""Nómina formal de Colombia.

Calcula, en este orden: lo devengado, lo que descuenta el trabajador, lo que
aporta la empresa por encima y lo que se provisiona. Cada paso deja su partida
guardada, de modo que el desprendible se lee de la base y no se vuelve a
calcular.

Ninguna cifra está escrita aquí. El salario mínimo, el auxilio de transporte,
los porcentajes y los topes salen de los parámetros legales que mantiene el área
de nómina, y se toman **los vigentes en la fecha que se liquida**.

Advertencia que conviene no perder de vista: esto decide pagos reales. Antes de
usarlo en producción hay que liquidar tres periodos en paralelo con el método
actual de la empresa y que los revise quien hace la nómina.
"""
import datetime as dt
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from legal.holidays import is_rest_day
from legal.schema import missing_required
from legal.services import get_decimal, get_rate, parameters_for
from workers.models import CONTRACT_APRENDIZ

from .base import EmployeeResult, PayrollRegime
from .hours import (
    DIURNA,
    DOMINICAL_DIURNA,
    DOMINICAL_NOCTURNA,
    NOCTURNA,
    Franjas,
    classify_shift,
)

CERO = Decimal("0")
MES_NOMINA = Decimal(30)  # el mes de nómina colombiano siempre son 30 días
DIAS_SEMANA_LEGAL = Decimal(6)  # la jornada semanal se reparte en 6 días
# Mínimo legal del salario integral: 10 SMMLV + 30 % de factor prestacional
# (CST art. 132). Es el respaldo si el parámetro no está cargado.
INTEGRAL_MINIMO_SMMLV = Decimal(13)

# Valores de respaldo si el parámetro no está cargado. Son los de la norma y
# están aquí solo para que el cálculo no se detenga; la falta se avisa aparte.
NOCHE_DESDE = dt.time(19, 0)
NOCHE_HASTA = dt.time(6, 0)


def tiene_salario_mensual(empleado) -> bool:
    """¿Lo paga la nómina formal? Quien cobra por hora o por día, no."""
    from workers.models import PAY_MONTHLY

    return empleado.pay_type == PAY_MONTHLY or (empleado.monthly_salary or CERO) > 0


def pesos(valor: Decimal) -> str:
    """Un importe como se escribe en el detalle: 1.646.999, no 1646999.

    Redondea como el resto de la aplicación —hacia arriba en el medio—, no como
    Python por defecto: si no, el texto decía un peso menos que la columna de
    al lado y parecía un error de cálculo.
    """
    entero = Decimal(valor).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return f"{entero:,}".replace(",", ".")


def porcentaje(tasa: Decimal) -> str:
    """Una tasa (0,0833) como se lee en el desprendible: «8,33».

    Sin ceros de relleno —`Decimal('8.333300')` se imprimía entero— y con coma,
    que es el separador decimal del idioma en el que está escrito el detalle.
    """
    valor = (Decimal(tasa) * 100).normalize()
    # `normalize()` deja 4E+1 para los enteros grandes: se vuelve a fijo.
    if valor == valor.to_integral_value():
        valor = valor.quantize(Decimal(1))
    return f"{valor:f}".replace(".", ",")


def _origen_del_tope(ctx) -> str:
    """De dónde sale el piso del integral, solo si sigue siendo el de la ley.

    El 13 es un parámetro editable. Cuando alguien lo cambia, repetir «10 más
    el 30 % de factor prestacional» al lado de otra cifra es citar una norma
    que ya no es la que se está aplicando.
    """
    return (
        ": 10 más el 30 % de factor prestacional, CST art. 132"
        if ctx.integral_minimo_smmlv == INTEGRAL_MINIMO_SMMLV
        else ", según los parámetros legales cargados"
    )


def peso_dia(fecha: dt.date) -> int:
    """Cuánto vale ese día en un mes de nómina de 30 días.

    El 31 no cuenta y el último día de febrero vale por los que faltan hasta 30.
    Así una quincena siempre son 15 días, caiga en el mes que caiga, que es como
    se paga y como la gente espera ver su desprendible.
    """
    if fecha.day == 31:
        return 0
    siguiente = fecha + dt.timedelta(days=1)
    if fecha.month == 2 and siguiente.month == 3:
        return 1 + (30 - fecha.day)
    return 1


def dias_nomina(inicio: dt.date, fin: dt.date) -> int:
    """Días de nómina entre dos fechas, ambas incluidas."""
    if fin < inicio:
        return 0
    total, dia = 0, inicio
    while dia <= fin:
        total += peso_dia(dia)
        dia += dt.timedelta(days=1)
    return total


class ColombiaFormalRegime(PayrollRegime):
    code = "co_formal"
    name = "Colombia nómina legal"

    def compute(self, period, attendances) -> dict[int, EmployeeResult]:
        valores = parameters_for("CO", period.end_date, period.company)
        contexto = Contexto(valores, period)

        jornadas = defaultdict(list)
        for asistencia in attendances:
            jornadas[asistencia.employee_id].append(asistencia)

        novedades = self._novedades(period)
        empleados = self._empleados(period, jornadas, novedades)

        resultados: dict[int, EmployeeResult] = {}
        for empleado in empleados:
            resultado = self._liquidar(
                empleado, period, contexto, jornadas.get(empleado.pk, []),
                novedades.get(empleado.pk, []),
            )
            if resultado is not None:
                resultados[empleado.pk] = resultado
        return resultados

    # ── a quién se le liquida ──

    @staticmethod
    def _novedades(period) -> dict[int, list]:
        from payroll.novelties import PayrollNovelty

        porEmpleado = defaultdict(list)
        novedades = PayrollNovelty.all_objects.filter(
            company=period.company,
            start_date__lte=period.end_date,
            end_date__gte=period.start_date,
        ).select_related("employee")
        for novedad in novedades:
            porEmpleado[novedad.employee_id].append(novedad)
        return porEmpleado

    @staticmethod
    def _empleados(period, jornadas, novedades) -> list:
        """En nómina formal se paga a quien tiene contrato, haya o no marcado.

        Quien estuvo todo el mes incapacitado no aparece en la asistencia y aun
        así cobra. Por eso la lista sale del contrato y no de las marcaciones.

        Queda fuera quien cobra por hora o por día: ese se liquida en el modo
        informal, y meterlo aquí solo añadía una línea en cero con un aviso.
        """
        from workers.models import Employee

        base = Employee.all_objects.filter(company=period.company, active=True)
        if period.project_id:
            base = base.filter(projects=period.project)
        conContrato = {e.pk: e for e in base.distinct() if tiene_salario_mensual(e)}

        # Quien marcó asistencia entra aunque esté inactivo o fuera del proyecto.
        faltantes = (set(jornadas) | set(novedades)) - set(conContrato)
        if faltantes:
            for empleado in Employee.all_objects.filter(pk__in=faltantes):
                if tiene_salario_mensual(empleado):
                    conContrato[empleado.pk] = empleado
        return list(conContrato.values())

    # ── liquidación de una persona ──

    def _liquidar(self, empleado, period, ctx, jornadas, novedades) -> EmployeeResult | None:
        inicio = max(period.start_date, empleado.hire_date or period.start_date)
        fin = min(period.end_date, empleado.termination_date or period.end_date)
        if fin < inicio:
            return None  # no estuvo vinculado en este periodo

        resultado = EmployeeResult(employee=empleado)
        ctx.avisar_parametros(resultado)

        salario = empleado.monthly_salary or CERO
        if salario <= 0:
            if not jornadas and not novedades:
                return None
            resultado.warnings.append(
                "No tiene salario mensual configurado: la nómina formal no puede "
                "calcular su pago. Revísalo en la ficha del trabajador."
            )
            return resultado

        if empleado.contract_type == CONTRACT_APRENDIZ:
            resultado.warnings.append(
                "Contrato de aprendizaje: no causa prestaciones sociales, y sus "
                "aportes tienen reglas propias que esta liquidación no aplica. "
                "Revísalo a mano."
            )

        self._revisar_minimo(resultado, ctx, empleado, salario)

        dias = _Dias(inicio, fin, novedades)
        resultado.days = dias.base
        salarioDiario = salario / MES_NOMINA

        devengado = self._devengado(resultado, ctx, empleado, salario, salarioDiario, dias, jornadas)
        ibc = self._ibc(resultado, ctx, empleado, devengado, dias)
        deducciones = self._deducciones(resultado, ctx, ibc, salario)
        self._aportes(resultado, ctx, empleado, ibc, salario)
        self._provisiones(resultado, ctx, empleado, devengado, dias)

        resultado.amount = devengado.neto(deducciones)
        resultado.minutes = int(devengado.horas_trabajadas * 60)
        return resultado

    # ── devengado ──

    def _devengado(self, resultado, ctx, empleado, salario, salarioDiario, dias, jornadas):
        devengado = _Devengado()

        basico = salarioDiario * dias.salario
        devengado.salarial += basico
        resultado.add("salario_basico", dias.salario, salarioDiario, basico)

        if ctx.auxilio_aplica(empleado, salario):
            porDia = ctx.auxilio / MES_NOMINA
            valor = porDia * dias.con_auxilio
            devengado.no_salarial += valor
            devengado.no_salarial_prestacional += valor
            resultado.add("auxilio_transporte", dias.con_auxilio, porDia, valor)

        # Novedades que sí se pagan, cada una a su porcentaje.
        for concepto, (diasNovedad, pct) in dias.pagadas.items():
            if diasNovedad <= 0:
                continue
            tarifa = salarioDiario * pct / Decimal(100)
            comoSePaga = f"al {porcentaje(pct / 100)} %"
            if concepto == "incapacidad":
                # El auxilio por incapacidad nunca baja del salario mínimo: el
                # 66,67 % de un sueldo mínimo dejaría a la persona cobrando menos
                # de lo que la ley le garantiza por esos mismos días.
                minimo = ctx.smmlv / MES_NOMINA if ctx.smmlv else CERO
                if minimo > tarifa:
                    resultado.warnings.append(
                        "La incapacidad se ajustó al salario mínimo diario: el "
                        "porcentaje de ley dejaba el auxilio por debajo del mínimo."
                    )
                    tarifa = minimo
                    # El detalle tiene que decir lo que de verdad se pagó, no el
                    # porcentaje que se descartó.
                    comoSePaga = "al mínimo legal diario"
            valor = tarifa * diasNovedad
            # La incapacidad no es salario: no cotiza igual ni causa prestaciones.
            if concepto == "incapacidad":
                devengado.no_salarial += valor
            else:
                devengado.salarial += valor
            resultado.add(concepto, diasNovedad, tarifa, valor, comoSePaga)

        self._recargos(resultado, ctx, devengado, salario, jornadas, empleado)
        return devengado

    def _recargos(self, resultado, ctx, devengado, salario, jornadas, empleado):
        """Recargos y horas extra a partir de lo que dice la asistencia.

        El salario integral los lleva dentro: el artículo 132 del CST dice que
        compensa de antemano el trabajo nocturno, extraordinario y el dominical
        y festivo. Se cuentan las horas, para que el desprendible las muestre,
        pero no se pagan aparte.
        """
        franjas = Franjas()
        for asistencia in jornadas:
            # La asistencia se guarda en UTC; las franjas son horas de reloj de la
            # obra. Sin convertir, un turno de noche en Bogotá se clasificaría con
            # la hora de Greenwich y el recargo saldría donde no es.
            franjas.add(
                classify_shift(
                    _local(asistencia.check_in),
                    _local(asistencia.check_out),
                    asistencia.worked_minutes(),
                    night_from=ctx.noche_desde,
                    night_to=ctx.noche_hasta,
                    daily_limit_hours=ctx.jornada_diaria,
                    is_rest_day=lambda fecha: is_rest_day("CO", fecha),
                )
            )
        devengado.horas_trabajadas = franjas.total
        if franjas.total <= 0:
            return
        if ctx.integral_efectivo(empleado):
            return

        valorHora = salario / ctx.horas_mes

        # Ordinarias: el salario del mes ya las paga, solo falta el recargo.
        recargos = [
            ("recargo_nocturno", franjas.ordinarias[NOCTURNA], ctx.recargo_nocturno,
             "recargo sobre la hora ordinaria"),
            ("recargo_dominical", franjas.ordinarias[DOMINICAL_DIURNA], ctx.recargo_dominical,
             "recargo sobre la hora ordinaria"),
        ]
        # Una hora dominical nocturna lleva los dos recargos. Si falta alguno de
        # los dos no se inventa la mitad: se deja sin liquidar y lo dice el aviso
        # de parámetros incompletos.
        nocturnaDominical = franjas.ordinarias[DOMINICAL_NOCTURNA]
        if nocturnaDominical > 0 and None not in (ctx.recargo_dominical, ctx.recargo_nocturno):
            recargos.append(
                ("recargo_dominical", nocturnaDominical,
                 ctx.recargo_dominical + ctx.recargo_nocturno, "dominical y nocturna"),
            )

        acumulado: dict[str, tuple[Decimal, Decimal, str]] = {}
        for codigo, horas, tasa, detalle in recargos:
            if horas <= 0 or tasa is None:
                continue
            tarifa = valorHora * tasa
            valor = tarifa * horas
            anterior = acumulado.get(codigo)
            if anterior:
                acumulado[codigo] = (anterior[0] + horas, anterior[1] + valor, anterior[2])
            else:
                acumulado[codigo] = (horas, valor, detalle)

        for codigo, (horas, valor, detalle) in acumulado.items():
            devengado.salarial += valor
            resultado.add(codigo, horas, valor / horas, valor, detalle)

        # Extras: la hora completa más su recargo, porque no están en el salario.
        extras = [
            ("hora_extra_diurna", franjas.extras[DIURNA], ctx.extra_diurna),
            ("hora_extra_nocturna", franjas.extras[NOCTURNA], ctx.extra_nocturna),
            ("hora_extra_dominical_diurna", franjas.extras[DOMINICAL_DIURNA],
             ctx.extra_dominical_diurna),
            ("hora_extra_dominical_nocturna", franjas.extras[DOMINICAL_NOCTURNA],
             ctx.extra_dominical_nocturna),
        ]
        for codigo, horas, tasa in extras:
            if horas <= 0 or tasa is None:
                continue
            tarifa = valorHora * (Decimal(1) + tasa)
            valor = tarifa * horas
            devengado.salarial += valor
            resultado.add(codigo, horas, tarifa, valor)

    def _revisar_minimo(self, resultado, ctx, empleado, salario) -> None:
        """¿Este contrato paga menos del mínimo que le corresponde?

        No se bloquea aquí porque hay casos en que es legal —el aprendiz tiene
        su propia tabla y el tiempo parcial cobra en proporción—, pero tampoco
        se deja pasar en una nota entre otras diez: se marca, y al cerrar hay
        que responder por ello.

        El integral no se compara contra el salario mínimo sino contra **el
        suyo**: 13 SMMLV. Darlo por bueno porque «el integral va muy por encima
        del mínimo» es confundir la regla con la garantía: un integral de un
        millón y medio no es un salario alto, es un contrato inválido, y se
        liquidaría sin prima ni cesantías. Paga de menos y no avisa nadie.
        """
        if not ctx.smmlv or empleado.contract_type == CONTRACT_APRENDIZ:
            return
        if empleado.integral_salary:
            minimo = ctx.smmlv * ctx.integral_minimo_smmlv
            if salario >= minimo:
                return
            resultado.below_minimum = True
            resultado.warnings.append(
                f"El salario integral del contrato ({pesos(salario)}) está por debajo "
                f"del mínimo del integral ({pesos(minimo)} = "
                f"{ctx.integral_minimo_smmlv:f} SMMLV{_origen_del_tope(ctx)}). Un "
                "integral por debajo de ese tope no es válido: se liquida como salario "
                "ordinario, con prima, cesantías y auxilio. Revísalo."
            )
            return
        if salario >= ctx.smmlv:
            return
        resultado.below_minimum = True
        resultado.warnings.append(
            f"El salario del contrato ({pesos(salario)}) está por debajo del mínimo "
            f"legal ({pesos(ctx.smmlv)}). Solo es válido si es de tiempo parcial, y "
            "entonces se paga en proporción a la jornada pactada. Revísalo."
        )

    # ── ingreso base de cotización ──

    def _ibc(self, resultado, ctx, empleado, devengado, dias) -> Decimal:
        """Sobre qué se cotiza. No entra el auxilio de transporte ni la incapacidad."""
        base = devengado.salarial
        if ctx.integral_efectivo(empleado):
            # El salario integral cotiza sobre el 70 %. El que no llega a su
            # piso no es integral: cotiza sobre el 100 %, como cualquier otro.
            base = base * Decimal("0.70")

        # El piso y el techo van sobre los días que de verdad cotizan: quien
        # estuvo incapacitado media quincena no tiene que llegar al mínimo de una
        # quincena completa.
        proporcion = Decimal(dias.salario) / MES_NOMINA
        if ctx.smmlv and dias.salario > 0:
            minimo = ctx.smmlv * ctx.ibc_minimo * proporcion
            maximo = ctx.smmlv * ctx.ibc_maximo * proporcion
            if base < minimo:
                resultado.warnings.append(
                    f"El IBC quedó por debajo del mínimo legal y se ajustó a {pesos(minimo)}."
                )
                base = minimo
            if maximo and base > maximo:
                base = maximo

        if dias.incapacidad:
            resultado.warnings.append(
                "Hay días de incapacidad: los aportes durante la incapacidad tienen "
                "reglas propias que esta liquidación no aplica. Revísalos."
            )
        return base

    # ── deducciones del trabajador ──

    def _deducciones(self, resultado, ctx, ibc, salario) -> Decimal:
        total = CERO
        for codigo, tasa in (
            ("salud_empleado", ctx.salud_empleado),
            ("pension_empleado", ctx.pension_empleado),
        ):
            if tasa is None:
                continue
            valor = ibc * tasa
            total += valor
            resultado.add(codigo, Decimal(1), valor, valor, f"{porcentaje(tasa)} % del IBC")

        if ctx.fsp_aplica(salario):
            valor = ibc * ctx.fsp_tasa
            total += valor
            resultado.add(
                "fsp", Decimal(1), valor, valor,
                f"{porcentaje(ctx.fsp_tasa)} % del IBC",
            )
        return total

    # ── aportes de la empresa ──

    def _aportes(self, resultado, ctx, empleado, ibc, salario) -> None:
        exonerada = ctx.exoneracion_aplica(salario)
        aportes = [
            ("salud_empleador", ctx.salud_empleador, exonerada),
            ("pension_empleador", ctx.pension_empleador, False),
            ("arl", ctx.arl(empleado), False),
            ("sena", ctx.sena, exonerada),
            ("icbf", ctx.icbf, exonerada),
            ("caja_compensacion", ctx.caja, False),
        ]
        for codigo, tasa, exento in aportes:
            if tasa is None or exento:
                continue
            valor = ibc * tasa
            resultado.add(codigo, Decimal(1), valor, valor, f"{porcentaje(tasa)} % del IBC")

        if exonerada:
            resultado.warnings.append(
                "Aplica la exoneración del artículo 114-1 del Estatuto Tributario: "
                "no se liquidan SENA, ICBF ni salud a cargo de la empresa."
            )
        if not empleado.arl_risk_class:
            resultado.warnings.append(
                "No tiene clase de riesgo de ARL: no se liquidó ese aporte."
            )

    # ── provisiones ──

    def _provisiones(self, resultado, ctx, empleado, devengado, dias) -> None:
        # Prima y cesantías se liquidan sobre el salario más el auxilio de transporte.
        baseConAuxilio = devengado.salarial + devengado.no_salarial_prestacional
        baseSinAuxilio = devengado.salarial

        # El aprendizaje no es un contrato de trabajo: no causa prima, cesantías
        # ni vacaciones. Lo suyo tiene reglas propias y se liquida aparte.
        if empleado.contract_type == CONTRACT_APRENDIZ:
            return

        # El salario integral ya incluye las prestaciones, salvo las vacaciones:
        # el artículo 132 del CST las deja fuera del pacto, así que se provisionan.
        provisiones = (
            ("prov_prima", baseConAuxilio, ctx.prima),
            ("prov_cesantias", baseConAuxilio, ctx.cesantias),
            ("prov_vacaciones", baseSinAuxilio, ctx.vacaciones),
        )
        if ctx.integral_efectivo(empleado):
            resultado.warnings.append(
                "Salario integral: no causa prima, cesantías ni auxilio de transporte. "
                "Las vacaciones sí se causan y quedan provisionadas."
            )
            provisiones = (("prov_vacaciones", baseSinAuxilio, ctx.vacaciones),)
        elif empleado.integral_salary:
            # Está marcado como integral pero no llega a su piso: se liquidó
            # como ordinario. Hay que decirlo en el desprendible, porque es
            # distinto de lo que dice la ficha del trabajador.
            resultado.warnings.append(
                "Este contrato está marcado como salario integral pero no llega a su "
                "mínimo legal, así que se liquidó como salario ordinario: con auxilio "
                "de transporte si le corresponde, con recargos y horas extra, y "
                "causando prima y cesantías."
            )

        cesantias = CERO
        for codigo, base, tasa in provisiones:
            if tasa is None or base <= 0:
                continue
            valor = base * tasa
            if codigo == "prov_cesantias":
                cesantias = valor
            resultado.add(codigo, Decimal(1), valor, valor, f"{porcentaje(tasa)} % de la base")

        if cesantias > 0 and ctx.intereses is not None:
            # El 12 % anual se aplica sobre las cesantías **del periodo**, no sobre
            # un prorrateo adicional: la parte del año ya está en esas cesantías.
            # Doce provisiones mensuales así suman el 12 % de la cesantía anual,
            # que es lo que se paga en enero.
            valor = cesantias * ctx.intereses
            resultado.add("prov_intereses_cesantias", Decimal(1), valor, valor,
                          f"{porcentaje(ctx.intereses)} % de las cesantías del periodo")


# ───────────────── apoyos ─────────────────


class _Devengado:
    """Lo que se devenga, separado por su efecto en la cotización."""

    def __init__(self):
        self.salarial = CERO  # cotiza y causa prestaciones
        self.no_salarial = CERO  # auxilio de transporte e incapacidad
        self.no_salarial_prestacional = CERO  # el auxilio sí entra en prima y cesantías
        self.horas_trabajadas = CERO

    @property
    def total(self) -> Decimal:
        return self.salarial + self.no_salarial

    def neto(self, deducciones: Decimal) -> Decimal:
        return self.total - deducciones


class _Dias:
    """Días del periodo repartidos entre salario y novedades."""

    def __init__(self, inicio: dt.date, fin: dt.date, novedades):
        from payroll.novelties import (
            INCAPACIDAD_GENERAL,
            INCAPACIDAD_LABORAL,
            LICENCIA_REMUNERADA,
            VACACIONES,
        )

        self.base = dias_nomina(inicio, fin)

        # Una fecha solo puede estar en una novedad: la primera registrada manda.
        tomadas: set[dt.date] = set()
        porTipo: dict[str, list] = defaultdict(list)
        for novedad in novedades:
            for fecha in novedad.dates_within(inicio, fin):
                if fecha in tomadas:
                    continue
                tomadas.add(fecha)
                porTipo[novedad.kind].append((fecha, novedad.percentage))

        def dias_y_porcentaje(tipos):
            total, porcentaje = 0, Decimal("0")
            for tipo in tipos:
                for fecha, pct in porTipo.get(tipo, []):
                    peso = peso_dia(fecha)
                    total += peso
                    porcentaje = pct  # el de la novedad; si hay varias, la última
            return total, porcentaje

        incapacidadDias, incapacidadPct = dias_y_porcentaje(
            [INCAPACIDAD_GENERAL, INCAPACIDAD_LABORAL]
        )
        licenciaDias, licenciaPct = dias_y_porcentaje([LICENCIA_REMUNERADA])
        vacacionesDias, vacacionesPct = dias_y_porcentaje([VACACIONES])

        self.incapacidad = incapacidadDias
        self.pagadas = {
            "incapacidad": (incapacidadDias, incapacidadPct),
            "licencia_remunerada": (licenciaDias, licenciaPct),
            "vacaciones_disfrutadas": (vacacionesDias, vacacionesPct),
        }

        interrumpidos = sum(peso_dia(fecha) for fecha in tomadas)
        self.salario = max(0, self.base - interrumpidos)
        # El auxilio de transporte es para desplazarse: solo los días trabajados.
        self.con_auxilio = self.salario


class Contexto:
    """Los parámetros legales ya leídos, para no releerlos por cada trabajador."""

    def __init__(self, valores: dict, period):
        self.valores = valores
        self.faltantes = missing_required("CO", valores) if valores else []
        self.sin_parametros = not valores

        self.smmlv = get_decimal(valores, "smmlv")
        self.auxilio = get_decimal(valores, "auxilio_transporte") or CERO

        semanal = get_decimal(valores, "jornada_semanal_horas") or Decimal(48)
        diaria = get_decimal(valores, "jornada_diaria_horas")
        self.jornada_diaria = diaria or (semanal / DIAS_SEMANA_LEGAL)
        self.horas_mes = self.jornada_diaria * MES_NOMINA

        self.noche_desde = _hora(valores.get("hora_nocturna_desde"), NOCHE_DESDE)
        self.noche_hasta = _hora(valores.get("hora_nocturna_hasta"), NOCHE_HASTA)

        self.recargo_nocturno = get_rate(valores, "recargos.nocturno")
        self.recargo_dominical = get_rate(valores, "recargos.dominical_festivo")
        self.extra_diurna = get_rate(valores, "recargos.extra_diurna")
        self.extra_nocturna = get_rate(valores, "recargos.extra_nocturna")
        # La extra en domingo o festivo no es un valor aparte: es la hora
        # ordinaria más el recargo del día más el de la extra. Tenerla suelta
        # obligaba a moverla a mano cada vez que cambiaba el dominical, y el día
        # que no se movió se pagó de menos.
        self.extra_dominical_diurna = _suma(self.recargo_dominical, self.extra_diurna)
        self.extra_dominical_nocturna = _suma(self.recargo_dominical, self.extra_nocturna)

        self.salud_empleado = get_rate(valores, "seguridad_social.salud.empleado")
        self.salud_empleador = get_rate(valores, "seguridad_social.salud.empleador")
        self.pension_empleado = get_rate(valores, "seguridad_social.pension.empleado")
        self.pension_empleador = get_rate(valores, "seguridad_social.pension.empleador")
        self.fsp_tasa = get_rate(valores, "seguridad_social.fsp.tasa") or CERO
        self.fsp_desde = get_decimal(valores, "seguridad_social.fsp.desde_smmlv")

        self.sena = get_rate(valores, "parafiscales.sena")
        self.icbf = get_rate(valores, "parafiscales.icbf")
        self.caja = get_rate(valores, "parafiscales.caja_compensacion")
        self.exoneracion = bool((valores.get("exoneracion_114_1") or {}).get("aplica"))
        self.exoneracion_tope = get_decimal(valores, "exoneracion_114_1.tope_smmlv")

        self.prima = get_rate(valores, "prestaciones.prima")
        self.cesantias = get_rate(valores, "prestaciones.cesantias")
        self.intereses = get_rate(valores, "prestaciones.intereses_cesantias")
        self.vacaciones = get_rate(valores, "prestaciones.vacaciones")

        self.ibc_minimo = get_decimal(valores, "topes.ibc_minimo_smmlv") or Decimal(1)
        self.ibc_maximo = get_decimal(valores, "topes.ibc_maximo_smmlv") or Decimal(25)
        # Salario integral: 10 SMMLV más el factor prestacional, que no baja del
        # 30 % (CST art. 132). El respaldo es la norma, no una cifra inventada:
        # sin él, un integral por debajo del mínimo pasaba sin que nadie lo viera.
        self.integral_minimo_smmlv = (
            get_decimal(valores, "topes.salario_integral_smmlv") or INTEGRAL_MINIMO_SMMLV
        )

    def avisar_parametros(self, resultado) -> None:
        if self.sin_parametros:
            resultado.warnings.append(
                "No hay parámetros legales de Colombia cargados para esta fecha. "
                "Cárgalos en «Parámetros legales» antes de pagar: el cálculo salió "
                "con lo poco que había."
            )
        elif self.faltantes:
            resultado.warnings.append(
                f"Faltan {len(self.faltantes)} valores legales por cargar; lo que "
                "dependía de ellos no se liquidó."
            )

    def integral_efectivo(self, empleado) -> bool:
        """¿Se le liquida **como** salario integral?

        Marcar la casilla no basta. El integral es un pacto que compensa de
        antemano las prestaciones, los recargos y el auxilio, y la ley le pone
        un piso justamente porque a cambio se pierden: por debajo de 13 SMMLV
        ese pacto **no es válido** (CST art. 132), y lo que hay es un contrato
        ordinario mal nombrado.

        Liquidar como integral lo que no lo es le quita a la persona la prima,
        las cesantías, el auxilio y los recargos. Avisarlo y pagarlo igual es
        peor que no avisar: el aviso dice que se liquida como ordinario, y el
        desprendible decía lo contrario. Aquí es donde se decide una sola vez,
        para que el cálculo entero diga lo mismo.

        Sin salario mínimo cargado no hay con qué juzgarlo: se respeta lo
        pactado, y la falta del parámetro ya se avisa aparte.
        """
        if not empleado.integral_salary:
            return False
        if not self.smmlv or not self.integral_minimo_smmlv:
            return True
        salario = empleado.monthly_salary or CERO
        return salario >= self.smmlv * self.integral_minimo_smmlv

    def auxilio_aplica(self, empleado, salario: Decimal) -> bool:
        """Se paga hasta 2 salarios mínimos, y nunca con salario integral válido."""
        if self.integral_efectivo(empleado) or self.auxilio <= 0 or not self.smmlv:
            return False
        return salario <= self.smmlv * Decimal(2)

    def fsp_aplica(self, salario: Decimal) -> bool:
        if not self.fsp_tasa or not self.fsp_desde or not self.smmlv:
            return False
        return salario >= self.smmlv * self.fsp_desde

    def exoneracion_aplica(self, salario: Decimal) -> bool:
        if not self.exoneracion or not self.smmlv or not self.exoneracion_tope:
            return False
        return salario < self.smmlv * self.exoneracion_tope

    def arl(self, empleado) -> Decimal | None:
        if not empleado.arl_risk_class:
            return None
        return get_rate(self.valores, f"arl.clase_{empleado.arl_risk_class}")


def _suma(*tasas):
    """Suma recargos; nulo si falta alguno, para no inventar la mitad."""
    if any(tasa is None for tasa in tasas):
        return None
    return sum(tasas, CERO)


def _local(momento):
    """La misma marca de tiempo, en la hora de la empresa."""
    return timezone.localtime(momento) if momento is not None else None


def _hora(crudo, porDefecto: dt.time) -> dt.time:
    if not crudo:
        return porDefecto
    try:
        hora, minuto = str(crudo).split(":")
        return dt.time(int(hora), int(minuto))
    except (ValueError, TypeError):
        return porDefecto
