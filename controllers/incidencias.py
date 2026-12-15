"""Creación de incidencias y consulta autorizada de marcadores."""

import math

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_wtf import FlaskForm
from wtforms import (
    FloatField,
    SelectChoice,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    ValidationError,
)

from controllers.autenticacion import requiere_rol, usuario_actual
from services.gestor_datos import (
    cambiar_estado_incidencia,
    crear_incidencia,
    eliminar_incidencia,
    listar_incidencias,
    obtener_incidencia_detallada,
)
from services.notificaciones import (
    notificar_incidencia_critica,
    notificar_incidencia_resuelta,
)


incidencias_bp = Blueprint("incidencias", __name__, url_prefix="/incidencias")
CATEGORIAS = (
    "Baches",
    "Alumbrado público",
    "Basura",
    "Fugas de agua",
    "Espacios públicos",
    "Otros",
)
ESTADOS_INCIDENCIA = ("Pendiente", "En Proceso", "Resuelto")


def validar_numero_finito(formulario, campo) -> None:
    """Rechaza valores no finitos que no representan coordenadas reales."""
    if campo.data is None or not math.isfinite(campo.data):
        raise ValidationError("Ingresa una coordenada numérica válida.")


class FormularioIncidencia(FlaskForm):
    """Campos del reporte ciudadano con límites geográficos validados."""

    titulo = StringField(
        "Título del reporte",
        validators=[DataRequired(), Length(min=4, max=120)],
    )
    descripcion = TextAreaField(
        "Descripción",
        validators=[DataRequired(), Length(min=10, max=2000)],
    )
    categoria = SelectField(
        "Categoría",
        choices=[SelectChoice(categoria, categoria) for categoria in CATEGORIAS],
        validators=[DataRequired()],
    )
    latitud = FloatField(
        validators=[
            InputRequired(message="Selecciona una ubicación en el mapa."),
            validar_numero_finito,
            NumberRange(min=-90, max=90, message="La latitud debe estar entre -90 y 90."),
        ],
    )
    longitud = FloatField(
        validators=[
            InputRequired(message="Selecciona una ubicación en el mapa."),
            validar_numero_finito,
            NumberRange(
                min=-180,
                max=180,
                message="La longitud debe estar entre -180 y 180.",
            ),
        ],
    )
    enviar = SubmitField("Registrar incidencia")


class FormularioEstadoIncidencia(FlaskForm):
    """Valida las transiciones de estado recibidas por administración."""

    estado = SelectField(
        "Estado",
        choices=[SelectChoice(estado, estado) for estado in ESTADOS_INCIDENCIA],
        validators=[DataRequired()],
    )


@incidencias_bp.route("/nueva", methods=["GET", "POST"])
@requiere_rol("ciudadano")
def nueva_incidencia():
    """Permite a un ciudadano reportar una incidencia con ubicación."""
    formulario = FormularioIncidencia()
    if formulario.validate_on_submit():
        usuario = usuario_actual()
        if usuario is None:
            flash("Tu sesión expiró. Inicia sesión nuevamente.", "error")
            return redirect(url_for("autenticacion.iniciar_sesion"))

        latitud = formulario.latitud.data
        longitud = formulario.longitud.data
        if latitud is None or longitud is None:
            raise RuntimeError("La validación de coordenadas no produjo valores.")

        incidencia = crear_incidencia(
            current_app.config["DATABASE_PATH"],
            formulario.titulo.data,
            formulario.descripcion.data,
            formulario.categoria.data,
            latitud,
            longitud,
            usuario.id,
        )
        resultado_notificacion = notificar_incidencia_critica(
            current_app.config,
            incidencia,
            current_app.logger,
        )
        if resultado_notificacion is not None and not resultado_notificacion.enviado:
            flash(resultado_notificacion.mensaje, "warning")
        else:
            flash("La incidencia se registró correctamente.", "success")
        return redirect(url_for("ciudadanos.dashboard"))

    return render_template("ciudadano/nueva_incidencia.html", formulario=formulario)


@incidencias_bp.post("/<int:id_incidencia>/estado")
@requiere_rol("administrador")
def actualizar_estado(id_incidencia: int):
    """Guarda el nuevo estado e historial y admite respuesta JSON para el mapa."""
    formulario = FormularioEstadoIncidencia()
    acepta_json = request.accept_mimetypes.best_match(
        ["application/json", "text/html"]
    ) == "application/json"

    if not formulario.validate_on_submit():
        if acepta_json:
            errores = [
                mensaje
                for mensajes in formulario.errors.values()
                for mensaje in mensajes
            ]
            return jsonify({"error": " ".join(errores)}), 400
        flash("Selecciona un estado válido.", "error")
        return redirect(url_for("administradores.gestionar_incidencias"))

    usuario = usuario_actual()
    if usuario is None:
        abort(401)

    try:
        cambio = cambiar_estado_incidencia(
            current_app.config["DATABASE_PATH"],
            id_incidencia,
            formulario.estado.data,
            usuario.id,
        )
    except PermissionError:
        abort(403)

    if cambio is None:
        abort(404)

    incidencia = cambio.incidencia
    aviso_notificacion = None
    if cambio.estado_anterior != "Resuelto" and incidencia.estado == "Resuelto":
        detalle = obtener_incidencia_detallada(
            current_app.config["DATABASE_PATH"],
            id_incidencia,
        )
        if detalle is None:
            raise RuntimeError("No se pudo recuperar el destinatario de la notificación.")
        resultado_notificacion = notificar_incidencia_resuelta(
            current_app.config,
            detalle,
            current_app.logger,
        )
        if resultado_notificacion is not None and not resultado_notificacion.enviado:
            aviso_notificacion = resultado_notificacion.mensaje

    datos = incidencia.a_dict()
    if acepta_json:
        if aviso_notificacion is not None:
            datos["aviso_notificacion"] = aviso_notificacion
        return jsonify(datos)

    if aviso_notificacion is not None:
        flash(aviso_notificacion, "warning")
    else:
        flash("El estado de la incidencia se actualizó.", "success")
    return redirect(url_for("administradores.gestionar_incidencias"))


@incidencias_bp.post("/<int:id_incidencia>/eliminar")
@requiere_rol("administrador")
def eliminar_reporte(id_incidencia: int):
    """Elimina un reporte y su historial solo desde una sesión administrativa."""
    eliminada = eliminar_incidencia(
        current_app.config["DATABASE_PATH"],
        id_incidencia,
    )
    if not eliminada:
        abort(404)
    flash("La incidencia y su historial se eliminaron.", "success")
    return redirect(url_for("administradores.gestionar_incidencias"))


@incidencias_bp.get("/mapa")
@requiere_rol("ciudadano", "administrador")
def incidencias_para_mapa():
    """Entrega solo las incidencias visibles para el rol autenticado."""
    usuario = usuario_actual()
    if usuario is None:
        return jsonify({"error": "La sesión no es válida."}), 401

    id_usuario = None if usuario.rol == "administrador" else usuario.id
    incidencias = listar_incidencias(
        current_app.config["DATABASE_PATH"],
        id_usuario=id_usuario,
    )
    datos = [
        {
            "id": incidencia.id,
            "titulo": incidencia.titulo,
            "descripcion": incidencia.descripcion,
            "categoria": incidencia.categoria,
            "estado": incidencia.estado,
            "latitud": incidencia.latitud,
            "longitud": incidencia.longitud,
            "fecha": incidencia.fecha_reporte,
        }
        for incidencia in incidencias
    ]
    return jsonify(datos)
