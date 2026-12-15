# Sistema Inteligente de Gestión de Incidencias Urbanas

Plataforma web para que la ciudadanía reporte incidencias urbanas y para que
personal autorizado gestione su atención.

## Objetivos

- Facilitar el registro de problemas urbanos con una ubicación precisa.
- Permitir el seguimiento de reportes y su estado.
- Dar al personal administrador herramientas para gestionar incidencias.
- Mantener los datos protegidos con autenticación, permisos y validaciones.

## Tecnologías

- **Backend:** Python y Flask.
- **Interfaz:** HTML5, CSS3, JavaScript y plantillas Jinja2.
- **Persistencia:** SQLite.
- **Mapa:** Leaflet y teselas de OpenStreetMap.
- **Automatización:** Requests y webhooks de Make (opcional).
- **Pruebas:** pytest.

## Requisitos

- Python 3.10 o posterior.
- PowerShell en Windows (o una terminal compatible).
- Conexión a Internet para cargar Leaflet y las teselas de OpenStreetMap.
- Git para crear un repositorio local y publicarlo en GitHub (opcional).

## Instalación y configuración

Desde esta carpeta del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Genera una clave de sesión segura y guárdala en `SECRET_KEY` dentro de `.env`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

El archivo `.env` está excluido de Git. No publiques su contenido ni copies su
clave a `.env.example`.

### Variables de configuración

Edita `.env` en tu máquina. Las URL de Make y las categorías críticas son
opcionales; el mapa usa OpenStreetMap si no cambias `MAP_TILE_URL`.

| Variable | Uso |
| --- | --- |
| `FLASK_ENV` | Entorno de ejecución, normalmente `development` en local. |
| `SECRET_KEY` | Firma de sesiones y tokens CSRF; usa un valor aleatorio privado. |
| `DATABASE_PATH` | Ruta local de SQLite. |
| `MAP_TILE_URL` | Plantilla URL de teselas con `{z}`, `{x}` y `{y}`. |
| `MAKE_CRITICAL_WEBHOOK_URL` | Webhook HTTPS de Make para reportes críticos. |
| `MAKE_CRITICAL_CATEGORIES` | Categorías críticas separadas por comas. |
| `MAKE_RESOLVED_WEBHOOK_URL` | Webhook HTTPS para incidencias resueltas. |

## Ejecución y pruebas

```powershell
python app.py
```

Abre `http://127.0.0.1:5010`. Para ejecutar las pruebas:

```powershell
python -m pytest -q
```

Las pruebas usan bases SQLite temporales y sustituyen las llamadas a Make; no
requieren credenciales ni crean datos en la base de desarrollo.

## Autenticación y roles

El registro crea únicamente cuentas ciudadanas y guarda las contraseñas con
hash. Los formularios están protegidos con CSRF. Las rutas privadas verifican
el usuario y consultan su rol actual en SQLite; no confían en un rol recibido
del navegador o de la sesión.

Para dar permisos de administrador, primero registra la cuenta y luego ejecuta
desde la terminal del proyecto:

```powershell
flask --app app promover-admin correo@ejemplo.com
```

Este comando de mantenimiento requiere acceso a la terminal y solo promueve
cuentas existentes. No existe una opción pública para registrarse como
administrador.

## Base de datos

SQLite se inicializa automáticamente al arrancar. La ruta se configura con
`DATABASE_PATH` en `.env`; por defecto es `database/incidencias.db`.
Esta base local se genera automáticamente y se excluye del repositorio para
evitar publicar datos personales.

## Interfaz

La plantilla base mantiene una identidad visual común. La portada, el acceso,
el registro y los paneles de cada rol usan estilos responsivos en español. El
ciudadano puede registrar una incidencia seleccionando su ubicación en Leaflet;
el mapa del ciudadano muestra únicamente sus propios reportes y el panel
administrativo muestra todos los marcadores autorizados desde SQLite. Los
dashboards muestran estadísticas y reportes recientes consultados desde SQLite.
Los ciudadanos pueden consultar todos sus reportes y sus detalles; el panel
administrativo permite filtrar por estado, categoría, fecha y título, revisar el
historial y cambiar estados. Cada cambio válido queda guardado en SQLite, y el
mapa actualiza el color del marcador correspondiente.

