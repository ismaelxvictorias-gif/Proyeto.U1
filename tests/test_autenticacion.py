"""Pruebas de registro, sesiones, CSRF y autorización por rol."""

import pytest

from app import crear_aplicacion
from database.conexion import conectar_base_datos
from services.gestor_datos import promover_usuario_a_administrador


CONTRASENA_SEGURA = "CiudadanoSeguro9!"


@pytest.fixture
def aplicacion(tmp_path):
    """Crea una aplicación y una base SQLite aisladas por prueba."""
    return crear_aplicacion(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "clave-de-prueba-larga-y-segura",
            "DATABASE_PATH": str(tmp_path / "autenticacion.db"),
        }
    )


def datos_registro(correo="vecino@example.com", **adicionales):
    """Devuelve los campos válidos de registro."""
    datos = {
        "nombre": "Vecino de prueba",
        "correo": correo,
        "contrasena": CONTRASENA_SEGURA,
        "confirmar_contrasena": CONTRASENA_SEGURA,
    }
    datos.update(adicionales)
    return datos


def registrar_usuario(cliente, correo="vecino@example.com", **adicionales):
    """Envía un formulario de registro válido."""
    return cliente.post(
        "/auth/registro",
        data=datos_registro(correo, **adicionales),
        follow_redirects=False,
    )


def test_registro_guarda_hash_y_no_acepta_rol_del_formulario(aplicacion):
    """El rol se fija en backend y la contraseña no se almacena en claro."""
    cliente = aplicacion.test_client()
    respuesta = registrar_usuario(cliente, rol="administrador")

    assert respuesta.status_code == 302
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        usuario = conexion.execute(
            "SELECT rol, password_hash FROM usuarios WHERE correo = ?",
            ("vecino@example.com",),
        ).fetchone()

    assert usuario["rol"] == "ciudadano"
    assert usuario["password_hash"] != CONTRASENA_SEGURA
    assert usuario["password_hash"].startswith("scrypt:")
    assert respuesta.headers["Location"].endswith("/ciudadano/dashboard")


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (datos_registro(correo="no-es-correo"), "correo válido"),
        (
            datos_registro(contrasena="debil", confirmar_contrasena="debil"),
            "10 caracteres",
        ),
        (
            datos_registro(confirmar_contrasena="OtraClave9!"),
            "no coinciden",
        ),
    ],
)
def test_registro_rechaza_datos_invalidos(aplicacion, datos, mensaje):
    """El formulario no crea usuarios ante errores de validación."""
    cliente = aplicacion.test_client()
    respuesta = cliente.post("/auth/registro", data=datos)

    assert respuesta.status_code == 200
    assert mensaje.encode() in respuesta.data
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        cantidad = conexion.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    assert cantidad == 0


def test_registro_rechaza_correo_duplicado(aplicacion):
    """Una cuenta no puede volver a registrar el mismo correo."""
    cliente = aplicacion.test_client()
    registrar_usuario(cliente)
    cliente.post("/auth/cerrar-sesion")

    respuesta = registrar_usuario(cliente, correo="VECINO@example.com")

    assert respuesta.status_code == 200
    assert b"Ya existe una cuenta" in respuesta.data


def test_inicio_sesion_credenciales_validas_y_logout(aplicacion):
    """El inicio establece una sesión y el cierre la invalida."""
    cliente = aplicacion.test_client()
    registrar_usuario(cliente)
    cliente.post("/auth/cerrar-sesion")

    respuesta = cliente.post(
        "/auth/iniciar-sesion",
        data={"correo": "VECINO@example.com", "contrasena": CONTRASENA_SEGURA},
        follow_redirects=True,
    )
    assert respuesta.status_code == 200
    assert "Vecino de prueba".encode() in respuesta.data
    assert b">Inicio</a>" not in respuesta.data

    cliente.post("/auth/cerrar-sesion")
    respuesta_protegida = cliente.get("/ciudadano/dashboard")
    assert respuesta_protegida.status_code == 302
    assert respuesta_protegida.headers["Location"].endswith(
        "/auth/iniciar-sesion"
    )


def test_inicio_sesion_rechaza_credenciales_invalidas(aplicacion):
    """El error de acceso no revela si existe el correo."""
    cliente = aplicacion.test_client()
    respuesta = cliente.post(
        "/auth/iniciar-sesion",
        data={"correo": "desconocido@example.com", "contrasena": "incorrecta"},
    )

    assert respuesta.status_code == 200
    assert b"El correo o la contrase" in respuesta.data


def test_rutas_separan_roles_y_no_confian_en_rol_de_sesion(aplicacion):
    """La autorización se determina con el rol actual guardado en SQLite."""
    cliente = aplicacion.test_client()
    respuesta_anonima = cliente.get("/administrador/dashboard")
    assert respuesta_anonima.status_code == 302
    assert respuesta_anonima.headers["Location"].endswith(
        "/auth/iniciar-sesion"
    )

    registrar_usuario(cliente)

    assert cliente.get("/administrador/dashboard").status_code == 403

    with cliente.session_transaction() as sesion:
        sesion["usuario_id"] = 1
        sesion["rol"] = "administrador"
    assert cliente.get("/administrador/dashboard").status_code == 403

    assert promover_usuario_a_administrador(
        aplicacion.config["DATABASE_PATH"],
        "vecino@example.com",
    )
    assert cliente.get("/administrador/dashboard").status_code == 200
    assert cliente.get("/ciudadano/dashboard").status_code == 403


def test_comando_promueve_cuenta_existente_desde_consola(aplicacion):
    """La asignación de administrador solo se ofrece como comando local."""
    cliente = aplicacion.test_client()
    registrar_usuario(cliente)
    resultado = aplicacion.test_cli_runner().invoke(
        args=["promover-admin", "vecino@example.com"]
    )

    assert resultado.exit_code == 0
    assert "promovida a administrador" in resultado.output
    assert promover_usuario_a_administrador(
        aplicacion.config["DATABASE_PATH"],
        "no-existe@example.com",
    ) is False


def test_proteccion_csrf_rechaza_post_sin_token(tmp_path):
    """Las solicitudes POST se rechazan cuando falta el token CSRF."""
    aplicacion = crear_aplicacion(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": True,
            "SECRET_KEY": "clave-de-prueba-larga-y-segura",
            "DATABASE_PATH": str(tmp_path / "csrf.db"),
        }
    )

    respuesta = aplicacion.test_client().post(
        "/auth/iniciar-sesion",
        data={"correo": "vecino@example.com", "contrasena": CONTRASENA_SEGURA},
    )

    assert respuesta.status_code == 400
