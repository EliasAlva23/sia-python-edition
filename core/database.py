"""Capa de persistencia: PostgreSQL en producción (Secret `SIA_DATABASE_URL`) o SQLite en local y en pruebas.

Cada operación usa una conexión corta mediante `get_connection()`, lo que la hace segura frente a los
múltiples hilos que usa Streamlit para atender sesiones. Con PostgreSQL las conexiones salen de un pool y el SQL
(escrito en el dialecto de SQLite) se traduce en `core/postgres.py`.

Por qué PostgreSQL en la nube: en Streamlit Community Cloud el disco del contenedor es efímero y un archivo
SQLite se borra en cada reinicio. Una base externa (por ejemplo, Supabase) conserva los datos siempre.

Modelo multi-institución (SaaS): cada persona tiene UNA cuenta (DNI único) y roles por institución en
`membresias` (un docente puede trabajar en dos institutos con la misma cuenta).
"""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent


def url_postgres() -> str | None:
    """Cadena de conexión de PostgreSQL (variable de entorno o Secret `SIA_DATABASE_URL`), o None para SQLite."""
    valor = os.environ.get("SIA_DATABASE_URL")
    if valor:
        return valor.strip()
    try:
        import streamlit as st

        if "SIA_DATABASE_URL" in st.secrets:
            return str(st.secrets["SIA_DATABASE_URL"]).strip() or None
    except Exception:  # sin Secrets (pruebas, scripts): SQLite
        pass
    return None


def usa_postgres() -> bool:
    return bool(url_postgres())


def identificador_base() -> str:
    """Identifica la base en uso (para cachés por base), sin exponer la contraseña de la cadena de conexión."""
    url = url_postgres()
    if url:
        import hashlib

        return "pg:" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return str(DB_PATH)

DB_PATH = Path(os.environ.get("SIA_DB_PATH", BASE_DIR / "database.db"))
SCHEMA_VERSION = "9"
ROLES = ("estudiante", "docente", "preceptor", "directivo")

TABLAS = (
    "config", "instituciones", "carreras", "usuarios", "membresias", "docente_carreras", "materias",
    "inscripciones", "clases", "asistencias", "justificativos", "sesiones", "intentos_login",
    "materia_programas", "clase_reportes", "invitaciones", "preceptor_carreras", "asistencia_docente", "actividad",
)

# Definiciones de las tablas que cambiaron su CHECK (se reconstruyen en bases existentes).
_USUARIOS = """
CREATE TABLE IF NOT EXISTS usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    dni           TEXT NOT NULL UNIQUE,
    nombre        TEXT NOT NULL,
    apellido      TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    rol           TEXT NOT NULL CHECK (rol IN ('docente', 'estudiante', 'preceptor', 'directivo')),
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    legajo        TEXT,
    departamento  TEXT,
    activo        INTEGER NOT NULL DEFAULT 1,
    creado_en     TEXT NOT NULL,
    debe_cambiar_password INTEGER NOT NULL DEFAULT 0
)"""

