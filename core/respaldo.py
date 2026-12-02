"""Respaldo automático de la base SQLite en Google Drive, para que los datos sobrevivan a los reinicios.

Por qué hace falta: en Streamlit Community Cloud el disco del contenedor es efímero. Cada vez que la app se
reinicia (por inactividad, por mantenimiento o al reconstruir el entorno) el archivo database.db vuelve a estar
vacío, y con él se pierden las altas, las contraseñas y las sesiones abiertas.

Cómo funciona (solo si Google Drive está configurado, ver core/drive.py):
  * al arrancar el proceso, si no existe database.db, se descarga el último respaldo antes de abrir la base;
  * cada escritura marca la base como «con cambios» (core.database.CAMBIOS_SIN_RESPALDAR) y, como máximo una
    vez por intervalo (SIA_RESPALDO_SEGUNDOS, 60 por defecto), se sube una copia consistente en segundo plano.

Es una solución puente: la definitiva para muchas instituciones es una base externa (PostgreSQL gestionado),
que no depende del disco del contenedor. Se desactiva con SIA_RESPALDO = "0".
"""
from __future__ import annotations

import logging
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

from core import database, drive
from core.database import CAMBIOS_SIN_RESPALDAR
from core.security import config_valor

_log = logging.getLogger("sia")
_LOCK = threading.Lock()
ESTADO: dict = {"restaurado": None, "ultimo_respaldo": None, "ultimo_error": None, "archivo_id": None}


def nombre_archivo() -> str:
    return config_valor("SIA_RESPALDO_NOMBRE", "sia_respaldo.sqlite") or "sia_respaldo.sqlite"


def intervalo() -> int:
    return max(15, int(config_valor("SIA_RESPALDO_SEGUNDOS", "60") or 60))


def activo() -> bool:
    """Solo para SQLite: con PostgreSQL (SIA_DATABASE_URL) los datos ya viven en una base externa permanente."""
    return (not database.usa_postgres() and drive.drive_configurado()
            and (config_valor("SIA_RESPALDO", "1") or "1") != "0")


def restaurar_si_hace_falta() -> None:
    """Una vez por proceso, antes de la primera consulta: si el contenedor arrancó sin base, trae el respaldo."""
    if getattr(restaurar_si_hace_falta, "_hecho", False):
        return
    restaurar_si_hace_falta._hecho = True
    if not activo() or database.DB_PATH.exists():
        return
    try:
        archivo = drive.buscar_archivo(nombre_archivo())
        if archivo is None:
            ESTADO["restaurado"] = "No había respaldo previo: se empieza con una base nueva."
            return
        contenido = drive.descargar_archivo(archivo["id"])
        database.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporal = database.DB_PATH.with_suffix(".restaurando")
        temporal.write_bytes(contenido)
        with sqlite3.connect(temporal) as conn:  # valida que sea una base SQLite sana antes de usarla
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("el respaldo no pasó el control de integridad")
        temporal.replace(database.DB_PATH)
        ESTADO.update(restaurado=f"Datos restaurados del respaldo del {archivo.get('modifiedTime', '')[:16]} (UTC).",
                      archivo_id=archivo["id"])
        _log.info("Base restaurada desde Google Drive (%s bytes)", len(contenido))
    except Exception as exc:  # noqa: BLE001 - sin respaldo la app igual arranca (con base nueva)
        ESTADO["ultimo_error"] = f"No se pudo restaurar el respaldo: {type(exc).__name__}: {exc}"
        _log.exception("Fallo al restaurar el respaldo")


def _copia_consistente() -> bytes:
    """Copia de la base con la API de backup de SQLite (incluye lo que esté en el WAL)."""
    with tempfile.TemporaryDirectory() as carpeta:
        destino_ruta = Path(carpeta) / "copia.sqlite"
        origen = sqlite3.connect(database.DB_PATH, timeout=15)
        destino = sqlite3.connect(destino_ruta)
        try:
            origen.backup(destino)
        finally:
            destino.close()
            origen.close()
        return destino_ruta.read_bytes()


def respaldar_ahora() -> tuple[bool, str]:
    """Sube una copia de la base ya mismo (lo usan el botón de la Administración y el respaldo periódico)."""
    if not activo():
        return False, "El respaldo necesita Google Drive configurado."
    with _LOCK:
        CAMBIOS_SIN_RESPALDAR.clear()
        try:
            contenido = _copia_consistente()
            if not ESTADO["archivo_id"]:
                existente = drive.buscar_archivo(nombre_archivo())
                ESTADO["archivo_id"] = existente["id"] if existente else None
            ESTADO["archivo_id"] = drive.guardar_archivo(nombre_archivo(), contenido, ESTADO["archivo_id"])
        except Exception as exc:  # noqa: BLE001
            CAMBIOS_SIN_RESPALDAR.set()  # se reintenta en el próximo ciclo
            ESTADO["ultimo_error"] = f"{type(exc).__name__}: {exc}"
            _log.exception("Fallo al subir el respaldo")
            return False, f"No se pudo subir el respaldo ({type(exc).__name__})."
        ESTADO.update(ultimo_respaldo=time.time(), ultimo_error=None)
        return True, f"Respaldo guardado en Google Drive ({len(contenido) // 1024} KB)."


def respaldar_si_corresponde() -> None:
    """Se llama al final de cada ejecución: si hubo cambios y pasó el intervalo, sube la copia en segundo plano."""
    if not activo() or not CAMBIOS_SIN_RESPALDAR.is_set() or _LOCK.locked():
        return
    ultimo = ESTADO["ultimo_respaldo"] or 0
    if time.time() - ultimo < intervalo():
        return
    ESTADO["ultimo_respaldo"] = time.time()  # evita que otra sesión lance un segundo hilo mientras tanto
    threading.Thread(target=respaldar_ahora, name="sia-respaldo", daemon=True).start()
