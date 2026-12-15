"""Creación idempotente del esquema relacional de la aplicación."""

from database.conexion import conectar_base_datos


ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL CHECK (length(trim(nombre)) > 0),
    correo TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK (length(trim(correo)) > 0),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    rol TEXT NOT NULL DEFAULT 'ciudadano'
        CHECK (rol IN ('ciudadano', 'administrador')),
    fecha_registro TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS incidencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo TEXT NOT NULL CHECK (length(trim(titulo)) > 0),
    descripcion TEXT NOT NULL CHECK (length(trim(descripcion)) > 0),
    categoria TEXT NOT NULL CHECK (
        categoria IN (
            'Baches',
            'Alumbrado público',
            'Basura',
            'Fugas de agua',
            'Espacios públicos',
            'Otros'
        )
    ),
    estado TEXT NOT NULL DEFAULT 'Pendiente'
        CHECK (estado IN ('Pendiente', 'En Proceso', 'Resuelto')),
    latitud REAL NOT NULL CHECK (latitud BETWEEN -90 AND 90),
    longitud REAL NOT NULL CHECK (longitud BETWEEN -180 AND 180),
    fecha_reporte TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    id_usuario INTEGER NOT NULL,
    FOREIGN KEY (id_usuario) REFERENCES usuarios (id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS historial_estados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_incidencia INTEGER NOT NULL,
    estado_anterior TEXT NOT NULL
        CHECK (estado_anterior IN ('Pendiente', 'En Proceso', 'Resuelto')),
    estado_nuevo TEXT NOT NULL
        CHECK (estado_nuevo IN ('Pendiente', 'En Proceso', 'Resuelto')),
    fecha_cambio TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    id_administrador INTEGER NOT NULL,
    CHECK (estado_anterior != estado_nuevo),
    FOREIGN KEY (id_incidencia) REFERENCES incidencias (id) ON DELETE CASCADE,
    FOREIGN KEY (id_administrador) REFERENCES usuarios (id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_incidencias_usuario
    ON incidencias (id_usuario);
CREATE INDEX IF NOT EXISTS idx_incidencias_estado
    ON incidencias (estado);
CREATE INDEX IF NOT EXISTS idx_historial_incidencia
    ON historial_estados (id_incidencia);

CREATE TRIGGER IF NOT EXISTS actualizar_fecha_incidencia
AFTER UPDATE OF titulo, descripcion, categoria, estado, latitud, longitud
ON incidencias
FOR EACH ROW
WHEN NEW.fecha_actualizacion = OLD.fecha_actualizacion
BEGIN
    UPDATE incidencias
    SET fecha_actualizacion = strftime('%Y-%m-%d %H:%M:%f', 'now')
    WHERE id = NEW.id;
END;
"""


def inicializar_base_datos(ruta_base_datos: str) -> None:
    """Crea las tablas e índices si todavía no existen."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        conexion.executescript(
            f"BEGIN IMMEDIATE;\n{ESQUEMA_SQL}\nCOMMIT;"
        )