_ASISTENCIAS = """
CREATE TABLE IF NOT EXISTS asistencias (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    clase_id       INTEGER NOT NULL REFERENCES clases(id) ON DELETE CASCADE,
    estudiante_id  INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    estado         TEXT NOT NULL DEFAULT 'presente'
                   CHECK (estado IN ('presente', 'tarde', 'justificado')),
    metodo         TEXT NOT NULL
                   CHECK (metodo IN ('qr_credencial', 'qr_clase', 'pin', 'manual', 'preceptoria', 'justificativo')),
    registrado_por INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    registrado_en  TEXT NOT NULL,
    UNIQUE (clase_id, estudiante_id)
)"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS config (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS instituciones (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    slug             TEXT NOT NULL UNIQUE,
    nombre           TEXT NOT NULL,
    nombre_corto     TEXT NOT NULL,
    color_primario   TEXT NOT NULL DEFAULT '#2E5772',
    color_secundario TEXT NOT NULL DEFAULT '#3F7C70',
    logo             BLOB,
    logo_mime        TEXT,
    umbral_regular   REAL NOT NULL DEFAULT 75 CHECK (umbral_regular BETWEEN 0 AND 100),
    umbral_promocion REAL NOT NULL DEFAULT 80 CHECK (umbral_promocion BETWEEN 0 AND 100),
    tolerancia_tarde INTEGER NOT NULL DEFAULT 10 CHECK (tolerancia_tarde BETWEEN 0 AND 120),
    codigo_docente   TEXT NOT NULL DEFAULT '',
    activa           INTEGER NOT NULL DEFAULT 1,
    creado_en        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS carreras (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    institucion_id INTEGER NOT NULL REFERENCES instituciones(id) ON DELETE CASCADE,
    nombre         TEXT NOT NULL,
    activa         INTEGER NOT NULL DEFAULT 1,
    UNIQUE (institucion_id, nombre)
);

{_USUARIOS};

CREATE TABLE IF NOT EXISTS membresias (
    usuario_id     INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    institucion_id INTEGER NOT NULL REFERENCES instituciones(id) ON DELETE CASCADE,
    rol            TEXT NOT NULL CHECK (rol IN ('estudiante', 'docente', 'preceptor', 'directivo')),
    creado_en      TEXT NOT NULL,
    PRIMARY KEY (usuario_id, institucion_id, rol)
);

CREATE TABLE IF NOT EXISTS docente_carreras (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    carrera_id INTEGER NOT NULL REFERENCES carreras(id) ON DELETE CASCADE,
    PRIMARY KEY (usuario_id, carrera_id)
);

CREATE TABLE IF NOT EXISTS preceptor_carreras (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    carrera_id INTEGER NOT NULL REFERENCES carreras(id) ON DELETE CASCADE,
    PRIMARY KEY (usuario_id, carrera_id)
);

CREATE TABLE IF NOT EXISTS materias (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre           TEXT NOT NULL,
    descripcion      TEXT NOT NULL DEFAULT '',
    curso            TEXT NOT NULL DEFAULT '',
    comision         TEXT NOT NULL DEFAULT '',
    turno            TEXT NOT NULL DEFAULT '',
    dias             TEXT NOT NULL DEFAULT '',
    hora_inicio      TEXT NOT NULL DEFAULT '',
    hora_fin         TEXT NOT NULL DEFAULT '',
    dia_horario      TEXT NOT NULL DEFAULT '',
    docente_id       INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    codigo_clase     TEXT NOT NULL UNIQUE,
    umbral           REAL NOT NULL DEFAULT 75 CHECK (umbral BETWEEN 0 AND 100),
    activa           INTEGER NOT NULL DEFAULT 1,
    creado_en        TEXT NOT NULL,
    institucion_id   INTEGER REFERENCES instituciones(id) ON DELETE CASCADE,
    carrera_id       INTEGER REFERENCES carreras(id) ON DELETE SET NULL,
    umbral_promocion REAL NOT NULL DEFAULT 80
);

CREATE TABLE IF NOT EXISTS inscripciones (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    materia_id    INTEGER NOT NULL REFERENCES materias(id) ON DELETE CASCADE,
    estudiante_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    inscripto_en  TEXT NOT NULL,
    resultado     TEXT CHECK (resultado IN ('aprobado', 'reprobado', 'abandono')),
    UNIQUE (materia_id, estudiante_id)
);

CREATE TABLE IF NOT EXISTS clases (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    materia_id INTEGER NOT NULL REFERENCES materias(id) ON DELETE CASCADE,
    fecha      TEXT NOT NULL,
    tema       TEXT NOT NULL DEFAULT '',
    abierta    INTEGER NOT NULL DEFAULT 1,
    creado_en  TEXT NOT NULL,
    UNIQUE (materia_id, fecha)
);

{_ASISTENCIAS};

CREATE TABLE IF NOT EXISTS asistencia_docente (
    id INTEGER PRIMARY KEY,
    institucion_id INTEGER NOT NULL REFERENCES instituciones(id) ON DELETE CASCADE,
    docente_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    materia_id INTEGER REFERENCES materias(id) ON DELETE CASCADE,
    fecha TEXT NOT NULL,
    estado TEXT NOT NULL CHECK (estado IN ('presente', 'tarde', 'justificado', 'ausente')),
    registrado_por INTEGER NOT NULL REFERENCES usuarios(id),
    registrado_en TEXT NOT NULL
);

-- Justificativos de inasistencia: los carga el alumno (o Preceptoría) y los aprueba Preceptoría o el docente.
CREATE TABLE IF NOT EXISTS justificativos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    estudiante_id  INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    institucion_id INTEGER NOT NULL REFERENCES instituciones(id) ON DELETE CASCADE,
    materia_id     INTEGER REFERENCES materias(id) ON DELETE CASCADE,
    fecha_desde    TEXT NOT NULL,
    fecha_hasta    TEXT NOT NULL,
    motivo         TEXT NOT NULL,
    archivo        BLOB,
    archivo_nombre TEXT,
    archivo_mime   TEXT,
    estado         TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'aprobado', 'rechazado')),
    observacion    TEXT NOT NULL DEFAULT '',
    creado_por     INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en      TEXT NOT NULL,
    resuelto_por   INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    resuelto_en    TEXT
);

-- Sesiones persistentes: la cookie del navegador guarda el token; acá solo su hash.
CREATE TABLE IF NOT EXISTS sesiones (
    token_hash     TEXT PRIMARY KEY,
    usuario_id     INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    institucion_id INTEGER REFERENCES instituciones(id) ON DELETE CASCADE,
    rol            TEXT NOT NULL,
    creada_en      TEXT NOT NULL,
    expira_en      TEXT NOT NULL,
    ultimo_uso     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS intentos_login (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    identificador TEXT NOT NULL,
    exito         INTEGER NOT NULL,
    momento       TEXT NOT NULL
);

-- Programa de la materia (PDF opcional). Tabla aparte para no cargar el archivo al listar materias.
CREATE TABLE IF NOT EXISTS materia_programas (
    materia_id INTEGER PRIMARY KEY REFERENCES materias(id) ON DELETE CASCADE,
    nombre     TEXT NOT NULL,
    contenido  BLOB NOT NULL,
    subido_en  TEXT NOT NULL
);

-- Invitaciones de un solo uso (QR de alta del personal): se guarda solo el hash del token.
CREATE TABLE IF NOT EXISTS invitaciones (
    token_hash     TEXT PRIMARY KEY,
    usuario_id     INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    institucion_id INTEGER NOT NULL REFERENCES instituciones(id) ON DELETE CASCADE,
    rol            TEXT NOT NULL,
    creado_por     INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    creado_en      TEXT NOT NULL,
    expira_en      TEXT NOT NULL,
    usada_en       TEXT
);

-- Registro de actividad: inicios de sesión, altas, correos (enviados o simulados), envíos a Drive, respaldos…
-- Sirve para auditar y para mostrar en la demostración todo lo que hace el sistema.
CREATE TABLE IF NOT EXISTS actividad (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    institucion_id INTEGER REFERENCES instituciones(id) ON DELETE CASCADE,
    usuario_id     INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    tipo           TEXT NOT NULL,
    titulo         TEXT NOT NULL,
    detalle        TEXT NOT NULL DEFAULT '',
    estado         TEXT NOT NULL DEFAULT 'ok',
    creado_en      TEXT NOT NULL
);

-- Reporte PDF generado al cerrar cada clase (para Preceptoría).
CREATE TABLE IF NOT EXISTS clase_reportes (
    clase_id    INTEGER PRIMARY KEY REFERENCES clases(id) ON DELETE CASCADE,
    pdf         BLOB NOT NULL,
    generado_en TEXT NOT NULL
);
"""

