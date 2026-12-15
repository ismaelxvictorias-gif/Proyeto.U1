"""Pruebas CRUD y de permisos de incidencias."""

import sqlite3

import pytest

from database.conexion import conectar_base_datos
from database.inicializar_db import inicializar_base_datos
from services.gestor_datos import (
    actualizar_incidencia,
    cambiar_estado_incidencia,
    crear_incidencia,
    crear_usuario,
    eliminar_incidencia,
    listar_historial_estados,
    listar_incidencias,
    obtener_incidencia,
)


def crear_reporte(ruta, id_usuario, titulo="Bache central"):
    """Crea un reporte válido para las pruebas del servicio."""
    return crear_incidencia(
        ruta,
        titulo,
        "Bache profundo junto al cruce",
        "Baches",
        19.4326,
        -99.1332,
        id_usuario,
    )


def crear_administrador(ruta):
    """Crea un usuario de prueba y le asigna rol administrativo."""
    administrador = crear_usuario(
        ruta,
        "Administración de prueba",
        "admin@example.com",
        "hash-admin",
    )
    with conectar_base_datos(ruta) as conexion:
        conexion.execute(
            "UPDATE usuarios SET rol = ? WHERE id = ?",
            ("administrador", administrador.id),
        )
    return administrador


def test_crear_consultar_y_filtrar_incidencias(tmp_path):
    """Las incidencias nuevas quedan pendientes y admiten filtros."""
    ruta = str(tmp_path / "incidencias.db")
    inicializar_base_datos(ruta)
    ciudadano = crear_usuario(ruta, "Vecino", "vecino@example.com", "hash")
    otro_ciudadano = crear_usuario(ruta, "Otra persona", "otra@example.com", "hash")

    incidencia = crear_reporte(ruta, ciudadano.id)
    otra = crear_reporte(ruta, otro_ciudadano.id, "Otro bache")

    assert incidencia.estado == "Pendiente"
    assert obtener_incidencia(ruta, incidencia.id) == incidencia
    assert obtener_incidencia(ruta, 999) is None
    assert listar_incidencias(ruta, id_usuario=ciudadano.id) == [incidencia]
    assert listar_incidencias(ruta, estado="Pendiente", categoria="Baches") == [
        otra,
        incidencia,
    ]


def test_actualizar_incidencia_y_rechazar_datos_invalidos(tmp_path):
    """La edición conserva el estado y SQLite valida sus campos."""
    ruta = str(tmp_path / "incidencias.db")
    inicializar_base_datos(ruta)
    ciudadano = crear_usuario(ruta, "Vecino", "vecino@example.com", "hash")
    incidencia = crear_reporte(ruta, ciudadano.id)

    actualizada = actualizar_incidencia(
        ruta,
        incidencia.id,
        "Bache reparado parcialmente",
        "La superficie está desnivelada",
        "Baches",
        19.4,
        -99.1,
    )

    assert actualizada is not None
    assert actualizada.titulo == "Bache reparado parcialmente"
    assert actualizada.estado == "Pendiente"
    assert actualizada.latitud == 19.4
    assert actualizada.fecha_actualizacion != incidencia.fecha_actualizacion
    assert actualizar_incidencia(ruta, 999, "X", "Y", "Baches", 0, 0) is None

    with pytest.raises(sqlite3.IntegrityError):
        actualizar_incidencia(
            ruta,
            incidencia.id,
            "Título",
            "Descripción",
            "Baches",
            91,
            0,
        )


def test_cambiar_estado_registra_historial_atomico(tmp_path):
    """Solo administradores cambian estados y cada cambio guarda historial."""
    ruta = str(tmp_path / "incidencias.db")
    inicializar_base_datos(ruta)
    ciudadano = crear_usuario(ruta, "Vecino", "vecino@example.com", "hash")
    administrador = crear_administrador(ruta)
    incidencia = crear_reporte(ruta, ciudadano.id)

    with pytest.raises(PermissionError):
        cambiar_estado_incidencia(ruta, incidencia.id, "Resuelto", ciudadano.id)

    resuelta = cambiar_estado_incidencia(
        ruta,
        incidencia.id,
        "Resuelto",
        administrador.id,
    )

    assert resuelta is not None
    assert resuelta.incidencia.estado == "Resuelto"
    assert resuelta.estado_anterior == "Pendiente"
    historial = listar_historial_estados(ruta, incidencia.id)
    assert len(historial) == 1
    assert historial[0]["id_incidencia"] == incidencia.id
    assert historial[0]["estado_anterior"] == "Pendiente"
    assert historial[0]["estado_nuevo"] == "Resuelto"
    assert historial[0]["id_administrador"] == administrador.id
    assert historial[0]["administrador"] == "Administración de prueba"
    assert historial[0]["fecha_cambio"]


def test_rechazar_estado_invalido_y_mantener_estado_original(tmp_path):
    """Un estado inválido revierte el cambio por la transacción."""
    ruta = str(tmp_path / "incidencias.db")
    inicializar_base_datos(ruta)
    ciudadano = crear_usuario(ruta, "Vecino", "vecino@example.com", "hash")
    administrador = crear_administrador(ruta)
    incidencia = crear_reporte(ruta, ciudadano.id)

    with pytest.raises(sqlite3.IntegrityError):
        cambiar_estado_incidencia(
            ruta,
            incidencia.id,
            "Estado desconocido",
            administrador.id,
        )

    assert obtener_incidencia(ruta, incidencia.id).estado == "Pendiente"
    assert listar_historial_estados(ruta, incidencia.id) == []


def test_eliminar_incidencia_y_su_historial(tmp_path):
    """Eliminar un reporte elimina en cascada sus eventos de historial."""
    ruta = str(tmp_path / "incidencias.db")
    inicializar_base_datos(ruta)
    ciudadano = crear_usuario(ruta, "Vecino", "vecino@example.com", "hash")
    administrador = crear_administrador(ruta)
    incidencia = crear_reporte(ruta, ciudadano.id)
    cambiar_estado_incidencia(ruta, incidencia.id, "En Proceso", administrador.id)

    assert eliminar_incidencia(ruta, incidencia.id) is True
    assert eliminar_incidencia(ruta, incidencia.id) is False
    assert obtener_incidencia(ruta, incidencia.id) is None
    assert listar_historial_estados(ruta, incidencia.id) == []
