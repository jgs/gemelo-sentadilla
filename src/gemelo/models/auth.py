"""Usuarios y roles del panel y de la API (REQ-0056).

Tres roles, de menos a más:

- ``observador``: solo lectura (panel, estado, validación, eventos).
- ``operador``: además registra entradas y lanza simulaciones (POST /input, /demo, /simulate,
  /mod001/predict, /mod002/predict, /mod003/check).
- ``administrador``: además consulta el registro de incidencias (GET /incidents).

Autenticación HTTP Basic (el navegador la pide sola y la recuerda también para /events). Las contraseñas se
leen de variables de entorno (``PANEL_PASSWORD_<ROL>``, en ``.env``); los valores por defecto son solo para el
laboratorio y están documentados en docs/08_Despliegue_y_operacion.md. ``GEMELO_AUTH=0`` la desactiva (pruebas).
``/health`` queda abierto para la comprobación de salud de Docker.
"""

from __future__ import annotations

import base64
import hmac
import os

ROLES = ("observador", "operador", "administrador")
DEFAULTS = {"observador": "observador", "operador": "operador", "administrador": "administrador"}
OPEN_PATHS = {"/health"}
ADMIN_PATHS = {"/incidents"}


def enabled() -> bool:
    return os.environ.get("GEMELO_AUTH", "1") != "0"


def users() -> dict[str, str]:
    return {r: os.environ.get(f"PANEL_PASSWORD_{r.upper()}", DEFAULTS[r]) for r in ROLES}


def role_of(header: str | None) -> str | None:
    """Rol del usuario si las credenciales Basic son válidas; None si no."""
    if not header or not header.lower().startswith("basic "):
        return None
    try:
        user, _, pw = base64.b64decode(header[6:]).decode("utf-8").partition(":")
    except (ValueError, UnicodeDecodeError):
        return None
    expected = users().get(user)
    return user if expected is not None and hmac.compare_digest(pw, expected) else None


def required_role(method: str, path: str) -> str | None:
    if path in OPEN_PATHS:
        return None
    if path in ADMIN_PATHS:
        return "administrador"
    if method in {"GET", "HEAD"}:
        return "observador"
    return "operador"


def allowed(role: str, needed: str) -> bool:
    return ROLES.index(role) >= ROLES.index(needed)
