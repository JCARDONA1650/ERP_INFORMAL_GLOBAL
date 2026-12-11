"""
Configuración de Django para INFORMAL ERP.

Toda la configuración sensible se lee de variables de entorno (.env).
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    """Convierte una variable 'a,b,c' en lista, ignorando vacíos."""
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# ───────────────── Seguridad ─────────────────
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-insecure-key"
    else:
        raise ImproperlyConfigured(
            "Define DJANGO_SECRET_KEY en el entorno (.env) cuando DEBUG está desactivado."
        )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# URL pública del frontend: se usa para armar el enlace del QR de marcación.
FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://localhost:4300").rstrip("/")

# CORS: orígenes permitidos del frontend Angular (ej. http://localhost:4300)
CORS_ALLOWED_ORIGINS = env_list("DJANGO_CORS_ALLOWED_ORIGINS")

# Cookies seguras solo fuera de desarrollo
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = True

# Producción detrás de un proxy HTTPS (nginx/Caddy/Traefik). Todo se activa por entorno.
if os.getenv("DJANGO_BEHIND_PROXY", "0") == "1":
    # Confía en X-Forwarded-Proto SOLO si el proxy lo fija; el contenedor no se expone directo.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = (not DEBUG) and os.getenv("DJANGO_SSL_REDIRECT", "0") == "1"
SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]  # el healthcheck interno usa http
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0"))  # 0 = desactivado
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# ───────────────── Aplicaciones ─────────────────
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "tenants",
    "legal",
    "billing",
    "notifications",
    "superadmin",
    "accounts",
    "workers",
    "projects",
    "attendance",
    "payroll",
    "finance",
    "purchases",
    "reports",
    "api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Resuelve la empresa del slug de la URL antes de llegar a la vista.
    "tenants.middleware.TenantMiddleware",
    # Y corta el paso si esa empresa no tiene el plan vigente.
    "billing.middleware.SubscriptionGuardMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"
WSGI_APPLICATION = "core.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ───────────────── Base de datos (PostgreSQL) ─────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "erp_informal"),
        "USER": os.getenv("POSTGRES_USER", "erp_informal"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
        "HOST": os.getenv("POSTGRES_HOST", "localhost"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
    }
}

# ───────────────── Autenticación ─────────────────
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

# ───────────────── Internacionalización ─────────────────
LANGUAGE_CODE = "es"
# Base neutra: cada empresa activa la suya en cada petición (TenantMiddleware).
# Esto solo aplica fuera de una petición: consola, comandos y panel de Django.
TIME_ZONE = os.getenv("DJANGO_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

# ───────────────── Estáticos y media ─────────────────
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ───────────────── API REST (DRF + JWT) ─────────────────
from datetime import timedelta  # noqa: E402

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.authentication.ForcedChangeJWTAuthentication",
    ],
    # Todo endpoint exige sesión JWT salvo que declare lo contrario.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "EXCEPTION_HANDLER": "api.exceptions.api_exception_handler",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "api.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "30/min",
        "scan": "120/min",
        "geocode": "30/min",
        # Ingreso: ver api/throttling.py. Por IP queda holgado para una oficina
        # entera; por usuario, apretado, que es donde se prueba contraseñas.
        "login_ip": os.getenv("DJANGO_LOGIN_RATE_IP", "20/min"),
        "login_usuario": os.getenv("DJANGO_LOGIN_RATE_USER", "5/min"),
    },
}

# ───────────────── Caché ─────────────────
# El tope de intentos de ingreso se cuenta aquí. En desarrollo basta la memoria
# del proceso; con varios procesos (gunicorn) cada uno llevaría su propia cuenta
# y el tope real sería el doble o el triple, así que en producción se apunta a
# Redis con DJANGO_REDIS_URL.
_REDIS_URL = os.getenv("DJANGO_REDIS_URL", "")
CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": _REDIS_URL}
        if _REDIS_URL
        else {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "erp-global",
        }
    )
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ───────────────── Buscador de direcciones (Nominatim / OpenStreetMap) ─────────────────
# Se consulta desde el servidor (User-Agent propio, caché y límite de uso, como pide la política de OSM).
GEOCODER_URL = os.getenv("GEOCODER_URL", "https://nominatim.openstreetmap.org")
GEOCODER_USER_AGENT = os.getenv(
    "GEOCODER_USER_AGENT", "ERP-INFORMAL/1.0 (proyecto academico UNAD; github.com/JCARDONA1650/ERP_INFORMAL)"
)
GEOCODER_COUNTRIES = os.getenv("GEOCODER_COUNTRIES", "us")  # códigos ISO separados por coma

# ───────────────── Correo ─────────────────
# En desarrollo los avisos se imprimen en la consola; en producción se configura
# el SMTP por entorno. Un fallo de correo nunca pierde el aviso: ya está guardado.
EMAIL_BACKEND = os.getenv(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "INFORMAL ERP <no-reply@informalerp.local>")

# ───────────────── Logging ─────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "loggers": {
        "accounts": {"handlers": ["console"], "level": "INFO"},
        "billing": {"handlers": ["console"], "level": "INFO"},
        "notifications": {"handlers": ["console"], "level": "INFO"},
    },
}
