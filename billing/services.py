"""Reglas del plan: qué tiene contratado una empresa, cuánto lleva usado y qué
pasa cuando llega al tope.

Los límites se aplican **en el servidor**. El frontend puede ocultar un botón,
pero quien decide es esto: si no, bastaría con llamar a la API a mano para pasarse
del plan.
"""
import datetime as dt
import logging

from django.db import transaction
from django.db.models import Count, Max
from django.utils import timezone

from accounts.services import audit

from .models import (
    LIMIT_LABELS,
    REGIME_INFORMAL,
    REGIMENES_PRESTACIONES,
    STATUS_ACTIVE,
    STATUS_CANCELLED,
    STATUS_SUSPENDED,
    Plan,
    Subscription,
    SubscriptionEvent,
    limit_label,
)

logger = logging.getLogger("billing")


class PlanLimitExceeded(Exception):
    """La empresa llegó al tope de su plan."""

    def __init__(self, limit: str, allowed: int, current: int, plan: Plan):
        self.limit = limit
        self.allowed = allowed
        self.current = current
        self.plan = plan
        super().__init__(
            f"Tu plan «{plan.name}» permite {allowed} {limit_label(limit, allowed)}. "
            "Para ampliarlo, contacta al administrador de la plataforma."
        )

    def como_plataforma(self) -> str:
        """El mismo tope, dicho para el Super Admin.

        Quien lee esto en el panel **es** el administrador de la plataforma:
        mandarle a contactarse consigo mismo no le dice qué hacer. Lo que tiene
        a mano es cambiarle el plan a la empresa.
        """
        return (
            f"El plan «{self.plan.name}» admite {self.allowed} "
            f"{limit_label(self.limit, self.allowed)}. Cámbiale el plan a la empresa "
            "para crear otro."
        )

    def as_payload(self) -> dict:
        return {
            "code": "plan_limit",
            "detail": str(self),
            "limit": self.limit,
            "label": LIMIT_LABELS.get(self.limit, self.limit),
            "allowed": self.allowed,
            "current": self.current,
            "plan": self.plan.code,
        }


class RegimeNotAllowed(Exception):
    """El plan no habilita ese régimen de liquidación."""

    def __init__(self, regime: str, plan: Plan):
        self.regime = regime
        self.plan = plan
        super().__init__(f"Tu plan «{plan.name}» no incluye el régimen de nómina «{regime}».")


# ───────────────── suscripción vigente ─────────────────


def current_subscription(company) -> Subscription | None:
    """La suscripción que manda hoy: la más reciente que no esté cancelada."""
    if company is None:
        return None
    return (
        Subscription.objects.filter(company=company)
        .exclude(status=STATUS_CANCELLED)
        .select_related("plan")
        .order_by("-start_date", "-id")
        .first()
    )


def plan_of(company) -> Plan | None:
    subscription = current_subscription(company)
    return subscription.plan if subscription else None


# ───────────────── uso actual ─────────────────


def usage_for(company) -> dict:
    """Cuánto lleva usado la empresa de cada límite.

    Se consulta con `all_tenants()` y filtro explícito por empresa para que
    funcione igual dentro de una petición y desde el panel de Super Admin, que
    no tiene empresa activa.
    """
    from tenants.models import ROLE_ADMINISTRADOR, ROLE_RRHH, ROLE_SUPERVISOR, Membership
    from payroll.models import PayrollPeriod
    from projects.models import Project
    from workers.models import Employee

    hoy = timezone.localdate()
    roles = dict(
        Membership.objects.filter(company=company, active=True)
        .values_list("role")
        .annotate(total=Count("id"))
    )
    return {
        "max_projects": Project.all_objects.filter(company=company, active=True).count(),
        "max_supervisors": roles.get(ROLE_SUPERVISOR, 0),
        "max_admins": roles.get(ROLE_ADMINISTRADOR, 0),
        "max_hr_users": roles.get(ROLE_RRHH, 0),
        "max_employees_total": Employee.all_objects.filter(company=company, active=True).count(),
        # Lo que cuenta aquí es la obra más cargada: es la que choca con el tope.
        "max_employees_per_project": Project.all_objects.filter(company=company, active=True)
        .annotate(asignados=Count("employees"))
        .aggregate(tope=Max("asignados"))["tope"]
        or 0,
        "max_payrolls_per_month": PayrollPeriod.all_objects.filter(
            company=company, start_date__year=hoy.year, start_date__month=hoy.month
        )
        .exclude(regime__in=REGIMENES_PRESTACIONES)
        .count(),
    }


