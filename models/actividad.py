"""Registro de actividad del sistema: qué pasó, cuándo, en qué institución y con qué resultado.

Lo usan los correos (enviados o simulados), los envíos a Google Drive, las altas de cuentas, los inicios de sesión y
los respaldos. Rectoría y la Administración general lo consultan; en la institución de demostración permite
mostrar, paso a paso, todo lo que hace SIA aunque no estén configurados el correo ni Drive.

Registrar nunca interrumpe la acción principal: si falla, solo se anota en el log del servidor.
"""
from __future__ import annotations

import logging

import pandas as pd

from core.database import get_connection
from core.tiempo import ahora

TIPOS = {
    "sesion": "Inicio de sesión",
    "alta": "Alta de cuenta",
    "correo": "Correo",
    "drive": "Google Drive",
    "respaldo": "Respaldo de datos",
}
ESTADOS = {"ok": "Hecho", "simulado": "Simulado (demostración)", "error": "Con error"}


def registrar(tipo: str, titulo: str, detalle: str = "", estado: str = "ok", *, institucion_id: int | None = None,
              usuario_id: int | None = None) -> None:
    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO actividad (institucion_id, usuario_id, tipo, titulo, detalle, estado, creado_en)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (institucion_id, usuario_id, tipo, titulo[:200], (detalle or "")[:6000], estado,
                 ahora().replace(microsecond=0).isoformat()),
            )
    except Exception:  # noqa: BLE001 - el registro nunca debe frenar la acción que se registra
        logging.getLogger("sia").exception("No se pudo registrar la actividad «%s»", titulo)


def listar(institucion_id: int | None = None, tipos: list[str] | None = None, limite: int = 300) -> pd.DataFrame:
    """Actividad más reciente primero. institucion_id=None: toda la plataforma (Administración general)."""
    condiciones, parametros = [], []
    if institucion_id is not None:
        condiciones.append("a.institucion_id = ?")
        parametros.append(institucion_id)
    if tipos:
        condiciones.append(f"a.tipo IN ({', '.join('?' * len(tipos))})")
        parametros += list(tipos)
    donde = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    with get_connection() as conn:
        filas = conn.execute(
            f"""SELECT a.id, a.creado_en, a.tipo, a.titulo, a.detalle, a.estado, a.institucion_id,
                       COALESCE(u.apellido || ', ' || u.nombre, '') AS persona, COALESCE(i.nombre_corto, '') AS institucion
                FROM actividad a
                LEFT JOIN usuarios u ON u.id = a.usuario_id
                LEFT JOIN instituciones i ON i.id = a.institucion_id
                {donde} ORDER BY a.id DESC LIMIT ?""",
            (*parametros, int(limite)),
        ).fetchall()
    return pd.DataFrame([dict(f) for f in filas],
                        columns=["id", "creado_en", "tipo", "titulo", "detalle", "estado", "institucion_id", "persona",
                                 "institucion"])
