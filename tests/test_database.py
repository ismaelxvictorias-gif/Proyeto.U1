"""Pruebas del esquema SQLite y sus restricciones."""

import sqlite3

import pytest

from database.conexion import conectar_base_datos
from database.inicializar_db import inicializar_base_datos


def crear_usuario(conexion, correo="vecino@example.com", rol="ciudadano"):
    """Inserta un usuario válido para probar relaciones."""
    cursor = conexion.execute(
        """
        INSERT INTO usuarios (nombre, correo, password_hash, rol)
        VALUES (?, ?, ?, ?)
        """,
        ("Vecino de prueba", correo, "hash-de-prueba", rol),
    )
    return cursor.lastrowid


def test_inicializacion_es_idempotente_y_persiste(tmp_path):
    """Las tablas pueden crearse varias veces y conservar los datos."""
    ruta = str(tmp_path / "pruebas.db")

    inicializar_base_datos(ruta)
    inicializar_base_datos(ruta)

    with conectar_base_datos(ruta) as conexion:
        usuario_id = crear_usuario(conexion)
        cursor = conexion.execute(
            """
            INSERT INTO incidencias (
                titulo, descripcion, categoria, latitud, longitud, id_usuario
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("Bache de prueba", "Bache profundo", "Baches", 19.43, -99.13, usuario_id),
        )
        incidencia_id = cursor.lastrowid

    with conectar_base_datos(ruta) as conexion:
        incidencia = conexion.execute(
            "SELECT estado, id_usuario FROM incidencias WHERE id = ?",
            (incidencia_id,),
        ).fetchone()

    assert incidencia["estado"] == "Pendiente"
    assert incidencia["id_usuario"] == usuario_id


def test_rechaza_correo_duplicado_sin_distinguir_mayusculas(tmp_path):
    """El correo tiene unicidad sin distinción entre mayúsculas."""
    ruta = str(tmp_path / "pruebas.db")
    inicializar_base_datos(ruta)

    with conectar_base_datos(ruta) as conexion:
        crear_usuario(conexion, "Vecino@example.com")
        with pytest.raises(sqlite3.IntegrityError):
            crear_usuario(conexion, "vecino@EXAMPLE.com")


@pytest.mark.parametrize(
    ("latitud", "longitud"),
    [(91, 0), (-91, 0), (0, 181), (0, -181)],
)
def test_rechaza_coordenadas_fuera_de_rango(tmp_path, latitud, longitud):
    """La base de datos rechaza coordenadas geográficas inválidas."""
    ruta = str(tmp_path / "pruebas.db")
    inicializar_base_datos(ruta)

    with conectar_base_datos(ruta) as conexion:
        usuario_id = crear_usuario(conexion)
        with pytest.raises(sqlite3.IntegrityError):
            conexion.execute(
                """
                INSERT INTO incidencias (
                    titulo, descripcion, categoria, latitud, longitud, id_usuario
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("Reporte", "Descripción", "Baches", latitud, longitud, usuario_id),
            )


def test_rechaza_usuario_inexistente_en_incidencia(tmp_path):
    """La clave foránea impide incidencias sin ciudadano registrado."""
    ruta = str(tmp_path / "pruebas.db")
    inicializar_base_datos(ruta)

    with conectar_base_datos(ruta) as conexion:
        with pytest.raises(sqlite3.IntegrityError):
            conexion.execute(
                """
                INSERT INTO incidencias (
                    titulo, descripcion, categoria, latitud, longitud, id_usuario
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("Reporte", "Descripción", "Baches", 0, 0, 999),
            )


def test_actualizar_incidencia_cambia_fecha_actualizacion(tmp_path):
    """Un cambio de datos renueva la fecha de actualización."""
    ruta = str(tmp_path / "pruebas.db")
    inicializar_base_datos(ruta)

    with conectar_base_datos(ruta) as conexion:
        usuario_id = crear_usuario(conexion)
        cursor = conexion.execute(
            """
            INSERT INTO incidencias (
                titulo, descripcion, categoria, latitud, longitud, id_usuario
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("Reporte", "Descripción", "Baches", 0, 0, usuario_id),
        )
        incidencia_id = cursor.lastrowid
        conexion.execute(
            "UPDATE incidencias SET fecha_actualizacion = ? WHERE id = ?",
            ("fecha-anterior", incidencia_id),
        )
        conexion.execute(
            "UPDATE incidencias SET titulo = ? WHERE id = ?",
            ("Reporte actualizado", incidencia_id),
        )
        fecha = conexion.execute(
            "SELECT fecha_actualizacion FROM incidencias WHERE id = ?",
            (incidencia_id,),
        ).fetchone()["fecha_actualizacion"]

    assert fecha != "fecha-anterior"
