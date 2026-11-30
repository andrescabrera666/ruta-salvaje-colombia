import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Configurar la conexión antes de importar main protege incluso una DATABASE_URL de producción.
_carpeta = TemporaryDirectory(prefix="ruta_salvaje_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_carpeta.name) / 'pruebas.db'}"
os.environ["ENVIRONMENT"] = "test"

from sqlmodel import SQLModel

from app import database as db


@pytest.fixture(autouse=True)
def base_limpia():
    db.crear_tablas()
    with db.engine.begin() as conexion:
        for tabla in reversed(SQLModel.metadata.sorted_tables):
            conexion.execute(tabla.delete())
