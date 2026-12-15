"""Operaciones de persistencia para usuarios e incidencias."""

from models.incidencia import CambioEstadoIncidencia, Incidencia
from models.usuario import Usuario
from database.conexion import conectar_base_datos


def crear_usuario(
    ruta_base_datos: str,
    nombre: str,
    correo: str,
    password_hash: str,
) -> Usuario:
    """Registra un ciudadano; el rol no se acepta desde quien llama."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        cursor = conexion.execute(
            """
            INSERT INTO usuarios (nombre, correo, password_hash)
            VALUES (?, ?, ?)
            """,
            (nombre.strip(), correo.strip().lower(), password_hash),
        )
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite no devolvió el identificador del usuario.")

        fila = conexion.execute(
            "SELECT * FROM usuarios WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        if fila is None:
            raise RuntimeError("No se pudo recuperar el usuario recién creado.")
        return Usuario.desde_fila(fila)


def obtener_usuario_por_id(
    ruta_base_datos: str,
    id_usuario: int,
) -> Usuario | None:
    """Busca un usuario por su identificador."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        fila = conexion.execute(
            "SELECT * FROM usuarios WHERE id = ?",
            (id_usuario,),
        ).fetchone()
        return Usuario.desde_fila(fila) if fila is not None else None


def obtener_usuario_por_correo(
    ruta_base_datos: str,
    correo: str,
) -> Usuario | None:
    """Busca un usuario usando correo sin distinguir mayúsculas."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        fila = conexion.execute(
            "SELECT * FROM usuarios WHERE correo = ?",
            (correo.strip(),),
        ).fetchone()
        return Usuario.desde_fila(fila) if fila is not None else None


def promover_usuario_a_administrador(
    ruta_base_datos: str,
    correo: str,
) -> bool:
    """Promueve desde un comando local a un usuario ya registrado."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        cursor = conexion.execute(
            "UPDATE usuarios SET rol = ? WHERE correo = ?",
            ("administrador", correo.strip()),
        )
        return cursor.rowcount > 0


