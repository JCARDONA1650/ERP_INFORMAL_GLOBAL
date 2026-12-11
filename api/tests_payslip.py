"""El desprendible desde la API: quién lo baja y de quién puede bajarlo."""
import datetime as dt
import zipfile
from io import BytesIO
from unittest.mock import patch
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

    def test_el_nombre_del_archivo_sigue_el_idioma_de_la_empresa(self):
        """El contenido va en español a propósito; el nombre se ve en la
        carpeta de descargas, junto a los demás."""
        self.company.language = "en"
        self.company.save(update_fields=["language"])
        r = self.client.get(self.ruta())
        self.assertIn("payslip_ana-gomez_", r["Content-Disposition"])
        self.assertNotIn("desprendible_", r["Content-Disposition"])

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


class LoteDeDesprendiblesTests(TenantAPITestCase):
    """El ZIP: cada trabajador en su PDF, no los treinta en uno.

    Un solo PDF con todas las hojas sería otra vez el archivo que no se le
    puede reenviar a nadie, que es justo lo que el desprendible viene a evitar.
    """

    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.periodo = PayrollPeriod.objects.create(
            start_date=QUINCENA[0], end_date=QUINCENA[1], project=cls.obra,
            regime=REGIME_INFORMAL, created_by=cls.adm,
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def ruta(self, pk=None) -> str:
        return self.url(f"reports/payslips/{pk or self.periodo.pk}/")

    def linea(self, nombre, documento=""):
        empleado = Employee.objects.create(
            full_name=nombre, document_id=documento,
            pay_type=PAY_HOURLY, hourly_rate=Decimal("12000"),
        )
        return PayrollLine.objects.create(
            period=self.periodo, employee=empleado, minutes=7200, days=15,
            hourly_rate=Decimal("12000"), currency="COP", base_amount=Decimal("1440000"),
        )

    def nombres_del_zip(self, respuesta) -> list[str]:
        with zipfile.ZipFile(BytesIO(respuesta.content)) as z:
            return sorted(z.namelist())

    def test_trae_un_pdf_por_trabajador(self):
        self.linea("Ana Gómez", "52.148.903")
        self.linea("Carlos Mejía", "79.455.120")

        r = self.client.get(self.ruta())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/zip")
        self.assertEqual(
            self.nombres_del_zip(r),
            [
                "desprendible_ana-gomez_20261201_20261215.pdf",
                "desprendible_carlos-mejia_20261201_20261215.pdf",
            ],
        )

    def test_cada_archivo_es_un_pdf_de_verdad(self):
        self.linea("Ana Gómez", "52.148.903")
        with zipfile.ZipFile(BytesIO(self.client.get(self.ruta()).content)) as z:
            contenido = z.read(z.namelist()[0])
        self.assertTrue(contenido.startswith(b"%PDF"))

    def test_dos_trabajadores_que_se_llaman_igual_no_se_pisan(self):
        """El nombre sale del nombre: sin esto uno se comería al otro y nadie
        se enteraría hasta que alguien reclamara su desprendible."""
        self.linea("Ana Gómez", "52.148.903")
        self.linea("Ana Gómez", "41.900.112")

        nombres = self.nombres_del_zip(self.client.get(self.ruta()))
        self.assertEqual(len(nombres), 2)
        self.assertEqual(len(set(nombres)), 2)

    def test_el_archivo_dice_de_qué_periodo_es(self):
        self.linea("Ana Gómez", "52.148.903")
        r = self.client.get(self.ruta())
        self.assertIn("desprendibles_20261201_20261215.zip", r["Content-Disposition"])

    def test_no_se_guarda_en_cache(self):
        self.linea("Ana Gómez", "52.148.903")
        self.assertEqual(self.client.get(self.ruta())["Cache-Control"], "no-store")

    def test_queda_una_sola_entrada_en_la_bitácora(self):
        """Una por el lote, no treinta: la bitácora se lee."""
        self.linea("Ana Gómez", "52.148.903")
        self.linea("Carlos Mejía", "79.455.120")
        antes = AuditLog.objects.count()
        self.client.get(self.ruta())
        self.assertEqual(AuditLog.objects.count(), antes + 1)
        self.assertIn("2 trabajadores", AuditLog.objects.latest("id").detail)

    def test_un_periodo_sin_líneas_lo_dice_en_vez_de_dar_un_zip_vacío(self):
        r = self.client.get(self.ruta())
        self.assertEqual(r.status_code, 400)
        self.assertIn("Recalcula", r.data["detail"])

    def test_el_supervisor_no_lo_baja(self):
        self.linea("Ana Gómez", "52.148.903")
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.ruta()).status_code, 403)

    def test_hay_un_tope(self):
        """Quinientos PDF en una petición no es una descarga: es una petición
        que se cae a la mitad y deja al usuario sin saber qué pasó."""
        from api.reports import MAX_DESPRENDIBLES

        self.assertGreater(MAX_DESPRENDIBLES, 0)
        with patch("api.reports.MAX_DESPRENDIBLES", 1):
            self.linea("Ana Gómez", "52.148.903")
            self.linea("Carlos Mejía", "79.455.120")
            r = self.client.get(self.ruta())
        self.assertEqual(r.status_code, 400)
        self.assertIn("uno a uno", r.data["detail"])
