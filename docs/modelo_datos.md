# Modelo de datos

La base de datos principal es SQLite. El esquema se crea de forma idempotente
al iniciar Flask; su implementación está en
[`database/inicializar_db.py`](../database/inicializar_db.py). Cada conexión
activa las claves foráneas. Las pruebas utilizan archivos de base de datos
temporales.

## Diagrama entidad-relación

```mermaid
erDiagram
    USUARIOS ||--o{ INCIDENCIAS : registra
    INCIDENCIAS ||--o{ HISTORIAL_ESTADOS : conserva
    USUARIOS ||--o{ HISTORIAL_ESTADOS : administra

    USUARIOS {
        INTEGER id PK
        TEXT nombre
        TEXT correo UK
        TEXT password_hash
        TEXT rol
        TEXT fecha_registro
    }
    INCIDENCIAS {
        INTEGER id PK
        TEXT titulo
        TEXT descripcion
        TEXT categoria
        TEXT estado
        REAL latitud
        REAL longitud
        TEXT fecha_reporte
        TEXT fecha_actualizacion
        INTEGER id_usuario FK
    }
    HISTORIAL_ESTADOS {
        INTEGER id PK
        INTEGER id_incidencia FK
        TEXT estado_anterior
        TEXT estado_nuevo
        TEXT fecha_cambio
        INTEGER id_administrador FK
    }
```

## Tablas y restricciones

### `usuarios`

| Columna | Tipo | Regla |
| --- | --- | --- |
| `id` | INTEGER | Clave primaria autoincremental. |
| `nombre` | TEXT | Obligatorio, no puede quedar vacío. |
| `correo` | TEXT | Obligatorio, único con comparación `NOCASE`. |
| `password_hash` | TEXT | Obligatorio; almacena un hash, no la contraseña original. |
| `rol` | TEXT | `ciudadano` por defecto; valores permitidos: `ciudadano`, `administrador`. |
| `fecha_registro` | TEXT | Fecha UTC creada por SQLite por defecto. |

### `incidencias`

| Columna | Tipo | Regla |
| --- | --- | --- |
| `id` | INTEGER | Clave primaria autoincremental. |
| `titulo` | TEXT | Obligatorio, no puede quedar vacío. |
| `descripcion` | TEXT | Obligatoria, no puede quedar vacía. |
| `categoria` | TEXT | Una de las seis categorías aceptadas por el sistema. |
| `estado` | TEXT | `Pendiente` por defecto; `Pendiente`, `En Proceso` o `Resuelto`. |
| `latitud` | REAL | Obligatoria y dentro de `-90..90`. |
| `longitud` | REAL | Obligatoria y dentro de `-180..180`. |
| `fecha_reporte` | TEXT | Fecha de creación UTC asignada por SQLite. |
| `fecha_actualizacion` | TEXT | Fecha de modificación; se renueva mediante un trigger. |
| `id_usuario` | INTEGER | Clave foránea a `usuarios.id`; la eliminación del usuario se restringe. |

Categorías admitidas: `Baches`, `Alumbrado público`, `Basura`, `Fugas de agua`,
`Espacios públicos` y `Otros`.

### `historial_estados`

| Columna | Tipo | Regla |
| --- | --- | --- |
| `id` | INTEGER | Clave primaria autoincremental. |
| `id_incidencia` | INTEGER | Clave foránea; al eliminar una incidencia se borra su historial. |
| `estado_anterior` | TEXT | Debe ser un estado válido y diferente al nuevo. |
| `estado_nuevo` | TEXT | Debe ser un estado válido y diferente al anterior. |
| `fecha_cambio` | TEXT | Fecha UTC asignada por SQLite. |
| `id_administrador` | INTEGER | Clave foránea a `usuarios.id`; la aplicación valida el rol antes del cambio. |

## Relaciones, índices y comportamiento

- Un ciudadano puede registrar varias incidencias; cada incidencia pertenece a
  un único usuario.
- Una incidencia puede tener múltiples cambios de estado, cada uno vinculado a
  la cuenta administradora que lo realizó.
- `idx_incidencias_usuario`, `idx_incidencias_estado` e
  `idx_historial_incidencia` ayudan a las consultas habituales.
- El trigger `actualizar_fecha_incidencia` renueva `fecha_actualizacion` ante
  cambios de los datos o el estado.
- El servicio comprueba el rol administrador y actualiza el estado junto con
  el historial dentro de una transacción.
- La condición de incidencia crítica no es una columna: se determina mediante
  `MAKE_CRITICAL_CATEGORIES` en la configuración del entorno.

La ruta local se establece con `DATABASE_PATH`; por defecto es
`database/incidencias.db`. Ese archivo no debe publicarse ni contener datos
reales en GitHub. Consulta [arquitectura.md](./arquitectura.md) para los flujos
de lectura y escritura.
