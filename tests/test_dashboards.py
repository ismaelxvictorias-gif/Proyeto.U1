"""Pruebas de paneles, filtros, historial y acciones administrativas."""

import pytest

from app import crear_aplicacion
from database.conexion import conectar_base_datos
from services.gestor_datos import (
    listar_historial_estados,
    obtener_usuario_por_correo,
)


CONTRASENA = "DashboardSeguro123!"


@pytest.fixture
def aplicacion(tmp_path):
    """Crea una aplicación y base temporal para las rutas de dashboard."""
    return crear_aplicacion(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "clave-segura-para-pruebas-dashboard",
            "DATABASE_PATH": str(tmp_path / "dashboards.db"),
        }
    )


def registrar(cliente, correo):
    """Crea una cuenta ciudadana y conserva su sesión."""
    respuesta = cliente.post(
        "/auth/registro",
        data={
            "nombre": correo.split("@")[0],
            "correo": correo,
            "contrasena": CONTRASENA,
            "confirmar_contrasena": CONTRASENA,
        },
    )
    assert respuesta.status_code == 302
    return respuesta


def reportar(cliente, titulo, categoria="Baches"):
    """Registra un reporte por la ruta real de ciudadano."""
    return cliente.post(
        "/incidencias/nueva",
        data={
            "titulo": titulo,
            "descripcion": f"Descripción de prueba para {titulo}.",
            "categoria": categoria,
            "latitud": "19.432600",
            "longitud": "-99.133200",
        },
    )


def promover(aplicacion, correo):
    """Promueve una cuenta preexistente a través del comando de mantenimiento."""
    resultado = aplicacion.test_cli_runner().invoke(
        args=["promover-admin", correo]
    )
    assert resultado.exit_code == 0


def test_panel_ciudadano_muestra_sus_estadisticas_y_no_filtra_otros(
    aplicacion,
):
    """El resumen y la lista privada se calculan solo con los reportes propios."""
    ciudadano = aplicacion.test_client()
    otro_ciudadano = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    registrar(otro_ciudadano, "otro@example.com")

    reportar(ciudadano, "Bache de mi calle")
    reportar(ciudadano, "Luz apagada", "Alumbrado público")
    reportar(otro_ciudadano, "Reporte privado de otra persona")

    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        id_ajeno = conexion.execute(
            "SELECT id FROM incidencias WHERE titulo = ?",
            ("Reporte privado de otra persona",),
        ).fetchone()["id"]

    reporte = ciudadano.get("/ciudadano/dashboard")
    assert reporte.status_code == 200
    assert b"Total de reportes" in reporte.data
    assert b"Bache de mi calle" in reporte.data
    assert b"Reporte privado de otra persona" not in reporte.data
    assert b">2<" in reporte.data
    assert ciudadano.get(f"/ciudadano/incidencias/{id_ajeno}").status_code == 404


def test_rutas_ciudadanas_listan_y_protegen_detalles(aplicacion):
    """La lista y el detalle muestran al dueño, y ocultan incidencias ajenas."""
    ciudadano = aplicacion.test_client()
    otro_ciudadano = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    registrar(otro_ciudadano, "otro@example.com")
    reportar(ciudadano, "Reporte propio de prueba")
    reportar(otro_ciudadano, "Reporte privado")

    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        ids = {
            fila["titulo"]: fila["id"]
            for fila in conexion.execute("SELECT id, titulo FROM incidencias")
        }

    listado = ciudadano.get("/ciudadano/incidencias")
    detalle_propio = ciudadano.get(
        f"/ciudadano/incidencias/{ids['Reporte propio de prueba']}"
    )
    detalle_ajeno = ciudadano.get(
        f"/ciudadano/incidencias/{ids['Reporte privado']}"
    )

    assert listado.status_code == 200
    assert b"Reporte propio de prueba" in listado.data
    assert b"Reporte privado" not in listado.data
    assert detalle_propio.status_code == 200
    assert detalle_ajeno.status_code == 404


def test_panel_administrador_muestra_resumen_y_tabla_de_todos(aplicacion):
    """El dashboard administrativo consulta y muestra todos los ciudadanos."""
    ciudadano = aplicacion.test_client()
    administrador = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    registrar(administrador, "admin@example.com")
    reportar(ciudadano, "Bache de la avenida")
    reportar(ciudadano, "Luminaria del parque", "Alumbrado público")
    promover(aplicacion, "admin@example.com")

    with administrador.session_transaction() as sesion:
        sesion["usuario_id"] = obtener_usuario_por_correo(
            aplicacion.config["DATABASE_PATH"],
            "admin@example.com",
        ).id

    respuesta = administrador.get("/administrador/dashboard")

    assert respuesta.status_code == 200
    assert b"Total de incidencias" in respuesta.data
    assert b"Bache de la avenida" in respuesta.data
    assert b"Luminaria del parque" in respuesta.data
    assert b"Gestionar todas" in respuesta.data


