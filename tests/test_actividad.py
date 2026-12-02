"""Correo (simulado sin SMTP), registro de actividad, respaldo y perfil inicial automático."""
from __future__ import annotations


def test_correo_sin_smtp_queda_simulado_en_la_bandeja(db, institucion, monkeypatch):
    for clave in ("SIA_SMTP_HOST", "SIA_SMTP_USER", "SIA_SMTP_PASSWORD"):
        monkeypatch.delenv(clave, raising=False)
    from core import correo
    from models import actividad

    resultado = correo.enviar("laura@ejemplo.com", "Tu acceso a SIA", "Usuario: 30111222",
                              institucion_id=institucion.id)
    assert resultado.ok and resultado.simulado
    df = actividad.listar(institucion.id, ["correo"])
    assert len(df) == 1 and df.iloc[0]["estado"] == "simulado"
    assert "Usuario: 30111222" in df.iloc[0]["detalle"] and "laura@ejemplo.com" in df.iloc[0]["detalle"]

    invalido = correo.enviar("no-es-un-correo", "x", "y", institucion_id=institucion.id)
    assert not invalido.ok
    assert actividad.listar(institucion.id, ["correo"]).iloc[0]["estado"] == "error"


def test_escrituras_marcan_cambios_y_respaldo_inactivo_sin_drive(db, monkeypatch):
    monkeypatch.delenv("SIA_DRIVE_FOLDER_ID", raising=False)
    from core import respaldo
    from core.database import CAMBIOS_SIN_RESPALDAR, guardar_config

    CAMBIOS_SIN_RESPALDAR.clear()
    guardar_config("prueba", "1")
    assert CAMBIOS_SIN_RESPALDAR.is_set()
    assert not respaldo.activo()
    assert respaldo.respaldar_ahora()[0] is False
    respaldo.respaldar_si_corresponde()  # sin Drive no hace nada ni falla


def test_perfil_inicial_prioriza_enlace_recordado_y_responsabilidad(db, institucion, otra_institucion):
    from views.auth import perfil_inicial

    perfiles = [(institucion, "estudiante"), (institucion, "docente"), (otra_institucion, "directivo")]
    assert perfil_inicial(perfiles, None) == (otra_institucion, "directivo")
    assert perfil_inicial(perfiles, institucion) == (institucion, "docente")
