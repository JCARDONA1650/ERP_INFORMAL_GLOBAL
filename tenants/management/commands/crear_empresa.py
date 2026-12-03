"""Crea una empresa y, si se pide, su primer Administrador.

Es el punto de entrada para poner en marcha un cliente nuevo mientras el panel de
Super Admin (fase 3) no existe:

    python manage.py crear_empresa "Construcciones Andinas S.A.S." andinas --pais CO \
        --admin co.admin
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.db import transaction

from accounts.user_admin import generate_temp_password
from tenants.models import COUNTRY_CHOICES, ROLE_ADMINISTRADOR, Company
from tenants.services import set_role

User = get_user_model()
COUNTRIES = [code for code, _ in COUNTRY_CHOICES]


class Command(BaseCommand):
    help = "Crea una empresa (y opcionalmente su primer Administrador)."

    def add_arguments(self, parser):
        parser.add_argument("nombre")
        parser.add_argument("slug", help="Identificador en la URL: /<slug>/inicio")
        parser.add_argument("--pais", choices=COUNTRIES, default="CO")
        parser.add_argument("--admin", help="Usuario Administrador a crear o a vincular")
        parser.add_argument("--email", default="")

    @transaction.atomic
    def handle(self, *args, **options):
        slug = options["slug"]
        if Company.objects.filter(slug=slug).exists():
            raise CommandError(f"Ya existe una empresa con el identificador «{slug}».")

        company = Company.objects.create(
            name=options["nombre"], slug=slug, country=options["pais"],
            currency="", timezone="", contact_email=options["email"],
        )
        self.stdout.write(self.style.SUCCESS(
            f"Empresa creada: {company.name} · /{company.slug} · "
            f"{company.country} · {company.currency} · {company.timezone}"
        ))

        username = options.get("admin")
        if not username:
            return

        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            temp = generate_temp_password()
            user = User.objects.create_user(username=username, password=temp, email=options["email"])
            # Contraseña temporal: debe cambiarla al primer ingreso.
            from accounts.models import UserProfile

            UserProfile.objects.update_or_create(user=user, defaults={"must_change_password": True})
            self.stdout.write(self.style.WARNING(
                f"Administrador «{username}» creado. Contraseña temporal: {temp}\n"
                "Se muestra una sola vez y debe cambiarse al ingresar."
            ))
        else:
            self.stdout.write(f"Usuario «{username}» ya existía: se le añade la membresía.")

        set_role(user, company, ROLE_ADMINISTRADOR)
        self.stdout.write(self.style.SUCCESS(f"{username} es Administrador de {company.name}."))
