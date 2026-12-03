"""Base de pruebas de la API multiempresa.

Las utilidades viven en `tenants.testing` para que cualquier app pueda usarlas;
aquí solo se combina el mixin con `APITestCase` de DRF.
"""
from rest_framework.test import APITestCase

from tenants.testing import DEFAULT_SLUG, TenantTestMixin, api, make_company

__all__ = ["TenantAPITestCase", "api", "make_company", "DEFAULT_SLUG"]


class TenantAPITestCase(TenantTestMixin, APITestCase):
    """`APITestCase` con una empresa de prueba creada y activa.

    Las subclases que definan `setUpTestData` deben llamar primero a
    `super().setUpTestData()`: la empresa tiene que existir antes de crear
    proyectos, trabajadores o roles.
    """
