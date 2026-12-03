"""Avisos para las personas: vencimientos del plan y lo que haga falta después.

Cada aviso va dirigido a **una persona**, no a una empresa: quien tiene que
enterarse de que el plan vence es el Administrador de esa empresa y nosotros como
Super Admin, y cada uno lo marca como leído por su cuenta.
"""
from django.conf import settings
from django.db import models

KIND_PLAN_EXPIRING = "plan_expiring"
KIND_PLAN_EXPIRED = "plan_expired"
KIND_CHOICES = [
    (KIND_PLAN_EXPIRING, "El plan está por vencer"),
    (KIND_PLAN_EXPIRED, "El plan venció"),
]

LEVEL_INFO = "info"
LEVEL_WARNING = "warning"
LEVEL_CRITICAL = "critical"
LEVEL_CHOICES = [
    (LEVEL_INFO, "Informativo"),
    (LEVEL_WARNING, "Atención"),
    (LEVEL_CRITICAL, "Urgente"),
]


class Notification(models.Model):
    """Un aviso para una persona.

    `dedupe_key` es lo que hace que el comando de avisos se pueda correr dos veces
    el mismo día sin duplicar nada: identifica el hecho concreto que se avisa
    («a esta suscripción le quedan 7 días»), no el momento en que se envió.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    # Nula en los avisos que no son de una empresa concreta.
    company = models.ForeignKey(
        "tenants.Company", null=True, blank=True, on_delete=models.CASCADE,
        related_name="notifications", verbose_name="Empresa",
    )
    subscription = models.ForeignKey(
        "billing.Subscription", null=True, blank=True, on_delete=models.CASCADE,
        related_name="notifications",
    )

    kind = models.CharField("Tipo", max_length=40, choices=KIND_CHOICES)
    level = models.CharField("Nivel", max_length=10, choices=LEVEL_CHOICES, default=LEVEL_INFO)
    title = models.CharField("Título", max_length=160)
    body = models.TextField("Mensaje")

    dedupe_key = models.CharField("Clave del hecho", max_length=120)
    read_at = models.DateTimeField("Leído", null=True, blank=True)
    sent_email_at = models.DateTimeField("Correo enviado", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Aviso"
        verbose_name_plural = "Avisos"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "dedupe_key"], name="uniq_notification_user_fact"
            )
        ]
        indexes = [models.Index(fields=["user", "read_at"])]

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def __str__(self):
        return f"{self.user} · {self.title}"
