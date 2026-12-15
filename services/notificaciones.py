"""Reglas de notificación de incidencias mediante Make."""

import logging
from collections.abc import Mapping

from models.incidencia import Incidencia
from services.integracion_nocode import ResultadoWebhook, enviar_evento_make


def notificar_incidencia_critica(
    configuracion: Mapping[str, object],
    incidencia: Incidencia,
    logger: logging.Logger,
) -> ResultadoWebhook | None:
    """Notifica solo las categorías declaradas críticas en la configuración."""
    categorias = configuracion.get("MAKE_CRITICAL_CATEGORIES", ())
    if not isinstance(categorias, (tuple, list, set, frozenset)):
        raise TypeError("MAKE_CRITICAL_CATEGORIES debe ser una colección.")

    categorias_criticas = {
        categoria.strip().casefold()
        for categoria in categorias
        if isinstance(categoria, str) and categoria.strip()
    }
    if incidencia.categoria.strip().casefold() not in categorias_criticas:
        return None

    url_webhook = configuracion.get("MAKE_CRITICAL_WEBHOOK_URL", "")
    if not isinstance(url_webhook, str):
        raise TypeError("MAKE_CRITICAL_WEBHOOK_URL debe ser texto.")

    return enviar_evento_make(
        url_webhook,
        "incidencia_critica_creada",
        {
            "id": incidencia.id,
            "titulo": incidencia.titulo,
            "descripcion": incidencia.descripcion,
            "categoria": incidencia.categoria,
            "estado": incidencia.estado,
            "latitud": incidencia.latitud,
            "longitud": incidencia.longitud,
            "fecha_reporte": incidencia.fecha_reporte,
        },
        logger,
    )


def notificar_incidencia_resuelta(
    configuracion: Mapping[str, object],
    incidencia: Mapping[str, int | float | str],
    logger: logging.Logger,
) -> ResultadoWebhook | None:
    """Envía el contacto del ciudadano para que Make pueda avisarle."""
    url_webhook = configuracion.get("MAKE_RESOLVED_WEBHOOK_URL", "")
    if not isinstance(url_webhook, str):
        raise TypeError("MAKE_RESOLVED_WEBHOOK_URL debe ser texto.")

    campos_requeridos = (
        "id",
        "titulo",
        "estado",
        "fecha_actualizacion",
        "ciudadano",
        "correo_ciudadano",
    )
    if any(campo not in incidencia for campo in campos_requeridos):
        raise ValueError("Faltan datos requeridos para notificar la resolución.")

    return enviar_evento_make(
        url_webhook,
        "incidencia_resuelta",
        {
            "id": int(incidencia["id"]),
            "titulo": str(incidencia["titulo"]),
            "estado": str(incidencia["estado"]),
            "fecha_actualizacion": str(incidencia["fecha_actualizacion"]),
            "ciudadano": str(incidencia["ciudadano"]),
            "correo_ciudadano": str(incidencia["correo_ciudadano"]),
        },
        logger,
    )
