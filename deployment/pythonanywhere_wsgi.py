"""Configuración WSGI para copiar al archivo WSGI del sitio en PythonAnywhere."""

import os
import sys
from pathlib import Path


__all__ = ["application"]


project_home = Path("/home/REEMPLAZA_USUARIO/Sistema_Incidencias_Urbanas")
if not (project_home / "app.py").is_file():
    raise RuntimeError(
        "Edita project_home en la configuración WSGI con la ruta real del proyecto."
    )

project_path = str(project_home)
if project_path not in sys.path:
    sys.path.insert(0, project_path)

os.environ["FLASK_ENV"] = "production"

from app import app as application