def crear_incidencia(
    ruta_base_datos: str,
    titulo: str,
    descripcion: str,
    categoria: str,
    latitud: float,
    longitud: float,
    id_usuario: int,
) -> Incidencia:
    """Registra una incidencia en estado Pendiente."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        cursor = conexion.execute(
            """
            INSERT INTO incidencias (
                titulo, descripcion, categoria, latitud, longitud, id_usuario
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                titulo.strip(),
                descripcion.strip(),
                categoria,
                latitud,
                longitud,
                id_usuario,
            ),
        )
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite no devolvió el identificador de la incidencia.")

        fila = conexion.execute(
            "SELECT * FROM incidencias WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        if fila is None:
            raise RuntimeError("No se pudo recuperar la incidencia recién creada.")
        return Incidencia.desde_fila(fila)


def obtener_incidencia(
    ruta_base_datos: str,
    id_incidencia: int,
) -> Incidencia | None:
    """Busca una incidencia por su identificador."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        fila = conexion.execute(
            "SELECT * FROM incidencias WHERE id = ?",
            (id_incidencia,),
        ).fetchone()
        return Incidencia.desde_fila(fila) if fila is not None else None


def listar_incidencias(
    ruta_base_datos: str,
    id_usuario: int | None = None,
    estado: str | None = None,
    categoria: str | None = None,
) -> list[Incidencia]:
    """Lista incidencias con filtros opcionales aplicados mediante parámetros."""
    condiciones: list[str] = []
    parametros: list[int | str] = []

    if id_usuario is not None:
        condiciones.append("id_usuario = ?")
        parametros.append(id_usuario)
    if estado is not None:
        condiciones.append("estado = ?")
        parametros.append(estado)
    if categoria is not None:
        condiciones.append("categoria = ?")
        parametros.append(categoria)

    consulta = "SELECT * FROM incidencias"
    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)
    consulta += " ORDER BY fecha_reporte DESC, id DESC"

    with conectar_base_datos(ruta_base_datos) as conexion:
        filas = conexion.execute(consulta, parametros).fetchall()
        return [Incidencia.desde_fila(fila) for fila in filas]


def obtener_resumen_incidencias(
    ruta_base_datos: str,
    id_usuario: int | None = None,
) -> dict[str, int]:
    """Cuenta incidencias por estado, con filtro opcional por ciudadano."""
    consulta = """
        SELECT COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN estado = 'Pendiente' THEN 1 ELSE 0 END), 0)
                   AS pendientes,
               COALESCE(SUM(CASE WHEN estado = 'En Proceso' THEN 1 ELSE 0 END), 0)
                   AS en_proceso,
               COALESCE(SUM(CASE WHEN estado = 'Resuelto' THEN 1 ELSE 0 END), 0)
                   AS resueltas
        FROM incidencias
    """
    parametros: tuple[int, ...] = ()
    if id_usuario is not None:
        consulta += " WHERE id_usuario = ?"
        parametros = (id_usuario,)

    with conectar_base_datos(ruta_base_datos) as conexion:
        fila = conexion.execute(consulta, parametros).fetchone()
        if fila is None:
            raise RuntimeError("No se pudieron calcular las estadísticas.")
        return {clave: int(fila[clave]) for clave in fila.keys()}


def listar_incidencias_detalladas(
    ruta_base_datos: str,
    id_usuario: int | None = None,
    estado: str | None = None,
    categoria: str | None = None,
    fecha_desde: str | None = None,
    fecha_hasta: str | None = None,
    titulo: str | None = None,
    limite: int | None = None,
) -> list[dict[str, int | float | str]]:
    """Lista incidencias con datos del ciudadano y filtros parametrizados."""
    condiciones: list[str] = []
    parametros: list[int | str] = []

    if id_usuario is not None:
        condiciones.append("i.id_usuario = ?")
        parametros.append(id_usuario)
    if estado:
        condiciones.append("i.estado = ?")
        parametros.append(estado)
    if categoria:
        condiciones.append("i.categoria = ?")
        parametros.append(categoria)
    if fecha_desde:
        condiciones.append("date(i.fecha_reporte) >= date(?)")
        parametros.append(fecha_desde)
    if fecha_hasta:
        condiciones.append("date(i.fecha_reporte) <= date(?)")
        parametros.append(fecha_hasta)
    if titulo:
        condiciones.append("i.titulo LIKE ?")
        parametros.append(f"%{titulo}%")

    consulta = """
        SELECT i.id, i.titulo, i.descripcion, i.categoria, i.estado,
               i.latitud, i.longitud, i.fecha_reporte, i.fecha_actualizacion,
               i.id_usuario, u.nombre AS ciudadano, u.correo AS correo_ciudadano
        FROM incidencias AS i
        JOIN usuarios AS u ON u.id = i.id_usuario
    """
    if condiciones:
        consulta += " WHERE " + " AND ".join(condiciones)
    consulta += " ORDER BY i.fecha_reporte DESC, i.id DESC"
    if limite is not None:
        if limite < 1:
            raise ValueError("El límite debe ser mayor que cero.")
        consulta += " LIMIT ?"
        parametros.append(limite)

    with conectar_base_datos(ruta_base_datos) as conexion:
        filas = conexion.execute(consulta, parametros).fetchall()
        return [dict(fila) for fila in filas]


def obtener_incidencia_detallada(
    ruta_base_datos: str,
    id_incidencia: int,
) -> dict[str, int | float | str] | None:
    """Obtiene el detalle de una incidencia junto con su ciudadano."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        fila = conexion.execute(
            """
            SELECT i.id, i.titulo, i.descripcion, i.categoria, i.estado,
                   i.latitud, i.longitud, i.fecha_reporte, i.fecha_actualizacion,
                   i.id_usuario, u.nombre AS ciudadano, u.correo AS correo_ciudadano
            FROM incidencias AS i
            JOIN usuarios AS u ON u.id = i.id_usuario
            WHERE i.id = ?
            """,
            (id_incidencia,),
        ).fetchone()
        return dict(fila) if fila is not None else None


