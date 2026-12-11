"""Reporte de prestaciones y certificación laboral."""
import datetime as dt
from decimal import Decimal

from django.contrib.auth import get_user_model

from payroll.models import (
    REGIME_CO_FORMAL,
    REGIME_CO_PRIMA,
    PayrollConcept,
    PayrollLine,
    PayrollLineConcept,
    PayrollPeriod,
)
from tenants.testing import TenantTestCase
from workers.models import PAY_MONTHLY, Employee

from .exports import benefits_table, employment_certificate, to_letter_pdf, to_pdf, to_xlsx
from .services import benefits_balance_rows

ANIO = (dt.date(2026, 1, 1), dt.date(2026, 12, 31))


class PrestacionesReporteTests(TenantTestCase):
    company_slug = "andinas"
    company_country = "CO"

    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user("adm", password="x")
        self.ana = Employee.objects.create(
            full_name="Ana Gomez", document_id="CC-1", pay_type=PAY_MONTHLY,
            monthly_salary="1200000", hire_date=dt.date(2026, 1, 1),
            position="Oficial de obra", contract_type="indefinido",
        )

    def partida(self, periodo, codigo, importe):
        linea, _ = PayrollLine.objects.get_or_create(
            period=periodo, employee=self.ana, defaults={"hourly_rate": "0"}
        )
        PayrollLineConcept.objects.create(
            line=linea, concept=PayrollConcept.objects.get(code=codigo),
            quantity=Decimal("1"), rate=importe, amount=importe,
        )

    def periodo(self, inicio, fin, regime=REGIME_CO_FORMAL) -> PayrollPeriod:
        return PayrollPeriod.objects.create(
            start_date=inicio, end_date=fin, regime=regime, created_by=self.user
        )

    def test_empareja_lo_provisionado_con_lo_pagado(self):
        mes = self.periodo(dt.date(2026, 7, 1), dt.date(2026, 7, 31))
        self.partida(mes, "prov_prima", Decimal("100000"))
        prima = self.periodo(*ANIO, regime=REGIME_CO_PRIMA)
        self.partida(prima, "prima_servicios", Decimal("675000"))

        filas = {f["benefit"]: f for f in benefits_balance_rows(*ANIO)}
        self.assertEqual(filas["Prima de servicios"]["accrued"], Decimal("100000"))
        self.assertEqual(filas["Prima de servicios"]["settled"], Decimal("675000"))
        self.assertEqual(filas["Prima de servicios"]["difference"], Decimal("-575000"))

    def test_las_vacaciones_disfrutadas_cuentan_como_liquidadas(self):
        mes = self.periodo(dt.date(2026, 5, 1), dt.date(2026, 5, 31))
        self.partida(mes, "prov_vacaciones", Decimal("50000"))
        self.partida(mes, "vacaciones_disfrutadas", Decimal("200000"))

        filas = {f["benefit"]: f for f in benefits_balance_rows(*ANIO)}
        self.assertEqual(filas["Vacaciones"]["settled"], Decimal("200000"))

    def test_lo_de_fuera_del_rango_no_entra(self):
        viejo = self.periodo(dt.date(2025, 7, 1), dt.date(2025, 7, 31))
        self.partida(viejo, "prov_prima", Decimal("90000"))
        self.assertEqual(benefits_balance_rows(*ANIO), [])

    def test_el_trabajador_sin_prestaciones_no_aparece(self):
        Employee.objects.create(full_name="Beto Ruiz")
        mes = self.periodo(dt.date(2026, 7, 1), dt.date(2026, 7, 31))
        self.partida(mes, "prov_prima", Decimal("100000"))
        self.assertEqual({f["employee"] for f in benefits_balance_rows(*ANIO)}, {"Ana Gomez"})

    def test_la_tabla_suma_por_prestacion_y_se_exporta(self):
        mes = self.periodo(dt.date(2026, 7, 1), dt.date(2026, 7, 31))
        self.partida(mes, "prov_prima", Decimal("100000"))
        tabla = benefits_table(benefits_balance_rows(*ANIO), *ANIO)
        self.assertIn("Total · Prima de servicios", tabla.totals[0])
        self.assertTrue(to_xlsx(tabla))
        self.assertTrue(to_pdf(tabla))


class CertificacionLaboralTests(TenantTestCase):
    company_slug = "andinas"
    company_country = "CO"

    def setUp(self):
        super().setUp()
        self.ana = Employee.objects.create(
            full_name="Ana Gomez", document_id="CC-1", pay_type=PAY_MONTHLY,
            monthly_salary="1200000", hire_date=dt.date(2026, 1, 15),
            position="Oficial de obra", contract_type="indefinido",
        )

    def test_dice_quien_es_desde_cuando_y_en_que_cargo(self):
        carta = employment_certificate(self.ana, include_salary=False)
        texto = " ".join(carta.paragraphs)
        self.assertIn("Ana Gomez", texto)
        self.assertIn("CC-1", texto)
        self.assertIn("15/01/2026", texto)
        self.assertIn("Oficial de obra", texto)

    def test_la_empresa_se_identifica_con_el_numero_de_su_pais(self):
        """«NIT» es colombiano. En Estados Unidos el número es el EIN, y una
        certificación que diga NIT allí no la acepta nadie."""
        self.company.tax_id = "900.123.456-7"
        self.company.save(update_fields=["tax_id"])
        texto = " ".join(employment_certificate(self.ana, include_salary=False).paragraphs)
        self.assertIn("NIT 900.123.456-7", texto)

    def test_el_salario_solo_sale_si_se_pide(self):
        sin = employment_certificate(self.ana, include_salary=False)
        self.assertNotIn("Salario mensual", dict(sin.facts))

        con = employment_certificate(self.ana, include_salary=True)
        self.assertIn("1,200,000", dict(con.facts)["Salario mensual"])

    def test_a_quien_ya_se_fue_se_le_certifica_en_pasado(self):
        self.ana.termination_date = dt.date(2026, 9, 30)
        self.ana.save()
        carta = employment_certificate(self.ana, include_salary=False)
        self.assertIn("laboró", carta.paragraphs[0])
        self.assertIn("hasta el 30/09/2026", carta.paragraphs[0])

    def test_no_inventa_lo_que_no_esta_en_la_ficha(self):
        beto = Employee.objects.create(full_name="Beto Ruiz")
        carta = employment_certificate(beto, include_salary=True)
        self.assertIn("sin documento registrado", carta.paragraphs[0])
        self.assertEqual([k for k, _ in carta.facts], ["Documento"])

    def test_se_genera_el_pdf(self):
        self.assertTrue(to_letter_pdf(employment_certificate(self.ana, include_salary=True)))


class CertificacionEnEstadosUnidosTests(TenantTestCase):
    """El número de la empresa no se llama igual en todas partes."""

    company_slug = "ambugroup"
    company_country = "US"

    def test_dice_ein_y_no_nit(self):
        self.company.tax_id = "59-1234567"
        self.company.save(update_fields=["tax_id"])
        empleado = Employee.objects.create(
            full_name="Maria Lopez", document_id="US-002", pay_type=PAY_MONTHLY,
            monthly_salary="4000", hire_date=dt.date(2026, 1, 15),
        )
        texto = " ".join(employment_certificate(empleado, include_salary=False).paragraphs)
        self.assertIn("EIN 59-1234567", texto)
        self.assertNotIn("NIT", texto)
