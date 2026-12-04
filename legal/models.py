"""Parámetros legales por país y por fecha.

El salario mínimo, los topes y los porcentajes cambian cada año. Si viven en el
código, cada enero hay que desplegar una versión nueva para poder liquidar —y
quien tiene que actualizarlos (el área de nómina) no puede hacerlo—. Aquí son
datos: el Super Admin carga el juego del año y la nómina usa el que estaba
vigente en la fecha que se liquida, no el de hoy.

Eso último importa: recalcular en marzo una quincena de diciembre tiene que dar
el mismo resultado que daba en diciembre.
"""
from django.core.exceptions import ValidationError
from django.db import models

from tenants.models import COUNTRY_CHOICES


class LegalParameterSet(models.Model):
    """Juego de valores legales de un país, vigente desde una fecha."""

    country = models.CharField("País", max_length=2, choices=COUNTRY_CHOICES)
    name = models.CharField("Nombre", max_length=80, help_text="Por ejemplo: «Colombia 2026».")
    effective_from = models.DateField("Vigente desde")
    values = models.JSONField("Valores", default=dict)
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
                fields=["country", "effective_from"], name="uniq_legal_country_date"
            )
        ]

    def clean(self):
        if not isinstance(self.values, dict):
            raise ValidationError({"values": "Los valores deben ser un objeto."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_country_display()} · {self.name} (desde {self.effective_from})"
