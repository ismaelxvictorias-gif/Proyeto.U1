"""Rutas protegidas para el panel y los reportes del ciudadano."""

from flask import Blueprint, abort, current_app, render_template

from controllers.autenticacion import requiere_rol, usuario_actual
from services.gestor_datos import (
    listar_incidencias_detalladas,
    obtener_incidencia_detallada,
    obtener_resumen_incidencias,
)


ciudadanos_bp = Blueprint("ciudadanos", __name__, url_prefix="/ciudadano")


@ciudadanos_bp.get("/")
@ciudadanos_bp.get("/dashboard")
@requiere_rol("ciudadano")
def dashboard():
    """Muestra estadísticas y reportes del ciudadano autenticado."""
    usuario = usuario_actual()
    if usuario is None:
        abort(401)

    ruta_base_datos = current_app.config["DATABASE_PATH"]
    return render_template(
        "ciudadano/dashboard.html",
        usuario=usuario,
        resumen=obtener_resumen_incidencias(ruta_base_datos, usuario.id),
        incidencias=listar_incidencias_detalladas(
            ruta_base_datos,
            id_usuario=usuario.id,
            limite=5,
        ),
    )


@ciudadanos_bp.get("/incidencias")
@requiere_rol("ciudadano")
def mis_incidencias():
    """Lista todos los reportes propios y nunca los de otros usuarios."""
    usuario = usuario_actual()
    if usuario is None:
        abort(401)
    incidencias = listar_incidencias_detalladas(
        current_app.config["DATABASE_PATH"],
        id_usuario=usuario.id,
    )
    return render_template(
        "ciudadano/mis_incidencias.html",
        usuario=usuario,
        incidencias=incidencias,
    )


@ciudadanos_bp.get("/incidencias/<int:id_incidencia>")
@requiere_rol("ciudadano")
def detalle_incidencia(id_incidencia: int):
    """Muestra un reporte solo si pertenece al ciudadano de la sesión."""
    usuario = usuario_actual()
    incidencia = obtener_incidencia_detallada(
        current_app.config["DATABASE_PATH"],
        id_incidencia,
    )
    if usuario is None or incidencia is None:
        abort(404)
    if incidencia["id_usuario"] != usuario.id:
        abort(404)

    return render_template(
        "ciudadano/detalle_incidencia.html",
        usuario=usuario,
        incidencia=incidencia,
    )