# Índices: se crean después de las migraciones (algunos usan columnas que agregan las migraciones).
INDICES = """
CREATE INDEX IF NOT EXISTS idx_asist_estudiante ON asistencias(estudiante_id);
CREATE INDEX IF NOT EXISTS idx_clases_materia   ON clases(materia_id, fecha);
CREATE INDEX IF NOT EXISTS idx_insc_estudiante  ON inscripciones(estudiante_id);
CREATE INDEX IF NOT EXISTS idx_login            ON intentos_login(identificador, momento);
CREATE INDEX IF NOT EXISTS idx_materias_inst    ON materias(institucion_id, activa);
CREATE INDEX IF NOT EXISTS idx_membresias_inst  ON membresias(institucion_id, rol);
CREATE INDEX IF NOT EXISTS idx_justif_inst      ON justificativos(institucion_id, estado);
CREATE UNIQUE INDEX IF NOT EXISTS idx_asistencia_docente
    ON asistencia_docente(institucion_id, docente_id, fecha, COALESCE(materia_id, 0));
CREATE INDEX IF NOT EXISTS idx_sesiones_usuario ON sesiones(usuario_id);
CREATE INDEX IF NOT EXISTS idx_invitaciones_usr ON invitaciones(usuario_id, institucion_id);
CREATE INDEX IF NOT EXISTS idx_actividad_inst   ON actividad(institucion_id, creado_en);
"""

