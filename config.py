"""Configuración central de la aplicación Flask."""

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Configuración base compartida por todos los entornos."""

    SECRET_KEY = os.getenv("SECRET_KEY")
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = True
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8
    WTF_CSRF_ENABLED = True
    DATABASE_PATH = str(BASE_DIR / os.getenv(
        "DATABASE_PATH",
        "database/incidencias.db",
    ))
    MAKE_CRITICAL_WEBHOOK_URL = os.getenv(
        "MAKE_CRITICAL_WEBHOOK_URL",
        "",
    )
    MAKE_RESOLVED_WEBHOOK_URL = os.getenv(
        "MAKE_RESOLVED_WEBHOOK_URL",
        "",
    )
    MAKE_CRITICAL_CATEGORIES = tuple(
        categoria.strip()
        for categoria in os.getenv("MAKE_CRITICAL_CATEGORIES", "").split(",")
        if categoria.strip()
    )
    MAP_TILE_URL = os.getenv(
        "MAP_TILE_URL",
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    )


class DevelopmentConfig(Config):
    """Configuración utilizada durante el desarrollo local."""

    DEBUG = True
    SESSION_COOKIE_SECURE = False


class TestingConfig(Config):
    """Configuración independiente para las pruebas automatizadas."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    SECRET_KEY = "clave-segura-exclusiva-para-pruebas"


CLAVES_DE_EJEMPLO = {
    "",
    "clave-local-temporal",
    "cambiar-esta-clave-en-desarrollo",
    "genera-una-clave-secreta-larga-y-aleatoria",
}


def clave_de_sesion_para_entorno(entorno: str, clave_configurada: str | None) -> str:
    """Rechaza claves de ejemplo en producción y genera una clave local efímera."""
    clave = (clave_configurada or "").strip()
    if clave not in CLAVES_DE_EJEMPLO:
        return clave
    if entorno == "production":
        raise RuntimeError(
            "Configura una SECRET_KEY segura en .env antes de iniciar producción."
        )
    if entorno == "testing":
        return TestingConfig.SECRET_KEY
    return secrets.token_hex(32)
