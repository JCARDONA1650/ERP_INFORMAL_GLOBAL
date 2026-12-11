from rest_framework import serializers

from billing.models import Plan, PlanPrice, Subscription, SubscriptionEvent
from core.constants import CURRENCY_CHOICES
from billing.services import current_subscription, usage_for
from tenants.models import ROLE_ADMINISTRADOR, Company


class PlanPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanPrice
        fields = ["id", "currency", "interval", "amount"]


class PlanSerializer(serializers.ModelSerializer):
    prices = PlanPriceSerializer(many=True, read_only=True)
    companies = serializers.SerializerMethodField()

    class Meta:
        model = Plan
        fields = [
            "id", "code", "name", "country", "description",
            "max_projects", "max_supervisors", "max_admins", "max_hr_users",
            "max_employees_total", "max_employees_per_project", "max_payrolls_per_month",
            "allowed_regimes", "features", "trial_days", "active", "sort_order",
            "prices", "companies",
        ]
        read_only_fields = ["id", "prices", "companies"]

    def get_companies(self, plan) -> int:
        """Cuántas empresas lo tienen contratado ahora mismo."""
        return plan.subscriptions.exclude(status="cancelled").count()


class CompanySerializer(serializers.ModelSerializer):
    subscription = serializers.SerializerMethodField()
    usage = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()
    # Una empresa creada y con plan pero sin ningún Administrador no la puede
    # usar nadie. El panel necesita saberlo para ofrecer el alta.
    admins = serializers.SerializerMethodField()
    # La moneda sale del país si no se manda, igual que la zona horaria y el
    # idioma, que el modelo ya deja opcionales. Pedirla obligatoria hacía teclear
    # lo que ya se sabe y abría la puerta a una empresa de Florida que cobra en
    # pesos. Sigue siendo una lista cerrada: lo que no se puede es omitirla.
    currency = serializers.ChoiceField(
        choices=CURRENCY_CHOICES, required=False, allow_blank=True
    )

    class Meta:
        model = Company
        fields = [
            "id", "name", "slug", "country", "currency", "timezone", "language",
            "tax_id", "address", "contact_email", "contact_phone", "active",
            "created_at", "subscription", "usage", "members", "admins",
        ]
        read_only_fields = ["id", "created_at", "subscription", "usage", "members", "admins"]

    def validate_name(self, value):
        """Dos empresas con el mismo nombre no se distinguen en el panel.

        El identificador sí es único, pero en la lista —y en cada diálogo, que
        dice «Administradores de X»— lo que se lee es el nombre: con dos iguales
        no hay forma de saber a cuál se le está cambiando el plan. Se avisa con
        el identificador de la que ya lo tiene, por si es la misma empresa.
        """
        nombre = " ".join((value or "").split())
        existentes = Company.objects.filter(name__iexact=nombre)
        if self.instance is not None:
            existentes = existentes.exclude(pk=self.instance.pk)
        otra = existentes.first()
        if otra is not None:
            raise serializers.ValidationError(
                f"Ya hay una empresa con ese nombre: /{otra.slug}. "
                "Ponle un nombre que las distinga."
            )
        return nombre

    def get_subscription(self, company) -> dict | None:
        suscripcion = current_subscription(company)
        return None if suscripcion is None else SubscriptionSerializer(suscripcion).data

    def get_usage(self, company) -> dict:
        return usage_for(company)

    def get_members(self, company) -> int:
        return company.memberships.filter(active=True).count()

    def get_admins(self, company) -> int:
        return company.memberships.filter(active=True, role=ROLE_ADMINISTRADOR).count()


class SubscriptionSerializer(serializers.ModelSerializer):
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    company_slug = serializers.CharField(source="company.slug", read_only=True)
    days_left = serializers.SerializerMethodField()
    is_live = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            "id", "company_slug", "plan", "plan_code", "plan_name", "status",
            "start_date", "end_date", "grace_days", "price_amount", "price_currency",
            "interval", "notes", "days_left", "is_live",
        ]
        read_only_fields = fields

    def get_days_left(self, subscription) -> int:
        return subscription.days_left()

    def get_is_live(self, subscription) -> bool:
        return subscription.is_live()


class SubscriptionEventSerializer(serializers.ModelSerializer):
    user = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = SubscriptionEvent
        fields = ["id", "action", "detail", "user", "created_at"]
        read_only_fields = fields


class ActivateSerializer(serializers.Serializer):
    plan = serializers.SlugRelatedField(slug_field="code", queryset=Plan.objects.filter(active=True))
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    interval = serializers.ChoiceField(choices=["monthly", "yearly"], default="monthly")
    grace_days = serializers.IntegerField(min_value=0, max_value=90, default=0)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate(self, attrs):
        inicio, fin = attrs.get("start_date"), attrs.get("end_date")
        if inicio and fin and fin < inicio:
            raise serializers.ValidationError(
                {"end_date": "La fecha de vencimiento no puede ser anterior al inicio."}
            )
        return attrs


class RenewSerializer(serializers.Serializer):
    until = serializers.DateField()


class SuspendSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200)


class CompanyAdminUserSerializer(serializers.Serializer):
    """Alta del Administrador de una empresa, desde el panel de la plataforma.

    Es la única forma de que un cliente recién creado pueda entrar: su primer
    Administrador no se lo puede crear él mismo, porque todavía no hay nadie
    dentro. De ahí en adelante, los usuarios los gestiona ese Administrador
    desde «Usuarios».
    """

    username = serializers.CharField(max_length=150)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)

    def validate_username(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Ingresa el nombre de usuario.")
        return value