# Columnas agregadas en versiones posteriores: se crean en bases existentes sin perder datos.
_MIGRACIONES = {
    "justificativos": {
        "rol": "TEXT NOT NULL DEFAULT 'estudiante' CHECK (rol IN ('estudiante', 'docente'))",
        "visto_en": "TEXT",
        "visto_por": "INTEGER REFERENCES usuarios(id) ON DELETE SET NULL",
    },
    "usuarios": {
        "debe_cambiar_password": "INTEGER NOT NULL DEFAULT 0",
    },
    "clases": {
        "reabierta": "INTEGER NOT NULL DEFAULT 0",  # 1 si se cerró y se volvió a abrir: los ingresos son tardanza
    },
    "inscripciones": {
        "observacion": "TEXT NOT NULL DEFAULT ''",  # motivo de la vinculación hecha por Preceptoría
    },
    "materias": {
        "curso": "TEXT NOT NULL DEFAULT ''",
        "comision": "TEXT NOT NULL DEFAULT ''",
        "turno": "TEXT NOT NULL DEFAULT ''",
        "dias": "TEXT NOT NULL DEFAULT ''",
        "hora_inicio": "TEXT NOT NULL DEFAULT ''",
        "hora_fin": "TEXT NOT NULL DEFAULT ''",
        "dia_horario": "TEXT NOT NULL DEFAULT ''",
        "institucion_id": "INTEGER REFERENCES instituciones(id) ON DELETE CASCADE",
        "carrera_id": "INTEGER REFERENCES carreras(id) ON DELETE SET NULL",
        "umbral_promocion": "REAL NOT NULL DEFAULT 80",
    },
}


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


CAMBIOS_SIN_RESPALDAR = threading.Event()


def _conexion():
    url = url_postgres()
    if url:
        from core import postgres

        return postgres.conectar(url)
    return _connect()


def errores_integridad() -> tuple[type[Exception], ...]:
    """Excepciones de restricción violada (UNIQUE, FOREIGN KEY, CHECK) de ambos motores."""
    try:
        from core.postgres import ErrorIntegridad
    except ImportError:  # psycopg no instalado: solo SQLite
        return (sqlite3.IntegrityError,)
    return (sqlite3.IntegrityError, ErrorIntegridad)


