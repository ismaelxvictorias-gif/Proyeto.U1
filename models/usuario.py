"""Representación de un usuario persistido en SQLite."""

import sqlite3
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Usuario:
    """Datos de usuario; la serialización pública excluye su hash."""

    id: int
    nombre: str
    correo: str
    password_hash: str = field(repr=False)
    rol: str
    fecha_registro: str

    @classmethod
    def desde_fila(cls, fila: sqlite3.Row) -> "Usuario":
        """Construye el modelo a partir de una fila SQLite."""
        return cls(
            id=fila["id"],
            nombre=fila["nombre"],
            correo=fila["correo"],
            password_hash=fila["password_hash"],
            rol=fila["rol"],
            fecha_registro=fila["fecha_registro"],
        )

    def a_dict(self) -> dict[str, int | str]:
        """Devuelve los campos seguros para respuestas y plantillas."""
        return {
            "id": self.id,
            "nombre": self.nombre,
            "correo": self.correo,
            "rol": self.rol,
            "fecha_registro": self.fecha_registro,
        }
