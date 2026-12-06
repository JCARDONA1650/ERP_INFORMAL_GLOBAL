"""Crea las dos empresas de demostración de `documentos/USUARIOS_DEMO.md`.

Una de Estados Unidos y una de Colombia, con sus usuarios, obras, trabajadores,
asistencia y nóminas, para poder ver funcionando la multiempresa, los planes,
el vencimiento y los dos regímenes de nómina sin teclear nada.

    python manage.py seed_demo

Es idempotente: se puede volver a correr y actualiza en vez de duplicar.

**Solo para desarrollo.** Las contraseñas están en el repositorio, así que el
comando se niega a ejecutarse con `DJANGO_DEBUG=0`. Las cifras legales que
carga para Colombia son de demostración —el decreto del año lo carga el área de
nómina desde la aplicación— y están marcadas como tales.
"""
import datetime as dt
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from attendance.models import Attendance
from billing.models import Plan
from billing.services import activate, current_subscription
from legal.models import LegalParameterSet
from payroll.models import (
    REGIME_CO_FORMAL,
    REGIME_CO_PRIMA,
    REGIME_INFORMAL,
    REGIME_US_HOURLY,
    PayrollPeriod,
)
from payroll.novelties import INCAPACIDAD_GENERAL, PayrollNovelty
from payroll.services import close_period, recalculate_period
from purchases.models import (
    KIND_EQUIPMENT,
    KIND_MATERIAL,
    KIND_PPE,
    KIND_TOOL,
    Purchase,
    PurchaseCategory,
    PurchaseLine,
    Supplier,
)
from purchases.assets import (
    ACQ_CREDIT,
    ACQ_RENTAL,
    EVENT_HOURMETER,
    EVENT_INSTALMENT,
    EVENT_MAINTENANCE,
    EVENT_SOAT,
    EVENT_TAX_FILING,
    Asset,
    AssetEvent,
)
from purchases.ppe import PpeDelivery
from purchases.services import asset_from_purchase, register_event, save_purchase
from projects.models import Project, ProjectSite
from tenants.context import tenant_context
from tenants.models import ROLE_ADMINISTRADOR, ROLE_RRHH, ROLE_SUPERVISOR, Company
from tenants.services import set_role
from workers.models import (
    CONTRACT_APRENDIZ,
    CONTRACT_INDEFINIDO,
    CONTRACT_OBRA,
    PAY_DAILY,
    PAY_HOURLY,
    PAY_MONTHLY,
    Employee,
    RateHistory,
)

User = get_user_model()

SUPERADMIN = ("superadmin", "SuperAdmin.Demo-2026", "superadmin@informalerp.test")

# Salario mínimo de demostración. Es el del decreto de 2025: sirve para que las
# cifras de la demo sean verosímiles, no para liquidar. El del año lo carga el
# área de nómina en «Parámetros legales».
# Cifras de 2026. El salario mínimo se fijó con el Decreto 1469 de 2025, el
# Consejo de Estado lo suspendió, el Decreto 0159 de 2026 lo sostuvo de forma
# transitoria y en julio se levantó la suspensión; la nulidad sigue en
# trámite. Es decir: **hay que confirmarlas con el contador antes de
# liquidar de verdad**, y por eso el conjunto se llama «de demostración».
SMMLV = Decimal("1750905")
AUXILIO = Decimal("249095")

DICIEMBRE = dt.date(2026, 12, 1)
QUINCENA = (dt.date(2026, 12, 1), dt.date(2026, 12, 15))
SEMANA_FLSA = (dt.date(2026, 12, 7), dt.date(2026, 12, 13))
NOVIEMBRE = (dt.date(2026, 11, 1), dt.date(2026, 11, 30))
SEMESTRE_2 = (dt.date(2026, 7, 1), dt.date(2026, 12, 31))


# ───────────────── Estados Unidos ─────────────────

