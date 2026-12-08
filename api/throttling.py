"""Límite de intentos de ingreso.

El tope general para quien no tiene sesión (`anon`, 30/min) no sirve aquí: con
él, probar contraseñas es gratis hasta treinta veces por minuto y por IP, y
nada impide repartir el intento entre muchas IP contra una misma cuenta.

Se cuentan dos cosas distintas, y basta con que una se pase:

- **por IP**, para que un equipo no pruebe cuentas en serie. El tope deja
  margen a una oficina entera detrás de la misma salida a internet;
- **por nombre de usuario**, para que una cuenta concreta no se pueda atacar
  desde muchas IP. Este es el que de verdad frena el ataque.

Se cuentan los intentos, no los fallos: es lo que DRF sabe hacer sin guardar
estado propio, y entrar bien cinco veces por minuto con el mismo usuario no es
un caso real.
"""
from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle


class LoginIPThrottle(AnonRateThrottle):
    scope = "login_ip"


class LoginUsuarioThrottle(SimpleRateThrottle):
    scope = "login_usuario"

    def get_cache_key(self, request, view):
        usuario = (request.data.get("username") or "").strip().lower() if hasattr(request, "data") else ""
        if not usuario:
            # Sin nombre de usuario no hay nada que proteger: lo frena el tope por IP.
            return None
        return self.cache_format % {"scope": self.scope, "ident": usuario}
