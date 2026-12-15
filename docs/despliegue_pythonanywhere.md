# Despliegue en PythonAnywhere

Esta guía prepara el despliegue de la aplicación Flask en PythonAnywhere. El
despliegue real requiere una cuenta y una configuración manual en el panel; no
se suben credenciales ni datos de usuarios desde este repositorio.

## Antes de empezar

- Publica el proyecto en GitHub siguiendo la sección GitHub de
  [README.md](../README.md), o carga los archivos mediante el mecanismo
  permitido por tu cuenta.
- Usa una versión de Python igual o superior a 3.10 que esté disponible para
  tu cuenta de PythonAnywhere.
- Ten a mano una clave `SECRET_KEY` nueva, generada de forma segura.
- Decide si activarás webhooks de Make. No son necesarios para iniciar la web.

## Crear y preparar la aplicación web

1. En el panel de PythonAnywhere, crea una aplicación web Flask con una versión
   de Python compatible con el proyecto.
2. Clona o carga el proyecto en una carpeta dentro de tu directorio personal;
   por ejemplo:

   ```text
   /home/TU_USUARIO/Sistema_Incidencias_Urbanas
   ```

3. Crea un entorno virtual con la versión de Python elegida e instala las
   dependencias:

   ```bash
   cd ~/Sistema_Incidencias_Urbanas
   python3 -m venv ~/.virtualenvs/incidencias
   source ~/.virtualenvs/incidencias/bin/activate
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

   Si el panel ya creó un entorno virtual para la aplicación, puedes usar ese
   entorno en lugar de crear otro. Configura la ruta de ese entorno en la
   sección **Virtualenv** del panel.

## Configuración privada

Crea `.env` en la carpeta del proyecto en el servidor; no lo añadas al
repositorio. Incluye al menos:

```dotenv
FLASK_ENV=production
SECRET_KEY=PEGA_AQUI_UNA_CLAVE_ALEATORIA_PRIVADA
DATABASE_PATH=database/incidencias.db
MAP_TILE_URL=https://tile.openstreetmap.org/{z}/{x}/{y}.png
MAKE_CRITICAL_WEBHOOK_URL=
MAKE_RESOLVED_WEBHOOK_URL=
MAKE_CRITICAL_CATEGORIES=
```

Genera `SECRET_KEY` en el servidor con `python -c "import secrets;
print(secrets.token_hex(32))"` y reemplaza el marcador. Para activar Make,
añade URL HTTPS y las categorías que tu organización considere críticas.
Protege `.env` para que solo tu usuario del servidor pueda leerlo.

`database/incidencias.db` se crea automáticamente al importar la aplicación.
Debe permanecer en una carpeta escribible y persistente del directorio privado
del proyecto, nunca bajo la carpeta pública `static/`. Inclúyela en copias de
seguridad privadas si necesitas conservar los reportes. No la subas a GitHub.

## Configurar WSGI

Abre el archivo WSGI indicado por el panel de PythonAnywhere y copia el
contenido de [`deployment/pythonanywhere_wsgi.py`](../deployment/pythonanywhere_wsgi.py).
Cambia `project_home` por la ruta real de tu proyecto, por ejemplo:

```python
project_home = Path("/home/TU_USUARIO/Sistema_Incidencias_Urbanas")
```

El archivo WSGI configura `FLASK_ENV=production` antes de importar Flask, de
modo que `DEBUG` queda desactivado y las cookies de sesión requieren HTTPS.
En el panel, configura el entorno virtual seleccionado y la carpeta de archivos
estáticos:

```text
URL: /static/
Directorio: /home/TU_USUARIO/Sistema_Incidencias_Urbanas/static/
```

Guarda los cambios y pulsa **Reload** en el panel. No ejecutes `flask run` como
servidor de producción; el tráfico debe entrar por WSGI.

## Crear la cuenta administradora

Desde una consola del servidor, activa el mismo entorno virtual, cambia al
directorio del proyecto y promueve una cuenta que ya se haya registrado:

```bash
cd ~/Sistema_Incidencias_Urbanas
source ~/.virtualenvs/incidencias/bin/activate
flask --app app promover-admin correo@ejemplo.com
```

No crees administradores editando datos enviados por el navegador. El comando
solo puede ejecutarlo una persona con acceso a la consola del servidor.

## Comprobaciones posteriores

1. Abre la URL HTTPS asignada y confirma que cargue la página principal.
2. Registra una cuenta ciudadana, inicia sesión y crea un reporte de prueba.
3. Comprueba que el mapa cargue y que el reporte aparezca en SQLite.
4. Promueve una cuenta de prueba, inicia sesión como administrador, cambia el
   estado y comprueba el historial.
5. Si configuraste Make, confirma cada evento en el historial de ejecuciones de
   Make. Los fallos de webhook no revierten el reporte.
6. Elimina las cuentas y reportes de demostración si el sitio conservará otros
   datos.

Consulta los logs del sitio desde el panel si la aplicación no carga. Nunca
copies contraseñas, `.env`, URL completas de webhooks o datos personales a
capturas que se vayan a compartir.

## Límites de SQLite

SQLite es adecuado para una demostración académica de tráfico moderado en una
sola instancia con almacenamiento persistente. No compartas simultáneamente el
archivo entre instancias ni lo coloques en `static/`. Para mayor concurrencia,
escalado horizontal o alta disponibilidad, antes de publicar para producción
habría que migrar la persistencia a una base de datos de servidor y revisar el
esquema, las copias de seguridad y el despliegue.
