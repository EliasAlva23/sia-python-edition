from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace

import pytest
from conftest import crear_materia

from core.database import get_connection
from core.tiempo import hoy
from models import asistencia_docente, cuentas, demo, justificativo
from models.asistencia import RegistroAsistencia
from models.institucion import asignar_rol, quitar_rol
from models.materia import Materia
from views.exportar import planilla_asistencia


def _crear_persona(institucion, rol, dni):
    return cuentas.crear_o_asignar(institucion.id, rol, dni, "Ana", "Benítez", f"{dni}@example.com").persona


def test_justificativo_docente_requiere_otra_persona_y_no_se_duplica(institucion):
    docente = _crear_persona(institucion, "docente", "31001001")
    preceptor = _crear_persona(institucion, "preceptor", "31001002")
    asignar_rol(docente.id, institucion.id, "preceptor")
    materia = crear_materia(docente.id, institucion.id)
    fecha = hoy()
    adjunto = ("certificado.pdf", b"%PDF-prueba", "application/pdf")
    id_jus = justificativo.crear(docente.id, institucion.id, materia.id, fecha, fecha, "Turno médico", docente.id,
                                 adjunto, rol="docente")
    with pytest.raises(ValueError, match="Ya hay un justificativo"):
        justificativo.crear(docente.id, institucion.id, None, fecha - timedelta(days=1), fecha,
                             "Turno médico", docente.id, rol="docente")
    assert justificativo.listar(institucion.id, docente_id=docente.id).empty
    assert justificativo.listar(institucion.id, filtro_docente=docente.id)["id"].tolist() == [id_jus]
    assert justificativo.archivo(id_jus) == adjunto
    with pytest.raises(ValueError, match="debe resolverlo"):
        justificativo.resolver(id_jus, True, docente.id)
    asistencia_docente.registrar(institucion.id, docente.id, materia.id, fecha, "ausente", preceptor.id)
    assert justificativo.revisar_lote([id_jus], "visto", preceptor.id, institucion_id=institucion.id) == (1, 0)
    revisado = justificativo.listar(institucion.id, titular_docente=docente.id).iloc[0]
    assert revisado["estado"] == "pendiente" and revisado["visto_en"]
    assert asistencia_docente.historial(institucion.id, docente.id)["estado"].tolist() == ["ausente"]
    assert justificativo.revisar_lote([id_jus], "visto", preceptor.id, institucion_id=institucion.id) == (0, 0)
    assert justificativo.resolver(id_jus, True, preceptor.id, "Comprobante revisado") == 1
    assert asistencia_docente.historial(institucion.id, docente.id)["estado"].tolist() == ["justificado"]
    assert justificativo.listar(institucion.id, titular_docente=docente.id)["estado"].tolist() == ["aprobado"]


def test_justificacion_masiva_mixta_y_planilla(institucion):
    docente = _crear_persona(institucion, "docente", "31001001")
    preceptor = _crear_persona(institucion, "preceptor", "31001002")
    alumno = _crear_persona(institucion, "estudiante", "41001001")
    materia = crear_materia(docente.id, institucion.id)
    materia.inscribir(alumno.id)
    materia.abrir_clase("Unidad 1")
    fecha = hoy()
    asistencia_docente.registrar(institucion.id, docente.id, materia.id, fecha, "tarde", preceptor.id)
    personas, registros = justificativo.justificar_masivo(
        institucion.id, [alumno.id], materia.id, fecha, fecha, "Actividad institucional", preceptor.id,
        docente_ids=[docente.id],
    )
    assert (personas, registros) == (2, 1)
    assert asistencia_docente.historial(institucion.id, docente.id)["estado"].tolist() == ["tarde"]
    df = Materia.registros_df([materia.id])
    planilla = planilla_asistencia(df, [fecha.isoformat()], {materia.id: materia.nombre})
    assert list(planilla.columns) == ["Materia", "Alumno", "DNI", fecha.isoformat()]
    assert planilla[fecha.isoformat()].tolist() == ["J"]
    assert planilla_asistencia(df.iloc[:0], [fecha.isoformat()], {}).empty


