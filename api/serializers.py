import logging

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.roles import roles_of
from accounts.user_admin import must_change_password
from tenants.services import companies_for, role_in

logger = logging.getLogger("accounts")


class CompanySerializer(serializers.Serializer):
    """Empresa a la que el usuario puede entrar, con su rol allí."""

    slug = serializers.CharField()
    name = serializers.CharField()
    country = serializers.CharField()
    currency = serializers.CharField()
    language = serializers.CharField()
    timezone = serializers.CharField()
    role = serializers.SerializerMethodField()

    def get_role(self, company) -> str | None:
        user = self.context["user"]
        return "SuperAdmin" if user.is_superuser else role_in(user, company)


class UserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    full_name = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    companies = serializers.SerializerMethodField()
    is_superuser = serializers.BooleanField()
    must_change_password = serializers.SerializerMethodField()

    def get_full_name(self, user) -> str:
        return user.get_full_name() or user.get_username()

    def get_must_change_password(self, user) -> bool:
        return must_change_password(user)

    def get_roles(self, user) -> list[str]:
        """Roles en la empresa de la petición. Vacío en las rutas sin empresa."""
        return roles_of(user)

    def get_companies(self, user) -> list[dict]:
        """Empresas a las que puede entrar. El frontend elige con cuál trabajar."""
        return CompanySerializer(
            companies_for(user), many=True, context={"user": user}
        ).data


class LoginSerializer(TokenObtainPairSerializer):
    """Login JWT: devuelve tokens y el usuario con sus empresas; registra fallos sin la clave.

    El token no lleva los roles: ahora dependen de la empresa y un token es global.
    El rol se comprueba en el servidor en cada petición, contra la membresía.
    """

    def validate(self, attrs):
        try:
            data = super().validate(attrs)
        except Exception:
            logger.warning("API: acceso fallido usuario=%s", attrs.get(self.username_field, ""))
            raise
        # Quien ya no pertenece a ninguna empresa activa no entra. Antes la
        # sesión se abría igual y la persona quedaba dentro, sin empresas que
        # elegir y sin que nada le dijera por qué: no era una fuga, pero sí un
        # usuario desactivado al que seguía sirviéndole su contraseña.
        if not self.user.is_superuser and not companies_for(self.user).exists():
            logger.warning(
                "API: acceso de usuario sin empresa activa usuario=%s", self.user.get_username()
            )
            raise serializers.ValidationError(
                "Tu usuario está desactivado o no pertenece a ninguna empresa activa. "
                "Habla con el administrador de tu empresa."
            )
        data["user"] = UserSerializer(self.user).data
        logger.info("API: acceso correcto usuario=%s", self.user.get_username())
        return data
