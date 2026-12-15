"""Pruebas de creación y consulta de usuarios."""

import sqlite3

import pytest

from database.inicializar_db import inicializar_base_datos
from services.gestor_datos import (
    crear_usuario,
    obtener_usuario_por_correo,
    obtener_usuario_por_id,
)


def test_crear_y_consultar_usuario_sin_exponer_hash(tmp_path):
    """Un usuario queda como ciudadano y su serialización omite el hash."""
    ruta = str(tmp_path / "usuarios.db")
    inicializar_base_datos(ruta)

    usuario = crear_usuario(
        ruta,
        "  Ada Lovelace  ",
        " Ada@Example.com ",
        "hash-seguro-de-prueba",
    )

    assert usuario.nombre == "Ada Lovelace"
    assert usuario.correo == "ada@example.com"
    assert usuario.rol == "ciudadano"
    assert "password_hash" not in usuario.a_dict()
    assert usuario.password_hash == "hash-seguro-de-prueba"
    assert obtener_usuario_por_id(ruta, usuario.id) == usuario
    assert obtener_usuario_por_correo(ruta, "ADA@example.com") == usuario


def test_rechazar_correo_duplicado(tmp_path):
    """La restricción única de SQLite impide duplicar correos."""
    ruta = str(tmp_path / "usuarios.db")
    inicializar_base_datos(ruta)
    crear_usuario(ruta, "Usuario uno", "persona@example.com", "hash-uno")

    with pytest.raises(sqlite3.IntegrityError):
        crear_usuario(ruta, "Usuario dos", "PERSONA@example.com", "hash-dos")


def test_consulta_de_usuario_inexistente_devuelve_none(tmp_path):
    """Las consultas por identificador o correo inexistentes no fallan."""
    ruta = str(tmp_path / "usuarios.db")
    inicializar_base_datos(ruta)

    assert obtener_usuario_por_id(ruta, 123) is None
    assert obtener_usuario_por_correo(ruta, "nadie@example.com") is None
