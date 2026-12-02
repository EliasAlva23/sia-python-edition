"""Panel de Rectoría / Dirección general: vista ejecutiva, carreras, personal y configuración institucional."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core.reportes import clave_alfabetica
from core.tiempo import hoy
from models.asistencia_docente import plantel_historico
from models.institucion import (
    NOMBRES_ROL,
    ROLES_PERSONAL,
    Institucion,
    quitar_rol,
)
from models.materia import Materia
from models.persona import Persona
from models.predictor_ia import PredictorRiesgoIA
from views import graficos, personal
from views.config_institucion import form_identidad, form_umbrales
from views.exportar import exportaciones
from views.styles import (
    COLORES_CONDICION,
    COLORES_NIVEL,
    encabezado,
    estado_html,
    kpi_grid,
    mini_barra,
    tabla_html,
    tono_porcentaje,
)

PERIODOS = {"Semanal": ("D", "día"), "Mensual": ("W-SUN", "semana"), "Anual": ("M", "mes")}
ROLES_DIRECCION = ("preceptor", "directivo")


def render(directivo: Persona) -> None:
    inst = Institucion.obtener(st.session_state["institucion_id"])
    encabezado("Panel de Rectoría · Dirección", "Cómo viene la asistencia, la regularidad y la promoción")
    tabs = st.tabs(["Resumen institucional", "Carreras y materias", "Personal", "Configuración"],
                   key="dir_tabs", on_change="rerun")
    with tabs[0]:
        _resumen(inst)
    with tabs[1]:
        _carreras(inst)
    with tabs[2]:
        _personal(inst, directivo)
    with tabs[3]:
        st.markdown("#### Regularidad, promoción y llegada tarde")
        form_umbrales(inst, "dir")
        st.markdown("#### Identidad visual")
        form_identidad(inst, "dir")


# ---------------------------------------------------------------- datos institucionales
def _filtros_resumen(inst: Institucion, df: pd.DataFrame, materias: dict[int, Materia]) -> pd.DataFrame:
    carreras = {0: "Sin carrera", **{int(r.id): r.nombre for r in inst.carreras(solo_activas=False).itertuples()}}
    docentes = personal.opciones_personas(plantel_historico(inst.id))
    filtro1, filtro2, filtro3 = st.columns(3)
    df = df.assign(carrera_id=df["materia_id"].map(lambda i: materias[i].carrera_id or 0),
                   docente_id=df["materia_id"].map(lambda i: materias[i].docente_id))
    carrera = _filtro_resumen(filtro1, "Carrera", "dir_res_carrera", carreras, df["carrera_id"])
    if carrera is not None:
        df = df[df["carrera_id"] == carrera]
    docente = _filtro_resumen(filtro2, "Docente", "dir_res_docente", docentes, df["docente_id"])
    if docente is not None:
        df = df[df["docente_id"] == docente]
    estudiantes = {int(f.estudiante_id): f"{f.alumno} · DNI {f.dni}"
                   for f in df.drop_duplicates("estudiante_id").itertuples()}
    alumno = _filtro_resumen(filtro3, "Alumno/a", "dir_res_alumno", estudiantes, df["estudiante_id"])
    if alumno is not None:
        df = df[df["estudiante_id"] == alumno]
    return df.assign(carrera=df["carrera_id"].map(carreras), docente=df["docente_id"].map(docentes),
                     alumno_dni=df["alumno"] + " · DNI " + df["dni"])


def _filtro_resumen(columna, etiqueta: str, clave: str, nombres: dict[int, str], disponibles) -> int | None:
    opciones = sorted(disponibles.unique(), key=lambda i: clave_alfabetica(nombres[i]))
    if st.session_state.get(clave) not in opciones:
        st.session_state[clave] = None
    return columna.selectbox(etiqueta, [None, *opciones], format_func=lambda i: nombres.get(i, "Todos"),
                             key=clave, disabled=not opciones)


def _resumen_cursadas(df: pd.DataFrame, materias: dict[int, Materia]) -> pd.DataFrame:
    """Calcula la condición y el riesgo por alumno y materia con sus propios umbrales."""
    resultados = []
    for materia_id, grupo in df.groupby("materia_id"):
        materia = materias[materia_id]
        prediccion = PredictorRiesgoIA(umbral=materia.umbral).predecir(grupo)
        condicion = prediccion["pct_asistencia"].map(materia.condicion)
        resultados.append(prediccion.assign(materia_id=materia_id, condicion=condicion,
                                            carrera=grupo["carrera"].iloc[0], docente=grupo["docente"].iloc[0],
                                            alumno_dni=prediccion["alumno"] + " · DNI " + prediccion["dni"]))
    return pd.concat(resultados, ignore_index=True)


# ---------------------------------------------------------------- resumen ejecutivo
def _resumen(inst: Institucion) -> None:
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    periodo = c1.radio("Período", list(PERIODOS), horizontal=True, key="dir_periodo")
    referencia = c2.date_input("Fecha de referencia", hoy(), format="DD/MM/YYYY", key="dir_referencia")
    fecha = pd.Timestamp(referencia)
    if periodo == "Semanal":
        desde = referencia - timedelta(days=referencia.weekday())
        hasta = desde + timedelta(days=6)
    elif periodo == "Mensual":
        mes = fecha.to_period("M")
        desde, hasta = mes.start_time.date(), mes.end_time.date()
    else:
        desde, hasta = date(referencia.year, 1, 1), date(referencia.year, 12, 31)
    st.caption(f"Del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}")
    materias = {m.id: m for m in Materia.de_institucion(inst.id, incluir_archivadas=True)}
    df = Materia.registros_df(list(materias), periodo=(desde, hasta))
    df = _filtros_resumen(inst, df, materias)
    if df.empty:
        st.info("No hay registros de asistencia para los filtros y el período elegidos.")
        return
    alumnos = _resumen_cursadas(df, materias)
    promedio = 100 * df["presente"].mean()
    total = df["estudiante_id"].nunique()
    cond = alumnos.groupby("condicion")["estudiante_id"].nunique()
    riesgo = alumnos.loc[alumnos["nivel"] == "ALTO", "estudiante_id"].nunique()
    base = f"de {total} {'alumno' if total == 1 else 'alumnos'}"
    cursadas = f"{len(alumnos)} {'cursada' if len(alumnos) == 1 else 'cursadas'}"
    kpi_grid([
        ("Asistencia promedio", f"{promedio:.1f}%", f"{df['clase_id'].nunique()} clases dictadas",
         tono_porcentaje(promedio, inst.umbral_regular)),
        ("Promocionan", int(cond.get("Promociona", 0)), base, "verde", 100 * cond.get("Promociona", 0) / total),
        ("Regulares", int(cond.get("Regular", 0)), base, "neutro", 100 * cond.get("Regular", 0) / total),
        ("Libres", int(cond.get("Libre", 0)), base, "rojo", 100 * cond.get("Libre", 0) / total),
        ("En riesgo alto", riesgo, base, "rojo" if riesgo else "verde", 100 * riesgo / total),
        ("Materias con clases", df["materia_id"].nunique(), cursadas, "neutro"),
    ])
    st.caption("Cada tarjeta cuenta alumnos únicos. Un alumno puede aparecer en varias condiciones según sus materias.")

    desglose = {"Carreras": "carrera", "Docentes": "docente", "Alumnos": "alumno_dni"}
    elegido = st.radio("Desglosar por", list(desglose), horizontal=True, key="dir_res_desglose")
    grupo = desglose[elegido]
    asistencia = df.groupby(grupo)["presente"].mean().mul(100).reset_index(name="asistencia")
    # Mantiene visibles ambos extremos en listados largos; los filtros permiten buscar personas concretas.
    extremos = pd.concat([asistencia.nlargest(6, "asistencia"), asistencia.nsmallest(6, "asistencia")]).drop_duplicates(grupo)
    c1, c2 = st.columns(2)
    with c1:
        if len(asistencia) > 12:
            st.caption("Hasta seis valores altos y seis bajos.")
        graficos.barras(extremos if len(asistencia) > 12 else asistencia, grupo, "asistencia",
                        f"Asistencia · {elegido}", umbral=inst.umbral_regular,
                        horizontal=True)
    with c2:
        visibles = alumnos[alumnos[grupo].isin(extremos[grupo])] if len(asistencia) > 12 else alumnos
        conteos = visibles.groupby([grupo, "condicion"]).size().unstack(fill_value=0).reset_index()
        graficos.condicion_apilada(conteos, grupo, f"Condición de las cursadas · {elegido}")
    frecuencia, unidad = PERIODOS[periodo]
    tendencia = (df.assign(fecha=pd.to_datetime(df["fecha"]).dt.to_period(frecuencia).dt.start_time)
                   .groupby("fecha")["presente"].mean().mul(100).reset_index(name="asistencia"))
    graficos.tendencia(tendencia, "fecha", "asistencia", umbral=inst.umbral_regular,
                       titulo=f"Asistencia institucional por {unidad}")

    por_materia = (df.groupby(["materia_id", "materia", "docente", "carrera"])
                     .agg(asistencia=("presente", "mean"), clases=("clase_id", "nunique")).reset_index())
    por_materia["asistencia"] *= 100
    libres = alumnos[alumnos["condicion"] == "Libre"].groupby("materia_id").size()
    inscriptos = alumnos.groupby("materia_id").size()
    por_materia = por_materia.assign(libres=por_materia["materia_id"].map(libres).fillna(0).astype(int),
                                     inscriptos=por_materia["materia_id"].map(inscriptos).fillna(0).astype(int))
    peores = por_materia.nsmallest(12, "asistencia")
    graficos.barras(peores, "materia", "asistencia", "Materias con menor asistencia", umbral=inst.umbral_regular,
                    horizontal=True)

    st.markdown("#### Detalle por materia")
    tabla_html(
        [{"materia": f.materia, "carrera": f.carrera, "docente": f.docente,
          "asistencia": mini_barra(f.asistencia, tono_porcentaje(f.asistencia, inst.umbral_regular)),
          "inscriptos": f.inscriptos, "libres": f.libres, "clases": f.clases}
         for f in por_materia.sort_values("asistencia").itertuples()],
        {"materia": "Materia", "carrera": "Carrera", "docente": "Docente", "asistencia": "Asistencia",
         "inscriptos": "Alumnos", "libres": "Libres", "clases": "Clases"},
    )
    st.markdown("#### Alumnos en riesgo alto")
    altos = alumnos[alumnos["nivel"] == "ALTO"].sort_values("pct_asistencia")
    tabla_html(
        [{"alumno": f.alumno, "dni": f.dni, "materia": f.materia, "carrera": f.carrera,
          "condicion": estado_html(f.condicion, COLORES_CONDICION[f.condicion]),
          "riesgo": estado_html(f"{f.pct_asistencia:.0f}% · {f.motivos}", COLORES_NIVEL["ALTO"])} for f in altos.head(40).itertuples()],
        {"alumno": "Alumno/a", "dni": "DNI", "materia": "Materia", "carrera": "Carrera", "condicion": "Condición", "riesgo": "Motivo"},
        vacio="No hay alumnos en riesgo alto en el período.",
    )

    st.markdown("#### Reporte institucional")
    resumen_materias = por_materia.drop(columns=["materia_id"]).round({"asistencia": 1})
    detalle = alumnos[["carrera", "materia", "alumno", "dni", "pct_asistencia", "condicion", "nivel", "motivos"]].round(
        {"pct_asistencia": 1})
    exportaciones(f"reporte_institucional_{inst.slug}_{desde:%Y%m%d}_{hasta:%Y%m%d}",
                  {"Materias": resumen_materias, "Alumnos": detalle}, "dir_export")


# ---------------------------------------------------------------- carreras
def _carreras(inst: Institucion) -> None:
    carreras = inst.carreras(solo_activas=False)
    c1, c2 = st.columns([1.3, 1])
    with c1:
        st.markdown("#### Carreras")
        tabla_html([{"nombre": f.nombre, "estado": "Activa" if f.activa else "Inactiva", "docentes": f.docentes,
                     "materias": f.materias} for f in carreras.itertuples()],
                   {"nombre": "Carrera", "estado": "Estado", "docentes": "Docentes", "materias": "Materias"},
                   vacio="Todavía no hay carreras cargadas.")
    with c2:
        with st.form("form_carrera", clear_on_submit=True):
            st.markdown("##### Nueva carrera")
            nombre = st.text_input("Nombre", placeholder="Profesorado de Educación Primaria", max_chars=120)
            if st.form_submit_button("Agregar carrera", type="primary"):
                try:
                    inst.crear_carrera(nombre)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.rerun()
        if not carreras.empty:
            with st.popover("Editar una carrera", width="stretch"):
                por_id = {int(f.id): f for f in carreras.itertuples()}
                elegida = st.selectbox("Carrera", list(por_id), format_func=lambda i: por_id[i].nombre, key="dir_car_ed")
                nuevo = st.text_input("Nombre", value=por_id[elegida].nombre, key=f"dir_car_nom_{elegida}")
                activa = st.checkbox("Activa", value=bool(por_id[elegida].activa), key=f"dir_car_act_{elegida}")
                if st.button("Guardar", key="dir_car_guardar"):
                    try:
                        inst.editar_carrera(elegida, nuevo, activa)
                    except ValueError as exc:
                        st.error(str(exc))
                    else:
                        st.rerun()

    st.markdown("#### Asignar preceptores a carreras")
    st.caption("Dirección asigna las carreras. Preceptoría da de alta a los docentes y gestiona sus accesos y carreras.")
    preceptores = inst.personas("preceptor")
    activas = {int(f.id): f.nombre for f in carreras.itertuples() if f.activa}
    if preceptores.empty or not activas:
        st.caption("Cargá carreras activas y preceptores para asignarlas.")
    else:
        nombres = personal.opciones_personas(preceptores)
        elegido = st.selectbox("Preceptor", list(nombres), format_func=nombres.get, key="dir_preceptor")
        actuales = [c for c, _ in inst.carreras_de_preceptor(elegido)]
        with st.form(f"form_preceptor_car_{elegido}"):
            elegidas = st.multiselect("Carreras asignadas", list(activas), default=actuales, format_func=activas.get)
            if st.form_submit_button("Guardar asignación", type="primary"):
                try:
                    inst.asignar_carreras_preceptor(elegido, elegidas)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.toast("Carreras asignadas")
                    st.rerun()
        filas = [{"preceptor": nombre, "carreras": ", ".join(n for _, n in inst.carreras_de_preceptor(persona_id))}
                 for persona_id, nombre in nombres.items()]
        tabla_html(filas, {"preceptor": "Preceptoría", "carreras": "Carreras asignadas"}, clave="dir_preceptores")


# ---------------------------------------------------------------- personal
def _personal(inst: Institucion, directivo: Persona) -> None:
    plantel = inst.personas()
    plantel = plantel[plantel["rol"].isin(ROLES_PERSONAL)]
    st.markdown("#### Personal de la institución")
    c1, c2 = st.columns([2, 1])
    busqueda = c1.text_input("Buscar personal por DNI o apellido", key="dir_personal_buscar")
    rol = c2.selectbox("Filtrar por rol", [None, *ROLES_PERSONAL],
                       format_func=lambda r: NOMBRES_ROL.get(r, "Todos"), key="dir_personal_rol")
    plantel = personal.filtrar_personas(plantel, busqueda)
    if rol:
        plantel = plantel[plantel["rol"] == rol]
    listado = [{"persona": f"{f.apellido}, {f.nombre}", "dni": f.dni, "email": f.email, "rol": NOMBRES_ROL[f.rol]}
               for f in plantel.itertuples()]
    tabla_html(listado, {"persona": "Nombre", "dni": "DNI", "email": "Email", "rol": "Rol"},
               "No hay personal para los filtros elegidos.", clave="dir_personal")
    personal.tarjeta_credencial("dir_personal")
    c1, c2 = st.columns(2)
    with c1:
        personal.form_alta(inst, ROLES_DIRECCION, "dir_personal", directivo.id,
                           titulo="Dar de alta a Preceptoría o Dirección")
    with c2:
        gestion = plantel[plantel["rol"].isin(ROLES_DIRECCION)]
        if not gestion.empty:
            with st.form("form_quitar_rol"):
                st.markdown("##### Quitar un rol")
                opciones = [(int(f.id), f.rol) for f in gestion.itertuples()]
                nombres = {(int(f.id), f.rol): f"{f.apellido}, {f.nombre} · {NOMBRES_ROL[f.rol]}" for f in gestion.itertuples()}
                elegido = st.selectbox("Persona y rol", opciones, format_func=nombres.get)
                if st.form_submit_button("Quitar rol"):
                    if elegido == (directivo.id, "directivo"):
                        st.error("No podés quitarte tu propio rol de dirección.")
                    else:
                        quitar_rol(elegido[0], inst.id, elegido[1])
                        st.toast("Rol quitado")
                        st.rerun()
