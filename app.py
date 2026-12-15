"""Punto de entrada de la aplicación Flask."""

import os
import click
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, render_template
from flask_wtf.csrf import CSRFProtect

from config import (
    Config,
    DevelopmentConfig,
    TestingConfig,
    clave_de_sesion_para_entorno,
)
from database import inicializar_base_datos
from controllers.administradores import administradores_bp
from controllers.autenticacion import autenticacion_bp
from controllers.ciudadanos import ciudadanos_bp
from controllers.incidencias import incidencias_bp
from services.gestor_datos import promover_usuario_a_administrador


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

csrf = CSRFProtect()


def crear_aplicacion(configuracion=None):
    """Crea y configura una instancia independiente de Flask."""
    aplicacion = Flask(__name__)

    entorno = os.getenv("FLASK_ENV", "development").lower()
    configuraciones = {
        "development": DevelopmentConfig,
        "testing": TestingConfig,
        "production": Config,
    }
    clase_configuracion = configuraciones.get(entorno, DevelopmentConfig)
    aplicacion.config.from_object(clase_configuracion)

    if configuracion is not None:
        if isinstance(configuracion, dict):
            aplicacion.config.update(configuracion)
        else:
            aplicacion.config.from_object(configuracion)

    aplicacion.config["SECRET_KEY"] = clave_de_sesion_para_entorno(
        entorno,
        aplicacion.config.get("SECRET_KEY"),
    )
    inicializar_base_datos(aplicacion.config["DATABASE_PATH"])
    csrf.init_app(aplicacion)
    aplicacion.register_blueprint(autenticacion_bp)
    aplicacion.register_blueprint(ciudadanos_bp)
    aplicacion.register_blueprint(administradores_bp)
    aplicacion.register_blueprint(incidencias_bp)

    @aplicacion.get("/")
    def inicio():
        return render_template("index.html")

    @aplicacion.errorhandler(403)
    def acceso_prohibido(error):
        return render_template("errores/403.html"), 403

    @aplicacion.errorhandler(404)
    def pagina_no_encontrada(error):
        return render_template("errores/404.html"), 404

    @aplicacion.errorhandler(500)
    def error_interno(error):
        aplicacion.logger.error("Error interno al atender una solicitud.")
        return render_template("errores/500.html"), 500

    @aplicacion.cli.command("promover-admin")
    @click.argument("correo")
    def promover_admin(correo):
        """Asigna rol administrador a una cuenta registrada por consola."""
        promovido = promover_usuario_a_administrador(
            aplicacion.config["DATABASE_PATH"],
            correo,
        )
        if not promovido:
            raise click.ClickException(
                "No existe una cuenta registrada con ese correo."
            )
        click.echo("La cuenta fue promovida a administrador.")

    return aplicacion


app = crear_aplicacion()


if __name__ == "__main__":
    app.run()
