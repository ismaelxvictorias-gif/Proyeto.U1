"""Representación de una incidencia urbana persistida en SQLite."""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Incidencia:
    """Datos de una incidencia y sus coordenadas."""

    id: int
    titulo: str
    descripcion: str
    categoria: str
    estado: str
    latitud: float
    longitud: float
    fecha_reporte: str
    fecha_actualizacion: str
    id_usuario: int

    @classmethod
    def desde_fila(cls, fila: sqlite3.Row) -> "Incidencia":
        """Construye el modelo a partir de una fila SQLite."""
        return cls(
            id=fila["id"],
            titulo=fila["titulo"],
            descripcion=fila["descripcion"],
            categoria=fila["categoria"],
            estado=fila["estado"],
            latitud=fila["latitud"],
            longitud=fila["longitud"],
            fecha_reporte=fila["fecha_reporte"],
            fecha_actualizacion=fila["fecha_actualizacion"],
            id_usuario=fila["id_usuario"],
        )

    def a_dict(self) -> dict[str, int | float | str]:
        """Devuelve los campos de la incidencia como diccionario."""
        return {
            "id": self.id,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "categoria": self.categoria,
            "estado": self.estado,
            "latitud": self.latitud,
            "longitud": self.longitud,
            "fecha_reporte": self.fecha_reporte,
            "fecha_actualizacion": self.fecha_actualizacion,
            "id_usuario": self.id_usuario,
        }


@dataclass(frozen=True, slots=True)
class CambioEstadoIncidencia:
    """Incidencia actualizada y estado previo confirmado en la transacción."""

    incidencia: Incidencia
    estado_anterior: str
