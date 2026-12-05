"""Los dos recorridos completos, de principio a fin y por la API de verdad.

No prueban una pieza: prueban que las piezas encajan. Desde que el Super Admin
crea la empresa hasta que el gasto de la nómina aparece en Finanzas, pasando por
el alta del primer Administrador, su contraseña temporal, los parámetros
legales, la asistencia, la liquidación y el cierre.

Si uno de estos dos se rompe, la aplicación no sirve aunque todo lo demás esté
en verde.
"""
import datetime as dt
import json
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from attendance.models import Attendance
from billing.models import Subscription
from tenants.context import tenant_context
from tenants.models import Company
from workers.models import Employee

LUNES = dt.date(2026, 12, 7)  # semana del 7 al 13 de diciembre de 2026
QUINCENA = ("2026-12-01", "2026-12-15")
CLAVE = "Prueba.Recorrido-2026"

LEGAL_US = {
    "overtime": {"weekly_threshold_hours": "40", "multiplier": "1.5"},
    "minimum_wage": {"federal": "7.25", "by_state": {"FL": "15.00"}, "default_state": "FL"},
}
LEGAL_CO = {
    "smmlv": "1000000",
    "auxilio_transporte": "150000",
    "jornada_semanal_horas": "48",
    "jornada_diaria_horas": "8",
    "hora_nocturna_desde": "19:00",
    "hora_nocturna_hasta": "06:00",
    # La extra en festivo no se carga: se compone del dominical y de la extra.
    "recargos": {
        "nocturno": "35", "dominical_festivo": "75",
        "extra_diurna": "25", "extra_nocturna": "75",
    },
    "seguridad_social": {
        "salud": {"empleado": "4", "empleador": "8.5"},
        "pension": {"empleado": "4", "empleador": "12"},
    },
    "arl": {"clase_v": "6.96"},
    "parafiscales": {"sena": "2", "icbf": "3", "caja_compensacion": "4"},
    "prestaciones": {
        "prima": "8.3333", "cesantias": "8.3333",
        "intereses_cesantias": "12", "vacaciones": "4.17",
    },
    "topes": {"ibc_minimo_smmlv": "1", "ibc_maximo_smmlv": "25"},
}


def aplanar(valores: dict, prefijo: str = "") -> dict:
    """De diccionario anidado a rutas con punto, que es como las manda el formulario."""
    plano = {}
    for clave, valor in valores.items():
        ruta = f"{prefijo}{clave}"
        if isinstance(valor, dict):
            plano.update(aplanar(valor, f"{ruta}."))
        else:
            plano[ruta] = valor
    return plano


