"""Pruebas del formulario geográfico y del API de marcadores por rol."""

import pytest

from app import crear_aplicacion
from database.conexion import conectar_base_datos


CONTRASENA = "MapaSeguro123!"


@pytest.fixture
def aplicacion(tmp_path):
    """Crea una aplicación con persistencia aislada para mapas."""
    return crear_aplicacion(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "clave-de-mapa-segura-para-pruebas",
            "DATABASE_PATH": str(tmp_path / "mapa.db"),
        }
    )


def crear_cuenta(cliente, correo):
    """Registra una cuenta ciudadana y deja iniciada su sesión."""
    respuesta = cliente.post(
        "/auth/registro",
        data={
            "nombre": "Persona de prueba",
            "correo": correo,
            "contrasena": CONTRASENA,
            "confirmar_contrasena": CONTRASENA,
        },
    )
    assert respuesta.status_code == 302


def datos_incidencia(**sobrescrituras):
    """Devuelve un formulario válido para reportar una ubicación."""
    datos = {
        "titulo": "Luminaria sin funcionar",
        "descripcion": "La luminaria de la esquina no enciende por la noche.",
        "categoria": "Alumbrado público",
        "latitud": "19.432600",
        "longitud": "-99.133200",
    }
    datos.update(sobrescrituras)
    return datos


def test_formulario_leaflet_guarda_reporte_y_coordenadas(aplicacion):
    """Un reporte seleccionado en el mapa se persiste en SQLite."""
    cliente = aplicacion.test_client()
    crear_cuenta(cliente, "vecino@example.com")

    formulario = cliente.get("/incidencias/nueva")
    assert formulario.status_code == 200
    assert b"data-mode=\"seleccionar\"" in formulario.data
    assert b"leaflet@1.9.4" in formulario.data
    assert b"data-usar-ubicacion" in formulario.data

    respuesta = cliente.post(
        "/incidencias/nueva",
        data=datos_incidencia(),
        follow_redirects=True,
    )

    assert respuesta.status_code == 200
    assert b"se registr" in respuesta.data
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        incidencia = conexion.execute(
            """
            SELECT titulo, categoria, estado, latitud, longitud
            FROM incidencias
            """
        ).fetchone()

    assert incidencia["titulo"] == "Luminaria sin funcionar"
    assert incidencia["categoria"] == "Alumbrado público"
    assert incidencia["estado"] == "Pendiente"
    assert incidencia["latitud"] == pytest.approx(19.4326)
    assert incidencia["longitud"] == pytest.approx(-99.1332)


@pytest.mark.parametrize(
    ("latitud", "longitud"),
    [
        ("91", "-99.1"),
        ("-91", "-99.1"),
        ("19.4", "181"),
        ("19.4", "-181"),
        ("NaN", "-99.1"),
    ],
)
def test_formulario_rechaza_coordenadas_invalidas(
    aplicacion,
    latitud,
    longitud,
):
    """No se guardan coordenadas fuera de rango o no finitas."""
    cliente = aplicacion.test_client()
    crear_cuenta(cliente, "vecino@example.com")

    respuesta = cliente.post(
        "/incidencias/nueva",
        data=datos_incidencia(latitud=latitud, longitud=longitud),
    )

    assert respuesta.status_code == 200
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        total = conexion.execute("SELECT COUNT(*) FROM incidencias").fetchone()[0]
    assert total == 0


def test_api_mapa_aisla_reportes_de_ciudadanos_y_admin_ve_todos(aplicacion):
    """El API del mapa respeta el rol y la propiedad de cada reporte."""
    cliente_primero = aplicacion.test_client()
    cliente_segundo = aplicacion.test_client()
    crear_cuenta(cliente_primero, "primero@example.com")
    crear_cuenta(cliente_segundo, "segundo@example.com")

    cliente_primero.post("/incidencias/nueva", data=datos_incidencia())
    cliente_segundo.post(
        "/incidencias/nueva",
        data=datos_incidencia(
            titulo="Bache junto a la escuela",
            descripcion="Hay un bache grande en el cruce peatonal.",
            categoria="Baches",
            latitud="40.712800",
            longitud="-74.006000",
        ),
    )

    respuesta_ciudadana = cliente_primero.get("/incidencias/mapa")
    datos_ciudadana = respuesta_ciudadana.get_json()
    assert respuesta_ciudadana.status_code == 200
    assert len(datos_ciudadana) == 1
    assert datos_ciudadana[0]["titulo"] == "Luminaria sin funcionar"

    resultado = aplicacion.test_cli_runner().invoke(
        args=["promover-admin", "primero@example.com"]
    )
    assert resultado.exit_code == 0

    respuesta_admin = cliente_primero.get("/incidencias/mapa")
    assert respuesta_admin.status_code == 200
    assert len(respuesta_admin.get_json()) == 2


def test_api_mapa_exige_sesion(aplicacion):
    """Un usuario anónimo no puede consultar ubicaciones."""
    respuesta = aplicacion.test_client().get("/incidencias/mapa")

    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith("/auth/iniciar-sesion")
