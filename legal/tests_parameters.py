"""Parámetros legales: dos niveles, mezcla y vigencia por fecha."""
import datetime as dt
from decimal import Decimal

from tenants.context import tenant_context
from tenants.testing import TenantTestCase, make_company

from .models import LegalParameterSet
from .schema import (
    clear_path,
    fields_for,
    groups_for,
    missing_required,
    read_path,
    validate,
    write_path,
)
from .services import get_rate, origin_of, parameters_for, require_parameters
from .services import MissingLegalParameters

ENERO_2026 = dt.date(2026, 1, 1)
ENERO_2027 = dt.date(2027, 1, 1)
JUNIO_2026 = dt.date(2026, 6, 15)


def oficial(valores, desde=ENERO_2026, country="CO") -> LegalParameterSet:
    return LegalParameterSet.objects.create(
        country=country, name=f"Oficial {desde:%Y}", effective_from=desde, values=valores
    )


class VigenciaTests(TenantTestCase):
    company_country = "CO"

    def test_sin_nada_cargado_no_hay_valores(self):
        self.assertEqual(parameters_for("CO", JUNIO_2026, self.company), {})

    def test_require_falla_claro(self):
        with self.assertRaises(MissingLegalParameters) as ctx:
            require_parameters("CO", JUNIO_2026, self.company)
        self.assertIn("Parámetros legales", str(ctx.exception))

    def test_se_usa_el_juego_vigente_en_la_fecha_que_se_liquida(self):
        oficial({"smmlv": "1423500"}, desde=ENERO_2026)
        oficial({"smmlv": "1623500"}, desde=ENERO_2027)

        self.assertEqual(parameters_for("CO", JUNIO_2026)["smmlv"], "1423500")
        self.assertEqual(parameters_for("CO", dt.date(2027, 3, 1))["smmlv"], "1623500")

    def test_un_juego_futuro_no_se_adelanta(self):
        oficial({"smmlv": "1423500"}, desde=ENERO_2026)
        oficial({"smmlv": "1623500"}, desde=ENERO_2027)
        self.assertEqual(parameters_for("CO", dt.date(2026, 12, 31))["smmlv"], "1423500")

    def test_un_juego_desactivado_no_cuenta(self):
        juego = oficial({"smmlv": "1423500"})
        juego.active = False
        juego.save()
        self.assertEqual(parameters_for("CO", JUNIO_2026), {})


class DosNivelesTests(TenantTestCase):
    company_country = "CO"

    def setUp(self):
        super().setUp()
        oficial(
            {
                "smmlv": "1423500",
                "auxilio_transporte": "200000",
                "arl": {"clase_v": "6.96"},
                "parafiscales": {"sena": "2", "icbf": "3"},
            }
        )

    def propio(self, valores, desde=ENERO_2026):
        return LegalParameterSet.objects.create(
            company=self.company, country="CO", name="Propio",
            effective_from=desde, values=valores,
        )

    def test_sin_valores_propios_se_hereda_todo(self):
        valores = parameters_for("CO", JUNIO_2026, self.company)
        self.assertEqual(valores["smmlv"], "1423500")
        self.assertEqual(valores["arl"]["clase_v"], "6.96")

    def test_lo_propio_manda_y_lo_demas_se_hereda(self):
        self.propio({"smmlv": "1500000"})
        valores = parameters_for("CO", JUNIO_2026, self.company)
        self.assertEqual(valores["smmlv"], "1500000")  # el suyo
        self.assertEqual(valores["auxilio_transporte"], "200000")  # heredado

    def test_la_mezcla_entra_en_los_bloques_anidados(self):
        """Cambiar la clase de ARL no debe borrar los demás valores del bloque."""
        self.propio({"parafiscales": {"sena": "0"}})
        valores = parameters_for("CO", JUNIO_2026, self.company)
        self.assertEqual(valores["parafiscales"], {"sena": "0", "icbf": "3"})

    def test_lo_propio_de_una_empresa_no_toca_a_la_otra(self):
        self.propio({"smmlv": "1500000"})
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            self.assertEqual(parameters_for("CO", JUNIO_2026, otra)["smmlv"], "1423500")

    def test_se_ve_de_donde_sale_cada_valor(self):
        self.propio({"smmlv": "1500000"})
        origen = origin_of("CO", JUNIO_2026, self.company)
        self.assertEqual(origen["smmlv"], "empresa")
        self.assertEqual(origen["auxilio_transporte"], "oficial")

    def test_la_empresa_puede_adelantarse_al_ano_nuevo(self):
        """Si la plataforma aún no publicó los del año, el cliente no se queda parado."""
        self.propio({"smmlv": "1623500"}, desde=ENERO_2027)
        valores = parameters_for("CO", dt.date(2027, 2, 1), self.company)
        self.assertEqual(valores["smmlv"], "1623500")
        self.assertEqual(valores["auxilio_transporte"], "200000")  # sigue el oficial de 2026


