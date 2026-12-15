"""Pruebas de webhooks Make sin realizar solicitudes de red."""

import requests
import pytest

from app import crear_aplicacion
from database.conexion import conectar_base_datos
from services.gestor_datos import (
    listar_historial_estados,
    obtener_usuario_por_correo,
)


CONTRASENA = "WebhookSeguro123!"
URL_CRITICA = "https://hooks.make.example/critical-secret"
URL_RESUELTA = "https://hooks.make.example/resolved-secret"


class RespuestaWebhook:
    """Respuesta HTTP satisfactoria usada por las pruebas unitarias."""

    def raise_for_status(self):
        return None


@pytest.fixture
def crear_app(tmp_path):
    """Crea aplicaciones con SQLite temporal y endpoints de prueba."""

    def construir(**opciones):
        configuracion = {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "clave-segura-para-pruebas-webhook",
            "DATABASE_PATH": str(tmp_path / "webhooks.db"),
            "MAKE_CRITICAL_WEBHOOK_URL": URL_CRITICA,
            "MAKE_RESOLVED_WEBHOOK_URL": URL_RESUELTA,
            "MAKE_CRITICAL_CATEGORIES": ("Fugas de agua",),
        }
        configuracion.update(opciones)
        return crear_aplicacion(configuracion)

    return construir


def registrar(cliente, correo):
    """Registra una cuenta ciudadana y deja iniciada su sesión."""
    return cliente.post(
        "/auth/registro",
        data={
            "nombre": correo.split("@")[0],
            "correo": correo,
            "contrasena": CONTRASENA,
            "confirmar_contrasena": CONTRASENA,
        },
    )


def reportar(
    cliente,
    categoria="Fugas de agua",
    follow_redirects=False,
):
    """Crea un reporte válido desde el formulario web."""
    return cliente.post(
        "/incidencias/nueva",
        data={
            "titulo": "Reporte de prueba",
            "descripcion": "Descripción suficientemente extensa del reporte.",
            "categoria": categoria,
            "latitud": "19.432600",
            "longitud": "-99.133200",
        },
        follow_redirects=follow_redirects,
    )


def promover_administrador(aplicacion, correo):
    """Asigna el rol a una cuenta usando el comando administrativo local."""
    resultado = aplicacion.test_cli_runner().invoke(
        args=["promover-admin", correo]
    )
    assert resultado.exit_code == 0


def test_categoria_critica_envia_json_al_webhook_configurado(
    crear_app,
    monkeypatch,
):
    """Una categoría configurada genera el evento con datos del reporte."""
    aplicacion = crear_app()
    cliente = aplicacion.test_client()
    assert registrar(cliente, "vecina@example.com").status_code == 302
    llamadas = []

    def enviar(url, **opciones):
        llamadas.append((url, opciones))
        return RespuestaWebhook()

    monkeypatch.setattr("services.integracion_nocode.requests.post", enviar)

    respuesta = reportar(cliente)

    assert respuesta.status_code == 302
    assert len(llamadas) == 1
    url, opciones = llamadas[0]
    assert url == URL_CRITICA
    assert opciones["timeout"] == (3.05, 5)
    assert opciones["json"]["evento"] == "incidencia_critica_creada"
    assert opciones["json"]["datos"]["categoria"] == "Fugas de agua"
    assert opciones["json"]["datos"]["estado"] == "Pendiente"
    assert opciones["json"]["fecha_evento"]


def test_categoria_no_configurada_no_envia_evento(
    crear_app,
    monkeypatch,
):
    """Las incidencias no críticas no llaman al webhook de Make."""
    aplicacion = crear_app()
    cliente = aplicacion.test_client()
    assert registrar(cliente, "vecina@example.com").status_code == 302
    llamadas = []

    def no_deberia_enviar(*args, **kwargs):
        pytest.fail(f"No se esperaba un envío: {args}, {kwargs}")

    monkeypatch.setattr(
        "services.integracion_nocode.requests.post",
        no_deberia_enviar,
    )

    respuesta = reportar(cliente, "Baches")

    assert respuesta.status_code == 302
    assert llamadas == []
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        assert conexion.execute(
            "SELECT COUNT(*) FROM incidencias"
        ).fetchone()[0] == 1