def test_revision_lote_no_modifica_otras_instituciones(institucion, otra_institucion):
    preceptor = _crear_persona(institucion, "preceptor", "31001002")
    asignar_rol(preceptor.id, otra_institucion.id, "preceptor")
    alumno = _crear_persona(institucion, "estudiante", "41001001")
    asignar_rol(alumno.id, otra_institucion.id, "estudiante")
    local, ajeno = (
        justificativo.crear(alumno.id, i.id, None, hoy(), hoy(), "Turno médico", alumno.id)
        for i in (institucion, otra_institucion)
    )
    with pytest.raises(ValueError, match="Ya hay un justificativo"):
        justificativo.crear(alumno.id, institucion.id, None, hoy(), hoy(), "Turno médico", alumno.id)
    with pytest.raises(ValueError, match="debe resolverlo"):
        justificativo.revisar_lote([local, ajeno], "visto", preceptor.id, institucion_id=institucion.id)
    assert justificativo.listar(institucion.id)["visto_en"].isna().all()


def test_exportacion_diaria_solo_incluye_la_fecha_elegida(institucion):
    docente = _crear_persona(institucion, "docente", "31001001")
    alumno = _crear_persona(institucion, "estudiante", "41001001")
    materia = crear_materia(docente.id, institucion.id)
    materia.inscribir(alumno.id)
    ayer = hoy() - timedelta(days=1)
    with get_connection() as conn:
        conn.execute("UPDATE inscripciones SET inscripto_en = ? WHERE materia_id = ?", (ayer.isoformat(), materia.id))
    materia.clase_en_fecha(ayer, crear=True)
    materia.abrir_clase("Clase para exportar")
    fecha = hoy()
    assert len(Materia.registros_df([materia.id])) == 2
    df = Materia.registros_df([materia.id], periodo=(fecha, fecha))
    assert df["fecha"].tolist() == [fecha.isoformat()]
    assert planilla_asistencia(df, [fecha.isoformat()], {materia.id: materia.nombre}).iloc[0, -1] == "A"


def test_preceptor_asignado_a_carreras_de_su_institucion(institucion, otra_institucion):
    preceptor = _crear_persona(institucion, "preceptor", "31001002")
    institucion.crear_carrera("Matemática")
    otra_institucion.crear_carrera("Física")
    propia = int(institucion.carreras().iloc[0]["id"])
    ajena = int(otra_institucion.carreras().iloc[0]["id"])
    institucion.asignar_carreras_preceptor(preceptor.id, [propia])
    with pytest.raises(ValueError, match="carreras activas"):
        institucion.asignar_carreras_preceptor(preceptor.id, [ajena])
    assert institucion.carreras_de_preceptor(preceptor.id) == [(propia, "Matemática")]
    quitar_rol(preceptor.id, institucion.id, "preceptor")
    assert not institucion.carreras_de_preceptor(preceptor.id)


def test_qr_y_pin_comparten_instante_al_cambiar_la_ventana(db, monkeypatch):
    from models import asistencia

    instantes = iter([59.99, 60.01])
    monkeypatch.setattr(asistencia, "time", SimpleNamespace(time=lambda: next(instantes)))
    registro = RegistroAsistencia(1)
    token, pin, segundos = registro.codigos_proyeccion()
    assert token == registro.generar_token(59.99)
    assert pin == registro.generar_pin(59.99)
    assert segundos == 0
    assert next(instantes) == 60.01


def test_alumno_demo_ve_asistencia_de_clases_historicas(db, monkeypatch):
    from models.persona import RepositorioPersonas

    monkeypatch.setenv("SIA_DEMO", "1")
    demo.asegurar_demo()
    alumno = RepositorioPersonas.por_dni(demo.ALUMNOS[0][0])
    materias = Materia.de_estudiante(alumno.id, demo.institucion().id)
    df = Materia.registros_df([m.id for m in materias], estudiante_id=alumno.id)
    assert not df.empty
    assert df["fecha"].max() < hoy().isoformat()
    assert 0 < df["presente"].mean() < 1


