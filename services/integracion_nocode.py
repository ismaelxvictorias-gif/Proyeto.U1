"""Envío HTTP de eventos a escenarios configurados en Make."""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests


@dataclass(frozen=True, slots=True)
class ResultadoWebhook:
    """Resultado del envío sin incluir ni exponer la URL del webhook."""

    enviado: bool
    mensaje: str


def enviar_evento_make(
    url_webhook: str,
    nombre_evento: str,
    datos: dict[str, int | float | str],
    logger: logging.Logger,
) -> ResultadoWebhook | None:
    """Envía un evento JSON; un webhook no configurado se considera omitido."""
    url_segura = url_webhook.strip()
    if not url_segura:
        return None
    partes_url = urlsplit(url_segura)
    if partes_url.scheme.lower() != "https" or not partes_url.netloc:
        logger.warning(
            "No se envió el evento %s: la URL configurada no es HTTPS válida.",
            nombre_evento,
        )
        return ResultadoWebhook(
            enviado=False,
            mensaje="La URL del webhook debe ser válida y usar HTTPS.",
        )

    payload = {
        "evento": nombre_evento,
        "fecha_evento": datetime.now(timezone.utc).isoformat(),
        "datos": datos,
    }
    try:
        respuesta = requests.post(
            url_segura,
            json=payload,
            timeout=(3.05, 5),
        )
        respuesta.raise_for_status()
    except requests.RequestException as error:
        logger.warning(
            "No se pudo enviar el evento %s a Make (%s).",
            nombre_evento,
            type(error).__name__,
        )
        return ResultadoWebhook(
            enviado=False,
            mensaje="La incidencia se guardó, pero Make no recibió la notificación.",
        )

    return ResultadoWebhook(enviado=True, mensaje="Evento enviado a Make.")