def test_webhook_http_inseguro_no_envia_el_reporte(crear_app, monkeypatch):
    """Una URL HTTP se rechaza para no transmitir datos sin cifrado."""
    aplicacion = crear_app(MAKE_CRITICAL_WEBHOOK_URL="http://example.test/hook")
    cliente = aplicacion.test_client()
    assert registrar(cliente, "vecina@example.com").status_code == 302
    llamadas = []

    def no_deberia_enviar(*args, **kwargs):
        llamadas.append((args, kwargs))

    monkeypatch.setattr("services.integracion_nocode.requests.post", no_deberia_enviar)

    respuesta = reportar(cliente, follow_redirects=True)

    assert respuesta.status_code == 200
    assert b"URL del webhook debe ser v" in respuesta.data
    assert llamadas == []
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        assert conexion.execute(
            "SELECT COUNT(*) FROM incidencias"
        ).fetchone()[0] == 1


def test_fallo_de_webhook_critico_no_revierte_el_reporte(
    crear_app,
    monkeypatch,
    caplog,
):
    """Una caída de Make se informa sin perder el reporte ni filtrar la URL."""
    aplicacion = crear_app()
    cliente = aplicacion.test_client()
    assert registrar(cliente, "vecina@example.com").status_code == 302

    def fallar(url, **opciones):
        raise requests.Timeout(
            f"timeout de prueba: {url} ({opciones['timeout']})"
        )

    monkeypatch.setattr("services.integracion_nocode.requests.post", fallar)

    respuesta = reportar(cliente, follow_redirects=True)

    assert respuesta.status_code == 200
    assert b"se guard" in respuesta.data
    assert b"Make no recibi" in respuesta.data
    assert URL_CRITICA.encode() not in caplog.text.encode()
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        assert conexion.execute(
            "SELECT COUNT(*) FROM incidencias"
        ).fetchone()[0] == 1


@pytest.mark.parametrize("fallar_webhook", [False, True])
def test_resolucion_notifica_al_ciudadano_solo_en_la_transicion(
    crear_app,
    monkeypatch,
    fallar_webhook,
):
    """La resolución incluye al destinatario y no notifica estados repetidos."""
    aplicacion = crear_app()
    ciudadano = aplicacion.test_client()
    administrador = aplicacion.test_client()
    assert registrar(ciudadano, "vecina@example.com").status_code == 302
    assert registrar(administrador, "admin@example.com").status_code == 302
    assert reportar(ciudadano, "Baches").status_code == 302
    promover_administrador(aplicacion, "admin@example.com")

    admin = obtener_usuario_por_correo(
        aplicacion.config["DATABASE_PATH"],
        "admin@example.com",
    )
    assert admin is not None
    with administrador.session_transaction() as sesion:
        sesion["usuario_id"] = admin.id
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        id_incidencia = conexion.execute(
            "SELECT id FROM incidencias"
        ).fetchone()["id"]

    llamadas = []

    def enviar(url, **opciones):
        llamadas.append((url, opciones))
        if fallar_webhook:
            raise requests.Timeout("timeout de prueba")
        return RespuestaWebhook()

    monkeypatch.setattr("services.integracion_nocode.requests.post", enviar)

    respuesta = administrador.post(
        f"/incidencias/{id_incidencia}/estado",
        data={"estado": "Resuelto"},
        headers={"Accept": "application/json"},
    )
    datos = respuesta.get_json()

    assert respuesta.status_code == 200
    assert datos["estado"] == "Resuelto"
    assert len(llamadas) == 1
    url, opciones = llamadas[0]
    assert url == URL_RESUELTA
    assert opciones["json"]["evento"] == "incidencia_resuelta"
    assert opciones["json"]["datos"]["correo_ciudadano"] == "vecina@example.com"
    if fallar_webhook:
        assert "Make no recibió la notificación" in datos["aviso_notificacion"]
    else:
        assert "aviso_notificacion" not in datos

    repetida = administrador.post(
        f"/incidencias/{id_incidencia}/estado",
        data={"estado": "Resuelto"},
        headers={"Accept": "application/json"},
    )
    assert repetida.status_code == 200
    assert len(llamadas) == 1
    assert len(listar_historial_estados(
        aplicacion.config["DATABASE_PATH"],
        id_incidencia,
    )) == 1
