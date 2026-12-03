"""La empresa pasa a ser obligatoria, una vez asignada a los datos existentes.

Va después de `tenants.0002_backfill_company`, que es quien rellena la columna.
"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0002_backfill_company"),
        ("finance", "0003_projectexpense_company_projectincome_company"),
    ]

    operations = [
        migrations.AlterField(
            model_name="projectexpense",
            name="company",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="%(app_label)s_%(class)s_set",
                to="tenants.company",
                verbose_name="Empresa",
            ),
        ),
        migrations.AlterField(
            model_name="projectincome",
            name="company",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="%(app_label)s_%(class)s_set",
                to="tenants.company",
                verbose_name="Empresa",
            ),
        ),
    ]
