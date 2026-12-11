"""El desprendible: que diga lo que se pagó y no confunda al que lo lee.

Lo que más se vigila aquí no es que el PDF salga, sino **qué dice**: que no
aparezca nadie más que su dueño, que lo que la empresa paga por encima no se
lea como un descuento, y que el documento salga igual cuando no hay nada que
liquidar.
"""
import datetime as dt
from decimal import Decimal

from reportlab import rl_config

from payroll.models import (
    REGIME_CO_FORMAL,
    REGIME_INFORMAL,
    PayrollConcept,
    PayrollLine,
    PayrollLineConcept,
    PayrollPeriod,
)
from projects.models import Project
from tenants.testing import TenantTestCase
from workers.models import PAY_HOURLY, Employee

from .models import Letterhead
from .payslip import payslip_for, to_payslip_pdf
from .tests_letterhead import texto_del_pdf

QUINCENA = (dt.date(2026, 12, 1), dt.date(2026, 12, 15))


class Base(TenantTestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.company.tax_id = "900.123.456-7"
        cls.company.address = "Calle 100 #15-20, Bogotá"
        cls.company.save()

        cls.user = cls.make_user("adm")
        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.empleado = Employee.objects.create(
            full_name="Ana Gómez", document_id="52.148.903", position="Oficial de obra",
            pay_type=PAY_HOURLY, hourly_rate=Decimal("12000"),
        )
        cls.otro = Employee.objects.create(
            full_name="Carlos Mejía", document_id="79.455.120",
            pay_type=PAY_HOURLY, hourly_rate=Decimal("12000"),
        )
        cls.periodo = PayrollPeriod.objects.create(
            start_date=QUINCENA[0], end_date=QUINCENA[1], project=cls.obra,
            regime=REGIME_CO_FORMAL, created_by=cls.user,
        )

    def setUp(self):
        super().setUp()
        # Sin comprimir, para poder leer el texto del documento.
        self.addCleanup(setattr, rl_config, "pageCompression", rl_config.pageCompression)
        rl_config.pageCompression = 0

        self.linea = PayrollLine.objects.create(
            period=self.periodo, employee=self.empleado, minutes=7200, days=15,
            hourly_rate=Decimal("12000"), currency="COP",
            base_amount=Decimal("1728000"), earnings_amount=Decimal("1800000"),
            deductions_amount=Decimal("72000"), employer_amount=Decimal("405000"),
            provisions_amount=Decimal("150000"),
        )

    def partida(self, codigo, nombre, kind, cantidad, tarifa, importe, detalle="", linea=None):
        concepto, _ = PayrollConcept.objects.get_or_create(
            code=codigo, defaults={"name": nombre, "kind": kind}
        )
        return PayrollLineConcept.objects.create(
            line=linea or self.linea, concept=concepto, quantity=Decimal(cantidad),
            rate=Decimal(tarifa), amount=Decimal(importe), detail=detalle,
        )

    def nomina_completa(self):
        """Como las guarda el régimen de Colombia: la tarifa es el importe y el
        porcentaje va en el detalle, no al revés."""
        self.partida("salario_basico", "Salario básico", PayrollConcept.EARNING,
                     "120", "12000", "1440000")
        self.partida("auxilio_transporte", "Auxilio de transporte", PayrollConcept.EARNING,
                     "30", "12000", "360000")
        self.partida("salud_trabajador", "Salud (trabajador)", PayrollConcept.DEDUCTION,
                     "1", "72000", "72000", "4 % del IBC")
        self.partida("salud_empresa", "Salud (empresa)", PayrollConcept.EMPLOYER,
                     "1", "153000", "153000", "8,5 % del IBC")
        self.partida("prov_prima", "Provisión de prima", PayrollConcept.PROVISION,
                     "1", "150000", "150000", "8,33 % de la base")

    def texto(self, linea=None) -> list[str]:
        return texto_del_pdf(to_payslip_pdf(payslip_for(linea or self.linea)))


class ContenidoTests(Base):
    def test_lleva_a_quien_cobra_y_su_documento(self):
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn("Ana Gómez", piezas)
        self.assertIn("52.148.903", piezas)
        self.assertIn("Oficial de obra", piezas)

    def test_no_lleva_a_nadie_más(self):
        """Es la razón de existir del documento: el reporte de nómina no sirve
        para entregárselo a alguien porque lleva el sueldo de todos."""
        self.nomina_completa()
        otra = PayrollLine.objects.create(
            period=self.periodo, employee=self.otro, minutes=7200, days=15,
            hourly_rate=Decimal("12000"), currency="COP", base_amount=Decimal("1900000"),
        )
        self.partida("salario_basico", "Salario básico", PayrollConcept.EARNING,
                     "128", "12000", "1536000", linea=otra)

        piezas = self.texto()
        self.assertIn("Ana Gómez", piezas)
        self.assertNotIn("Carlos Mejía", piezas)

    def test_lleva_el_membrete_de_la_empresa(self):
        Letterhead.objects.create()
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn(self.company.name, piezas)
        self.assertIn("NIT 900.123.456-7", piezas)

    def test_dice_de_dónde_sale_cada_peso(self):
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn("Salario básico", piezas)
        self.assertIn("Auxilio de transporte", piezas)
        self.assertIn("Salud (trabajador)", piezas)
        # El porcentaje es lo que convierte una cifra en una explicación.
        self.assertIn("4 % del IBC", piezas)

    def test_va_numerado_como_los_demás_documentos(self):
        self.nomina_completa()
        self.assertTrue(any("1 de 1" in p for p in self.texto()))

    def test_en_pesos_no_salen_centavos(self):
        """«1.728.000,00» sugiere una precisión que el pago no tiene."""
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn("1,728,000", piezas)
        self.assertNotIn("1,728,000.00", piezas)


class LoQuePagaLaEmpresaTests(Base):
    """Un aporte no es un descuento, y el documento no puede dar a entender que sí."""

    def test_los_aportes_van_aparte_y_lo_dicen(self):
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn("Salud (empresa)", piezas)
        self.assertTrue(
            any("No se descuenta de lo que se le paga" in p for p in piezas),
            "falta la nota que explica que el aporte no sale del sueldo",
        )

    def test_el_neto_es_el_de_la_línea_y_no_le_restan_los_aportes(self):
        self.nomina_completa()
        slip = payslip_for(self.linea)
        self.assertEqual(slip.net, Decimal("1728000.00"))
        self.assertIn("1,728,000", self.texto())

    def test_sin_aportes_ni_provisiones_no_sale_el_bloque(self):
        """En una liquidación informal ese bloque no tiene nada que decir."""
        self.partida("regular_hours", "Horas ordinarias", PayrollConcept.EARNING,
                     "120", "12000", "1440000")
        piezas = self.texto()
        self.assertFalse(any("por encima del salario" in p for p in piezas))


class AjusteTests(Base):
    def test_el_ajuste_sale_con_su_motivo(self):
        """Quien recibe el papel tiene derecho a saber por qué le sumaron o
        le restaron algo que no sale de las horas."""
        self.nomina_completa()
        self.linea.adjustment = Decimal("50000")
        self.linea.notes = "Reconocimiento por trabajo en altura"
        self.linea.save()

        piezas = self.texto()
        self.assertIn("50,000", piezas)
        self.assertTrue(any("Reconocimiento por trabajo en altura" in p for p in piezas))

    def test_sin_ajuste_no_se_menciona(self):
        self.nomina_completa()
        self.assertFalse(any(p.startswith("Ajuste") for p in self.texto()))


class SinPartidasTests(Base):
    """Una línea que se quedó sin asistencia pero conserva su ajuste: el
    recálculo le borra las partidas y la deja en cero para no perderlo."""

    def test_el_documento_sale_igual_y_dice_por_qué_va_vacío(self):
        self.linea.concepts.all().delete()
        self.linea.base_amount = Decimal("0.00")
        self.linea.adjustment = Decimal("30000")
        self.linea.notes = "Pago pendiente de la quincena anterior"
        self.linea.save()

        piezas = self.texto()
        self.assertTrue(any("Sin partidas calculadas" in p for p in piezas))
        self.assertIn("30,000", piezas)


class PorHorasTests(Base):
    """Horas y días solo donde el pago sale de ellas."""

    def test_la_liquidación_informal_las_enseña(self):
        periodo = PayrollPeriod.objects.create(
            start_date=dt.date(2026, 11, 1), end_date=dt.date(2026, 11, 15),
            regime=REGIME_INFORMAL, created_by=self.user,
        )
        linea = PayrollLine.objects.create(
            period=periodo, employee=self.empleado, minutes=7230, days=15,
            hourly_rate=Decimal("12000"), currency="COP", base_amount=Decimal("1446000"),
        )
        self.partida("regular_hours", "Horas ordinarias", PayrollConcept.EARNING,
                     "120.5", "12000", "1446000", linea=linea)

        piezas = self.texto(linea)
        self.assertIn("120:30", piezas)
        self.assertIn("120.5", piezas)  # la cantidad, sin ceros de relleno

    def test_la_nómina_formal_no(self):
        """«Horas: 00:00» en una nómina mensual confunde y no informa."""
        self.nomina_completa()
        self.assertNotIn("Horas trabajadas", self.texto())


class FirmaTests(Base):
    def test_lleva_la_firma_de_la_empresa(self):
        """Es un documento de nómina: es justo donde la firma sí va."""
        Letterhead.objects.create(
            signature_name="Ana María Torres", signature_title="Jefe de Nómina"
        )
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn("Ana María Torres", piezas)
        self.assertIn("Jefe de Nómina", piezas)

    def test_no_se_parte_entre_dos_páginas(self):
        """La raya en una hoja y el cargo en la siguiente deja un papel suelto
        con un nombre suelto: no se entiende y no sirve de nada."""
        Letterhead.objects.create(
            signature_name="Ana María Torres", signature_title="Jefe de Nómina"
        )
        self.nomina_completa()
        piezas = self.texto()
        self.assertTrue(any("1 de 1" in p for p in piezas), piezas[-3:])

    def test_se_puede_apagar(self):
        Letterhead.objects.create(
            signature_name="Ana María Torres", show_signature_in_payroll=False
        )
        self.nomina_completa()
        self.assertNotIn("Ana María Torres", self.texto())

    def test_sin_membrete_el_desprendible_sale_igual(self):
        """Nadie se queda sin su desprendible por no haber subido un logo."""
        self.nomina_completa()
        piezas = self.texto()
        self.assertIn("Ana Gómez", piezas)
        self.assertIn("Salario básico", piezas)


class NombreDelArchivoTests(Base):
    def test_se_reconoce_de_quién_y_de_cuándo_es(self):
        """Una carpeta con treinta «desprendible.pdf» no sirve para nada."""
        self.assertEqual(
            payslip_for(self.linea).filename, "desprendible_ana-gomez_20261201_20261215"
        )
