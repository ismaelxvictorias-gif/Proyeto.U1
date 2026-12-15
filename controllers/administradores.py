"""Rutas protegidas para el panel y la gestión administrativa."""

from datetime import date

from flask import Blueprint, abort, current_app, render_template, request

from controllers.autenticacion import requiere_rol, usuario_actual
from controllers.incidencias import CATEGORIAS, ESTADOS_INCIDENCIA
from services.gestor_datos import (
    listar_historial_estados,
    listar_incidencias_detalladas,
    obtener_incidencia_detallada,
    obtener_resumen_incidencias,
)


administradores_bp = Blueprint(
    "administradores",
    __name__,
    url_prefix="/administrador",
)


@administradores_bp.get("/")
@administradores_bp.get("/dashboard")
@requiere_rol("administrador")
def dashboard():
    """Muestra estadísticas y reportes recientes de toda la ciudad."""
    ruta_base_datos = current_app.config["DATABASE_PATH"]
    return render_template(
        "administrador/dashboard.html",
        usuario=usuario_actual(),
        resumen=obtener_resumen_incidencias(ruta_base_datos),
        incidencias=listar_incidencias_detalladas(ruta_base_datos, limite=5),
    )


@administradores_bp.get("/incidencias")
@requiere_rol("administrador")
def gestionar_incidencias():
    """Filtra reportes por estado, categoría, fecha y texto del título."""
    filtros = {
        "estado": request.args.get("estado", "").strip(),
        "categoria": request.args.get("categoria", "").strip(),
        "fecha_desde": request.args.get("fecha_desde", "").strip(),
        "fecha_hasta": request.args.get("fecha_hasta", "").strip(),
        "titulo": request.args.get("titulo", "").strip(),
    }
    errores: list[str] = []

    if filtros["estado"] and filtros["estado"] not in ESTADOS_INCIDENCIA:
        errores.append("El estado seleccionado no es válido.")
    if filtros["categoria"] and filtros["categoria"] not in CATEGORIAS:
        errores.append("La categoría seleccionada no es válida.")
    if len(filtros["titulo"]) > 120:
        errores.append("El título de búsqueda no puede superar 120 caracteres.")

    for campo, etiqueta in (
        ("fecha_desde", "La fecha inicial"),
        ("fecha_hasta", "La fecha final"),
    ):
        valor = filtros[campo]
        if valor:
            try:
                date.fromisoformat(valor)
            except ValueError:
                errores.append(f"{etiqueta} no es válida.")

    if (
        filtros["fecha_desde"]
        and filtros["fecha_hasta"]
        and filtros["fecha_desde"] > filtros["fecha_hasta"]
    ):
        errores.append("La fecha inicial no puede ser posterior a la fecha final.")

    ruta_base_datos = current_app.config["DATABASE_PATH"]
    if errores:
        return (
            render_template(
                "administrador/gestionar_incidencias.html",
                usuario=usuario_actual(),
                incidencias=[],
                resumen=obtener_resumen_incidencias(ruta_base_datos),
                filtros=filtros,
                errores=errores,
                estados=ESTADOS_INCIDENCIA,
                categorias=CATEGORIAS,
            ),
            400,
        )

    incidencias = listar_incidencias_detalladas(
        ruta_base_datos,
        estado=filtros["estado"] or None,
        categoria=filtros["categoria"] or None,
        fecha_desde=filtros["fecha_desde"] or None,
        fecha_hasta=filtros["fecha_hasta"] or None,
        titulo=filtros["titulo"] or None,
    )
    return render_template(
        "administrador/gestionar_incidencias.html",
        usuario=usuario_actual(),
        incidencias=incidencias,
        resumen=obtener_resumen_incidencias(ruta_base_datos),
        filtros=filtros,
        errores=[],
        estados=ESTADOS_INCIDENCIA,
        categorias=CATEGORIAS,
    )


@administradores_bp.get("/incidencias/<int:id_incidencia>")
@requiere_rol("administrador")
def detalle_incidencia(id_incidencia: int):
    """Muestra todos los datos e historial de un reporte."""
    ruta_base_datos = current_app.config["DATABASE_PATH"]
    incidencia = obtener_incidencia_detallada(ruta_base_datos, id_incidencia)
    if incidencia is None:
        abort(404)

    return render_template(
        "administrador/detalle_incidencia.html",
        usuario=usuario_actual(),
        incidencia=incidencia,
        historial=listar_historial_estados(ruta_base_datos, id_incidencia),
    )
