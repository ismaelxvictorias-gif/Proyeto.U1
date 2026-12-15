"""Registro, inicio de sesión, cierre y autorización por rol."""

import re
import sqlite3
from functools import wraps
from typing import Callable, TypeVar

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    session,
    url_for,
)
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, EqualTo, Length, Regexp, ValidationError

from models.usuario import Usuario
from services.gestor_datos import (
    crear_usuario,
    obtener_usuario_por_correo,
    obtener_usuario_por_id,
)


autenticacion_bp = Blueprint("autenticacion", __name__, url_prefix="/auth")
Vista = TypeVar("Vista", bound=Callable)
PATRON_CORREO = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def validar_contrasena_segura(formulario, campo) -> None:
    """Exige longitud y combinación de distintos tipos de caracteres."""
    contrasena = campo.data or ""
    requisitos = (
        (len(contrasena) >= 10, "Debe tener al menos 10 caracteres."),
        (re.search(r"[a-z]", contrasena), "Debe incluir una letra minúscula."),
        (re.search(r"[A-Z]", contrasena), "Debe incluir una letra mayúscula."),
        (re.search(r"\d", contrasena), "Debe incluir un número."),
        (re.search(r"[^A-Za-z0-9]", contrasena), "Debe incluir un símbolo."),
    )
    for valido, mensaje in requisitos:
        if not valido:
            raise ValidationError(mensaje)


class FormularioRegistro(FlaskForm):
    """Campos y validaciones del alta de ciudadanos."""

    nombre = StringField(
        "Nombre completo",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    correo = StringField(
        "Correo electrónico",
        validators=[
            DataRequired(),
            Length(max=254),
            Regexp(PATRON_CORREO, message="Ingresa un correo válido."),
        ],
    )
    contrasena = PasswordField(
        "Contraseña",
        validators=[DataRequired(), validar_contrasena_segura],
    )
    confirmar_contrasena = PasswordField(
        "Confirmar contraseña",
        validators=[
            DataRequired(),
            EqualTo("contrasena", message="Las contraseñas no coinciden."),
        ],
    )
    enviar = SubmitField("Crear cuenta")


class FormularioInicioSesion(FlaskForm):
    """Campos y validaciones del inicio de sesión."""

    correo = StringField(
        "Correo electrónico",
        validators=[
            DataRequired(),
            Length(max=254),
            Regexp(PATRON_CORREO, message="Ingresa un correo válido."),
        ],
    )
    contrasena = PasswordField("Contraseña", validators=[DataRequired()])
    enviar = SubmitField("Iniciar sesión")


def usuario_actual() -> Usuario | None:
    """Recupera el usuario desde SQLite; no confía en un rol de la sesión."""
    if not hasattr(g, "usuario_actual"):
        id_usuario = session.get("usuario_id")
        if not isinstance(id_usuario, int):
            g.usuario_actual = None
        else:
            g.usuario_actual = obtener_usuario_por_id(
                current_app.config["DATABASE_PATH"],
                id_usuario,
            )
    return g.usuario_actual


def requiere_autenticacion(vista: Vista) -> Vista:
    """Redirige a la pantalla de acceso si no hay sesión válida."""

    @wraps(vista)
    def vista_protegida(*args, **kwargs):
        if usuario_actual() is None:
            session.clear()
            flash("Inicia sesión para continuar.", "info")
            return redirect(url_for("autenticacion.iniciar_sesion"))
        return vista(*args, **kwargs)

    return vista_protegida


def requiere_rol(*roles_permitidos: str):
    """Permite la vista solo a los roles declarados."""

    def decorador(vista: Vista) -> Vista:
        @wraps(vista)
        @requiere_autenticacion
        def vista_por_rol(*args, **kwargs):
            usuario = usuario_actual()
            if usuario is None or usuario.rol not in roles_permitidos:
                abort(403)
            return vista(*args, **kwargs)

        return vista_por_rol

    return decorador


@autenticacion_bp.get("/registro")
@autenticacion_bp.post("/registro")
def registro():
    """Registra ciudadanos; el formulario nunca permite asignar roles."""
    if usuario_actual() is not None:
        return redirect(url_for("autenticacion.destino_por_rol"))

    formulario = FormularioRegistro()
    if formulario.validate_on_submit():
        try:
            usuario = crear_usuario(
                current_app.config["DATABASE_PATH"],
                formulario.nombre.data,
                formulario.correo.data,
                generate_password_hash(formulario.contrasena.data),
            )
        except sqlite3.IntegrityError:
            formulario.correo.errors.append(
                "Ya existe una cuenta con ese correo electrónico."
            )
        else:
            session.clear()
            session["usuario_id"] = usuario.id
            session.permanent = True
            flash("Tu cuenta fue creada correctamente.", "success")
            return redirect(url_for("ciudadanos.dashboard"))

    return render_template("auth/registro.html", formulario=formulario)


@autenticacion_bp.get("/iniciar-sesion")
@autenticacion_bp.post("/iniciar-sesion")
def iniciar_sesion():
    """Valida credenciales y crea una sesión nueva."""
    if usuario_actual() is not None:
        return redirect(url_for("autenticacion.destino_por_rol"))

    formulario = FormularioInicioSesion()
    if formulario.validate_on_submit():
        usuario = obtener_usuario_por_correo(
            current_app.config["DATABASE_PATH"],
            formulario.correo.data,
        )
        if usuario is None or not check_password_hash(
            usuario.password_hash,
            formulario.contrasena.data,
        ):
            flash("El correo o la contraseña no son correctos.", "error")
        else:
            session.clear()
            session["usuario_id"] = usuario.id
            session.permanent = True
            return redirect(url_for("autenticacion.destino_por_rol"))

    return render_template("auth/login.html", formulario=formulario)


@autenticacion_bp.post("/cerrar-sesion")
@requiere_autenticacion
def cerrar_sesion():
    """Cierra la sesión actual."""
    session.clear()
    flash("La sesión se cerró correctamente.", "success")
    return redirect(url_for("autenticacion.iniciar_sesion"))


@autenticacion_bp.get("/destino")
@requiere_autenticacion
def destino_por_rol():
    """Dirige al panel autorizado del usuario actual."""
    usuario = usuario_actual()
    if usuario is None:
        return redirect(url_for("autenticacion.iniciar_sesion"))
    if usuario.rol == "administrador":
        return redirect(url_for("administradores.dashboard"))
    return redirect(url_for("ciudadanos.dashboard"))


@autenticacion_bp.app_context_processor
def proporcionar_usuario_actual():
    """Expone el usuario verificado a las plantillas."""
    return {"usuario_actual": usuario_actual()}