def test_clase_reabierta_registra_tardanza_y_qr_rota_cada_10_segundos(institucion, monkeypatch):
    from models import asistencia

    docente = _crear_persona(institucion, "docente", "31001001")
    alumnos = [_crear_persona(institucion, "estudiante", dni) for dni in ("41001001", "41001002")]
    materia = crear_materia(docente.id, institucion.id)
    for alumno in alumnos:
        materia.inscribir(alumno.id, "Vinculado por Preceptoría")
    assert materia.alumnos()["observacion"].tolist() == ["Vinculado por Preceptoría"] * 2
    monkeypatch.setattr(RegistroAsistencia, "_estado_por_horario", staticmethod(lambda clase: "presente"))
    clase_id = materia.abrir_clase("Unidad 1")
    registro = RegistroAsistencia(clase_id)
    assert registro.marcar(alumnos[0].id, "manual", docente.id).ok
    materia.cerrar_clase(clase_id)
    assert materia.abrir_clase() == clase_id and materia.clase_de_hoy()["reabierta"] == 1
    resultado = registro.marcar(alumnos[1].id, "qr_clase", alumnos[1].id)
    assert "tarde" in resultado.mensaje
    estados = dict(zip(registro.presentes()["id"], registro.presentes()["estado"], strict=True))
    assert estados == {alumnos[0].id: "presente", alumnos[1].id: "tarde"}
    assert asistencia.VENTANA_SEGUNDOS == 10
    token = registro.generar_token(asistencia.time.time() - 2 * asistencia.VENTANA_SEGUNDOS)
    assert RegistroAsistencia.validar_token_clase(token) == (clase_id, None)
    viejo = registro.generar_token(asistencia.time.time() - 4 * asistencia.VENTANA_SEGUNDOS)
    assert RegistroAsistencia.validar_token_clase(viejo)[0] is None


def test_justificativo_no_se_reenvia_el_mismo_dia_y_manual_con_adjunto(institucion):
    docente = _crear_persona(institucion, "docente", "31001001")
    preceptor = _crear_persona(institucion, "preceptor", "31001002")
    alumno = _crear_persona(institucion, "estudiante", "41001001")
    materia = crear_materia(docente.id, institucion.id)
    materia.inscribir(alumno.id)
    primero = justificativo.crear(alumno.id, institucion.id, materia.id, hoy(), hoy(), "Turno médico", alumno.id)
    justificativo.resolver(primero, False, preceptor.id, "Falta el certificado")
    with pytest.raises(ValueError, match="Hoy ya enviaste"):
        justificativo.crear(alumno.id, institucion.id, materia.id, hoy(), hoy(), "Turno médico", alumno.id)
    adjunto = ("certificado.pdf", b"%PDF-prueba", "application/pdf")
    assert justificativo.justificar_masivo(institucion.id, [alumno.id], materia.id, hoy(), hoy(),
                                           "Certificado en ventanilla", preceptor.id, archivo=adjunto,
                                           observacion="Justificación manual de Preceptoría")[0] == 1
    aprobado = justificativo.listar(institucion.id, "aprobado").iloc[0]
    assert aprobado["tiene_archivo"] and aprobado["observacion"] == "Justificación manual de Preceptoría"


