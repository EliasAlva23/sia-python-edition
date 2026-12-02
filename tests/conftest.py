"""Cada prueba usa una base nueva: SQLite en una carpeta temporal (nunca la database.db real) o, si se define
SIA_TEST_DATABASE_URL, un esquema PostgreSQL vacío que se borra al terminar.

    $env:SIA_TEST_DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/postgres"; python -m pytest -q
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


@pytest.fixture
def db(tmp_path, monkeypatch):
    ruta = tmp_path / "sia_test.db"
    monkeypatch.setenv("SIA_DB_PATH", str(ruta))
    monkeypatch.setenv("SIA_SECRET", "clave-de-pruebas-no-usar-en-produccion")
    monkeypatch.setenv("SIA_DEMO", "0")  # cada prueba activa la demostración solo si la necesita
    monkeypatch.delenv("SIA_DEMO_CLAVE", raising=False)
    monkeypatch.delenv("SIA_SUPERADMINS", raising=False)
    monkeypatch.delenv("SIA_SUPERADMIN_CLAVE_INICIAL", raising=False)
    monkeypatch.delenv("SIA_DATABASE_URL", raising=False)
    url_pg = os.environ.get("SIA_TEST_DATABASE_URL")
    esquema = None
    if url_pg:
        esquema = _esquema_postgres(url_pg)
        separador = "&" if "?" in url_pg else "?"
        monkeypatch.setenv("SIA_DATABASE_URL", f"{url_pg}{separador}options=-csearch_path%3D{esquema}")
    import core.database as database
    import core.security as security

    monkeypatch.setattr(database, "DB_PATH", ruta)
    monkeypatch.setattr(security, "_secreto_cache", None)
    database.init_db()
    yield ruta
    if esquema:
        from core import postgres

        postgres.POOL._cerrar_todas()
        _borrar_esquema(url_pg, esquema)


def _esquema_postgres(url: str) -> str:
    import psycopg

    nombre = "prueba_" + uuid.uuid4().hex[:12]
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {nombre}")
    return nombre


def _borrar_esquema(url: str, nombre: str) -> None:
    import psycopg

    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"DROP SCHEMA IF EXISTS {nombre} CASCADE")


@pytest.fixture
def institucion(db):
    from models.institucion import Institucion

    return Institucion.todas()[0]


@pytest.fixture
def otra_institucion(db):
    from models.institucion import Institucion

    return Institucion.crear(nombre="Instituto Superior N° 5", nombre_corto="IS N° 5", slug="is5",
                             color_primario="#3F7C70", color_secundario="#2E5772", umbral_regular=75,
                             umbral_promocion=80, tolerancia_tarde=10)


def crear_materia(docente_id: int, institucion_id: int, nombre: str = "Didáctica General"):
    from models.materia import Materia

    return Materia.crear(docente_id, institucion_id, nombre=nombre, curso="1° Año", comision="Comisión 1",
                         turno="Mañana", dias=["Lunes"], hora_inicio="08:00", hora_fin="10:00")
