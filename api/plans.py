"""Los planes, para quien todavía no es cliente.

Es la única pantalla de la aplicación que mira alguien de fuera. El panel de
plataforma —donde los planes se crean y se les ponen precios— es nuestro y no
se enseña: quien contrata nos escribe, y somos nosotros quienes damos de alta
la empresa, sus usuarios y la vigencia del plan.

**Se publica la tarifa de lista**, mensual y anual, en la moneda del país. El
anual son diez meses: se pagan diez y se usan doce. No hay pasarela de pago —el
alta la hacemos nosotros— así que el precio está aquí para que alguien decida
si le sirve antes de escribirnos, no para cobrarlo.

Un plan sin precio cargado no miente: sale como «Consultar».
"""
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.models import INTERVAL_MONTHLY, INTERVAL_YEARLY, Plan
from payroll.models import REGIME_CHOICES
from tenants.models import COUNTRY_CHOICES, COUNTRY_DEFAULTS

REGIMEN_NOMBRES = dict(REGIME_CHOICES)
PAIS_NOMBRES = dict(COUNTRY_CHOICES)

# Lo que cada bandera de `features` significa para quien lee, no para el código.
FUNCIONES = {
    "finance": "Finanzas por obra",
    "reports_pdf": "Reportes en PDF y Excel",
    "api": "Acceso por API",
}

# «Sin tope» y no «null»: lo lee una persona que está decidiendo si contratar.
SIN_TOPE = "Sin tope"


def _tope(valor) -> str:
    return SIN_TOPE if valor is None else f"{valor:,}".replace(",", ".")


class PublicPlanSerializer(serializers.ModelSerializer):
    """El plan como se le enseña a alguien de fuera: qué hace, no cuánto vale."""

    country_name = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    limits = serializers.SerializerMethodField()
    regimes = serializers.SerializerMethodField()
    functions = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = [
            "code", "name", "description", "country", "country_name",
            "currency", "price", "limits", "regimes", "functions",
        ]

    def get_country_name(self, plan) -> str:
        return PAIS_NOMBRES.get(plan.country, plan.country)

    def get_currency(self, plan) -> str:
        """En qué moneda factura y liquida ese país: la misma de la empresa."""
        return COUNTRY_DEFAULTS.get(plan.country, {}).get("currency", "")

    def get_price(self, plan) -> dict | None:
        """La tarifa de lista en la moneda del país, mensual y anual.

        Si falta alguna de las dos no se publica ninguna: media tarifa confunde
        más que ninguna, y la pantalla ya sabe decir «Consultar».
        """
        moneda = self.get_currency(plan)
        importes = {
            precio.interval: precio.amount
            for precio in plan.prices.all()
            if precio.currency == moneda
        }
        mensual, anual = importes.get(INTERVAL_MONTHLY), importes.get(INTERVAL_YEARLY)
        if mensual is None or anual is None:
            return None
        doce_meses = mensual * 12
        return {
            "currency": moneda,
            "monthly": str(mensual),
            "yearly": str(anual),
            # Lo que se ahorra quien paga el año de una vez, ya calculado: es la
            # cifra por la que pregunta todo el mundo.
            "yearly_saving": str(doce_meses - anual),
            "yearly_months_free": int((doce_meses - anual) / mensual) if mensual else 0,
        }

    def get_limits(self, plan) -> list[dict]:
        return [
            {"label": "Obras a la vez", "value": _tope(plan.max_projects)},
            {"label": "Trabajadores", "value": _tope(plan.max_employees_total)},
            {"label": "Trabajadores por obra", "value": _tope(plan.max_employees_per_project)},
            {"label": "Supervisores", "value": _tope(plan.max_supervisors)},
            {"label": "Administradores", "value": _tope(plan.max_admins)},
            {"label": "Usuarios de RRHH", "value": _tope(plan.max_hr_users)},
            {"label": "Nóminas al mes", "value": _tope(plan.max_payrolls_per_month)},
        ]

    def get_regimes(self, plan) -> list[str]:
        return [REGIMEN_NOMBRES.get(c, c) for c in (plan.allowed_regimes or [])]

    def get_functions(self, plan) -> list[str]:
        activas = plan.features or {}
        return [texto for clave, texto in FUNCIONES.items() if activas.get(clave)]


class PublicPlanListView(APIView):
    """Los planes activos, sin sesión. Agrupados por país.

    Agrupados y no en una lista plana porque el país es lo primero que decide
    si un plan te sirve: cambia la moneda, el modo de liquidar la nómina y la
    ley que se aplica.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        planes = (
            Plan.objects.filter(active=True)
            .prefetch_related("prices")
            .order_by("sort_order", "code")
        )
        datos = PublicPlanSerializer(planes, many=True).data

        paises: list[dict] = []
        por_codigo: dict[str, dict] = {}
        for plan in datos:
            grupo = por_codigo.get(plan["country"])
            if grupo is None:
                grupo = {
                    "country": plan["country"],
                    "country_name": plan["country_name"],
                    "currency": plan["currency"],
                    "plans": [],
                }
                por_codigo[plan["country"]] = grupo
                paises.append(grupo)
            grupo["plans"].append(plan)

        return Response({"countries": paises})