AMBU = {
    "name": "AmbuGroup LLC", "slug": "ambugroup", "country": "US", "language": "en",
    "tax_id": "00-0000000", "address": "Miami, FL",
    "contact_email": "office@ambugroup.test",
}
AMBU_USUARIOS = [
    ("us.admin", ROLE_ADMINISTRADOR, None, "Emily Carter"),
    ("us.hr", ROLE_RRHH, None, "Brian Walsh"),
    ("us.sup1", ROLE_SUPERVISOR, "montego-bay-residences", "Oscar Medina"),
    ("us.sup2", ROLE_SUPERVISOR, "doral-warehouse", "Nancy Pratt"),
]
AMBU_CLAVE = "Ambu.Demo-2026"
AMBU_OBRAS = [
    ("Montego Bay Residences", "montego-bay-residences", "480000",
     "25.7617", "-80.1918", 150, "Miami, FL"),
    ("Doral Warehouse", "doral-warehouse", "310000",
     "25.8195", "-80.3553", 200, "Doral, FL"),
    ("Hialeah Remodel", "hialeah-remodel", "95000",
     "25.8576", "-80.2781", 120, "Hialeah, FL"),
]
# código, nombre, tarifa/hora, obra
AMBU_TRABAJADORES = [
    ("US-001", "John Carter", "26.00", 0),
    ("US-002", "Maria Lopez", "24.00", 0),
    ("US-003", "David Brooks", "22.00", 0),
    ("US-004", "Samuel Pierce", "20.00", 0),   # cambio de tarifa a mitad de quincena
    ("US-005", "Anthony Ruiz", "19.00", 1),
    ("US-006", "Peter Navarro", "18.00", 1),
    ("US-007", "Luis Ferrer", "21.00", 1),
    ("US-008", "Kevin Doyle", "18.50", 2),
]
AMBU_POR_DIA = [
    ("US-101", "Robert Keane", "220.00", 0),
    ("US-102", "Thomas Hale", "220.00", 1),
]


# ───────────────── Colombia ─────────────────

ANDINAS = {
    "name": "Construcciones Andinas S.A.S.", "slug": "construandinas", "country": "CO",
    "language": "es", "tax_id": "900.000.000-0", "address": "Bogotá D.C.",
    "contact_email": "contacto@construandinas.test",
}
ANDINAS_USUARIOS = [
    ("co.admin", ROLE_ADMINISTRADOR, None, "Juliana Ríos"),
    ("co.rrhh", ROLE_RRHH, None, "Felipe Ochoa"),
    ("co.sup1", ROLE_SUPERVISOR, "torre-chapinero", "Gustavo Peña"),
    ("co.sup2", ROLE_SUPERVISOR, "via-soacha-tramo-2", "Marcela Duque"),
]
ANDINAS_CLAVE = "Andinas.Demo-2026"
ANDINAS_OBRAS = [
    ("Torre Chapinero", "torre-chapinero", "2400000000",
     "4.6486", "-74.0628", 150, "Bogotá D.C."),
    ("Vía Soacha Tramo 2", "via-soacha-tramo-2", "1150000000",
     "4.5794", "-74.2168", 300, "Soacha, Cundinamarca"),
    ("Remodelación Kennedy", "remodelacion-kennedy", "180000000",
     "4.6280", "-74.1500", 120, "Bogotá D.C."),
]
# código, nombre, salario (en SMMLV), contrato, obra, qué prueba
ANDINAS_MENSUALES = [
    ("CO-001", "Carlos Mejía", 1, CONTRACT_INDEFINIDO, 0, "auxilio y aportes completos"),
    ("CO-002", "Diana Restrepo", Decimal("2.5"), CONTRACT_INDEFINIDO, 0, "sin auxilio: supera 2 SMMLV"),
    ("CO-003", "Jorge Patiño", Decimal("1.2"), CONTRACT_OBRA, 1, "liquidación al terminar la obra"),
    ("CO-004", "Marta Quintero", 1, CONTRACT_INDEFINIDO, 0, "recargos nocturnos y extras"),
    ("CO-005", "Hernán Lozano", 1, CONTRACT_INDEFINIDO, 1, "tres días de incapacidad general"),
    ("CO-006", "Paula Guzmán", 5, CONTRACT_INDEFINIDO, 0, "Fondo de Solidaridad Pensional"),
    ("CO-007", "Ricardo Salas", 14, CONTRACT_INDEFINIDO, 0, "salario integral"),
    ("CO-008", "Laura Bernal", 1, CONTRACT_APRENDIZ, 2, "contrato de aprendizaje"),
]
# código, nombre, tarifa/hora, obra  → se liquidan en régimen informal
ANDINAS_POR_HORA = [
    ("CO-009", "Andrés Vela", "9500", 1),
    ("CO-010", "Sofía Cárdenas", "9000", 1),
    ("CO-011", "Mauricio Peña", "10500", 2),
    ("CO-012", "Elena Rojas", "8800", 2),
]
EPS, AFP, CCF = "Sura", "Porvenir", "Compensar"

# Lo que compra una constructora: material, dotación, herramienta y una
# máquina. Las categorías son el catálogo que después amplía cada empresa.
CATEGORIAS = [
    ("Pintura y acabados", KIND_MATERIAL),
    ("Concreto y agregados", KIND_MATERIAL),
    ("Dotación y EPP", KIND_PPE),
    ("Herramienta menor", KIND_TOOL),
    ("Maquinaria", KIND_EQUIPMENT),
]

# Lo que cambia con el decreto del año y por eso no está en `seed_legal`.
LEGAL_DEMO_CO = {
    "smmlv": str(SMMLV),
    "auxilio_transporte": str(AUXILIO),
    "jornada_semanal_horas": "48",
    "jornada_diaria_horas": "8",
}

