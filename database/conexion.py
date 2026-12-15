"""Apertura y administración del ciclo de vida de conexiones SQLite."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def conectar_base_datos(ruta_base_datos: str) -> Iterator[sqlite3.Connection]:
    """Abre una conexión SQLite y garantiza su cierre y transacción."""
    if ruta_base_datos != ":memory:":
        Path(ruta_base_datos).parent.mkdir(parents=True, exist_ok=True)

    conexion = sqlite3.connect(ruta_base_datos, timeout=10)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.execute("PRAGMA busy_timeout = 10000")

    try:
        yield conexion
        conexion.commit()
    except sqlite3.Error:
        conexion.rollback()
        raise
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()
