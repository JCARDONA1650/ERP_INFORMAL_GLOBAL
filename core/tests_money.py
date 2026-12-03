from decimal import ROUND_FLOOR, Decimal
from unittest import TestCase

from core.money import decimals_for, excel_number_format, money, quantum_for


class DecimalesPorMonedaTests(TestCase):
    def test_el_peso_colombiano_no_tiene_centavos(self):
        self.assertEqual(decimals_for("COP"), 0)
        self.assertEqual(quantum_for("COP"), Decimal("1"))

    def test_el_dolar_si(self):
        self.assertEqual(decimals_for("USD"), 2)
        self.assertEqual(quantum_for("USD"), Decimal("0.01"))

    def test_una_moneda_desconocida_usa_dos_decimales(self):
        for valor in ("EUR", "", None, "cop "):
            self.assertEqual(decimals_for(valor), 2, valor)

    def test_no_distingue_mayusculas(self):
        self.assertEqual(decimals_for("cop"), 0)


class RedondeoTests(TestCase):
    def test_en_pesos_se_redondea_al_entero(self):
        self.assertEqual(money("12345.67", "COP"), Decimal("12346"))
        self.assertEqual(money("12345.49", "COP"), Decimal("12345"))

    def test_el_medio_peso_sube(self):
        self.assertEqual(money("1500.50", "COP"), Decimal("1501"))

    def test_en_dolares_se_redondea_al_centavo(self):
        self.assertEqual(money("20.005", "USD"), Decimal("20.01"))
        self.assertEqual(money("20.004", "USD"), Decimal("20.00"))

    def test_acepta_numeros_y_cadenas(self):
        self.assertEqual(money(1500.4, "COP"), Decimal("1500"))
        self.assertEqual(money(Decimal("1500.6"), "COP"), Decimal("1501"))
        self.assertEqual(money("7", "USD"), Decimal("7.00"))

    def test_se_puede_truncar_en_lugar_de_redondear(self):
        """El reparto proporcional trunca y luego reparte el resto."""
        self.assertEqual(money("1500.99", "COP", rounding=ROUND_FLOOR), Decimal("1500"))

    def test_los_negativos_tambien(self):
        self.assertEqual(money("-1500.60", "COP"), Decimal("-1501"))


class FormatoExcelTests(TestCase):
    def test_el_formato_de_celda_depende_de_la_moneda(self):
        self.assertEqual(excel_number_format("COP"), "#,##0")
        self.assertEqual(excel_number_format("USD"), "#,##0.00")
        self.assertEqual(excel_number_format(""), "#,##0.00")