# En Colombia no todo cambia el 1 de enero: la Ley 2101 de 2021 baja la jornada
# y la Ley 2466 de 2025 sube el recargo dominical, las dos a mitad de año. La
# demo carga el segundo tramo para que se vea que el sistema lo admite —y que
# una quincena vieja se sigue recalculando con lo que regía entonces—.
LEGAL_DEMO_CO_JULIO = {
    **LEGAL_DEMO_CO,
    "jornada_semanal_horas": "42",
    "jornada_diaria_horas": "7",
    "recargos": {"dominical_festivo": "90"},
}
DESDE_JULIO = dt.date(2026, 7, 16)


class Command(BaseCommand):
    help = "Crea las dos empresas de demostración (solo con DJANGO_DEBUG=1)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help=(
                "Borra antes TODAS las empresas y las vuelve a crear desde cero. "
                "Sirve para dejar la demostración limpia después de una revisión: "
                "se lleva por delante lo que se haya creado probando."
            ),
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self.verbose = options.get("verbosity", 1) >= 1
        if not settings.DEBUG:
            raise CommandError(
                "seed_demo solo corre en desarrollo: sus contraseñas están en el "
                "repositorio. Con DJANGO_DEBUG=0 no se ejecuta."
            )

        if options.get("reset"):
            self._borrar_todo()

        call_command("seed_plans", verbosity=0)
        # Con --force porque la demo necesita el juego completo: si el entorno
        # tiene uno a medias, la nómina colombiana no podría liquidar.
        call_command("seed_legal", "--force", verbosity=0)

        self._superadmin()
        ambu = self._ambugroup()
        andinas = self._andinas()
        self._resumen(ambu, andinas)

    def _borrar_todo(self) -> None:
        """Deja la base sin empresas. Solo con --reset y solo en desarrollo.

        El modelo protege a la empresa con `PROTECT` para que nadie borre un
        cliente con nóminas dentro, así que hay que vaciarla por orden, de lo
        que depende a lo que sostiene. Si mañana se añade un modelo colgado de
        la empresa, hay que añadirlo aquí: la prueba
        `test_reset_deja_la_base_como_recien_sembrada` falla si no se hace.
        """
        from attendance.models import Attendance, AttendanceScan, ProjectLunchRule
        from billing.models import Subscription
        from finance.models import ProjectExpense, ProjectIncome
        from legal.models import LegalParameterSet
        from payroll.models import PayrollLine, PayrollPeriod
        from payroll.novelties import PayrollNovelty
        from projects.models import Project, ProjectSite
        from purchases.assets import Asset
        from purchases.models import Purchase, PurchaseCategory, Supplier
        from purchases.ppe import PpeDelivery
        from tenants.models import Membership
        from workers.models import Employee, RateHistory

        # De las hojas al tronco. Lo que cuelga por `CASCADE` de otra fila
        # —las partidas de una línea, los eventos de una suscripción— se va con
        # ella y no hace falta nombrarlo.
        EN_ORDEN = (
            AttendanceScan,
            Attendance,
            ProjectLunchRule,
            # El equipo protege su obra, así que va antes. Sus eventos no
            # se nombran: cuelgan de él por CASCADE y se van con él.
            Asset,
            # La entrega protege al trabajador y a la línea de la compra.
            PpeDelivery,
            # Una compra y su gasto van juntos: la compra primero.
            Purchase,
            PurchaseCategory,
            Supplier,
            # El gasto de nómina apunta a su periodo, así que va antes que él.
            ProjectExpense,
            ProjectIncome,
            PayrollLine,
            PayrollPeriod,
            PayrollNovelty,
            RateHistory,
            Employee,
            ProjectSite,
            Project,
            LegalParameterSet,
            Subscription,
            Membership,
        )
        for empresa in Company.objects.all():
            for modelo in EN_ORDEN:
                gestor = getattr(modelo, "all_objects", modelo.objects)
                gestor.filter(company=empresa).delete()
            self.say(f"borrada: {empresa.slug} · {empresa.name}", self.style.WARNING)
            empresa.delete()

    def say(self, texto, estilo=None):
        """Respeta --verbosity 0: el comando también se llama desde las pruebas."""
        if self.verbose:
            self.stdout.write(estilo(texto) if estilo else texto)

    # ── cuentas ──

    def _superadmin(self):
        username, clave, correo = SUPERADMIN
        usuario, _ = User.objects.update_or_create(
            username=username,
            defaults={"email": correo, "is_staff": True, "is_superuser": True},
        )
        usuario.set_password(clave)
        usuario.save()
        self._sin_cambio_de_clave(usuario)
        self.say(f"Super Admin: {username}")
        return usuario

    @staticmethod
    def _sin_cambio_de_clave(usuario):
        """La demo entra directo. En producción el alta siempre es temporal."""
        from accounts.models import UserProfile

        UserProfile.objects.update_or_create(
            user=usuario, defaults={"must_change_password": False}
        )

    def _usuario(self, username, clave, company, role, nombre="") -> User:
        pila, _, apellido = nombre.partition(" ")
        usuario, _ = User.objects.update_or_create(
            username=username,
            defaults={
                "email": f"{username}@informalerp.test",
                "first_name": pila,
                "last_name": apellido,
            },
        )
        usuario.set_password(clave)
        usuario.save()
        self._sin_cambio_de_clave(usuario)
        set_role(usuario, company, role)
        return usuario

    # ── piezas comunes ──

    def _contratar(self, company, codigo, desde, hasta, grace_days, notas) -> None:
        """Contrata el plan solo si no está ya contratado igual.

        Volver a llamar a `activate` crearía una suscripción nueva y cancelaría
        la anterior: el comando dejaría de ser idempotente en la bitácora.
        """
        plan = Plan.objects.get(code=codigo)
        vigente = current_subscription(company)
        if vigente and vigente.plan_id == plan.pk and vigente.end_date == hasta:
            return
        activate(
            company, plan, start_date=desde, end_date=hasta,
            grace_days=grace_days, notes=notas,
        )

    @staticmethod
    def _empresa(datos) -> Company:
        company, _ = Company.objects.update_or_create(
            slug=datos["slug"],
            defaults={k: v for k, v in datos.items() if k != "slug"},
        )
        return company

    @staticmethod
    def _obra(nombre, slug, valor, lat, lon, radio, direccion) -> Project:
        proyecto, _ = Project.objects.update_or_create(
            slug=slug,
            defaults={
                "name": nombre, "contract_value": valor,
                "work_days": [0, 1, 2, 3, 4, 5], "photo_required": False,
            },
        )
        ProjectSite.objects.update_or_create(
            project=proyecto,
            defaults={
                "latitude": lat, "longitude": lon, "radius_m": radio, "address": direccion,
            },
        )
        return proyecto

    @staticmethod
    def _trabajador(codigo, nombre, obra, **extra) -> Employee:
        empleado, _ = Employee.objects.update_or_create(
            document_id=codigo, defaults={"full_name": nombre, **extra}
        )
        obra.employees.add(empleado)
        return empleado

    @staticmethod
    def _jornada(proyecto, empleado, dia, desde, horas, zona):
        entrada = dt.datetime.combine(dia, dt.time(desde), tzinfo=zona)
        salida = entrada + dt.timedelta(hours=horas)
        Attendance.objects.update_or_create(
            project=proyecto, employee=empleado, date=dia,
            defaults={"check_in": entrada, "check_out": salida, "in_zone": True},
        )

    @staticmethod
    def _periodo(inicio, fin, regime, usuario, **extra) -> PayrollPeriod:
        """Se llama dentro de `tenant_context`: la empresa la pone el contexto."""
        periodo, _ = PayrollPeriod.objects.get_or_create(
            start_date=inicio, end_date=fin, regime=regime, project=None,
            defaults={"created_by": usuario, **extra},
        )
        if periodo.is_open:
            recalculate_period(periodo, usuario)
        return periodo

    # ── Estados Unidos ──

    def _ambugroup(self) -> Company:
        company = self._empresa(AMBU)
        self._contratar(
            company, "us-pro", DICIEMBRE, dt.date(2027, 3, 15), 0,
            "Suscripción de demostración.",
        )
        zona = ZoneInfo(company.timezone)

        with tenant_context(company):
            obras = [self._obra(*datos) for datos in AMBU_OBRAS]
            porSlug = {o.slug: o for o in obras}

            usuarios = {}
            for username, role, obraSlug, nombre in AMBU_USUARIOS:
                usuario = self._usuario(username, AMBU_CLAVE, company, role, nombre)
                usuarios[username] = usuario
                if obraSlug:
                    porSlug[obraSlug].supervisors.add(usuario)

            gente = []
            for codigo, nombre, tarifa, indice in AMBU_TRABAJADORES:
                gente.append(self._trabajador(
                    codigo, nombre, obras[indice],
                    pay_type=PAY_HOURLY, hourly_rate=tarifa, hire_date=dt.date(2026, 1, 15),
                ))
            for codigo, nombre, diaria, indice in AMBU_POR_DIA:
                self._trabajador(
                    codigo, nombre, obras[indice],
                    pay_type=PAY_DAILY, daily_rate=diaria, hourly_rate="0",
                    hire_date=dt.date(2026, 1, 15),
                )

            # US-004 sube de tarifa a mitad de la quincena: es lo que prueba
            # que la nómina aplica cada tarifa a los días que le tocan.
            RateHistory.objects.update_or_create(
                employee=gente[3], effective_from=dt.date(2026, 12, 9),
                defaults={"rate": "23.00"},
            )

            # Semana del 7 al 13: US-002 hace 45 horas pagadas y dispara la extra
            # de la FLSA. Los turnos llevan una hora de más porque de lunes a
            # viernes se descuenta el almuerzo.
            for empleado in gente:
                turno = 10 if empleado.document_id == "US-002" else 9
                for i in range(5):
                    self._jornada(
                        empleado.projects.first(), empleado,
                        SEMANA_FLSA[0] + dt.timedelta(days=i), 7, turno, zona,
                    )

            semana = self._periodo(*SEMANA_FLSA, REGIME_US_HOURLY, usuarios["us.admin"])
            self._cerrar(semana, usuarios["us.admin"])
            self._compras_estados_unidos(obras, usuarios["us.admin"])
            self._equipos_estados_unidos(obras[0], usuarios["us.admin"])
            self._dotacion_estados_unidos(gente, usuarios["us.admin"])
        return company

    # ── Colombia ──

    def _andinas(self) -> Company:
        company = self._empresa(ANDINAS)
        self._contratar(
            company, "co-empresarial", DICIEMBRE, dt.date(2026, 12, 31), 3,
            "Vence pronto a propósito: sirve para ver los avisos y el bloqueo.",
        )
        zona = ZoneInfo(company.timezone)

        for desde, valores, nombre in (
            (dt.date(2026, 1, 1), LEGAL_DEMO_CO, "Colombia 2026 · cifras de demostración"),
            (DESDE_JULIO, LEGAL_DEMO_CO_JULIO, "Colombia 2026 · desde julio"),
        ):
            LegalParameterSet.objects.update_or_create(
                country="CO", company=company, effective_from=desde,
                defaults={
                    "name": nombre,
                    "values": valores,
                    "notes": (
                        "Cifras de demostración. Antes de liquidar de verdad, cárgalas "
                        "del decreto del año y de la norma vigente ese día."
                    ),
                },
            )

        with tenant_context(company):
            obras = [self._obra(*datos) for datos in ANDINAS_OBRAS]
            porSlug = {o.slug: o for o in obras}

            usuarios = {}
            for username, role, obraSlug, nombre in ANDINAS_USUARIOS:
                usuario = self._usuario(username, ANDINAS_CLAVE, company, role, nombre)
                usuarios[username] = usuario
                if obraSlug:
                    porSlug[obraSlug].supervisors.add(usuario)

            mensuales = {}
            for codigo, nombre, salarios, contrato, indice, _ in ANDINAS_MENSUALES:
                mensuales[codigo] = self._trabajador(
                    codigo, nombre, obras[indice],
                    pay_type=PAY_MONTHLY, hourly_rate="0",
                    monthly_salary=(SMMLV * Decimal(salarios)).quantize(Decimal("1")),
                    integral_salary=(codigo == "CO-007"),
                    contract_type=contrato, arl_risk_class="v",
                    eps=EPS, afp=AFP, ccf=CCF, hire_date=dt.date(2026, 1, 15),
                )
            porHora = [
                self._trabajador(
                    codigo, nombre, obras[indice],
                    pay_type=PAY_HOURLY, hourly_rate=tarifa, arl_risk_class="v",
                    eps=EPS, afp=AFP, ccf=CCF, hire_date=dt.date(2026, 1, 15),
                )
                for codigo, nombre, tarifa, indice in ANDINAS_POR_HORA
            ]

            # CO-005: tres días de incapacidad al 66,67 %.
            PayrollNovelty.objects.update_or_create(
                employee=mensuales["CO-005"], kind=INCAPACIDAD_GENERAL,
                start_date=dt.date(2026, 12, 2),
                defaults={"end_date": dt.date(2026, 12, 4), "percentage": Decimal("66.67")},
            )

            self._asistencia_colombia(mensuales, porHora, zona)

            # Noviembre informal y diciembre formal: los dos modos conviven.
            self._periodo(*NOVIEMBRE, REGIME_INFORMAL, usuarios["co.admin"])
            quincena = self._periodo(*QUINCENA, REGIME_CO_FORMAL, usuarios["co.admin"])
            self._periodo(*SEMESTRE_2, REGIME_CO_PRIMA, usuarios["co.admin"])
            # La quincena cerrada deja el gasto en Finanzas; las demás quedan
            # abiertas para poder recalcularlas durante la demostración.
            self._cerrar(quincena, usuarios["co.admin"])
            self._compras_colombia(obras[0], usuarios["co.admin"])
            self._equipos_colombia(obras[0], usuarios["co.admin"])
            self._dotacion_colombia(mensuales, porHora, usuarios["co.admin"])
        return company

    def _asistencia_colombia(self, mensuales, porHora, zona):
        """Noviembre para el periodo informal y la quincena de diciembre para el formal.

        En noviembre solo marcan los de por hora: son los que el régimen
        informal sabe pagar. Los turnos llevan una hora de más porque de lunes a
        viernes se descuenta el almuerzo.
        """
        for empleado in porHora:
            obra = empleado.projects.first()
            for i in range(5):  # última semana de noviembre
                self._jornada(obra, empleado, dt.date(2026, 11, 23) + dt.timedelta(days=i), 7, 9, zona)

        for empleado in list(mensuales.values()) + porHora:
            obra = empleado.projects.first()
            dia = QUINCENA[0]
            while dia <= QUINCENA[1]:
                if dia.weekday() < 5:
                    if empleado.document_id == "CO-004":
                        # Turno de noche de 20:00 a 6:00: deja recargo nocturno y
                        # una hora extra sobre la jornada de ocho.
                        self._jornada(obra, empleado, dia, 20, 10, zona)
                    else:
                        self._jornada(obra, empleado, dia, 7, 9, zona)
                dia += dt.timedelta(days=1)

    @staticmethod
    def _cerrar(periodo, usuario) -> None:
        if periodo.is_open:
            close_period(periodo, usuario)

    # ── compras ──

    def _compras_colombia(self, obra, usuario) -> None:
        """Cuatro compras, una de cada clase, con su proveedor y su soporte."""
        categorias = {
            nombre: PurchaseCategory.objects.get_or_create(
                name=nombre, defaults={"kind": clase}
            )[0]
            for nombre, clase in CATEGORIAS
        }
        proveedores = {
            nombre: Supplier.objects.get_or_create(
                tax_id=nit, defaults={"name": nombre, "city": "Bogotá D.C."}
            )[0]
            for nombre, nit in (
                ("Ferretería El Tornillo", "900123456"),
                ("Distribuciones Andinas", "901222333"),
                ("Maquinaria del Oriente", "830445566"),
            )
        }

        compras = [
            ("Ferretería El Tornillo", "Pintura y acabados", "FE-2041", "formal",
             [("Pintura blanca tipo 1", 20, "galón", "92000"),
              ("Brocha de 4 pulgadas", 12, "unidad", "18500")]),
            ("Distribuciones Andinas", "Concreto y agregados", "FE-7788", "formal",
             [("Cemento gris 50 kg", 80, "bulto", "34500"),
              ("Arena de río", 6, "m³", "145000")]),
            ("Ferretería El Tornillo", "Dotación y EPP", "", "informal",
             [("Casco de seguridad", 12, "unidad", "38000"),
              ("Botas con puntera", 12, "par", "129000")]),
            ("Maquinaria del Oriente", "Maquinaria", "FE-0912", "formal",
             [("Mezcladora de concreto 1 saco", 1, "unidad", "7450000")]),
        ]
        for proveedor, categoria, numero, soporte, lineas in compras:
            if numero and Purchase.objects.filter(doc_number=numero).exists():
                continue
            compra = Purchase(
                created_by=usuario, date=dt.date(2026, 12, 2),
                supplier=proveedores[proveedor], category=categorias[categoria],
                project=obra, doc_type=soporte, doc_number=numero,
            )
            save_purchase(
                compra,
                [
                    {"description": d, "quantity": Decimal(c), "unit": u,
                     "unit_price": Decimal(p)}
                    for d, c, u, p in lineas
                ],
                usuario,
            )

    def _compras_estados_unidos(self, obras, usuario) -> None:
        """Cuatro compras en dos meses: el tablero necesita forma, no una barra."""
        categorias = {
            nombre: PurchaseCategory.objects.get_or_create(
                name=nombre, defaults={"kind": clase}
            )[0]
            for nombre, clase in (
                ("Lumber and drywall", KIND_MATERIAL),
                ("Safety gear", KIND_PPE),
                ("Power tools", KIND_TOOL),
            )
        }
        proveedores = {
            nombre: Supplier.objects.get_or_create(
                tax_id=ein, defaults={"name": nombre, "city": "Miami, FL"}
            )[0]
            for nombre, ein in (
                ("Gulf Building Supply", "59-1234567"),
                ("Miami Safety Depot", "65-7654321"),
            )
        }

        compras = [
            (dt.date(2026, 11, 6), "Gulf Building Supply", "Lumber and drywall",
             "INV-4471", "formal",
             [("2x4 stud, 8 ft", 220, "unit", "6.85"),
              ("Drywall sheet 4x8", 60, "sheet", "17.40")]),
            (dt.date(2026, 11, 20), "Miami Safety Depot", "Safety gear",
             "INV-8810", "formal",
             [("Hard hat", 14, "unit", "28.00"),
              ("Hi-vis vest", 14, "unit", "12.50")]),
            (dt.date(2026, 12, 1), "Gulf Building Supply", "Lumber and drywall",
             "INV-4620", "formal",
             [("Concrete mix 60 lb", 90, "bag", "7.20")]),
            (dt.date(2026, 12, 3), "Miami Safety Depot", "Power tools", "", "informal",
             [("Circular saw", 2, "unit", "189.00")]),
        ]
        for i, (fecha, proveedor, categoria, numero, soporte, lineas) in enumerate(compras):
            if numero and Purchase.objects.filter(doc_number=numero).exists():
                continue
            compra = Purchase(
                created_by=usuario, date=fecha, supplier=proveedores[proveedor],
                category=categorias[categoria], project=obras[i % len(obras)],
                doc_type=soporte, doc_number=numero,
            )
            save_purchase(
                compra,
                [
                    {"description": d, "quantity": Decimal(str(c)), "unit": u,
                     "unit_price": Decimal(pr)}
                    for d, c, u, pr in lineas
                ],
                usuario,
            )

    # ── equipos ──

    def _equipos_colombia(self, obra, usuario) -> None:
        """Tres máquinas: una comprada, una a crédito y una alquilada.

        La de crédito es la que explica el módulo: no entra de golpe el día de
        la compra, entra cuota a cuota. Y su SOAT vence pronto, para que el
        aviso se vea sin tener que inventar nada en la demostración.
        """
        mezcladora = Purchase.objects.filter(doc_number="FE-0912").first()
        if mezcladora and not Asset.objects.filter(purchase=mezcladora).exists():
            asset_from_purchase(
                mezcladora, usuario, name="Mezcladora de concreto",
                brand="Imcoinsa", model="1S", year=2024,
                serial="IMC-1S-4471", in_service_on=dt.date(2026, 12, 3),
                useful_life_months=120,
            )

        retro, nueva = Asset.objects.get_or_create(
            serial="CAT420F-0099",
            defaults={
                "name": "Retroexcavadora", "brand": "Caterpillar", "model": "420F",
                "year": 2019, "engine_serial": "C44-118873",
                "acquisition": ACQ_CREDIT, "project": obra,
                "cost": Decimal("320000000"), "bought_on": dt.date(2026, 3, 10),
                "in_service_on": dt.date(2026, 3, 20), "useful_life_months": 120,
                "hourmeter": 4180, "created_by": usuario,
                "country_data": {
                    "runt_codigo": "RNMA-884512",
                    "tarjeta_registro": "TR-2019-44821",
                    "organismo_transito": "SDM Bogotá D.C.",
                    "placa": "SKT123",
                    "gps_proveedor": "Rastreo Seguro S.A.S.",
                    "gps_imei": "356938035643809",
                    "soat_numero": "SOAT-9912034",
                    "soat_aseguradora": "Sura",
                    "depreciacion_anual_pct": "10.0",
                },
            },
        )
        if nueva:
            # Dos cuotas pagadas, el SOAT que vence en veinte días y un taller.
            for mes, dia in ((10, 10), (11, 10)):
                register_event(
                    AssetEvent(
                        asset=retro, type=EVENT_INSTALMENT, date=dt.date(2026, mes, dia),
                        cost=Decimal("8500000"), notes="Cuota del crédito",
                    ),
                    usuario,
                )
            register_event(
                AssetEvent(
                    asset=retro, type=EVENT_SOAT, date=dt.date(2026, 3, 20),
                    due_on=dt.date(2026, 12, 25), notes="Póliza anual",
                ),
                usuario,
            )
            register_event(
                AssetEvent(
                    asset=retro, type=EVENT_MAINTENANCE, date=dt.date(2026, 11, 18),
                    cost=Decimal("1240000"), hourmeter=4180,
                    notes="Cambio de aceite y filtros a las 4.000 horas",
                ),
                usuario,
            )

        grua, nueva = Asset.objects.get_or_create(
            name="Torre grúa 32 m",
            defaults={
                "brand": "Potain", "model": "MDT 219", "acquisition": ACQ_RENTAL,
                "project": obra, "bought_on": dt.date(2026, 9, 1), "created_by": usuario,
                "notes": "Alquilada por obra. No se deprecia: cuesta cada mes.",
            },
        )
        if nueva:
            register_event(
                AssetEvent(
                    asset=grua, type=EVENT_INSTALMENT, date=dt.date(2026, 12, 1),
                    cost=Decimal("14800000"), notes="Alquiler de diciembre",
                ),
                usuario,
            )

    def _equipos_estados_unidos(self, obra, usuario) -> None:
        """Una máquina de Florida: sin título, con su DR-405 y su clase MACRS."""
        excavadora, nueva = Asset.objects.get_or_create(
            serial="JD310SL-77312",
            defaults={
                "name": "Backhoe loader", "brand": "John Deere", "model": "310SL",
                "year": 2021, "project": obra, "cost": Decimal("68500.00"),
                "bought_on": dt.date(2026, 2, 4), "in_service_on": dt.date(2026, 2, 10),
                "useful_life_months": 180, "hourmeter": 2310, "created_by": usuario,
                "country_data": {
                    "bill_of_sale": "BOS-2026-0204",
                    "titled": False,
                    "dr405_county": "Miami-Dade",
                    "dr405_account": "TPP-558120",
                    "dr405_year": "2026.0",
                    "sales_tax": "4795.0",
                    "macrs_class": "15.0",
                    "section_179": True,
                },
            },
        )
        if nueva:
            # La DR-405 se presenta antes del 1.º de abril: el aviso del año
            # que viene ya queda puesto.
            register_event(
                AssetEvent(
                    asset=excavadora, type=EVENT_TAX_FILING, date=dt.date(2026, 3, 28),
                    due_on=dt.date(2027, 4, 1), notes="Tangible personal property return",
                ),
                usuario,
            )
            register_event(
                AssetEvent(
                    asset=excavadora, type=EVENT_HOURMETER, date=dt.date(2026, 12, 1),
                    hourmeter=2310,
                ),
                usuario,
            )

    # ── dotación ──

    def _dotacion_colombia(self, mensuales, porHora, usuario) -> None:
        """Dotación entregada: unos al día, uno atrasado y otros sin nada.

        No se le entrega a todo el mundo a propósito: así el aviso de «a quién
        le toca» tiene a quién nombrar sin que haya que inventar datos.
        """
        if PpeDelivery.objects.exists():
            return
        linea = PurchaseLine.objects.filter(
            purchase__category__kind=KIND_PPE, description__icontains="Botas"
        ).first()

        gente = list(mensuales.values()) + list(porHora)
        al_dia = gente[:4]
        atrasado = gente[4] if len(gente) > 4 else None

        for trabajador in al_dia:
            for que, talla in (("Botas con puntera", "42"), ("Casco de seguridad", "")):
                PpeDelivery.objects.create(
                    employee=trabajador, item=que, size=talla,
                    delivered_on=dt.date(2026, 12, 2),
                    purchase_line=linea if que.startswith("Botas") else None,
                    signed=True, created_by=usuario,
                )
        if atrasado is not None:
            # El artículo 230 manda entregar el 30 de abril, el 31 de agosto
            # y el 20 de diciembre. A este se le entregó en abril y en agosto
            # no: en diciembre lleva siete meses con las mismas botas.
            PpeDelivery.objects.create(
                employee=atrasado, item="Botas con puntera", size="41",
                delivered_on=dt.date(2026, 4, 30), signed=True, created_by=usuario,
                notes="Entrega del primer periodo.",
            )

    def _dotacion_estados_unidos(self, gente, usuario) -> None:
        if PpeDelivery.objects.exists():
            return
        for trabajador in gente[:2]:
            PpeDelivery.objects.create(
                employee=trabajador, item="Hard hat", size="",
                delivered_on=dt.date(2026, 11, 20), signed=True, created_by=usuario,
            )

    # ── salida ──

    def _resumen(self, ambu, andinas):
        if not self.verbose:
            return
        self.stdout.write(self.style.SUCCESS("\nEmpresas de demostración listas.\n"))
        filas = [
            ("—", SUPERADMIN[0], SUPERADMIN[1], "Super Admin"),
            *[(ambu.slug, u, AMBU_CLAVE, r) for u, r, _, _n in AMBU_USUARIOS],
            *[(andinas.slug, u, ANDINAS_CLAVE, r) for u, r, _, _n in ANDINAS_USUARIOS],
        ]
        ancho = max(len(f[0]) for f in filas)
        for empresa, usuario, clave, rol in filas:
            self.stdout.write(f"  {empresa:<{ancho}}  {usuario:<12} {clave:<22} {rol}")
        self.stdout.write(
            f"\n  http://localhost:4300/{ambu.slug}/inicio"
            f"\n  http://localhost:4300/{andinas.slug}/inicio\n"
        )
        self.stdout.write(self.style.WARNING(
            "Las cifras legales de Colombia son de demostración. Antes de liquidar de "
            "verdad, carga el decreto del año en «Parámetros legales»."
        ))
        self.stdout.write(self.style.WARNING(
            f"La suscripción de {andinas.slug} vence el 31/12/2026 con 3 días de gracia: "
            "es a propósito, para ver los avisos y el bloqueo con 402."
        ))
