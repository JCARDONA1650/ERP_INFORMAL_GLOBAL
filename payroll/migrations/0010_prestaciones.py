"""Periodos de prestaciones: prima, cesantías, intereses, vacaciones y liquidación.

Dos cambios. El primero, el régimen entra en la unicidad del periodo: la prima
del segundo semestre y las cesantías del año pueden coincidir en fechas y son
cosas distintas. El segundo, un periodo puede decidir si su costo va a Finanzas,
porque el de una prima ya entró mes a mes como provisión.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("payroll", "0009_payrollline_deductions_amount_and_more")]

    operations = [
        migrations.AddField(
            model_name="payrollperiod",
            name="posts_expense",
            field=models.BooleanField(
                blank=True, default=None, null=True, verbose_name="Llevar el costo a Finanzas"
            ),
        ),
        migrations.AlterField(
            model_name="payrollperiod",
            name="regime",
            field=models.CharField(
                choices=[
                    ("informal", "Informal (horas × tarifa)"),
                    ("us_hourly", "Estados Unidos por hora"),
                    ("co_formal", "Colombia nómina legal"),
                    ("co_prima", "Colombia · prima de servicios"),
                    ("co_cesantias", "Colombia · cesantías"),
                    ("co_intereses", "Colombia · intereses de cesantías"),
                    ("co_vacaciones", "Colombia · vacaciones"),
                    ("co_liquidacion", "Colombia · liquidación definitiva"),
                ],
                default="informal",
                max_length=20,
                verbose_name="Modo de liquidación",
            ),
        ),
        migrations.RemoveConstraint(model_name="payrollperiod", name="uniq_period_project"),
        migrations.RemoveConstraint(model_name="payrollperiod", name="uniq_period_all_projects"),
        migrations.AddConstraint(
            model_name="payrollperiod",
            constraint=models.UniqueConstraint(
                fields=("company", "start_date", "end_date", "project", "regime"),
                name="uniq_period_project",
            ),
        ),
        migrations.AddConstraint(
            model_name="payrollperiod",
            constraint=models.UniqueConstraint(
                condition=models.Q(("project__isnull", True)),
                fields=("company", "start_date", "end_date", "regime"),
                name="uniq_period_all_projects",
            ),
        ),
    ]