class PorcentajesTests(TenantTestCase):
    def test_un_porcentaje_se_guarda_como_se_escribe_y_se_usa_como_fraccion(self):
        valores = {"seguridad_social": {"salud": {"empleado": "4"}}}
        self.assertEqual(get_rate(valores, "seguridad_social.salud.empleado"), Decimal("0.04"))

    def test_los_decimales_tambien(self):
        self.assertEqual(get_rate({"arl": {"clase_v": "6.96"}}, "arl.clase_v"), Decimal("0.0696"))

    def test_lo_que_no_existe_devuelve_el_valor_indicado(self):
        self.assertIsNone(get_rate({}, "no.existe"))
        self.assertEqual(get_rate({}, "no.existe", Decimal("1")), Decimal("1"))


class EsquemaTests(TenantTestCase):
    def test_colombia_declara_lo_que_hace_falta_para_liquidar(self):
        rutas = {campo.path for campo in fields_for("CO")}
        for esperado in (
            "smmlv", "auxilio_transporte",
            "seguridad_social.salud.empleado", "seguridad_social.pension.empleador",
            "arl.clase_v", "parafiscales.sena",
            "prestaciones.prima", "prestaciones.cesantias",
            "recargos.nocturno", "recargos.dominical_festivo",
        ):
            self.assertIn(esperado, rutas, esperado)

    def test_los_grupos_salen_en_orden_y_sin_repetir(self):
        grupos = groups_for("CO")
        self.assertEqual(grupos[0], "Bases del año")
        self.assertEqual(len(grupos), len(set(grupos)))

    def test_un_pais_sin_esquema_no_tiene_campos(self):
        self.assertEqual(fields_for("XX"), [])

    def test_escribir_y_leer_por_ruta(self):
        valores = {}
        write_path(valores, "seguridad_social.salud.empleado", "4")
        self.assertEqual(valores, {"seguridad_social": {"salud": {"empleado": "4"}}})
        self.assertEqual(read_path(valores, "seguridad_social.salud.empleado"), "4")

    def test_borrar_una_ruta_deja_el_resto(self):
        valores = {"parafiscales": {"sena": "2", "icbf": "3"}}
        clear_path(valores, "parafiscales.sena")
        self.assertEqual(valores, {"parafiscales": {"icbf": "3"}})


class ValidacionTests(TenantTestCase):
    def test_acepta_lo_normal_y_lo_normaliza(self):
        resultado = validate("CO", {"smmlv": " 1423500 ", "arl.clase_v": "6,96"})
        self.assertTrue(resultado.ok)
        self.assertEqual(resultado.values["smmlv"], "1423500")
        # La coma decimal se acepta: es como se escribe en Colombia.
        self.assertEqual(resultado.values["arl"]["clase_v"], "6.96")

    def test_rechaza_lo_que_no_es_un_numero(self):
        resultado = validate("CO", {"smmlv": "un millón"})
        self.assertFalse(resultado.ok)
        self.assertIn("smmlv", resultado.errors)

    def test_rechaza_negativos(self):
        self.assertIn("smmlv", validate("CO", {"smmlv": "-100"}).errors)

    def test_un_porcentaje_mayor_que_cien_casi_siempre_es_un_error(self):
        self.assertIn("arl.clase_v", validate("CO", {"arl.clase_v": "696"}).errors)

    def test_un_entero_no_admite_decimales(self):
        self.assertIn(
            "topes.ibc_maximo_smmlv",
            validate("CO", {"topes.ibc_maximo_smmlv": "25.5"}).errors,
        )

    def test_la_hora_exige_formato(self):
        self.assertTrue(validate("CO", {"hora_nocturna_desde": "19:00"}).ok)
        self.assertIn("hora_nocturna_desde", validate("CO", {"hora_nocturna_desde": "7pm"}).errors)

    def test_un_valor_que_no_existe_se_rechaza(self):
        """Mejor un error visible que guardar algo que la nómina nunca leerá."""
        self.assertIn("inventado", validate("CO", {"inventado": "1"}).errors)

    def test_un_campo_vacio_se_deja_heredar(self):
        resultado = validate("CO", {"smmlv": "", "auxilio_transporte": "200000"})
        self.assertTrue(resultado.ok)
        self.assertNotIn("smmlv", resultado.values)
        self.assertEqual(resultado.values["auxilio_transporte"], "200000")

    def test_el_multiplicador_de_la_extra_puede_pasar_de_cien(self):
        """1.5 no es un porcentaje; su tope no aplica."""
        self.assertTrue(validate("US", {"overtime.multiplier": "1.5"}).ok)

    def test_el_estado_es_texto(self):
        resultado = validate("US", {"minimum_wage.default_state": "fl"})
        self.assertEqual(resultado.values["minimum_wage"]["default_state"], "FL")

    def test_dice_que_falta_para_liquidar(self):
        faltantes = missing_required("CO", {"smmlv": "1423500"})
        self.assertNotIn("smmlv", faltantes)
        self.assertIn("auxilio_transporte", faltantes)
