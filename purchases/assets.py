"""Equipos: la máquina como ficha, no solo como gasto.

Una retroexcavadora no se acaba cuando se paga. Tiene seriales que probar, un
registro que mantener, pólizas que vencen, mantenimientos que cuestan y un
horómetro que dice cuánto ha trabajado. Todo eso vive aquí, y lo que cuesta
—una cuota, un seguro, un taller— se va a Finanzas el día que se paga, no de
golpe el día de la compra.

Lo que cambia de un país a otro no son columnas: es `country_data`, un JSON
validado por esquema, igual que los parámetros legales de la nómina. Así una
empresa de Florida no arrastra veinte casillas del RUNT.
"""
import datetime as dt
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from tenants.models import TenantModel

MONEY = dict(max_digits=14, decimal_places=2)
POSITIVE = [MinValueValidator(Decimal("0.00"))]

# Cómo se consiguió. El alquiler no es un activo: no se deprecia ni se vende,
# pero cuesta todos los meses y hay que saber cuánto.
ACQ_CASH = "cash"
ACQ_CREDIT = "credit"
ACQ_LEASING = "leasing"
ACQ_RENTAL = "rental"
ACQUISITION_CHOICES = [
    (ACQ_CASH, "Contado"),
    (ACQ_CREDIT, "Crédito"),
    (ACQ_LEASING, "Leasing"),
    (ACQ_RENTAL, "Alquiler"),
]

STATUS_ACTIVE = "active"
STATUS_REPAIR = "repair"
STATUS_SOLD = "sold"
STATUS_RETIRED = "retired"
STATUS_CHOICES = [
    (STATUS_ACTIVE, "Activa"),
    (STATUS_REPAIR, "En taller"),
    (STATUS_SOLD, "Vendida"),
    (STATUS_RETIRED, "Dada de baja"),
]

# Qué le pasa a la máquina. Los que llevan `due_on` son los que vencen y se
# avisan; los que llevan costo dejan su gasto en Finanzas.
EVENT_MAINTENANCE = "maintenance"
EVENT_INSURANCE = "insurance"
EVENT_SOAT = "soat"
EVENT_TAX_FILING = "tax_filing"
EVENT_INSTALMENT = "instalment"
EVENT_TRANSFER = "transfer"
EVENT_HOURMETER = "hourmeter"
EVENT_RETIREMENT = "retirement"
# Los que solo existen en un país. El SOAT es colombiano: ofrecérselo a una
# empresa de Florida no es un texto sin traducir, es un trámite que allí no
# existe, y quien lo elija apunta su póliza donde nadie la va a buscar.
EVENTOS_POR_PAIS = {"CO": frozenset({EVENT_SOAT})}

EVENT_CHOICES = [
    (EVENT_MAINTENANCE, "Mantenimiento"),
    (EVENT_INSURANCE, "Póliza de seguro"),
    (EVENT_SOAT, "SOAT"),
    (EVENT_TAX_FILING, "Declaración de bienes"),
    (EVENT_INSTALMENT, "Cuota"),
    (EVENT_TRANSFER, "Traslado de obra"),
    (EVENT_HOURMETER, "Lectura del horómetro"),
    (EVENT_RETIREMENT, "Baja o venta"),
]


def event_choices_for(country: str) -> list[tuple[str, str]]:
    """Los tipos de evento que tienen sentido en ese país.

    Se filtra aquí y no en la pantalla: el que no aplica tampoco se debe poder
    mandar por la API.
    """
    pais = (country or "").upper()
    ajenos = {
        tipo
        for suyos in (EVENTOS_POR_PAIS.keys() - {pais})
        for tipo in EVENTOS_POR_PAIS[suyos]
    }
    return [(valor, texto) for valor, texto in EVENT_CHOICES if valor not in ajenos]


# A partir de cuántos días antes se considera que algo «vence pronto».
AVISO_DIAS = 30