def actualizar_incidencia(
    ruta_base_datos: str,
    id_incidencia: int,
    titulo: str,
    descripcion: str,
    categoria: str,
    latitud: float,
    longitud: float,
) -> Incidencia | None:
    """Actualiza los datos descriptivos y la ubicación de una incidencia."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        cursor = conexion.execute(
            """
            UPDATE incidencias
            SET titulo = ?, descripcion = ?, categoria = ?,
                latitud = ?, longitud = ?
            WHERE id = ?
            """,
            (
                titulo.strip(),
                descripcion.strip(),
                categoria,
                latitud,
                longitud,
                id_incidencia,
            ),
        )
        if cursor.rowcount == 0:
            return None

        fila = conexion.execute(
            "SELECT * FROM incidencias WHERE id = ?",
            (id_incidencia,),
        ).fetchone()
        if fila is None:
            raise RuntimeError("No se pudo recuperar la incidencia actualizada.")
        return Incidencia.desde_fila(fila)


def cambiar_estado_incidencia(
    ruta_base_datos: str,
    id_incidencia: int,
    estado_nuevo: str,
    id_administrador: int,
) -> CambioEstadoIncidencia | None:
    """Cambia estado y registra su historial en una transacción atómica."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        administrador = conexion.execute(
            "SELECT rol FROM usuarios WHERE id = ?",
            (id_administrador,),
        ).fetchone()
        if administrador is None or administrador["rol"] != "administrador":
            raise PermissionError("Solo un administrador puede cambiar estados.")

        incidencia = conexion.execute(
            "SELECT * FROM incidencias WHERE id = ?",
            (id_incidencia,),
        ).fetchone()
        if incidencia is None:
            return None
        if incidencia["estado"] == estado_nuevo:
            return CambioEstadoIncidencia(
                incidencia=Incidencia.desde_fila(incidencia),
                estado_anterior=incidencia["estado"],
            )

        estado_anterior = incidencia["estado"]
        conexion.execute(
            "UPDATE incidencias SET estado = ? WHERE id = ?",
            (estado_nuevo, id_incidencia),
        )
        conexion.execute(
            """
            INSERT INTO historial_estados (
                id_incidencia, estado_anterior, estado_nuevo, id_administrador
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                id_incidencia,
                estado_anterior,
                estado_nuevo,
                id_administrador,
            ),
        )
        fila_actualizada = conexion.execute(
            "SELECT * FROM incidencias WHERE id = ?",
            (id_incidencia,),
        ).fetchone()
        if fila_actualizada is None:
            raise RuntimeError("No se pudo recuperar la incidencia actualizada.")
        return CambioEstadoIncidencia(
            incidencia=Incidencia.desde_fila(fila_actualizada),
            estado_anterior=estado_anterior,
        )


def eliminar_incidencia(
    ruta_base_datos: str,
    id_incidencia: int,
) -> bool:
    """Elimina una incidencia existente y su historial relacionado."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        cursor = conexion.execute(
            "DELETE FROM incidencias WHERE id = ?",
            (id_incidencia,),
        )
        return cursor.rowcount > 0


def listar_historial_estados(
    ruta_base_datos: str,
    id_incidencia: int,
) -> list[dict[str, int | str]]:
    """Devuelve los cambios de estado y el nombre del administrador."""
    with conectar_base_datos(ruta_base_datos) as conexion:
        filas = conexion.execute(
            """
            SELECT h.id, h.id_incidencia, h.estado_anterior, h.estado_nuevo,
                   h.fecha_cambio, h.id_administrador, u.nombre AS administrador
            FROM historial_estados AS h
            JOIN usuarios AS u ON u.id = h.id_administrador
            WHERE h.id_incidencia = ?
            ORDER BY h.fecha_cambio DESC, h.id DESC
            """,
            (id_incidencia,),
        ).fetchall()
        return [dict(fila) for fila in filas]
