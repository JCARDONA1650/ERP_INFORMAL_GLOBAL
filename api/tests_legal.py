"""El área de nómina mantiene los valores legales de su empresa."""
import datetime as dt

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from legal.models import LegalParameterSet
from tenants.context import tenant_context
from tenants.testing import api, make_company

from .testing import TenantAPITestCase

RUTA = "legal/parameters/"
ENERO_2026 = dt.date(2026, 1, 1)


class ParametrosLegalesApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        LegalParameterSet.objects.create(
            country="CO", name="Colombia 2026", effective_from=ENERO_2026,
            values={"smmlv": "1423500", "auxilio_transporte": "200000",
                    "parafiscales": {"sena": "2", "icbf": "3"}},
        )

    def url_fecha(self, fecha="2026-06-15"):
        return f"{self.url(RUTA)}?date={fecha}"

    # ── quién entra ──

    def test_recursos_humanos_puede_verlos_y_editarlos(self):
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get(self.url_fecha()).status_code, 200)

    def test_el_administrador_tambien(self):
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url_fecha()).status_code, 200)

    def test_el_supervisor_no(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url_fecha()).status_code, 403)

    def test_sin_sesion_tampoco(self):
        self.assertEqual(self.client.get(self.url(RUTA)).status_code, 401)

    # ── lo que se ve ──

    def test_trae_el_formulario_y_los_valores_heredados(self):
        self.client.force_authenticate(self.hr)
        datos = self.client.get(self.url_fecha()).data

        self.assertEqual(datos["country"], "CO")
        self.assertIn("Bases del año", datos["groups"])
        rutas = {campo["path"] for campo in datos["schema"]}
        self.assertIn("smmlv", rutas)
        self.assertIn("prestaciones.prima", rutas)

        self.assertEqual(datos["values"]["smmlv"], "1423500")
        self.assertEqual(datos["origin"]["smmlv"], "oficial")
        self.assertIsNone(datos["company_set"])

    def test_dice_que_falta_para_poder_liquidar(self):
        self.client.force_authenticate(self.hr)
        faltantes = self.client.get(self.url_fecha()).data["missing"]
        self.assertIn("prestaciones.prima", faltantes)
        self.assertNotIn("smmlv", faltantes)

    # ── lo que se guarda ──

    def test_guarda_los_valores_propios_sin_tocar_lo_heredado(self):
        self.client.force_authenticate(self.hr)
        r = self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "1500000"}},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["saved"], ["smmlv"])

        datos = self.client.get(self.url_fecha()).data
        self.assertEqual(datos["values"]["smmlv"], "1500000")
        self.assertEqual(datos["origin"]["smmlv"], "empresa")
        self.assertEqual(datos["values"]["auxilio_transporte"], "200000")
        self.assertEqual(datos["origin"]["auxilio_transporte"], "oficial")

    def test_guardar_dos_veces_acumula_en_vez_de_reemplazar(self):
        """El formulario puede mandar solo lo que cambió."""
        self.client.force_authenticate(self.hr)
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "1500000"}},
            format="json",
        )
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"prestaciones.prima": "8.33"}},
            format="json",
        )
        valores = self.client.get(self.url_fecha()).data["values"]
        self.assertEqual(valores["smmlv"], "1500000")
        self.assertEqual(valores["prestaciones"]["prima"], "8.33")

    def test_un_valor_mal_escrito_no_se_guarda_y_se_explica(self):
        self.client.force_authenticate(self.hr)
        r = self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "un millón", "arl.clase_v": "696"}},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(r.data["code"], "invalid_values")
        self.assertIn("smmlv", r.data["errors"])
        self.assertIn("arl.clase_v", r.data["errors"])
        self.assertFalse(LegalParameterSet.objects.filter(company=self.company).exists())

    def test_cada_ano_es_un_juego_aparte(self):
        """Cambiar el salario mínimo de 2027 no mueve lo ya liquidado en 2026."""
        self.client.force_authenticate(self.hr)
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "1423500"}},
            format="json",
        )
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2027-01-01", "values": {"smmlv": "1623500"}},
            format="json",
        )
        self.assertEqual(self.client.get(self.url_fecha("2026-06-15")).data["values"]["smmlv"], "1423500")
        self.assertEqual(self.client.get(self.url_fecha("2027-06-15")).data["values"]["smmlv"], "1623500")

    def test_se_puede_volver_a_lo_oficial(self):
        self.client.force_authenticate(self.hr)
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "1500000"}},
            format="json",
        )
        r = self.client.delete(f"{self.url(RUTA)}?date=2026-06-15&path=smmlv")
        self.assertEqual(r.status_code, 200, r.data)

        datos = self.client.get(self.url_fecha()).data
        self.assertEqual(datos["values"]["smmlv"], "1423500")
        self.assertEqual(datos["origin"]["smmlv"], "oficial")

    def test_lo_que_cambia_una_empresa_no_le_llega_a_otra(self):
        self.client.force_authenticate(self.hr)
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "1500000"}},
            format="json",
        )

        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            vecino = self.make_user("hr-otra", RRHH, company=otra)
        self.client.force_authenticate(vecino)
        datos = self.client.get(f"{api(RUTA, 'otra')}?date=2026-06-15").data
        self.assertEqual(datos["values"]["smmlv"], "1423500")

    def test_el_cambio_queda_en_la_bitacora(self):
        from accounts.models import AuditLog

        self.client.force_authenticate(self.hr)
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01", "values": {"smmlv": "1500000"}},
            format="json",
        )
        registro = AuditLog.objects.get(action="parametros_legales")
        self.assertEqual(registro.user, self.hr)
        self.assertIn("smmlv", registro.detail)


