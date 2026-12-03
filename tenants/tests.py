from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.test import RequestFactory, TestCase

from accounts.roles import ADMINISTRADOR, SUPERVISOR, assign_role, roles_of, user_has_role
from projects.models import Project
from workers.models import Employee

from .context import current_company, tenant_context
from .models import Company, Membership
from .services import companies_for, is_member, role_in
from .testing import make_company


class CompanyModelTests(TestCase):
    def test_slug_se_deduce_del_nombre_y_los_valores_salen_del_pais(self):
        company = Company.objects.create(name="  Construcciones   Andinas  ", slug="", country="CO")
        self.assertEqual(company.name, "Construcciones Andinas")
        self.assertEqual(company.slug, "construcciones-andinas")
        self.assertEqual(company.currency, "COP")
        self.assertEqual(company.timezone, "America/Bogota")

    def test_empresa_de_estados_unidos_usa_dolares_y_hora_de_florida(self):
        company = Company.objects.create(name="AmbuGroup LLC", slug="", country="US")
        self.assertEqual((company.currency, company.timezone), ("USD", "America/New_York"))

    def test_el_slug_no_puede_chocar_con_una_ruta_del_sistema(self):
        with self.assertRaises(ValidationError) as ctx:
            Company.objects.create(name="Admin", slug="admin", country="CO")
        self.assertIn("slug", ctx.exception.message_dict)

    def test_dos_empresas_con_el_mismo_nombre_obtienen_slugs_distintos(self):
        primera = Company.objects.create(name="Obras SA", slug="", country="CO")
        segunda = Company.objects.create(name="Obras SA", slug="", country="US")
        self.assertEqual(primera.slug, "obras-sa")
        self.assertEqual(segunda.slug, "obras-sa-2")


class TenantManagerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.uno = make_company("uno", country="CO")
        cls.dos = make_company("dos", country="US")
        with tenant_context(cls.uno):
            cls.emp_uno = Employee.objects.create(full_name="Ana Uno")
        with tenant_context(cls.dos):
            cls.emp_dos = Employee.objects.create(full_name="Beto Dos")

    def test_con_empresa_activa_solo_se_ve_lo_suyo(self):
        with tenant_context(self.uno):
            self.assertEqual(list(Employee.objects.all()), [self.emp_uno])
        with tenant_context(self.dos):
            self.assertEqual(list(Employee.objects.all()), [self.emp_dos])

    def test_sin_empresa_activa_se_ve_todo(self):
        """La consola, las migraciones y los comandos trabajan entre empresas."""
        self.assertIsNone(current_company())
        self.assertEqual(Employee.objects.count(), 2)

    def test_all_tenants_se_salta_el_filtro_de_forma_explicita(self):
        with tenant_context(self.uno):
            self.assertEqual(Employee.objects.count(), 1)
            self.assertEqual(Employee.objects.all_tenants().count(), 2)

    def test_el_objeto_nace_en_la_empresa_activa(self):
        with tenant_context(self.dos):
            nuevo = Employee.objects.create(full_name="Carla Dos")
        self.assertEqual(nuevo.company_id, self.dos.pk)

    def test_sin_empresa_ni_contexto_no_se_puede_guardar(self):
        with self.assertRaises(ValidationError) as ctx:
            Employee.objects.create(full_name="Sin Empresa")
        self.assertIn("company", ctx.exception.message_dict)

    def test_los_hijos_heredan_la_empresa_de_su_padre(self):
        with tenant_context(self.uno):
            project = Project.objects.create(name="Torre")
        self.assertEqual(project.company_id, self.uno.pk)


class MembershipTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth import get_user_model

        cls.uno = make_company("uno", country="CO")
        cls.dos = make_company("dos", country="US")
        cls.user = get_user_model().objects.create_user("jorge", password="x")
        assign_role(cls.user, ADMINISTRADOR, company=cls.uno)
        assign_role(cls.user, SUPERVISOR, company=cls.dos)

    def test_el_rol_depende_de_la_empresa(self):
        self.assertEqual(role_in(self.user, self.uno), ADMINISTRADOR)
        self.assertEqual(role_in(self.user, self.dos), SUPERVISOR)

    def test_user_has_role_usa_la_empresa_activa(self):
        with tenant_context(self.uno):
            self.assertTrue(user_has_role(self.user, ADMINISTRADOR))
            self.assertFalse(user_has_role(self.user, SUPERVISOR))
        with tenant_context(self.dos):
            self.assertTrue(user_has_role(self.user, SUPERVISOR))
            self.assertFalse(user_has_role(self.user, ADMINISTRADOR))

    def test_sin_empresa_activa_no_hay_rol(self):
        self.assertFalse(user_has_role(self.user, ADMINISTRADOR))
        self.assertEqual(roles_of(self.user), [])

    def test_un_usuario_tiene_un_solo_rol_por_empresa(self):
        assign_role(self.user, SUPERVISOR, company=self.uno)
        self.assertEqual(Membership.objects.filter(user=self.user, company=self.uno).count(), 1)
        self.assertEqual(role_in(self.user, self.uno), SUPERVISOR)

    def test_membresia_suspendida_deja_de_dar_acceso(self):
        Membership.objects.filter(user=self.user, company=self.uno).update(active=False)
        self.assertFalse(is_member(self.user, self.uno))
        self.assertNotIn(self.uno, companies_for(self.user))
        self.assertIn(self.dos, companies_for(self.user))

    def test_companies_for_lista_las_empresas_del_usuario(self):
        self.assertCountEqual(companies_for(self.user), [self.uno, self.dos])

    def test_el_super_admin_pertenece_a_todas(self):
        from django.contrib.auth import get_user_model

        root = get_user_model().objects.create_superuser("root", password="x")
        self.assertTrue(is_member(root, self.uno))
        self.assertTrue(is_member(root, self.dos))
        self.assertCountEqual(companies_for(root), [self.uno, self.dos])

    def test_una_empresa_inactiva_no_se_ofrece(self):
        self.uno.active = False
        self.uno.save()
        self.assertEqual(list(companies_for(self.user)), [self.dos])


class TenantMiddlewareTests(TestCase):
    """El slug de la URL es lo único que decide la empresa de la petición.

    Sin contexto de prueba activo, para poder comprobar que el middleware deja
    el hilo tal y como lo encontró.
    """

    @classmethod
    def setUpTestData(cls):
        cls.beta = make_company("beta", country="CO")

    def test_una_peticion_sin_empresa_no_deja_empresa_activa(self):
        self.client.get("/api/health/")
        self.assertIsNone(current_company())

    def test_la_empresa_se_limpia_al_terminar_la_peticion(self):
        self.assertEqual(self.client.get("/api/t/beta/employees/").status_code, 401)
        self.assertIsNone(current_company())

    def test_un_slug_desconocido_corta_antes_de_la_vista(self):
        self.assertEqual(self.client.get("/api/t/fantasma/employees/").status_code, 404)

    def test_una_empresa_desactivada_responde_como_inexistente(self):
        self.beta.active = False
        self.beta.save()
        self.assertEqual(self.client.get("/api/t/beta/employees/").status_code, 404)

    def test_activa_la_zona_horaria_de_la_empresa(self):
        """El middleware deja la zona de la empresa activa mientras dura la petición.

        De esto depende a qué día pertenece una marcación: sin ello, una entrada
        nocturna en Bogotá se guardaria con la fecha del dia siguiente.
        """
        from django.utils import timezone

        from .middleware import TenantMiddleware

        vista = make_company("usa-tz", country="US")
        observado = {}

        def recoge(request):
            observado["zona"] = timezone.get_current_timezone_name()
            observado["empresa"] = request.company.slug
            return HttpResponse()

        middleware = TenantMiddleware(recoge)
        middleware(RequestFactory().get(f"/api/t/{self.beta.slug}/employees/"))
        self.assertEqual(observado, {"zona": "America/Bogota", "empresa": "beta"})

        middleware(RequestFactory().get(f"/api/t/{vista.slug}/employees/"))
        self.assertEqual(observado, {"zona": "America/New_York", "empresa": "usa-tz"})

        # Al terminar no queda ninguna zona activa pegada al hilo.
        self.assertEqual(timezone.get_current_timezone_name(), settings.TIME_ZONE)