def test_rectoria_designa_preceptoria_y_reasigna_materias(institucion):
    from views.directivo import rango_periodo

    preceptor = _crear_persona(institucion, "preceptor", "31001002")
    docente, otro = (_crear_persona(institucion, "docente", dni) for dni in ("31001001", "31001003"))
    institucion.crear_carrera("Matemática")
    carrera = int(institucion.carreras().iloc[0]["id"])
    institucion.designar_preceptores_carrera(carrera, [preceptor.id])
    assert institucion.preceptores_de_carrera(carrera) == [preceptor.id]
    with pytest.raises(ValueError, match="Preceptoría"):
        institucion.designar_preceptores_carrera(carrera, [docente.id])
    materia = crear_materia(docente.id, institucion.id)
    materia.asignar_docente(otro.id)
    assert Materia.obtener(materia.id).docente_id == otro.id
    with pytest.raises(ValueError, match="docente de la institución"):
        materia.asignar_docente(preceptor.id)
    from datetime import date
    referencia = date(2026, 12, 2)
    assert rango_periodo("Diario", referencia) == (referencia, referencia)
    assert rango_periodo("Semanal", referencia) == (date(2026, 11, 30), date(2026, 12, 6))
    assert rango_periodo("Mensual", referencia) == (date(2026, 12, 1), date(2026, 12, 31))
    assert rango_periodo("Anual", referencia) == (date(2026, 1, 1), date(2026, 12, 31))


def test_validaciones_de_nombre_dni_correo_y_fechas(institucion):
    from datetime import date

    from core import validaciones as val

    assert val.capitalizar_nombre("maría DE LOS ángeles") == "María de los Ángeles"
    assert val.capitalizar_nombre("juan-pablo  o'brien") == "Juan-Pablo O'Brien"
    assert val.error_dni("40.111.222") is None and val.error_dni("123456789") is None
    assert "8 o 9" in val.error_dni("1234567") and val.error_dni("1234567", minimo=7) is None
    assert "solo con números" in val.error_dni("40A11122")
    assert "solo con letras" in val.error_nombre("Ana2", "Nombre")
    assert val.error_email("ana@correo") and val.error_email("ana@correo.com") is None
    assert val.error_fechas(date(2026, 1, 2), date(2026, 1, 1))
    alta = cuentas.crear_o_asignar(institucion.id, "docente", "40.222.333", "  laura  ", "GÓMEZ de la torre",
                                   "laura@ejemplo.com")
    assert (alta.persona.dni, alta.persona.nombre, alta.persona.apellido) == ("40222333", "Laura", "Gómez de la Torre")
    with pytest.raises(ValueError, match="8 o 9"):
        cuentas.crear_o_asignar(institucion.id, "docente", "1234567", "Ana", "Paz", "ana@ejemplo.com")
    with pytest.raises(ValueError, match="solo con letras"):
        cuentas.crear_o_asignar(institucion.id, "docente", "41222333", "Ana3", "Paz", "ana@ejemplo.com")


def test_nombres_de_carreras_y_materias_se_normalizan_y_no_se_duplican(institucion):
    from core import validaciones as val

    assert val.capitalizar_titulo("PROGRAMACIÓN DE  sistemas ii") == "Programación de Sistemas II"
    assert val.capitalizar_titulo("análisis matemático y estadística") == "Análisis Matemático y Estadística"
    assert val.capitalizar_titulo("la práctica en el aula") == "La Práctica en el Aula"
    assert val.capitalizar_titulo("TIC en la educación") == "TIC en la Educación"
    assert val.capitalizar_titulo("SER Y SOCIEDAD") == "Ser y Sociedad"
    institucion.crear_carrera("profesorado DE educación primaria")
    assert "Profesorado de Educación Primaria" in set(institucion.carreras()["nombre"])
    with pytest.raises(ValueError, match="ya existe"):
        institucion.crear_carrera("PROFESORADO de Educación PRIMARIA")
    docente = _crear_persona(institucion, "docente", "30999888")
    materia = crear_materia(docente.id, institucion.id, nombre="didáctica DE la matemática i")
    assert materia.nombre == "Didáctica de la Matemática I"
    with pytest.raises(ValueError, match="ya está cargada"):
        crear_materia(docente.id, institucion.id, nombre="DIDÁCTICA de la Matemática I")
