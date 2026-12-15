# Arquitectura

## Resumen

La aplicación es un monolito Flask organizado por responsabilidades. Los
controladores atienden HTTP y validan permisos; los servicios concentran las
operaciones de persistencia y las integraciones; SQLite conserva los datos.
Jinja2 renderiza las vistas y JavaScript añade interacciones de mapas y
actualización de estados.

```mermaid
flowchart LR
    U[Ciudadano o administrador] -->|HTTP y formularios| F[Aplicación Flask]
    F --> C[Controladores]
    C --> S[Servicios]
    S --> DB[(SQLite)]
    C -->|HTML| U
    U -->|JavaScript y Leaflet| OSM[OpenStreetMap]
    C -->|Notificaciones| N[Servicio de notificaciones]
    N -->|HTTPS JSON| M[Webhook de Make]
```

OpenStreetMap entrega las teselas del mapa al navegador. Make no se conecta a
SQLite: recibe eventos HTTP después de que la operación local ha terminado.

## Capas y responsabilidades

- **`app.py`** crea la aplicación, registra blueprints, configura CSRF y
  proporciona el comando local para promover una cuenta a administrador.
- **`config.py`** lee la configuración del proceso y `.env`; la base de datos
  y los webhooks se pueden cambiar sin modificar código.
- **`controllers/`** valida formularios, autentica solicitudes y prepara las
  respuestas HTML/JSON. Los blueprints separan autenticación, ciudadanía,
  administración e incidencias.
- **`models/`** define objetos de usuario e incidencia y sus serializaciones.
- **`services/gestor_datos.py`** contiene consultas SQLite parametrizadas y
  operaciones de usuarios, incidencias, estadísticas e historial.
- **`services/notificaciones.py`** decide qué eventos enviar y selecciona el
  webhook configurado.
- **`services/integracion_nocode.py`** envía JSON a Make con Requests, exige
  HTTPS y aplica límites de espera.
- **`templates/`** contiene la interfaz Jinja2 y las páginas de error.
- **`static/`** contiene CSS, JavaScript y el logotipo.
- **`database/`** contiene la conexión y la inicialización idempotente del
  esquema SQLite.
- **`deployment/`** contiene plantillas de despliegue; no incluye credenciales.

## Flujos principales

### Registro y acceso

1. Flask-WTF valida los campos y el token CSRF.
2. El controlador de autenticación verifica los datos y almacena la contraseña
   mediante un hash de Werkzeug.
3. La sesión conserva el identificador de usuario, no la contraseña ni el rol.
4. En una ruta protegida, el decorador vuelve a consultar el usuario y el rol
   actual en SQLite.

El registro público solo crea ciudadanos. La asignación administrativa se
realiza mediante el comando local `flask --app app promover-admin correo`.

### Reportes y mapa

1. El formulario ciudadano valida título, descripción, categoría y coordenadas.
2. El servicio crea la incidencia con estado `Pendiente`.
3. El endpoint `GET /incidencias/mapa` devuelve solo los reportes del usuario
   autenticado; el administrador puede consultar todos.
4. Leaflet representa los datos persistidos, no una colección estática.

### Gestión y notificaciones

1. Un administrador cambia el estado desde el panel.
2. SQLite actualiza la incidencia y agrega el historial dentro de una misma
   transacción.
3. Al pasar por primera vez a `Resuelto`, el controlador obtiene los datos del
   ciudadano y solicita el envío del evento a Make.
4. Al crear un reporte de una categoría configurada en
   `MAKE_CRITICAL_CATEGORIES`, se envía el evento crítico.

El envío HTTP es síncrono y tiene tiempos de espera acotados. Si Make no está
configurado, la notificación se omite. Si falla, la incidencia no se revierte:
la interfaz muestra un aviso y el servidor registra el tipo de error sin
escribir la URL secreta en el log. El evento no se reintenta automáticamente.

## Configuración y ejecución

La configuración local se guarda en `.env`; ese archivo y la base de desarrollo
se excluyen de Git. La aplicación inicializa el esquema al crear la instancia
Flask. Consulta [README.md](../README.md) para instalación, pruebas y variables
de entorno. El diagrama de tablas está en [modelo_datos.md](./modelo_datos.md).
