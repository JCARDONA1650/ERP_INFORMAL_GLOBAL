"""El membrete de la empresa: cómo se ve lo que se descarga.

Un desprendible de nómina que sale con el logo de la empresa deja de parecer
una impresión de una prueba y pasa a ser un documento que se le entrega a un
trabajador o a un banco.

No es un editor de plantillas. No se mueven cajas ni se eligen tipografías: se
cargan unos datos y el membrete se arma solo. Un editor libre produce
documentos rotos y soporte infinito.
"""
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from tenants.models import TenantModel, document_label

# Lo que cabe en una cabecera sin empujar la tabla a la página siguiente.
MAX_BYTES = 2 * 1024 * 1024
MAX_LADO = 3000

color_hex = RegexValidator(
    r"^#[0-9A-Fa-f]{6}$", "Escribe un color en formato #RRGGBB, por ejemplo #2F6FB0."
)


def _ruta_logo(instancia, nombre):
    return f"membrete/{instancia.company_id}/logo_{nombre}"


def _ruta_firma(instancia, nombre):
    return f"membrete/{instancia.company_id}/firma_{nombre}"


class Letterhead(TenantModel):
    """La plantilla de la empresa. Una, no más."""

    logo = models.ImageField("Logo", upload_to=_ruta_logo, blank=True, null=True)

    # La firma es una imagen escaneada, lo mismo que lleva hoy un desprendible
    # en papel. **No es una firma digital** y en ningún sitio se dice que lo
    # sea: confundirlo es de las cosas que después se usan en una discusión.
    signature_image = models.ImageField(
        "Firma escaneada", upload_to=_ruta_firma, blank=True, null=True
    )
    signature_name = models.CharField("Quién firma", max_length=120, blank=True)
    signature_title = models.CharField("Cargo de quien firma", max_length=120, blank=True)
    show_signature_in_payroll = models.BooleanField(
        "Firmar los desprendibles de nómina", default=True,
        help_text="La firma solo sale en la nómina, nunca en los demás reportes.",
    )

    accent_color = models.CharField(
        "Color de acento", max_length=7, default="#2F6FB0", validators=[color_hex]
    )

    # Lo que va bajo el nombre de la empresa. Vacío = se leen los datos de la
    # empresa, que ya los tiene: no se teclea dos veces lo mismo.
    header_lines = models.CharField(
        "Líneas de la cabecera", max_length=300, blank=True,
        help_text="Una por renglón. Si lo dejas vacío se usan los datos de la empresa.",
    )
    footer_text = models.CharField("Texto del pie", max_length=200, blank=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Membrete"
        verbose_name_plural = "Membretes"
        constraints = [
            models.UniqueConstraint(fields=["company"], name="uniq_letterhead_company")
        ]

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        self.accent_color = (self.accent_color or "#2F6FB0").upper()
        for campo in ("signature_name", "signature_title", "footer_text"):
            valor = getattr(self, campo)
            if valor:
                setattr(self, campo, " ".join(valor.strip().split()))
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    # ── lo que lee el renderizador ──

    def lineas(self) -> list[str]:
        """Lo que va bajo el nombre de la empresa, ya resuelto."""
        if self.header_lines.strip():
            return [l.strip() for l in self.header_lines.splitlines() if l.strip()]
        empresa = self.company
        if empresa is None:
            return []
        etiqueta = document_label(empresa.country)
        documento = f"{etiqueta} {empresa.tax_id}".strip() if empresa.tax_id else ""
        contacto = " · ".join(
            x for x in (empresa.contact_phone, empresa.contact_email) if x
        )
        return [x for x in (documento, empresa.address, contacto) if x]

    @property
    def firma_lista(self) -> bool:
        """Con el nombre basta, y con la imagen sola también.

        La imagen es opcional porque en obra lo normal es imprimir el
        desprendible y firmarlo a mano: para eso hace falta la raya con el
        nombre debajo, no una firma escaneada. Y el nombre es opcional porque
        exigirlo **antes** de poder subir la imagen convierte el formulario en
        una trampa: se sube lo que se tiene y se completa después.
        """
        return bool(self.signature_name or self.signature_image)

    def __str__(self):
        return f"Membrete de {self.company.name}" if self.company_id else "Membrete"


def for_company(company) -> "Letterhead | None":
    """La plantilla de una empresa, o nada si no la ha configurado.

    Sin plantilla los documentos salen como salían: nadie se queda sin poder
    descargar por no haber subido un logo.
    """
    if company is None:
        return None
    return Letterhead.all_objects.filter(company=company).first()