ERRORES_INTEGRIDAD = errores_integridad()


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Conexión transaccional: commit al salir, rollback ante excepción."""
    conn = _conexion()
    try:
        yield conn
        conn.commit()
        if conn.total_changes:
            CAMBIOS_SIN_RESPALDAR.set()  # core/respaldo.py sube una copia a Drive (si está configurado)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ahora() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _reconstruir(conn: sqlite3.Connection, tabla: str, definicion: str) -> None:
    """Cambia el CHECK de una tabla existente sin perder datos (procedimiento recomendado por SQLite)."""
    viejas = [c["name"] for c in conn.execute(f"PRAGMA table_info({tabla})")]
    conn.execute(definicion.replace(f"CREATE TABLE IF NOT EXISTS {tabla}", f"CREATE TABLE {tabla}__nueva"))
    nuevas = {c["name"] for c in conn.execute(f"PRAGMA table_info({tabla}__nueva)")}
    comunes = ", ".join(c for c in viejas if c in nuevas)
    conn.execute(f"INSERT INTO {tabla}__nueva ({comunes}) SELECT {comunes} FROM {tabla}")
    conn.execute(f"DROP TABLE {tabla}")
    conn.execute(f"ALTER TABLE {tabla}__nueva RENAME TO {tabla}")


def _migrar_checks() -> None:
    """Reconstruye usuarios/asistencias si su CHECK es de una versión anterior (requiere FK desactivadas)."""
    conn = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        sql = {f["name"]: f["sql"] or "" for f in conn.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")}
        pendientes = []
        if "usuarios" in sql and "'preceptor'" not in sql["usuarios"]:
            pendientes.append(("usuarios", _USUARIOS))
        if "asistencias" in sql and "'preceptoria'" not in sql["asistencias"]:
            pendientes.append(("asistencias", _ASISTENCIAS))
        if not pendientes:
            return
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN")
        for tabla, definicion in pendientes:
            _reconstruir(conn, tabla, definicion)
        problemas = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problemas:
            conn.execute("ROLLBACK")
            raise RuntimeError(f"La migración dejaría referencias rotas: {[tuple(p) for p in problemas[:5]]}")
        conn.execute("COMMIT")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.close()


def _migrar_columnas(conn: sqlite3.Connection) -> None:
    for tabla, columnas in _MIGRACIONES.items():
        existentes = {f["name"] for f in conn.execute(f"PRAGMA table_info({tabla})")}
        for columna, definicion in columnas.items():
            if columna not in existentes:
                conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")


def _institucion_inicial(conn: sqlite3.Connection) -> None:
    """Primera institución: la base de una instalación de una sola institución pasa a ser su primer cliente."""
    if conn.execute("SELECT 1 FROM instituciones LIMIT 1").fetchone() is None:
        logo = BASE_DIR / "assets" / "logo_ies11.png"
        conn.execute(
            """INSERT INTO instituciones (slug, nombre, nombre_corto, color_primario, color_secundario, logo, logo_mime,
                                          creado_en) VALUES ('ies11', 'Instituto de Educación Superior N° 11',
                                          'IES N° 11', '#2E5772', '#3F7C70', ?, ?, ?)""",
            (logo.read_bytes() if logo.exists() else None, "image/png" if logo.exists() else None, _ahora()),
        )
    inicial = conn.execute("SELECT id FROM instituciones ORDER BY id LIMIT 1").fetchone()["id"]
    conn.execute("UPDATE materias SET institucion_id = ? WHERE institucion_id IS NULL", (inicial,))
    # Usuarios de la versión de una sola institución: su rol pasa a ser una membresía en la institución inicial.
    conn.execute(
        """INSERT OR IGNORE INTO membresias (usuario_id, institucion_id, rol, creado_en)
           SELECT u.id, ?, u.rol, u.creado_en FROM usuarios u
           WHERE NOT EXISTS (SELECT 1 FROM membresias m WHERE m.usuario_id = u.id)""",
        (inicial,),
    )


_INDICES_POSTGRES = """
CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email ON usuarios (lower(email));
"""


def _cerrar_api_publica(conn) -> None:
    """Supabase expone el esquema `public` por su API REST con la clave pública (roles anon y authenticated).

    SIA solo accede con su propia conexión (la dueña de las tablas, que no está sujeta a RLS), así que se activa
    RLS sin políticas y se quitan los permisos de esos roles: por la API no se puede leer ni escribir nada."""
    for tabla in TABLAS:
        conn.executescript(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
    conn.executescript("""
DO $$
DECLARE rol text;
BEGIN
    FOREACH rol IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = rol) THEN
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA %I FROM %I', current_schema(), rol);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA %I FROM %I', current_schema(), rol);
        END IF;
    END LOOP;
