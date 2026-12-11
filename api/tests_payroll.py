import datetime as dt
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from accounts.models import AuditLog
from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR, assign_role
from attendance.models import Attendance
from legal.models import LegalParameterSet
from payroll.models import (
    REGIME_CO_FORMAL,
    REGIME_INFORMAL,
    REGIME_US_HOURLY,
    PayrollLine,
    PayrollPeriod,
)
from projects.models import Project
from workers.models import PAY_MONTHLY, Employee
from .testing import TenantAPITestCase

TZ = ZoneInfo("America/New_York")
URL = "/api/t/demo/payroll/periods/"


class PayrollApiTests(TenantAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        User = get_user_model()
        cls.adm = User.objects.create_user("adm", password="x")
        cls.hr = User.objects.create_user("hr", password="x")
        cls.sup = User.objects.create_user("sup", password="x")
        assign_role(cls.adm, ADMINISTRADOR)
        assign_role(cls.hr, RRHH)
        assign_role(cls.sup, SUPERVISOR)
        cls.project = Project.objects.create(name="Montego")
        cls.ana = Employee.objects.create(full_name="Ana Gomez", hourly_rate="20")
        cls.beto = Employee.objects.create(full_name="Beto Ruiz", hourly_rate="10", currency="COP")

    def work(self, emp, day):
        d = dt.date(2026, 11, day)
        Attendance.objects.create(
            project=self.project, employee=emp, date=d,
            check_in=dt.datetime(d.year, d.month, d.day, 7, tzinfo=TZ),
            check_out=dt.datetime(d.year, d.month, d.day, 15, tzinfo=TZ),
        )

    def create_period(self, user=None, **kw):
        self.client.force_authenticate(user or self.hr)
        data = {"start_date": "2026-11-02", "end_date": "2026-11-08", **kw}
        return self.client.post(URL, data, format="json")

    # ── acceso ──
    def test_supervisor_y_anonimo_no_acceden(self):
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertEqual(self.client.post(URL, {}, format="json").status_code, 403)

    # ── crear ──
    def test_crear_periodo(self):
        r = self.create_period()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["status"], "OPEN")
        self.assertEqual(PayrollPeriod.objects.get().created_by, self.hr)

    def test_fechas_invertidas_y_duplicado_son_400(self):
        self.assertEqual(self.create_period(end_date="2026-11-01").status_code, 400)
        self.assertEqual(self.create_period().status_code, 201)
        self.assertEqual(self.create_period().status_code, 400)  # mismo rango, todos los proyectos

    def test_no_se_puede_forzar_el_estado_al_crear(self):
        r = self.create_period(status="CLOSED")
        self.assertEqual(r.data["status"], "OPEN")

    def test_no_hay_put(self):
        pid = self.create_period().data["id"]
        self.assertEqual(self.client.put(f"{URL}{pid}/", {}, format="json").status_code, 405)

    def test_un_periodo_abierto_lo_borra_el_administrador(self):
        """Crear uno con el régimen o las fechas equivocadas es fácil; antes se
        quedaba en la lista para siempre."""
        pid = self.create_period().data["id"]
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.delete(f"{URL}{pid}/").status_code, 204)
        self.assertEqual(self.client.get(f"{URL}{pid}/").status_code, 404)

    def test_borrar_un_periodo_no_lo_hace_recursos_humanos(self):
        """Como cerrar y reabrir: lo decide el Administrador."""
        pid = self.create_period().data["id"]  # autenticado como RRHH
        self.assertEqual(self.client.delete(f"{URL}{pid}/").status_code, 403)

    def test_un_periodo_cerrado_no_se_borra(self):
        """Es el soporte de lo que se pagó, y tiene gastos colgando en Finanzas."""
        pid = self.create_period().data["id"]
        self.client.force_authenticate(self.adm)
        self.client.post(f"{URL}{pid}/close/")
        r = self.client.delete(f"{URL}{pid}/")
        self.assertEqual(r.status_code, 409, r.data)
        self.assertIn("cerrado no se borra", r.data["detail"])

    def test_no_se_liquida_la_misma_gente_dos_veces(self):
        """Una de «todos los proyectos» y otra de una obra se pisan.

        Cada una pagaría la prestación entera al mismo trabajador, y quedarían
        dos papeles diciendo que se le pagó.
        """
        self.create_period()  # todos los proyectos
        r = self.create_period(project=self.project.pk)
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("Se cruza con la liquidación", str(r.data))
        self.assertIn("cada una pagaría entero", str(r.data))

    def test_dos_obras_distintas_sí_se_liquidan_por_separado(self):
        otra = Project.objects.create(name="Otra obra")
        self.assertEqual(self.create_period(project=self.project.pk).status_code, 201)
        self.assertEqual(self.create_period(project=otra.pk).status_code, 201)

    def test_dos_modos_distintos_tampoco_liquidan_la_misma_semana(self):
        """Informal y «Estados Unidos por hora» calculan distinto, pero pagan
        el mismo tiempo trabajado: la misma semana en los dos se paga dos
        veces."""
        self.create_period(regime=REGIME_INFORMAL)
        r = self.create_period(regime=REGIME_US_HOURLY)
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("Se cruza con la liquidación", str(r.data))

    def test_una_prestacion_sí_convive_con_la_nomina_del_mismo_rango(self):
        """La prima del semestre no es la nómina del semestre: son dos pagos."""
        self.create_period(regime=REGIME_INFORMAL)
        from payroll.models import REGIME_CO_PRIMA

        periodo = PayrollPeriod.objects.create(
            company=self.company, start_date=dt.date(2026, 11, 2),
            end_date=dt.date(2026, 11, 8), regime=REGIME_CO_PRIMA, created_by=self.adm,
        )
        self.assertIsNotNone(periodo.pk)

    def test_el_periodo_repetido_se_explica_sin_hablar_de_la_base_de_datos(self):
        """Antes respondía «No se cumple la restricción "uniq_period_all_projects"»."""
        self.create_period()
        r = self.create_period()
        self.assertEqual(r.status_code, 400, r.data)
        mensaje = str(r.data)
        self.assertIn("Ya hay una liquidación", mensaje)
        self.assertIn("todos los proyectos", mensaje)
        self.assertNotIn("uniq_period", mensaje)

    # ── recalcular ──
    def test_recalcular_y_totales_por_moneda(self):
        self.work(self.ana, 3)   # 7 h * 20 = 140 USD
        self.work(self.beto, 3)  # 7 h * 10 = 70 COP
        pid = self.create_period().data["id"]
        r = self.client.post(f"{URL}{pid}/recalculate/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(len(r.data["lines"]), 2)
        self.assertEqual(r.data["totals"], {"USD": "140.00", "COP": "70.00"})
        line = next(l for l in r.data["lines"] if l["employee"]["full_name"] == "Ana Gomez")
        self.assertEqual(line["hours"], "07:00")
        self.assertEqual(Decimal(line["total"]), Decimal("140.00"))

    def test_detalle_sin_n_mas_1(self):
        for i in range(8):
            e = Employee.objects.create(full_name=f"Persona {chr(65 + i)}", hourly_rate="10")
            self.work(e, 3)
        pid = self.create_period().data["id"]
        self.client.post(f"{URL}{pid}/recalculate/")
        with self.assertNumQueries(8):  # empresa + plan + rol + periodo + lineas + trabajadores
            # + las partidas del cálculo y su catálogo (prefetch); constante
            self.client.get(f"{URL}{pid}/")

    # ── ajustes ──
    def test_ajustar_linea_con_motivo(self):
        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        line_id = self.client.post(f"{URL}{pid}/recalculate/").data["lines"][0]["id"]
        r = self.client.post(f"/api/t/demo/payroll/lines/{line_id}/adjust/", {"amount": "-10", "reason": "Anticipo"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(Decimal(r.data["total"]), Decimal("130.00"))
        self.assertTrue(AuditLog.objects.filter(action="ajuste").exists())

    def test_ajuste_sin_motivo_es_400(self):
        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        line_id = self.client.post(f"{URL}{pid}/recalculate/").data["lines"][0]["id"]
        r = self.client.post(f"/api/t/demo/payroll/lines/{line_id}/adjust/", {"amount": "5", "reason": ""}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_supervisor_no_ajusta(self):
        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        line_id = self.client.post(f"{URL}{pid}/recalculate/").data["lines"][0]["id"]
        self.client.force_authenticate(self.sup)
        r = self.client.post(f"/api/t/demo/payroll/lines/{line_id}/adjust/", {"amount": "5", "reason": "x"}, format="json")
        self.assertEqual(r.status_code, 403)

    # ── cierre ──
    def test_rrhh_no_cierra_pero_admin_si(self):
        self.work(self.ana, 3)
        pid = self.create_period().data["id"]  # autenticado como RRHH
        self.assertEqual(self.client.post(f"{URL}{pid}/close/").status_code, 403)
        self.assertTrue(PayrollPeriod.objects.get(pk=pid).is_open)
        self.client.force_authenticate(self.adm)
        r = self.client.post(f"{URL}{pid}/close/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "CLOSED")
        self.assertEqual(r.data["closed_by"], "adm")
        self.assertTrue(AuditLog.objects.filter(action="cerrar").exists())

    def test_periodo_cerrado_es_inmutable_409(self):
        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        line_id = self.client.post(f"{URL}{pid}/recalculate/").data["lines"][0]["id"]
        self.client.force_authenticate(self.adm)
        self.client.post(f"{URL}{pid}/close/")
        self.assertEqual(self.client.post(f"{URL}{pid}/recalculate/").status_code, 409)
        self.assertEqual(self.client.post(f"{URL}{pid}/close/").status_code, 409)
        r = self.client.post(f"/api/t/demo/payroll/lines/{line_id}/adjust/", {"amount": "5", "reason": "x"}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(PayrollLine.objects.get(pk=line_id).adjustment, Decimal("0.00"))

    # ── Finanzas: el cierre registra el gasto y reabrir lo elimina ──
    def work_at(self, emp, day, project, hours=8):
        d = dt.date(2026, 11, day)
        Attendance.objects.create(
            project=project, employee=emp, date=d,
            check_in=dt.datetime(d.year, d.month, d.day, 7, tzinfo=TZ),
            check_out=dt.datetime(d.year, d.month, d.day, 7 + hours, tzinfo=TZ),
        )

    def close(self, pid):
        self.client.force_authenticate(self.adm)
        self.client.post(f"{URL}{pid}/recalculate/")
        return self.client.post(f"{URL}{pid}/close/")

    def test_cerrar_registra_un_gasto_de_nomina_por_proyecto_repartido_por_asistencia(self):
        from finance.models import ProjectExpense

        other = Project.objects.create(name="Otra obra")
        self.work_at(self.ana, 3, self.project, 8)   # 7 h netas (almuerzo) * 20 = 140
        self.work_at(self.ana, 4, other, 8)          # 140 en la otra obra
        self.work_at(self.beto, 3, self.project, 8)  # 70 COP
        pid = self.create_period().data["id"]
        self.assertEqual(self.close(pid).status_code, 200)
        expenses = ProjectExpense.objects.filter(payroll_period_id=pid)
        got = {(e.project_id, e.currency): e.amount for e in expenses}
        self.assertEqual(got, {
            (self.project.pk, "USD"): Decimal("140.00"),
            (other.pk, "USD"): Decimal("140.00"),
            (self.project.pk, "COP"): Decimal("70.00"),
        })
        first = expenses.first()
        self.assertEqual(first.category, "payroll")
        self.assertEqual(first.date, dt.date(2026, 11, 8))
        self.assertEqual(first.created_by, self.adm)

    def test_el_total_de_gastos_coincide_con_el_total_de_la_nomina_con_ajustes(self):
        from django.db.models import Sum

        from finance.models import ProjectExpense

        other = Project.objects.create(name="Otra obra")
        self.work_at(self.ana, 3, self.project, 3)   # menos horas
        self.work_at(self.ana, 4, other, 8)          # donde más trabajó: recibe el ajuste
        pid = self.create_period().data["id"]
        self.client.force_authenticate(self.adm)
        line_id = self.client.post(f"{URL}{pid}/recalculate/").data["lines"][0]["id"]
        self.client.post(f"/api/t/demo/payroll/lines/{line_id}/adjust/", {"amount": "-10", "reason": "Anticipo"}, format="json")
        r = self.client.post(f"{URL}{pid}/close/")
        self.assertEqual(r.status_code, 200, r.data)
        total = ProjectExpense.objects.filter(payroll_period_id=pid).aggregate(t=Sum("amount"))["t"]
        self.assertEqual(total, Decimal(r.data["totals"]["USD"]))
        self.assertEqual(ProjectExpense.objects.get(payroll_period_id=pid, project=other).amount, Decimal("130.00"))

    def test_reabrir_elimina_los_gastos_y_cerrar_de_nuevo_los_recrea_sin_duplicar(self):
        from finance.models import ProjectExpense

        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        self.close(pid)
        self.assertEqual(ProjectExpense.objects.count(), 1)
        r = self.client.post(f"{URL}{pid}/reopen/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "OPEN")
        self.assertIsNone(r.data["closed_by"])
        self.assertEqual(ProjectExpense.objects.count(), 0)
        self.assertTrue(AuditLog.objects.filter(action="reabrir").exists())
        self.assertEqual(self.client.post(f"{URL}{pid}/recalculate/").status_code, 200)  # vuelve a ser editable
        self.client.post(f"{URL}{pid}/close/")
        self.assertEqual(ProjectExpense.objects.count(), 1)

    def test_solo_el_administrador_reabre_y_solo_si_esta_cerrado(self):
        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.post(f"{URL}{pid}/reopen/").status_code, 409)  # ya abierto
        self.close(pid)
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.post(f"{URL}{pid}/reopen/").status_code, 403)
        self.assertEqual(PayrollPeriod.objects.get(pk=pid).status, "CLOSED")

    def test_el_gasto_generado_por_nomina_no_se_edita_a_mano(self):
        from finance.models import ProjectExpense

        self.work(self.ana, 3)
        pid = self.create_period().data["id"]
        self.close(pid)
        expense = ProjectExpense.objects.get(payroll_period_id=pid)
        r = self.client.patch(f"/api/t/demo/finance/expenses/{expense.pk}/", {"amount": "1.00"}, format="json")
        self.assertEqual(r.status_code, 400)
        expense.refresh_from_db()
        self.assertEqual(expense.amount, Decimal("140.00"))
        self.assertEqual(self.client.get(f"/api/t/demo/finance/expenses/{expense.pk}/").data["payroll_period"], pid)

    def test_cierre_con_trabajador_sin_proyecto_para_cargar_es_409_y_no_deja_nada(self):
        from finance.models import ProjectExpense

        pid = self.create_period().data["id"]
        period = PayrollPeriod.objects.get(pk=pid)
        PayrollLine.objects.create(
            period=period, employee=self.ana, hourly_rate="20", currency="USD",
            base_amount="0.00", adjustment="50.00", notes="Bono",
        )
        self.client.force_authenticate(self.adm)
        r = self.client.post(f"{URL}{pid}/close/")
        self.assertEqual(r.status_code, 409)
        self.assertTrue(PayrollPeriod.objects.get(pk=pid).is_open)
        self.assertEqual(ProjectExpense.objects.count(), 0)

    # ── filtros ──
    def test_filtro_por_estado(self):
        a = self.create_period().data["id"]
        self.create_period(start_date="2026-11-09", end_date="2026-11-15")
        self.client.force_authenticate(self.adm)
        self.client.post(f"{URL}{a}/close/")
        self.assertEqual(self.client.get(URL + "?status=CLOSED").data["count"], 1)
        self.assertEqual(self.client.get(URL + "?status=OPEN").data["count"], 1)
        self.assertEqual(self.client.get(URL + "?project=abc").data["count"], 0)

    def test_filtro_por_mes_incluye_periodos_que_se_cruzan(self):
        self.create_period(start_date="2026-10-26", end_date="2026-11-01")  # cruza octubre y noviembre
        self.create_period(start_date="2026-11-09", end_date="2026-11-15")
        self.create_period(start_date="2026-12-01", end_date="2026-12-07")
        self.assertEqual(self.client.get(URL + "?month=2026-11").data["count"], 2)
        self.assertEqual(self.client.get(URL + "?month=2026-10").data["count"], 1)
        self.assertEqual(self.client.get(URL + "?month=2026-12").data["count"], 1)
        self.assertEqual(self.client.get(URL + "?month=2027-01").data["count"], 0)
        self.assertEqual(self.client.get(URL + "?month=xx").status_code, 400)


class CierreConSalarioBajoElMinimoTests(TenantAPITestCase):
    """Cerrar es firmar: si alguien va por debajo del mínimo, hay que decirlo."""

    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.obra = Project.objects.create(name="Torre Chapinero")
        LegalParameterSet.objects.create(
            country="CO", name="Prueba", effective_from=dt.date(2026, 1, 1),
            values={
                "smmlv": "1000000",
                "auxilio_transporte": "100000",
                "jornada_diaria_horas": "8",
                "jornada_semanal_horas": "42",
            },
        )
        cls.empleado = Employee.objects.create(
            full_name="Ana Gomez", pay_type=PAY_MONTHLY, monthly_salary="700000",
            hourly_rate="0", arl_risk_class="v",
        )
        cls.obra.employees.add(cls.empleado)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)
        periodo = PayrollPeriod.objects.create(
            start_date=dt.date(2026, 12, 1), end_date=dt.date(2026, 12, 15),
            regime=REGIME_CO_FORMAL, created_by=self.adm,
        )
        self.client.post(self.url(f"payroll/periods/{periodo.pk}/recalculate/"))
        self.periodo = periodo

    def cerrar(self, **cuerpo):
        return self.client.post(
            self.url(f"payroll/periods/{self.periodo.pk}/close/"), cuerpo, format="json"
        )

    def test_el_cierre_se_frena_y_dice_quién(self):
        r = self.cerrar()
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["code"], "below_minimum_wage")
        self.assertEqual(r.data["employees"], ["Ana Gomez"])

    def test_la_línea_viene_marcada_para_que_la_pantalla_lo_pinte(self):
        detalle = self.client.get(self.url(f"payroll/periods/{self.periodo.pk}/")).data
        self.assertTrue(detalle["lines"][0]["below_minimum"])

    def test_confirmándolo_se_cierra(self):
        r = self.cerrar(confirm_below_minimum=True)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "CLOSED")
