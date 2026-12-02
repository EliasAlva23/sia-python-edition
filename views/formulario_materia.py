"""Campos de alta y edición de una materia (compartidos por el panel docente y Rectoría)."""
from __future__ import annotations

import streamlit as st

from core.validaciones import COMISIONES, CURSOS, DIAS_SEMANA, HORAS, MAX_PDF_BYTES, TURNOS, error_pdf
from models.institucion import Institucion
from models.materia import Materia


def _indice(opciones, valor):
    opciones = list(opciones)
    return opciones.index(valor) if valor in opciones else None


def campos_materia(prefijo: str, institucion: Institucion, carreras: list[tuple[int, str]],
                   materia: Materia | None = None, carrera_por_defecto: int | None = None) -> tuple[dict, object]:
    """Dibuja los campos (dentro de un st.form) y devuelve (datos para Materia.crear/actualizar, archivo PDF)."""
    todas = carreras or [(int(r.id), r.nombre) for r in institucion.carreras().itertuples()]
    nombres_carrera = dict(todas)
    carrera_actual = materia.carrera_id if materia else carrera_por_defecto
    c0, c1 = st.columns([2, 1])
    nombre = c0.text_input("Nombre de la materia *", value=materia.nombre if materia else "",
                           placeholder="Programación I", max_chars=120, key=f"{prefijo}_nombre")
    carrera = c1.selectbox("Carrera", list(nombres_carrera), index=_indice(nombres_carrera, carrera_actual),
                           format_func=nombres_carrera.get,
                           placeholder="Sin carrera" if todas else "Dirección todavía no cargó carreras",
                           key=f"{prefijo}_carrera", disabled=not todas)
    c2, c3, c4 = st.columns(3)
    curso = c2.selectbox("Curso *", CURSOS, index=_indice(CURSOS, materia.curso if materia else None),
                         placeholder="Elegí el curso", key=f"{prefijo}_curso")
    comision = c3.selectbox("Comisión *", COMISIONES, index=_indice(COMISIONES, materia.comision if materia else None),
                            placeholder="Elegí la comisión", key=f"{prefijo}_comision")
    turno = c4.selectbox("Turno *", TURNOS, index=_indice(TURNOS, materia.turno if materia else None),
                         placeholder="Elegí el turno", key=f"{prefijo}_turno")
    dias = st.multiselect("Días de cursada *", DIAS_SEMANA, default=materia.dias if materia else [],
                          placeholder="Elegí uno o más días", key=f"{prefijo}_dias")
    h1, h2 = st.columns(2)
    hora_inicio = h1.selectbox("Desde *", HORAS, index=_indice(HORAS, materia.hora_inicio if materia else None),
                               placeholder="Hora de inicio", key=f"{prefijo}_inicio", help="Intervalos de 10 minutos.")
    hora_fin = h2.selectbox("Hasta *", HORAS, index=_indice(HORAS, materia.hora_fin if materia else None),
                            placeholder="Hora de fin", key=f"{prefijo}_fin")
    u1, u2 = st.columns(2)
    umbral = u1.slider("Asistencia para regularizar (%)", 50, 100,
                       int(materia.umbral if materia else institucion.umbral_regular), step=5, key=f"{prefijo}_umbral")
    promocion = u2.slider("Asistencia para promocionar (%)", 50, 100,
                          int(materia.umbral_promocion if materia else institucion.umbral_promocion), step=5,
                          key=f"{prefijo}_promocion")
    descripcion = st.text_area("Descripción (opcional)", value=materia.descripcion if materia else "",
                               placeholder="Aula, modalidad, observaciones…", height=80, max_chars=500,
                               key=f"{prefijo}_desc")
    programa = st.file_uploader("Programa de la materia (PDF, opcional)", type=["pdf"], key=f"{prefijo}_pdf",
                                help=f"Máximo {MAX_PDF_BYTES // (1024 * 1024)} MB.")
    return dict(nombre=nombre, curso=curso, comision=comision, turno=turno, dias=dias, hora_inicio=hora_inicio,
                hora_fin=hora_fin, umbral=umbral, umbral_promocion=promocion, descripcion=descripcion,
                carrera_id=carrera), programa


def validar_programa(programa) -> tuple[bytes | None, str | None]:
    if programa is None:
        return None, None
    contenido = programa.getvalue()
    return contenido, error_pdf(programa.name, contenido)