END $$""")


def _init_postgres() -> None:
    from core import postgres

    with get_connection() as conn:
        conn.execute(f"SELECT pg_advisory_xact_lock({postgres.CLAVE_BLOQUEO_ESQUEMA})")  # una sola réplica migra
        conn.executescript(postgres.ddl(SCHEMA))
        for tabla, columnas in _MIGRACIONES.items():
            for columna, definicion in columnas.items():
                conn.executescript(f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS {columna} {postgres.ddl(definicion)}")
        conn.executescript(INDICES + _INDICES_POSTGRES)
        _cerrar_api_publica(conn)
        _institucion_inicial(conn)
        conn.execute(
            """INSERT INTO config (clave, valor) VALUES ('schema_version', ?)
               ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor""",
            (SCHEMA_VERSION,),
        )


def init_db() -> None:
    """Crea las tablas, aplica migraciones e índices (idempotente)."""
    if usa_postgres():
        _init_postgres()
        return
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
    _migrar_checks()
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        _migrar_columnas(conn)
        conn.executescript(INDICES)
        _institucion_inicial(conn)
        conn.execute(
            """INSERT INTO config (clave, valor) VALUES ('schema_version', ?)
               ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor""",
            (SCHEMA_VERSION,),
        )


_LOCK_ESQUEMA = threading.Lock()
_TABLAS_CLAVE = ("instituciones", "membresias", "sesiones", "config", "preceptor_carreras", "asistencia_docente",
                 "actividad")


def esquema_al_dia() -> bool:
    """True si la base existe, tiene las tablas de la versión actual y su schema_version coincide."""
    if not usa_postgres() and not DB_PATH.exists():
        return False
    try:
        with get_connection() as conn:
            presentes = set(_nombres_de_tablas(conn))
            if not set(_TABLAS_CLAVE) <= presentes:
                return False
            fila = conn.execute("SELECT valor FROM config WHERE clave = 'schema_version'").fetchone()
            return bool(fila) and fila["valor"] == SCHEMA_VERSION and \
                conn.execute("SELECT 1 FROM instituciones LIMIT 1").fetchone() is not None
    except sqlite3.DatabaseError:
        return False
    except Exception as exc:  # PostgreSQL: tabla inexistente → hay que migrar; otros errores se propagan
        if type(exc).__name__ in ("UndefinedTable", "UndefinedColumn"):
            return False
        raise


def asegurar_esquema() -> None:
    """Garantiza el esquema actual antes de cualquier consulta (idempotente y seguro entre hilos).

    Se llama en CADA ejecución de la app y no se cachea con st.cache_resource: en Streamlit Cloud el proceso
    sobrevive a las actualizaciones del repositorio, y un resultado cacheado de la versión anterior dejaría la
    base sin migrar (p. ej. sin la tabla «instituciones»). El chequeo cuesta una consulta liviana.
    """
    if esquema_al_dia():
        return
    with _LOCK_ESQUEMA:
        if not esquema_al_dia():  # otro hilo pudo haberla migrado mientras esperábamos
            init_db()


def _nombres_de_tablas(conn) -> list[str]:
    if usa_postgres():
        filas = conn.execute("SELECT table_name AS name FROM information_schema.tables "
                             "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE'").fetchall()
    else:
        filas = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
    return sorted(f["name"] for f in filas)


def tablas_existentes() -> list[str]:
    with get_connection() as conn:
        return _nombres_de_tablas(conn)


def columnas_de(tabla: str) -> set[str]:
    with get_connection() as conn:
        if usa_postgres():
            filas = conn.execute("SELECT column_name AS name FROM information_schema.columns "
                                 "WHERE table_schema = current_schema() AND table_name = ?", (tabla,)).fetchall()
        else:
            filas = conn.execute(f"PRAGMA table_info({tabla})").fetchall()
    return {f["name"] for f in filas}


def leer_config(clave: str) -> str | None:
    with get_connection() as conn:
        fila = conn.execute("SELECT valor FROM config WHERE clave = ?", (clave,)).fetchone()
    return fila["valor"] if fila else None


def guardar_config(clave: str, valor: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO config (clave, valor) VALUES (?, ?)
               ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor""",
            (clave, valor),
        )
