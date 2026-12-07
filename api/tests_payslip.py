"""El desprendible desde la API: quién lo baja y de quién puede bajarlo."""
import datetime as dt
from decimal import Decimal

from accounts.models import AuditLog
from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from payroll.models import REGIME_INFORMAL, PayrollLine, PayrollPeriod
from projects.models import Project
from tenants.context import tenant_context
from workers.models import PAY_HOURLY, Employee

from .testing import TenantAPITestCase, make_company

QUINCENA = (dt.date(2026, 12, 1), dt.date(2026, 12, 15))


class DesprendibleApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)

        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.empleado = Employee.objects.create(
            full_name="Ana Gómez", document_id="52.148.903",
            pay_type=PAY_HOURLY, hourly_rate=Decimal("12000"),
        )
        cls.periodo = PayrollPeriod.objects.create(
            start_date=QUINCENA[0], end_date=QUINCENA[1], project=cls.obra,
            regime=REGIME_INFORMAL, created_by=cls.adm,
        )
        cls.linea = PayrollLine.objects.create(
            period=cls.periodo, employee=cls.empleado, minutes=7200, days=15,
            hourly_rate=Decimal("12000"), currency="COP", base_amount=Decimal("1440000"),
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def ruta(self, pk=None) -> str:
        return self.url(f"reports/payslip/{pk or self.linea.pk}/")

    def test_baja_un_pdf_con_el_nombre_de_quien_cobra(self):
        r = self.client.get(self.ruta())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn("desprendible_ana-gomez_20261201_20261215.pdf", r["Content-Disposition"])

    def test_no_se_guarda_en_cache(self):
        """Es el sueldo de una persona: no se queda en el disco del navegador."""
        r = self.client.get(self.ruta())
        self.assertEqual(r["Cache-Control"], "no-store")

    def test_queda_en_la_bitácora_con_el_nombre(self):
        self.client.get(self.ruta())
        registro = AuditLog.objects.latest("id")
        self.assertEqual(registro.action, "exportar")
        self.assertEqual(registro.entity, "PayrollLine")
        self.assertIn("Ana Gómez", registro.detail)

    def test_rrhh_también_lo_baja(self):
        """Es quien reparte los desprendibles."""
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get(self.ruta()).status_code, 200)

    def test_el_supervisor_no(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.ruta()).status_code, 403)

    def test_una_línea_que_no_existe_da_404(self):
        self.assertEqual(self.client.get(self.ruta(99999)).status_code, 404)

    def test_no_se_alcanza_el_desprendible_de_otra_empresa(self):
        """El número de la línea se adivina en un segundo: lo que lo impide es
        el filtro de empresa, no que la URL sea difícil."""
        otra = make_company("ambugroup", country="US")
        with tenant_context(otra):
            empleado = Employee.objects.create(
                full_name="Mary Johnson", pay_type=PAY_HOURLY, hourly_rate=Decimal("22")
            )
            periodo = PayrollPeriod.objects.create(
                start_date=QUINCENA[0], end_date=QUINCENA[1],
                regime=REGIME_INFORMAL, created_by=self.adm,
            )
            ajena = PayrollLine.objects.create(
                period=periodo, employee=empleado, minutes=4800, days=10,
                hourly_rate=Decimal("22"), currency="USD", base_amount=Decimal("1760.00"),
            )

        r = self.client.get(self.ruta(ajena.pk))
        self.assertEqual(r.status_code, 404)