class ParametrosDeEstadosUnidosTests(TenantAPITestCase):
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.hr = cls.make_user("hr", RRHH)

    def test_el_formulario_es_el_de_su_pais(self):
        self.client.force_authenticate(self.hr)
        datos = self.client.get(self.url(RUTA)).data
        rutas = {campo["path"] for campo in datos["schema"]}
        self.assertIn("overtime.weekly_threshold_hours", rutas)
        self.assertNotIn("smmlv", rutas)

    def test_lo_que_edita_aqui_cambia_su_nomina(self):
        """El umbral de horas extra propio manda sobre el de la norma."""
        import datetime as dt

        from payroll.models import REGIME_US_HOURLY, PayrollPeriod
        from payroll.regimes.usa import UsHourlyRegime

        self.client.force_authenticate(self.hr)
        self.client.put(
            self.url(RUTA),
            {"effective_from": "2026-01-01",
             "values": {"overtime.weekly_threshold_hours": "35", "overtime.multiplier": "1.5"}},
            format="json",
        )
        periodo = PayrollPeriod(
            company=self.company, start_date=dt.date(2026, 12, 7),
            end_date=dt.date(2026, 12, 13), regime=REGIME_US_HOURLY,
        )
        from legal.services import get_decimal, parameters_for

        valores = parameters_for("US", periodo.end_date, self.company)
        self.assertEqual(get_decimal(valores, "overtime.weekly_threshold_hours"), 35)
        self.assertEqual(UsHourlyRegime().code, REGIME_US_HOURLY)


class VigenciaAMitadDeAnioTests(TenantAPITestCase):
    """No todo cambia el 1 de enero: en Colombia la jornada y los recargos
    cambian en julio, y eso tiene que poder registrarse."""

    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.rrhh = cls.make_user("rrhh-vig", RRHH)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.rrhh)

    def guardar(self, desde, valores):
        return self.client.put(
            self.url(RUTA), {"effective_from": desde, "values": valores}, format="json"
        )

    def test_un_juego_nuevo_continua_el_anterior_en_vez_de_empezar_vacio(self):
        self.assertEqual(
            self.guardar("2026-01-01", {"smmlv": "1000000", "jornada_semanal_horas": "48"})
            .status_code,
            201,
        )
        # En julio solo cambia la jornada: el salario mínimo tiene que seguir ahí.
        self.assertEqual(
            self.guardar("2026-07-16", {"jornada_semanal_horas": "42"}).status_code, 201
        )

        julio = self.client.get(f"{self.url(RUTA)}?date=2026-08-01").data["values"]
        self.assertEqual(julio["jornada_semanal_horas"], "42")
        self.assertEqual(julio["smmlv"], "1000000")

        # Y lo de enero se queda como estaba: recalcular una quincena vieja da igual.
        enero = self.client.get(f"{self.url(RUTA)}?date=2026-03-01").data["values"]
        self.assertEqual(enero["jornada_semanal_horas"], "48")