class RecorridoBase(TestCase):
    """Un cliente por actor. Nadie hereda la sesión de nadie."""

    def setUp(self):
        super().setUp()
        # El login tiene límite de peticiones y la caché se comparte entre
        # pruebas: sin esto, el tercer recorrido del día se quedaría sin cupo.
        cache.clear()
        self.root = self._superusuario()
        self.admin_api = APIClient()

    @staticmethod
    def _superusuario():
        from django.contrib.auth import get_user_model

        usuario = get_user_model().objects.create_user("root", password=CLAVE)
        usuario.is_staff = usuario.is_superuser = True
        usuario.save()
        return usuario

    def entrar(self, cliente: APIClient, username: str, password: str) -> str:
        respuesta = cliente.post(
            "/api/auth/login/", {"username": username, "password": password}, format="json"
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        token = respuesta.data["access"]
        cliente.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return token

    # ── pasos que comparten los dos recorridos ──

    def crear_plan(self, cliente, **datos) -> dict:
        respuesta = cliente.post("/api/admin/plans/", datos, format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        return respuesta.data

    def crear_empresa(self, cliente, **datos) -> dict:
        respuesta = cliente.post("/api/admin/companies/", datos, format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        return respuesta.data

    def contratar(self, cliente, slug, plan_code, desde, hasta, **extra) -> dict:
        respuesta = cliente.post(
            f"/api/admin/companies/{slug}/activate/",
            {"plan": plan_code, "start_date": desde, "end_date": hasta, **extra},
            format="json",
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        return respuesta.data

    def alta_de_usuario(self, cliente, slug, username, role) -> str:
        """Crea el usuario y devuelve su contraseña temporal."""
        respuesta = cliente.post(
            f"/api/t/{slug}/users/", {"username": username, "role": role}, format="json"
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertTrue(respuesta.data["temp_password"])
        return respuesta.data["temp_password"]

    def primer_ingreso(self, cliente, slug, username, temporal) -> None:
        """Entra con la contraseña temporal y la cambia, que es lo que exige el alta."""
        self.entrar(cliente, username, temporal)
        yo = cliente.get("/api/auth/me/")
        self.assertTrue(yo.data["must_change_password"], yo.data)

        cambio = cliente.post(
            "/api/auth/change-password/",
            {"current_password": temporal, "new_password": CLAVE},
            format="json",
        )
        self.assertEqual(cambio.status_code, 200, cambio.data)
        self.entrar(cliente, username, CLAVE)

    def cargar_parametros(self, cliente, slug, valores) -> None:
        respuesta = cliente.put(
            f"/api/t/{slug}/legal/parameters/",
            {"effective_from": "2026-01-01", "name": "Recorrido", "values": aplanar(valores)},
            format="json",
        )
        self.assertIn(respuesta.status_code, (200, 201), respuesta.data)

    @staticmethod
    def marcar(company, proyecto_id, empleado_id, dias, hora, duracion):
        """Jornadas de la semana. Se escriben directamente porque la marcación
        real es el escaneo del QR, que tiene sus propias pruebas."""
        with tenant_context(company):
            zona = timezone.get_default_timezone()
            with timezone.override(company.timezone):
                zona = timezone.get_current_timezone()
            for dia in dias:
                entrada = dt.datetime.combine(dia, dt.time(hora), tzinfo=zona)
                Attendance.objects.create(
                    project_id=proyecto_id, employee_id=empleado_id, date=dia,
                    check_in=entrada, check_out=entrada + dt.timedelta(hours=duracion),
                    in_zone=True,
                )

    def liquidar(self, cliente, slug, inicio, fin, regime, **extra) -> dict:
        creado = cliente.post(
            f"/api/t/{slug}/payroll/periods/",
            {"start_date": inicio, "end_date": fin, "regime": regime, **extra},
            format="json",
        )
        self.assertEqual(creado.status_code, 201, creado.data)
        calculado = cliente.post(f"/api/t/{slug}/payroll/periods/{creado.data['id']}/recalculate/")
        self.assertEqual(calculado.status_code, 200, calculado.data)
        return calculado.data

    @staticmethod
    def partidas(linea) -> dict:
        return {c["code"]: c for c in linea["concepts"]}


class RecorridoEstadosUnidosTests(RecorridoBase):
    """AmbuGroup LLC: de la empresa vacía a la nómina cerrada, con horas extra FLSA."""

    def test_de_crear_la_empresa_a_pagar_la_nomina(self):
        raiz = APIClient()
        self.entrar(raiz, "root", CLAVE)

        # 1. El Super Admin arma el plan y la empresa.
        plan = self.crear_plan(
            raiz, code="us-pro", name="United States Pro", country="US",
            max_projects=2, max_payrolls_per_month=2, max_admins=2,
            allowed_regimes=["informal", "us_hourly"],
        )
        empresa = self.crear_empresa(
            raiz, name="AmbuGroup LLC", slug="ambugroup", country="US"
        )
        # El país decide la moneda, la zona horaria y el idioma.
        self.assertEqual(empresa["currency"], "USD")
        self.assertEqual(empresa["timezone"], "America/New_York")
        self.assertEqual(empresa["language"], "en")

        self.contratar(raiz, "ambugroup", plan["code"], "2026-12-01", "2027-03-15")

        # 2. Primer Administrador: se crea con contraseña temporal y la cambia.
        temporal = self.alta_de_usuario(raiz, "ambugroup", "us.admin", "Administrador")
        self.primer_ingreso(self.admin_api, "ambugroup", "us.admin", temporal)

        # 3. Los parámetros legales del país los carga la empresa.
        self.cargar_parametros(self.admin_api, "ambugroup", LEGAL_US)

        # 4. Obra y trabajador.
        obra = self.admin_api.post(
            "/api/t/ambugroup/projects/",
            {"name": "Montego Bay Residences", "contract_value": "480000"}, format="json",
        )
        self.assertEqual(obra.status_code, 201, obra.data)
        trabajador = self.admin_api.post(
            "/api/t/ambugroup/employees/",
            {"full_name": "Maria Lopez", "document_id": "US-002", "initial_rate": "20"},
            format="json",
        )
        self.assertEqual(trabajador.status_code, 201, trabajador.data)
        asignado = self.admin_api.patch(
            f"/api/t/ambugroup/projects/{obra.data['id']}/",
            {"employees": [trabajador.data["id"]]}, format="json",
        )
        self.assertEqual(asignado.status_code, 200, asignado.data)

        # 5. Cinco jornadas de diez horas: con la hora de almuerzo son 45 pagadas.
        company = Company.objects.get(slug="ambugroup")
        self.marcar(
            company, obra.data["id"], trabajador.data["id"],
            [LUNES + dt.timedelta(days=i) for i in range(5)], 7, 10,
        )

        # 6. Nómina por hora: 40 ordinarias y 5 extra a 1.5×.
        detalle = self.liquidar(
            self.admin_api, "ambugroup", "2026-12-07", "2026-12-13", "us_hourly"
        )
        linea = detalle["lines"][0]
        partidas = self.partidas(linea)
        self.assertEqual(partidas["regular_hours"]["quantity"], "40.0000")
        self.assertEqual(partidas["overtime_hours"]["quantity"], "5.0000")
        self.assertEqual(partidas["overtime_hours"]["amount"], "150.00")
        self.assertEqual(linea["total"], "950.00")

        # 7. Al cerrar, el costo llega a Finanzas como gasto de la obra.
        cerrado = self.admin_api.post(
            f"/api/t/ambugroup/payroll/periods/{detalle['id']}/close/"
        )
        self.assertEqual(cerrado.status_code, 200, cerrado.data)
        self.assertEqual(cerrado.data["status"], "CLOSED")

        gastos = self.admin_api.get("/api/t/ambugroup/finance/expenses/?category=payroll")
        self.assertEqual(gastos.data["count"], 1, gastos.data)
        self.assertEqual(gastos.data["results"][0]["amount"], "950.00")

        # 8. El desprendible se puede descargar.
        reporte = self.admin_api.get(f"/api/t/ambugroup/reports/payroll/{detalle['id']}/xlsx/")
        self.assertEqual(reporte.status_code, 200)

        # 9. El tope del plan se aplica en el servidor.
        self.admin_api.post(
            "/api/t/ambugroup/projects/", {"name": "Doral Warehouse"}, format="json"
        )
        tercera = self.admin_api.post(
            "/api/t/ambugroup/projects/", {"name": "Hialeah Remodel"}, format="json"
        )
        self.assertEqual(tercera.status_code, 409, tercera.data)
        self.assertEqual(tercera.data["code"], "plan_limit")


class RecorridoColombiaTests(RecorridoBase):
    """Construcciones Andinas: nómina legal, prestaciones y bloqueo por vencimiento."""

    def test_de_crear_la_empresa_a_la_prima_y_al_bloqueo(self):
        raiz = APIClient()
        self.entrar(raiz, "root", CLAVE)

        plan = self.crear_plan(
            raiz, code="co-empresarial", name="Colombia Empresarial", country="CO",
            max_projects=10, max_payrolls_per_month=1, max_admins=2, max_hr_users=2,
            allowed_regimes=["informal", "co_formal", "co_prima"],
        )
        empresa = self.crear_empresa(
            raiz, name="Construcciones Andinas S.A.S.", slug="construandinas", country="CO"
        )
        self.assertEqual(empresa["currency"], "COP")
        self.assertEqual(empresa["timezone"], "America/Bogota")

        self.contratar(
            raiz, "construandinas", plan["code"], "2026-12-01", "2026-12-31", grace_days=3
        )

        temporal = self.alta_de_usuario(raiz, "construandinas", "co.admin", "Administrador")
        self.primer_ingreso(self.admin_api, "construandinas", "co.admin", temporal)

        # Recursos Humanos es quien mantiene las cifras del año.
        rrhh = APIClient()
        temporal_rrhh = self.alta_de_usuario(self.admin_api, "construandinas", "co.rrhh", "RRHH")
        self.primer_ingreso(rrhh, "construandinas", "co.rrhh", temporal_rrhh)
        self.cargar_parametros(rrhh, "construandinas", LEGAL_CO)

        obra = self.admin_api.post(
            "/api/t/construandinas/projects/",
            {"name": "Torre Chapinero", "contract_value": "2400000000"}, format="json",
        )
        self.assertEqual(obra.status_code, 201, obra.data)
        trabajador = self.admin_api.post(
            "/api/t/construandinas/employees/",
            {
                "full_name": "Carlos Mejia", "document_id": "CO-001", "pay_type": "monthly",
                "monthly_salary": "1200000", "contract_type": "indefinido",
                "arl_risk_class": "v", "eps": "Sura", "hire_date": "2026-01-15",
            },
            format="json",
        )
        self.assertEqual(trabajador.status_code, 201, trabajador.data)
        self.admin_api.patch(
            f"/api/t/construandinas/projects/{obra.data['id']}/",
            {"employees": [trabajador.data["id"]]}, format="json",
        )

        # Recursos Humanos registra una incapacidad de tres días.
        novedad = rrhh.post(
            "/api/t/construandinas/payroll/novelties/",
            {
                "employee": trabajador.data["id"], "kind": "incapacidad_general",
                "start_date": "2026-12-02", "end_date": "2026-12-04",
            },
            format="json",
        )
        self.assertEqual(novedad.status_code, 201, novedad.data)
        self.assertEqual(novedad.data["days"], 3)

        # Nómina formal de la primera quincena.
        detalle = self.liquidar(self.admin_api, "construandinas", *QUINCENA, "co_formal")
        linea = detalle["lines"][0]
        partidas = self.partidas(linea)
        # 12 días de salario (40.000 al día) y 3 de incapacidad al 66,67 %.
        self.assertEqual(partidas["salario_basico"]["quantity"], "12.0000")
        self.assertEqual(partidas["salario_basico"]["amount"], "480000.00")
        self.assertEqual(partidas["incapacidad"]["quantity"], "3.0000")
        self.assertIn("auxilio_transporte", partidas)
        self.assertIn("salud_empleado", partidas)
        self.assertIn("prov_prima", partidas)
        # Lo que cuesta la persona es más que lo que se le paga.
        self.assertGreater(
            Decimal(linea["employer_cost"]), Decimal(linea["total"]), partidas
        )

        cerrado = self.admin_api.post(
            f"/api/t/construandinas/payroll/periods/{detalle['id']}/close/"
        )
        self.assertEqual(cerrado.status_code, 200, cerrado.data)
        gasto = self.admin_api.get("/api/t/construandinas/finance/expenses/?category=payroll")
        self.assertEqual(gasto.data["count"], 1)
        self.assertEqual(gasto.data["results"][0]["amount"], linea["employer_cost"])

        # La prima del semestre: no gasta el cupo de nóminas del mes…
        prima = self.liquidar(
            self.admin_api, "construandinas", "2026-07-01", "2026-12-31", "co_prima"
        )
        self.assertTrue(prima["is_benefit_settlement"])
        self.assertFalse(prima["charges_finance"])
        self.assertIn("prima_servicios", self.partidas(prima["lines"][0]))

        # …y al cerrarla no vuelve a cargar el costo a la obra.
        self.admin_api.post(f"/api/t/construandinas/payroll/periods/{prima['id']}/close/")
        self.assertEqual(
            self.admin_api.get(
                "/api/t/construandinas/finance/expenses/?category=payroll"
            ).data["count"],
            1,
        )

        # Vencida la suscripción y pasada la gracia, la empresa queda bloqueada.
        suscripcion = Subscription.objects.get(company__slug="construandinas")
        suscripcion.start_date = timezone.localdate() - dt.timedelta(days=40)
        suscripcion.end_date = timezone.localdate() - dt.timedelta(days=10)
        suscripcion.save(update_fields=["start_date", "end_date"])

        bloqueado = self.admin_api.get("/api/t/construandinas/employees/")
        # Lo devuelve el middleware, antes de DRF: es una respuesta JSON pelada.
        self.assertEqual(bloqueado.status_code, 402, bloqueado.content)
        self.assertEqual(json.loads(bloqueado.content)["code"], "subscription_expired")
        # «Mi plan» sigue abierto: es lo único que explica el bloqueo.
        self.assertEqual(
            self.admin_api.get("/api/t/construandinas/billing/status/").status_code, 200
        )

        # El Super Admin renueva y la empresa vuelve, con sus datos intactos.
        renovado = raiz.post(
            "/api/admin/companies/construandinas/renew/",
            {"until": (timezone.localdate() + dt.timedelta(days=30)).isoformat()},
            format="json",
        )
        self.assertEqual(renovado.status_code, 200, renovado.data)
        vuelta = self.admin_api.get("/api/t/construandinas/employees/")
        self.assertEqual(vuelta.status_code, 200)
        self.assertEqual(vuelta.data["count"], 1)

        with tenant_context(Company.objects.get(slug="construandinas")):
            self.assertEqual(Employee.objects.count(), 1)
