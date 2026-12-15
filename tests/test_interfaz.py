"""Pruebas de renderizado y entrega de recursos de la interfaz."""

import pytest

from app import crear_aplicacion


@pytest.fixture
def cliente(tmp_path):
    """Proporciona un cliente Flask con base de datos de prueba aislada."""
    aplicacion = crear_aplicacion(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "clave-de-interfaz-para-pruebas",
            "DATABASE_PATH": str(tmp_path / "interfaz.db"),
        }
    )
    return aplicacion.test_client(), aplicacion


def test_portada_renderiza_navegacion_y_recursos_visuales(cliente):
    """La portada sirve su estructura en español y los recursos de marca."""
    navegador, aplicacion = cliente

    respuesta = navegador.get("/")
    css = navegador.get("/static/css/estilos.css")
    logo = navegador.get("/static/img/logo.svg")

    assert respuesta.status_code == 200
    assert b"Proyecto en desarrollo" in respuesta.data
    assert b"Crear una cuenta" in respuesta.data
    assert css.status_code == 200
    assert b"@media (max-width: 680px)" in css.data
    assert logo.status_code == 200
    assert b"<svg" in logo.data
    assert aplicacion.jinja_env.get_template("index.html")


def test_plantillas_auth_y_dashboard_cargan_sus_estilos(cliente):
    """Los formularios y las vistas por rol renderizan hojas de estilo."""
    navegador, aplicacion = cliente

    registro = navegador.get("/auth/registro")
    assert registro.status_code == 200
    assert b"aria-describedby=\"ayuda-contrasena\"" in registro.data
    assert navegador.get("/static/css/autenticacion.css").status_code == 200

    creado = navegador.post(
        "/auth/registro",
        data={
            "nombre": "Ciudadana de prueba",
            "correo": "ciudadana@example.com",
            "contrasena": "CiudadanaFuerte9!",
            "confirmar_contrasena": "CiudadanaFuerte9!",
        },
        follow_redirects=True,
    )
    assert creado.status_code == 200
    assert b"Haz visible lo que necesita atenci" in creado.data
    assert navegador.get("/static/css/ciudadano.css").status_code == 200

    resultado = aplicacion.test_cli_runner().invoke(
        args=["promover-admin", "ciudadana@example.com"]
    )
    assert resultado.exit_code == 0
    navegador.post("/auth/cerrar-sesion")
    navegador.post(
        "/auth/iniciar-sesion",
        data={
            "correo": "ciudadana@example.com",
            "contrasena": "CiudadanaFuerte9!",
        },
    )
    assert navegador.get("/administrador/dashboard").status_code == 200
    assert navegador.get("/static/css/administrador.css").status_code == 200
    assert aplicacion.jinja_env.get_template("administrador/dashboard.html")