def project_employee_count(project) -> int:
    return project.employees.count()


# ───────────────── comprobación de límites ─────────────────


def check_limit(company, limit: str, *, current: int | None = None, adding: int = 1) -> None:
    """Lanza `PlanLimitExceeded` si crear `adding` elementos más pasa del tope.

    Sin plan contratado no hay tope: una empresa sin suscripción no se queda
    bloqueada por esta vía, de eso se encarga la guardia de vencimiento.
    """
    plan = plan_of(company)
    if plan is None:
        return
    allowed = plan.limit(limit)
    if allowed is None:
        return
    if current is None:
        current = usage_for(company).get(limit, 0)
    if current + adding > allowed:
        raise PlanLimitExceeded(limit, allowed, current, plan)


def check_payrolls_in_month(company, when, regime: str = REGIME_INFORMAL) -> None:
    """Tope de nóminas del mes **al que pertenece el periodo que se va a crear**.

    No del mes en curso: en diciembre se puede dejar preparada la primera quincena
    de enero sin gastar el cupo de diciembre, y al revés, no se puede colar una
    tercera nómina de diciembre solo porque ya estemos en enero.

    Las liquidaciones de prestaciones no entran en la cuenta ni gastan cupo: la
    prima de junio no es la nómina de junio, y quien tenga una nómina al mes no
    puede quedarse sin poder pagarla.
    """
    from payroll.models import PayrollPeriod

    plan = plan_of(company)
    if plan is None or plan.max_payrolls_per_month is None:
        return
    if regime in REGIMENES_PRESTACIONES:
        return
    actuales = (
        PayrollPeriod.all_objects.filter(
            company=company, start_date__year=when.year, start_date__month=when.month
        )
        .exclude(regime__in=REGIMENES_PRESTACIONES)
        .count()
    )
    if actuales + 1 > plan.max_payrolls_per_month:
        raise PlanLimitExceeded(
            "max_payrolls_per_month", plan.max_payrolls_per_month, actuales, plan
        )


def check_project_employees(company, project, adding: int) -> None:
    """Tope de trabajadores asignados a un mismo proyecto."""
    plan = plan_of(company)
    if plan is None or plan.max_employees_per_project is None:
        return
    actuales = project_employee_count(project) if project.pk else 0
    if adding > plan.max_employees_per_project:
        raise PlanLimitExceeded(
            "max_employees_per_project", plan.max_employees_per_project, actuales, plan
        )


def assert_regime_allowed(company, regime: str) -> None:
    plan = plan_of(company)
    if plan is None:
        if regime != REGIME_INFORMAL:
            raise RegimeNotAllowed(regime, Plan(name="sin plan", code="none"))
        return
    if regime not in plan.regimes():
        raise RegimeNotAllowed(regime, plan)


def allows_feature(company, feature: str, default: bool = True) -> bool:
    plan = plan_of(company)
    return default if plan is None else plan.allows(feature, default)


# ───────────────── estado para la pantalla «Mi plan» ─────────────────