La URL de las teselas de OpenStreetMap se configura mediante `MAP_TILE_URL`.
La integración muestra la atribución requerida y solicita geolocalización solo
cuando el usuario pulsa el botón correspondiente. Consulta las condiciones de
uso en [docs/investigacion_apis.md](./docs/investigacion_apis.md).

## Automatización con Make

La aplicación puede enviar dos eventos HTTP a escenarios de Make:

- `incidencia_critica_creada`: se activa solo para categorías incluidas en
  `MAKE_CRITICAL_CATEGORIES`, separadas por comas.
- `incidencia_resuelta`: se activa cuando un administrador cambia el estado a
  `Resuelto`; incluye el correo del ciudadano para que Make pueda notificarle.

En Make, crea un escenario con el módulo **Webhooks > Custom webhook**, copia
la URL generada y configúrala en `.env`:

```dotenv
MAKE_CRITICAL_WEBHOOK_URL=https://hook.make.com/...
MAKE_CRITICAL_CATEGORIES=Fugas de agua,Alumbrado público
MAKE_RESOLVED_WEBHOOK_URL=https://hook.make.com/...
```

Los valores de arriba son ejemplos: define las categorías críticas según las
reglas de tu proyecto y no publiques las URL reales. Los webhooks son
opcionales; si una entrega falla, la incidencia y su estado permanecen
guardados, se muestra un aviso y el servidor registra el fallo sin revelar la
URL. El contrato JSON y los pasos de prueba están en
[docs/investigacion_apis.md](./docs/investigacion_apis.md).

## Estructura del proyecto

```text
Sistema_Incidencias_Urbanas/
├── app.py, config.py, requirements.txt
├── .env.example, .gitignore, README.md
├── controllers/       # Rutas, formularios y autorización por rol
├── database/          # Conexión y creación del esquema SQLite
├── models/            # Usuario e incidencia
├── services/          # Persistencia, mapas y webhooks
├── deployment/        # Plantillas de configuración WSGI
├── templates/         # Jinja2: portada, auth, ciudadano, administrador, errores
├── static/
│   ├── css/           # Estilos compartidos y por rol
│   ├── js/            # Mapas, formularios y acciones de incidencias
│   └── img/           # Logotipo SVG
├── tests/             # Autenticación, SQLite, mapas, dashboards y webhooks
├── evidencias/        # Material académico revisado antes de publicar
│   └── .gitkeep
└── docs/
    ├── arquitectura.md
    ├── despliegue_pythonanywhere.md
    ├── guia_exposicion.md
    ├── modelo_datos.md
    └── investigacion_apis.md
```

`.env`, `.venv/` y `database/incidencias.db` son locales y no deben subirse.

Las notificaciones de Make usan webhooks configurables por entorno y no forman
parte de las transacciones de SQLite.

## Despliegue

La aplicación está preparada para configurar Flask mediante WSGI en
PythonAnywhere. Consulta la guía de [despliegue](./docs/despliegue_pythonanywhere.md).
Se requiere una cuenta y una configuración manual del sitio; antes de publicar,
genera una clave privada, crea `.env` en el servidor y conserva SQLite en una
ruta persistente y privada. No se ha desplegado ni publicado esta aplicación.

## GitHub

Antes de publicar:

1. Instala [Git para Windows](https://git-scm.com/download/win) y abre una
   terminal nueva.
2. Desde esta carpeta, confirma que los archivos privados y la base local se
   ignoran:

   ```powershell
   git check-ignore -v .env database/incidencias.db
   ```

3. Inicializa el repositorio y revisa exactamente qué publicar:

   ```powershell
   git init
   git add .
   git status --short
   git diff --cached --check
   ```

   Comprueba que `.env`, `.venv/` y `database/incidencias.db` no aparecen entre
   los archivos preparados.
4. Crea un repositorio vacío en GitHub, revisa su visibilidad y añade el remoto
   siguiendo las instrucciones de GitHub. Revisa otra vez los archivos antes
   de crear commits o subirlos.

No incluyas contraseñas, URL de webhooks, bases de datos con datos reales ni
capturas que revelen información personal. `.env.example` contiene marcadores
de configuración y no es la configuración real.