class Asset(TenantModel):
    """Una máquina o equipo de la empresa."""

    name = models.CharField("Nombre", max_length=120, help_text="Cómo la llaman en la obra.")
    brand = models.CharField("Marca", max_length=60, blank=True)
    model = models.CharField("Modelo", max_length=60, blank=True)
    year = models.PositiveIntegerField("Año", null=True, blank=True)
    serial = models.CharField(
        "Serial, VIN o PIN", max_length=60, blank=True,
        help_text="Es lo que prueba de quién es y lo que se denuncia si la roban.",
    )
    engine_serial = models.CharField("Serial del motor", max_length=60, blank=True)

    acquisition = models.CharField(
        "Forma de adquisición", max_length=10, choices=ACQUISITION_CHOICES, default=ACQ_CASH
    )
    purchase = models.ForeignKey(
        "purchases.Purchase", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="assets", verbose_name="Compra",
    )
    supplier = models.ForeignKey(
        "purchases.Supplier", null=True, blank=True, on_delete=models.PROTECT,
        related_name="assets", verbose_name="Proveedor o arrendador",
    )
    cost = models.DecimalField("Costo", **MONEY, validators=POSITIVE, default=Decimal("0"))
    bought_on = models.DateField("Fecha de compra", null=True, blank=True)
    in_service_on = models.DateField(
        "Puesta en servicio", null=True, blank=True,
        help_text="Desde cuándo trabaja. Es cuando empieza a depreciarse.",
    )
    useful_life_months = models.PositiveIntegerField(
        "Vida útil (meses)", null=True, blank=True,
        help_text="La que fije el contador. La aplicación no la decide.",
    )

    project = models.ForeignKey(
        "projects.Project", null=True, blank=True, on_delete=models.PROTECT,
        related_name="assets", verbose_name="Obra actual",
    )
    hourmeter = models.PositiveIntegerField("Horómetro", default=0)
    status = models.CharField("Estado", max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    notes = models.CharField("Observaciones", max_length=250, blank=True)

    # Lo que pide cada país: RUNT, GPS y SOAT en Colombia; condado, cuenta
    # DR-405 y clase MACRS en Estados Unidos. Validado por esquema, no por
    # columnas: así ninguna empresa carga con las casillas de la otra.
    country_data = models.JSONField("Datos del país", default=dict, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Equipo"
        verbose_name_plural = "Equipos"
        ordering = ["name"]
        indexes = [models.Index(fields=["company", "status"])]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "serial"],
                condition=~models.Q(serial=""),
                name="uniq_asset_serial_company",
            )
        ]

    @property
    def is_owned(self) -> bool:
        """¿Es de la empresa? La alquilada no se deprecia ni se da de baja."""
        return self.acquisition != ACQ_RENTAL

    def clean(self):
        if self.in_service_on and self.bought_on and self.in_service_on < self.bought_on:
            raise ValidationError(
                {"in_service_on": "No puede entrar en servicio antes de comprarse."}
            )
        if not self.is_owned and self.useful_life_months:
            raise ValidationError(
                {"useful_life_months": "Una máquina alquilada no se deprecia: no tiene vida útil."}
            )

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        for campo in ("name", "brand", "model"):
            valor = getattr(self, campo)
            if valor:
                setattr(self, campo, " ".join(valor.strip().split()))
        if self.serial:
            self.serial = self.serial.strip().upper()
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        partes = [self.name, self.brand, self.model]
        return " ".join(p for p in partes if p)


class AssetEvent(models.Model):
    """Lo que le pasa a una máquina: un taller, una póliza, una cuota, un traslado.

    El que cuesta deja su gasto en Finanzas **el día que se paga**. Por eso una
    máquina a crédito no entra de golpe: entra cuota a cuota.
    """

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="events")
    type = models.CharField("Tipo", max_length=15, choices=EVENT_CHOICES)
    date = models.DateField("Fecha")
    due_on = models.DateField(
        "Vence el", null=True, blank=True,
        # Sin nombrar un trámite de un solo país: el SOAT no existe en Estados
        # Unidos, y la ayuda lo seguía ofreciendo aunque el tipo ya no estuviera.
        help_text="Para lo que caduca: una póliza, una declaración.",
    )
    cost = models.DecimalField("Costo", **MONEY, validators=POSITIVE, null=True, blank=True)
    hourmeter = models.PositiveIntegerField("Horómetro", null=True, blank=True)
    notes = models.CharField("Detalle", max_length=250, blank=True)

    expense = models.OneToOneField(
        "finance.ProjectExpense", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="asset_event", verbose_name="Gasto en Finanzas",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Evento del equipo"
        verbose_name_plural = "Eventos del equipo"
        ordering = ["-date", "-id"]

    @property
    def days_left(self) -> int | None:
        """Días hasta el vencimiento. Negativo si ya pasó."""
        if not self.due_on:
            return None
        from django.utils import timezone

        return (self.due_on - timezone.localdate()).days

    def clean(self):
        if self.due_on and self.date and self.due_on < self.date:
            raise ValidationError({"due_on": "No puede vencer antes de empezar."})

    def __str__(self):
        return f"{self.asset} · {self.get_type_display()} · {self.date}"


def proximos_vencimientos(dias: int = AVISO_DIAS) -> list[AssetEvent]:
    """Lo que vence pronto o ya venció, de los equipos que siguen en uso.

    Solo el último de cada tipo y máquina: renovar una póliza no borra la
    anterior, y avisar de la vieja sería ruido.

    El evento no lleva `company_id` —lo lleva su máquina—, así que se filtra
    por `Asset.objects`, que sí es del inquilino. Sin eso, una empresa vería
    los vencimientos de la otra.
    """
    from django.utils import timezone

    hoy = timezone.localdate()
    limite = hoy + dt.timedelta(days=dias)
    eventos = (
        AssetEvent.objects.filter(
            due_on__isnull=False,
            asset__in=Asset.objects.filter(status__in=(STATUS_ACTIVE, STATUS_REPAIR)),
        )
        .select_related("asset")
        .order_by("asset_id", "type", "-due_on")
    )
    # Primero se elige el último de cada tipo y máquina, y **después** se mira
    # si cae dentro del plazo. Al revés —filtrando por fecha antes— renovar el
    # SOAT para el año que viene no callaría el aviso del que está venciendo:
    # el nuevo se quedaría fuera del plazo y el viejo seguiría siendo el único
    # candidato. Es justo lo contrario de lo que se quiere.
    ultimos: dict[tuple[int, str], AssetEvent] = {}
    for evento in eventos:
        ultimos.setdefault((evento.asset_id, evento.type), evento)
    return sorted(
        (e for e in ultimos.values() if e.due_on <= limite), key=lambda e: e.due_on
    )