def status_for(company) -> dict:
    """Plan, uso, topes y vigencia. Es lo que ve el Administrador de la empresa."""
    subscription = current_subscription(company)
    if subscription is None:
        return {"has_plan": False, "company": company.slug}

    plan = subscription.plan
    uso = usage_for(company)
    limites = [
        {
            "limit": nombre,
            "label": etiqueta,
            "used": uso.get(nombre, 0),
            "allowed": plan.limit(nombre),
        }
        for nombre, etiqueta in LIMIT_LABELS.items()
        if nombre in uso or plan.limit(nombre) is not None
    ]
    hoy = timezone.localdate()
    return {
        "has_plan": True,
        "company": company.slug,
        "plan": {
            "code": plan.code,
            "name": plan.name,
            "description": plan.description,
            "regimes": plan.regimes(),
            "features": plan.features,
        },
        "subscription": {
            "status": subscription.status,
            "start_date": subscription.start_date,
            "end_date": subscription.end_date,
            "grace_days": subscription.grace_days,
            "days_left": subscription.days_left(hoy),
            "in_grace": subscription.in_grace(hoy),
            "is_live": subscription.is_live(hoy),
            "price_amount": subscription.price_amount,
            "price_currency": subscription.price_currency,
            "interval": subscription.interval,
        },
        "limits": limites,
    }


# ───────────────── operaciones del Super Admin ─────────────────


def _record(subscription, action: str, user, detail: str = "") -> SubscriptionEvent:
    audit(user, action, "Subscription", subscription.pk, detail or str(subscription))
    logger.info(
        "Suscripción %s: empresa=%s plan=%s %s",
        action, subscription.company.slug, subscription.plan.code, detail,
    )
    return SubscriptionEvent.objects.create(
        subscription=subscription, action=action, detail=detail, user=user
    )


def _price_for(plan: Plan, currency: str, interval: str):
    precio = plan.prices.filter(currency=currency, interval=interval).first()
    return precio.amount if precio else None


@transaction.atomic
def activate(company, plan: Plan, *, start_date=None, end_date=None, interval="monthly",
             grace_days=0, user=None, notes="") -> Subscription:
    """Contrata un plan para la empresa. Cancela la suscripción anterior, si la hay."""
    from decimal import Decimal

    start_date = start_date or timezone.localdate()
    if end_date is None:
        dias = 365 if interval == "yearly" else 30
        end_date = start_date + dt.timedelta(days=plan.trial_days or dias)

    anterior = current_subscription(company)
    if anterior is not None:
        anterior.status = STATUS_CANCELLED
        anterior.save(update_fields=["status"])
        _record(anterior, "reemplazada", user, f"sustituida por el plan {plan.code}")

    suscripcion = Subscription.objects.create(
        company=company,
        plan=plan,
        status=STATUS_ACTIVE,
        start_date=start_date,
        end_date=end_date,
        grace_days=grace_days,
        interval=interval,
        price_currency=company.currency,
        price_amount=_price_for(plan, company.currency, interval) or Decimal("0"),
        notes=notes,
        created_by=user,
    )
    _record(suscripcion, "activar", user, f"{plan.code} hasta {end_date}")
    return suscripcion


@transaction.atomic
def renew(subscription: Subscription, until, user=None) -> Subscription:
    """Corre la fecha de vencimiento y, si estaba suspendida, la reactiva."""
    anterior = subscription.end_date
    subscription.end_date = until
    if subscription.status == STATUS_SUSPENDED:
        subscription.status = STATUS_ACTIVE
    subscription.save(update_fields=["end_date", "status"])
    _record(subscription, "renovar", user, f"{anterior} → {until}")
    return subscription


@transaction.atomic
def suspend(subscription: Subscription, user=None, reason: str = "") -> Subscription:
    """Corta el acceso sin esperar al vencimiento. No borra nada."""
    subscription.status = STATUS_SUSPENDED
    subscription.save(update_fields=["status"])
    _record(subscription, "suspender", user, reason)
    return subscription


@transaction.atomic
def reactivate(subscription: Subscription, user=None) -> Subscription:
    subscription.status = STATUS_ACTIVE
    subscription.save(update_fields=["status"])
    _record(subscription, "reactivar", user)
    return subscription


def is_live(company, today=None) -> bool:
    """¿La empresa puede trabajar hoy?

    Sin suscripción se deja pasar: una empresa recién creada, antes de que el
    Super Admin le asigne plan, no debe quedar bloqueada por accidente.
    """
    subscription = current_subscription(company)
    return True if subscription is None else subscription.is_live(today)
