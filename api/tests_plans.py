"""Los planes públicos: lo único que ve alguien que todavía no es cliente.

Dos cosas se vigilan aquí. Que **se pueda ver sin sesión**, porque quien lo
mira aún no tiene usuario; y que **no se escape nada que no toque**: ni
precios, ni cuántas empresas hay, ni quién está suscrito.
"""
import json

from django.test import TestCase

from billing.models import Plan, PlanPrice


class PlanesPublicosTests(TestCase):
    url = "/api/plans/"

    @classmethod
    def setUpTestData(cls):
        cls.co = Plan.objects.create(
            code="co-basico", name="Colombia Básico", country="CO",
            description="Para una constructora pequeña que empieza.",
            max_projects=3, max_supervisors=3, max_admins=1, max_hr_users=1,
            max_employees_total=75, max_employees_per_project=25,
            max_payrolls_per_month=1, allowed_regimes=["informal"],
            features={"finance": True, "reports_pdf": True}, sort_order=10,
        )
        cls.co_grande = Plan.objects.create(
            code="co-corporativo", name="Colombia Corporativo", country="CO",
            description="Sin tope de obras ni de personal.",
            max_projects=None, max_supervisors=None, max_admins=5, max_hr_users=5,
            max_employees_total=None, max_employees_per_project=None,
            max_payrolls_per_month=4, allowed_regimes=["informal", "co_formal"],
            features={"finance": True, "reports_pdf": True, "api": True}, sort_order=30,
        )
        cls.us = Plan.objects.create(
            code="us-basic", name="United States Basic", country="US",
            description="Small crew, one jobsite at a time.",
            max_projects=3, max_supervisors=3, max_admins=1, max_hr_users=1,
            max_employees_total=75, max_employees_per_project=25,
            max_payrolls_per_month=1, allowed_regimes=["informal", "us_hourly"],
            features={"finance": True, "reports_pdf": True}, sort_order=40,
        )
        # El básico tiene tarifa de lista; el corporativo, a propósito, no.
        PlanPrice.objects.create(
            plan=cls.co, currency="COP", interval="monthly", amount="139000.00"
        )
        PlanPrice.objects.create(
            plan=cls.co, currency="COP", interval="yearly", amount="1390000.00"
        )
        # Un precio en otra moneda no es el de este país: no se publica.
        PlanPrice.objects.create(
            plan=cls.co, currency="USD", interval="monthly", amount="45.00"
        )

    def plan(self, code: str) -> dict:
        for grupo in self.get()["countries"]:
            for plan in grupo["plans"]:
                if plan["code"] == code:
                    return plan
        raise AssertionError(f"No salió el plan {code}")

    def get(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200, respuesta.content[:200])
        return respuesta.json()

    # ── quién lo ve ──

    def test_se_ve_sin_sesión(self):
        """Quien lo mira todavía no tiene usuario: ese es el motivo de mirarlo."""
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_no_hace_falta_empresa_en_la_dirección(self):
        """Va bajo `/api/plans/`, fuera de `/api/t/<empresa>/`: no hay empresa."""
        self.assertNotIn("/t/", self.url)

    # ── qué no puede salir ──

    def test_publica_la_tarifa_de_lista_en_la_moneda_del_país(self):
        """Quien mira decide si le sirve antes de escribirnos, y para eso
        necesita el precio. El anual son diez meses: dos de regalo."""
        plan = self.plan("co-basico")
        self.assertEqual(
            plan["price"],
            {
                "currency": "COP",
                "monthly": "139000.00",
                "yearly": "1390000.00",
                "yearly_saving": "278000.00",
                "yearly_months_free": 2,
            },
        )

    def test_un_plan_sin_tarifa_cargada_no_inventa_una(self):
        self.assertIsNone(self.plan("co-corporativo")["price"])

    def test_no_sale_el_precio_de_otra_moneda(self):
        """El plan colombiano se cotiza en pesos aunque tenga una línea en dólares."""
        crudo = json.dumps(self.get())
        self.assertNotIn("45.00", crudo)

    def test_no_dice_quién_está_suscrito(self):
        crudo = json.dumps(self.get())
        for palabra in ("subscription", "company", "empresa"):
            self.assertNotIn(palabra, crudo)

    def test_un_plan_apagado_no_sale(self):
        self.us.active = False
        self.us.save()
        paises = [g["country"] for g in self.get()["countries"]]
        self.assertNotIn("US", paises)

    # ── qué sí dice ──

    def test_viene_agrupado_por_país_con_su_moneda(self):
        """El país es lo primero que decide si un plan sirve: cambia la moneda
        y la forma de liquidar la nómina."""
        grupos = {g["country"]: g for g in self.get()["countries"]}
        self.assertEqual(grupos["CO"]["country_name"], "Colombia")
        self.assertEqual(grupos["CO"]["currency"], "COP")
        self.assertEqual(grupos["US"]["country_name"], "Estados Unidos")
        self.assertEqual(grupos["US"]["currency"], "USD")

    def test_los_planes_salen_en_su_orden(self):
        co = next(g for g in self.get()["countries"] if g["country"] == "CO")
        self.assertEqual([p["code"] for p in co["plans"]], ["co-basico", "co-corporativo"])

    def test_los_regímenes_salen_con_nombre_y_no_con_código(self):
        """«co_formal» no le dice nada a quien está decidiendo si contratar."""
        co = next(g for g in self.get()["countries"] if g["country"] == "CO")
        grande = next(p for p in co["plans"] if p["code"] == "co-corporativo")
        self.assertIn("Colombia nómina legal", grande["regimes"])
        self.assertNotIn("co_formal", grande["regimes"])

    def test_sin_tope_se_lee_sin_tope(self):
        """Un hueco vacío se lee como «cero», que es lo contrario de lo que es."""
        co = next(g for g in self.get()["countries"] if g["country"] == "CO")
        grande = next(p for p in co["plans"] if p["code"] == "co-corporativo")
        topes = {l["label"]: l["value"] for l in grande["limits"]}
        self.assertEqual(topes["Obras a la vez"], "Sin tope")
        self.assertEqual(topes["Trabajadores"], "Sin tope")

    def test_los_números_grandes_llevan_separador(self):
        co = next(g for g in self.get()["countries"] if g["country"] == "CO")
        basico = next(p for p in co["plans"] if p["code"] == "co-basico")
        topes = {l["label"]: l["value"] for l in basico["limits"]}
        self.assertEqual(topes["Trabajadores"], "75")

    def test_las_funciones_salen_con_nombre(self):
        co = next(g for g in self.get()["countries"] if g["country"] == "CO")
        grande = next(p for p in co["plans"] if p["code"] == "co-corporativo")
        self.assertIn("Acceso por API", grande["functions"])
        basico = next(p for p in co["plans"] if p["code"] == "co-basico")
        self.assertNotIn("Acceso por API", basico["functions"])
