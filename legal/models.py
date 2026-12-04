"""Parámetros legales por país y por fecha.

El salario mínimo, los topes y los porcentajes cambian cada año. Si viven en el
código, cada enero hay que desplegar una versión nueva para poder liquidar —y
quien tiene que actualizarlos, el área de nómina, no puede hacerlo—. Aquí son
datos, y en **dos niveles**:

- `company` nulo: los valores oficiales del país, que publica la plataforma y
  heredan todas las empresas de ese país.
- `company` con empresa: los valores propios de esa empresa, que mandan sobre
  los oficiales. Los edita su área de nómina sin afectar a nadie más.

Ese segundo nivel existe por dos razones. La primera es práctica: si en enero la
plataforma no ha cargado el salario mínimo nuevo, el cliente no tiene por qué
quedarse esperando. La segunda es que no todo es igual para todos: la clase de
riesgo de ARL o la exoneración del artículo 114-1 dependen de la empresa.

La nómina usa el juego vigente **en la fecha que se liquida**, no el de hoy:
recalcular en marzo una quincena de diciembre tiene que dar el mismo resultado
que daba en diciembre.
"""
from django.core.exceptions import ValidationError
from django.db import models

from tenants.models import COUNTRY_CHOICES


class LegalParameterSet(models.Model):
    """Juego de valores legales vigente desde una fecha."""

    # Nulo = valores oficiales del país, de la plataforma. Con empresa = los suyos.
    company = models.ForeignKey(
        "tenants.Company",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="legal_parameters",
        verbose_name="Empresa",
        help_text="Vacío: valores oficiales del país que heredan todas las empresas.",
    )
    country = models.CharField("País", max_length=2, choices=COUNTRY_CHOICES)
    name = models.CharField("Nombre", max_length=80, help_text="Por ejemplo: «Colombia 2026».")
    effective_from = models.DateField("Vigente desde")
    # `blank=True` es necesario: sin él, Django trata `{}` como vacío y un juego
    # recién creado —antes de escribirle el primer valor— no se podría guardar.
    values = models.JSONField("Valores", default=dict, blank=True)
    notes = models.TextField("Notas", blank=True)
    active = models.BooleanField("Activo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Juego de parámetros legales"
        verbose_name_plural = "Juegos de parámetros legales"
        ordering = ["country", "-effective_from"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "country", "effective_from"],
                name="uniq_legal_company_country_date",
            ),
            # En PostgreSQL NULL != NULL: se refuerza el caso "valores del país".
            models.UniqueConstraint(
                fields=["country", "effective_from"],
                condition=models.Q(company__isnull=True),
                name="uniq_legal_official_country_date",
            ),
        ]

    def clean(self):
        if not isinstance(self.values, dict):
            raise ValidationError({"values": "Los valores deben ser un objeto."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_official(self) -> bool:
        """¿Son los valores del país o los propios de una empresa?"""
        return self.company_id is None

    def __str__(self):
        ambito = "oficial" if self.is_official else self.company.slug
        return f"{self.get_country_display()} · {self.name} ({ambito}, desde {self.effective_from})"