def test_filtros_admin_combinan_estado_categoria_fecha_y_titulo(aplicacion):
    """Los filtros parametrizados devuelven únicamente coincidencias."""
    ciudadano = aplicacion.test_client()
    administrador = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    registrar(administrador, "admin@example.com")
    reportar(ciudadano, "Bache principal", "Baches")
    reportar(ciudadano, "Luz de la plaza", "Alumbrado público")
    promover(aplicacion, "admin@example.com")

    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        incidencia = conexion.execute(
            "SELECT id, date(fecha_reporte) AS fecha "
            "FROM incidencias WHERE titulo = ?",
            ("Bache principal",),
        ).fetchone()
    administrador.post(
        f"/incidencias/{incidencia['id']}/estado",
        data={"estado": "Resuelto"},
        headers={"Accept": "application/json"},
    )

    respuesta = administrador.get(
        "/administrador/incidencias",
        query_string={
            "estado": "Resuelto",
            "categoria": "Baches",
            "fecha_desde": incidencia["fecha"],
            "fecha_hasta": incidencia["fecha"],
            "titulo": "Bache",
        },
    )

    assert respuesta.status_code == 200
    assert b"Bache principal" in respuesta.data
    assert b"Luz de la plaza" not in respuesta.data

    invalido = administrador.get(
        "/administrador/incidencias",
        query_string={"estado": "Desconocido"},
    )
    assert invalido.status_code == 400
    assert b"estado seleccionado no es v" in invalido.data


def test_estado_actualiza_sql_historial_y_marcador_json(aplicacion):
    """Un cambio de estado registra historial y devuelve datos para el mapa."""
    ciudadano = aplicacion.test_client()
    administrador = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    registrar(administrador, "admin@example.com")
    reportar(ciudadano, "Bache que debe resolverse")
    promover(aplicacion, "admin@example.com")

    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        incidencia_id = conexion.execute(
            "SELECT id FROM incidencias"
        ).fetchone()["id"]
        administrador_id = obtener_usuario_por_correo(
            aplicacion.config["DATABASE_PATH"],
            "admin@example.com",
        ).id
    with administrador.session_transaction() as sesion:
        sesion["usuario_id"] = administrador_id

    respuesta = administrador.post(
        f"/incidencias/{incidencia_id}/estado",
        data={"estado": "Resuelto"},
        headers={"Accept": "application/json"},
    )
    datos = respuesta.get_json()

    assert respuesta.status_code == 200
    assert datos["estado"] == "Resuelto"
    historial = listar_historial_estados(
        aplicacion.config["DATABASE_PATH"],
        incidencia_id,
    )
    assert len(historial) == 1
    assert historial[0]["estado_anterior"] == "Pendiente"
    assert historial[0]["estado_nuevo"] == "Resuelto"


def test_solo_admin_puede_actualizar_o_eliminar_incidente(aplicacion):
    """Las rutas de modificación rechazan a ciudadanos y anónimos."""
    ciudadano = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    reportar(ciudadano, "Incidencia protegida")
    incidencia_id = 1

    actualizar = ciudadano.post(
        f"/incidencias/{incidencia_id}/estado",
        data={"estado": "Resuelto"},
    )
    eliminar = ciudadano.post(
        f"/incidencias/{incidencia_id}/eliminar",
        data={"csrf_token": "token-prueba"},
    )

    assert actualizar.status_code == 403
    assert eliminar.status_code == 403
    assert (
        aplicacion.test_client()
        .post(f"/incidencias/{incidencia_id}/eliminar")
        .status_code
        == 302
    )


def test_admin_detalle_historial_y_eliminacion(aplicacion):
    """La vista admin presenta historial y permite borrar con CSRF."""
    ciudadano = aplicacion.test_client()
    administrador = aplicacion.test_client()
    registrar(ciudadano, "vecina@example.com")
    registrar(administrador, "admin@example.com")
    reportar(ciudadano, "Reporte para eliminar")
    promover(aplicacion, "admin@example.com")
    admin = obtener_usuario_por_correo(
        aplicacion.config["DATABASE_PATH"],
        "admin@example.com",
    )
    with administrador.session_transaction() as sesion:
        sesion["usuario_id"] = admin.id

    detalle = administrador.get("/administrador/incidencias/1")
    assert detalle.status_code == 200
    assert b"Historial de estados" in detalle.data
    assert b"Eliminar reporte" in detalle.data

    eliminado = administrador.post(
        "/incidencias/1/eliminar",
        data={"csrf_token": "token-de-prueba"},
        follow_redirects=True,
    )
    assert eliminado.status_code == 200
    assert b"se eliminaron" in eliminado.data
    with conectar_base_datos(aplicacion.config["DATABASE_PATH"]) as conexion:
        assert conexion.execute("SELECT COUNT(*) FROM incidencias").fetchone()[0] == 0
