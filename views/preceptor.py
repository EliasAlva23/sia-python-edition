"""Panel de Preceptoría: registro (docentes y vinculación de alumnos a materias), justificativos, clases del día
e historial de asistencia.

Preceptoría no corrige la asistencia de los alumnos: ese registro lo generan el docente y los propios alumnos (QR,
PIN o credencial) y solo cambia por justificativos aprobados."""
from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from core import validaciones as val
from core.reportes import METODOS_REGISTRO, nombre_reporte_clase, pdf_reporte_clase
from core.tiempo import hoy
from models import asistencia_docente, cuentas, demo
from models import justificativo as jus
from models.asistencia import RegistroAsistencia
from models.institucion import Institucion
from models.materia import Materia
from models.persona import Persona, RepositorioPersonas
from views import graficos, personal
from views.actividad import render_actividad
from views.justificativos import bandeja, consulta, justificacion_manual
from views.styles import (
    COLORES_CONDICION,
    encabezado,
    estado_html,
    kpi_grid,
    mini_barra,
    mostrar_errores,
    tabla_html,
    tono_porcentaje,
)

ESTADOS = ["presente", "tarde", "justificado", "ausente"]
NOMBRE_ESTADO = {"presente": "Presente", "tarde": "Tarde", "justificado": "Justificado", "ausente": "Ausente"}


def render(preceptor: Persona) -> None:
    institucion = Institucion.obtener(st.session_state["institucion_id"])
    carreras = institucion.carreras_de_preceptor(preceptor.id)
    encabezado("Panel de Preceptoría", " · ".join(nombre for _, nombre in carreras) or institucion.nombre_corto)
    materias = Materia.de_institucion(institucion.id)
    pendientes = len(jus.listar(institucion.id, "pendiente"))
    abiertas_hoy = sum(1 for m in materias if (c := m.clase_de_hoy()) and c["abierta"])
    docentes = cuentas.personal_con_estado(institucion, "docente")
    sin_activar = int(docentes["pendiente"].sum()) if not docentes.empty else 0
    kpi_grid([
        ("Materias activas", len(materias), institucion.nombre_corto, "neutro"),
        ("Clases abiertas hoy", abiertas_hoy, f"{hoy():%d/%m/%Y}", "neutro",
         100 * abiertas_hoy / len(materias) if materias else None),
        ("Docentes", len(docentes), f"{sin_activar} sin activar su acceso" if sin_activar else "todos con acceso activo",
         "ambar" if sin_activar else "neutro"),
        ("Justificativos pendientes", pendientes, "para revisar", "ambar" if pendientes else "neutro"),
    ])
    tabs = st.tabs(["Registro", "Justificativos", "Clases de hoy", "Historial de asistencia", "Actividad"],
                   key="pre_tabs", on_change="rerun", bind="query-params")
    with tabs[0]:
        opciones = ["Docentes", "Vincular alumno a materia"]
        opcion = st.segmented_control("Registro de", opciones, default=opciones[0], key="pre_registro", bind="query-params",
                                      label_visibility="collapsed") or opciones[0]
        if opcion == opciones[0]:
            _docentes(preceptor, institucion, docentes)
        else:
            _vincular(preceptor, institucion, materias)
    with tabs[1]:
        _justificativos(preceptor, institucion, materias)
    with tabs[2]:
        _clases_de_hoy(materias)
    with tabs[3]:
        _consultar_persona(institucion)
    with tabs[4]:
        render_actividad(preceptor, institucion.id, "pre")


def _elegir_materia(materias: list[Materia], clave: str, institucion: Institucion) -> Materia | None:
    if not materias:
        st.info("La institución todavía no tiene materias activas.")
        return None
    carreras = {int(r.id): r.nombre for r in institucion.carreras().itertuples()}
    if carreras:
        filtro = st.selectbox("Carrera", [None, *carreras], format_func=lambda c: "Todas" if c is None else carreras[c],
                              key=f"{clave}_carrera")
        materias = [m for m in materias if filtro is None or m.carrera_id == filtro]
    por_id = {m.id: m for m in materias}
    if not por_id:
        st.caption("No hay materias en esa carrera.")
        return None
    elegida = st.selectbox("Materia", list(por_id), key=f"{clave}_materia",
                           format_func=lambda i: f"{por_id[i].nombre} · {por_id[i].curso_comision}".rstrip(" ·"))
    return por_id[elegida]


def _registro_docente(preceptor: Persona, institucion: Institucion, docente: int) -> None:
    """Asistencia del docente elegido: general (toda la jornada) o de una materia puntual."""
    materias = {m.id: m.nombre for m in Materia.de_docente(docente, institucion.id)}
    c1, c2 = st.columns(2)
    materia = c1.selectbox("Materia", [None, *materias], key=f"reg_doc_mat_{docente}",
                           format_func=lambda i: materias.get(i, "General (toda la jornada)"))
    fecha = c2.date_input("Fecha del registro", hoy(), max_value=hoy(), format="DD/MM/YYYY", key="reg_doc_fecha")
    historial = asistencia_docente.historial(institucion.id, docente)
    alcance = historial["materia_id"].isna() if materia is None else historial["materia_id"] == materia
    actual = historial.loc[alcance & (historial["fecha"] == fecha.isoformat()), "estado"]
    previo = actual.iloc[0] if not actual.empty else None
    st.caption(f"Ya registrado: {NOMBRE_ESTADO[previo]}" if previo else "Todavía no hay registro para esa fecha y materia.")
    with st.form(f"reg_doc_form_{docente}_{materia}_{fecha}"):
        estado = st.selectbox("Estado", ESTADOS, index=ESTADOS.index(previo) if previo else None,
                              format_func=NOMBRE_ESTADO.get, placeholder="Elegí el estado")
        if st.form_submit_button("Guardar asistencia del docente", type="primary"):
            if estado is None:
                st.error("Elegí si estuvo presente, llegó tarde, faltó o está justificado.")
                return
            try:
                asistencia_docente.registrar(institucion.id, docente, materia, fecha, estado, preceptor.id)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.toast("Asistencia docente guardada")
                st.rerun()


# ---------------------------------------------------------------- vincular alumno
def _vincular(preceptor: Persona, institucion: Institucion, materias: list[Materia]) -> None:
    st.caption("Para alumnos que no pudieron inscribirse solos. Si todavía no tienen cuenta, se crea con una clave "
               "temporal y un QR de invitación; al ingresar, el alumno crea su propia contraseña.")
    personal.tarjeta_credencial("pre_alumno")
    materia = _elegir_materia(materias, "vin", institucion)
    if materia is None:
        return
    dni = st.text_input("DNI del alumno", max_chars=10, key="vin_dni")
    if not dni.strip():
        return
    error = val.error_dni(dni)
    if error:
        st.error(error)
        return
    persona = RepositorioPersonas.por_dni(dni)
    if persona is not None:
        st.markdown(f"**{escape(persona.nombre_completo)}** · {escape(persona.email)}")
        if materia.esta_inscripto(persona.id):
            st.info(f"Ya está inscripto/a en {materia.nombre}.")
            return
        with st.form("form_vincular_existente"):
            motivo = st.text_input("Motivo u observación", max_chars=300,
                                   placeholder="Ej. No pudo escanear el QR de inscripción")
            if st.form_submit_button(f"Inscribir en {materia.nombre}", type="primary"):
                ok, mensaje = materia.inscribir(persona.id, motivo)
                (st.success if ok else st.error)(mensaje)
        return
    st.info("No hay una cuenta con ese DNI. Completá los datos para crearla e inscribir al alumno.")
    with st.form("form_alta_alumno"):
        f1 = st.columns(2)
        nombre = f1[0].text_input("Nombre *")
        apellido = f1[1].text_input("Apellido *")
        email = st.text_input("Correo electrónico *", placeholder="nombre@dominio.com")
        motivo = st.text_input("Motivo u observación", max_chars=300, placeholder="Ej. Ingresó fuera de término")
        crear = st.form_submit_button("Crear cuenta e inscribir", type="primary")
    if not crear:
        return
    errores = val.requeridos({"Nombre": nombre, "Apellido": apellido, "Correo electrónico": email})
    errores += [e for e in (val.error_nombre(nombre, "Nombre"), val.error_nombre(apellido, "Apellido"),
                            val.error_email(email)) if e]
    if errores:
        mostrar_errores(errores)
        return
    try:
        alta = cuentas.crear_o_asignar(institucion.id, "estudiante", dni, val.limpiar(nombre), val.limpiar(apellido),
                                       email.strip(), creado_por=preceptor.id)
    except ValueError as exc:
        mostrar_errores([str(exc)])
        return
    materia.inscribir(alta.persona.id, motivo)
    personal.guardar_credencial("pre_alumno", alta.persona, "estudiante", alta.clave_temporal, alta.invitacion,
                                institucion)
    st.toast(f"Cuenta creada e inscripta en {materia.nombre}")
    st.rerun()


# ---------------------------------------------------------------- docentes
def _docentes(preceptor: Persona, institucion: Institucion, docentes) -> None:
    st.caption("Alta de docentes (con su invitación por QR o enlace), registro de su asistencia y consulta de sus "
               "carreras, materias y alumnos.")
    personal.tarjeta_credencial("pre_docente")
    with st.expander("Dar de alta un docente en la institución", icon=":material/person_add:", expanded=docentes.empty):
        personal.form_alta(institucion, ("docente",), "pre_docente", preceptor.id, titulo="Alta de docente")
    busqueda = st.text_input("Buscar docente por DNI o apellido", key="pre_doc_buscar")
    coincidencias = personal.filtrar_personas(docentes, busqueda)
    if coincidencias.empty:
        st.info("No se encontró ningún docente con ese DNI o apellido." if busqueda.strip()
                else "Todavía no hay docentes. Dá de alta al primero con el formulario de arriba.")
        return
    nombres = personal.opciones_personas(coincidencias)
    if len(nombres) == 1:
        docente_id = next(iter(nombres))
    else:
        docente_id = st.selectbox(f"Docentes encontrados ({len(nombres)})", list(nombres), format_func=nombres.get,
                                  key="pre_doc_sel")
    fila = coincidencias.set_index("id").loc[docente_id]
    acceso = "Todavía no activó su acceso" if fila.pendiente else "Acceso activo"
    actividad = cuentas.momento_legible(fila.ultimo_uso) or "sin actividad registrada"
    with st.container(border=True):
        st.markdown(f"#### {escape(nombres[docente_id])}")
        st.caption(f"{acceso} · Última actividad: {actividad}")
        _acceso_docente(preceptor, institucion, docente_id, nombres[docente_id], bool(fila.pendiente), fila.dni)
        st.markdown("##### Asistencia del docente")
        _registro_docente(preceptor, institucion, docente_id)
        st.markdown("##### Carreras, materias y alumnos")
        _asignar_carreras_docente(docente_id, preceptor, institucion)
        _materias_del_docente(docente_id, institucion)


def _acceso_docente(preceptor: Persona, institucion: Institucion, docente_id: int, nombre: str, pendiente: bool,
                    dni: str) -> None:
    if demo.es_cuenta_demo(dni):
        st.caption("Cuenta de demostración: su acceso no se restablece ni se da de baja.")
        return
    c1, c2 = st.columns(2)
    if cuentas.puede_gestionar_clave(docente_id, institucion.id):
        etiqueta = "Generar invitación (QR o enlace)" if pendiente else "Restablecer acceso (QR o enlace)"
        if c1.button(etiqueta, key=f"pre_reset_{docente_id}", icon=":material/qr_code_2:", width="stretch",
                     type="primary", help="Crea una clave temporal, un QR y un enlace de un solo uso para que entre "
                                          "y cree su contraseña. Cierra sus sesiones abiertas."):
            temporal, token = cuentas.restablecer_clave(docente_id, institucion.id, "docente", preceptor.id)
            persona = RepositorioPersonas.obtener(docente_id)
            personal.guardar_credencial("pre_docente", persona, "docente", temporal, token, institucion,
                                        motivo="restablecer")
            st.rerun()
    else:
        c1.caption("Esta cuenta también se usa en otro rol o en otra institución: su acceso lo restablece la "
                   "Administración general.")
    with c2.popover("Dar de baja", icon=":material/person_remove:", width="stretch"):
        st.markdown(f"**{escape(nombre)}**")
        st.caption("Deja de tener acceso como docente en esta institución y se cierran sus sesiones. Sus materias "
                   "y el historial de asistencia se conservan para consulta.")
        confirmar = st.checkbox("Sí, quiero darlo de baja", key=f"pre_baja_ok_{docente_id}")
        if st.button("Confirmar baja", type="primary", disabled=not confirmar, key=f"pre_baja_{docente_id}"):
            cuentas.dar_de_baja(docente_id, institucion.id, "docente")
            st.toast("Docente dado de baja")
            st.rerun()


def _asignar_carreras_docente(docente_id: int, preceptor: Persona, institucion: Institucion) -> None:
    if demo.es_cuenta_demo(RepositorioPersonas.obtener(docente_id).dni):
        return
    propias = dict(institucion.carreras_de_preceptor(preceptor.id))
    disponibles = propias or {int(f.id): f.nombre for f in institucion.carreras().itertuples()}
    if not disponibles:
        return
    actuales = [i for i, _ in institucion.carreras_de_docente(docente_id) if i in disponibles]
    with st.form(f"pre_doc_car_{docente_id}"):
        elegidas = st.multiselect("Carreras del docente", list(disponibles), default=actuales,
                                  format_func=disponibles.get, placeholder="Elegí una o más carreras")
        if st.form_submit_button("Guardar carreras"):
            try:
                institucion.asignar_carreras(docente_id, elegidas, preceptor_id=preceptor.id)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.toast("Carreras asignadas")
                st.rerun()


def _materias_del_docente(docente_id: int, institucion: Institucion) -> None:
    materias = Materia.de_docente(docente_id, institucion.id)
    filas = []
    for m in materias:
        clase = m.clase_de_hoy()
        hoy_txt = "Sin abrir" if clase is None else ("Abierta" if clase["abierta"] else "Cerrada")
        filas.append({"materia": m.nombre, "curso": m.curso_comision or None, "horario": m.dia_horario or None,
                      "alumnos": len(m.alumnos()), "hoy": hoy_txt})
    tabla_html(filas, {"materia": "Materia", "curso": "Curso", "horario": "Días y horario", "alumnos": "Alumnos",
                       "hoy": "Clase de hoy"}, vacio="No tiene materias activas en la institución.")
    if materias:
        por_id = {m.id: m for m in materias}
        materia_id = st.selectbox("Ver los alumnos de", list(por_id), format_func=lambda i: por_id[i].nombre,
                                  key="pre_detalle_materia")
        tabla_html(por_id[materia_id].alumnos().to_dict("records"),
                   {"apellido": "Apellido", "nombre": "Nombre", "dni": "DNI"},
                   "No hay alumnos inscriptos.", clave=f"pre_materia_{materia_id}")


# ---------------------------------------------------------------- justificativos
def _justificativos(preceptor: Persona, institucion: Institucion, materias: list[Materia]) -> None:
    secciones = ["Pendientes de decisión", "Consultar justificativos", "Justificación manual"]
    seccion = st.segmented_control("Sección", secciones, default=secciones[0], key="pre_jus_seccion", bind="query-params",
                                   label_visibility="collapsed") or secciones[0]
    if seccion == secciones[0]:
        bandeja(institucion, preceptor.id, clave="pre")
    elif seccion == secciones[1]:
        st.caption("Todos los justificativos cargados: pendientes, aprobados y rechazados.")
        consulta(institucion, materias, clave="pre_con")
    else:
        justificacion_manual(institucion, preceptor.id, clave="pre_man")


# ---------------------------------------------------------------- clases de hoy
def _clases_de_hoy(materias: list[Materia]) -> None:
    filas, cerradas = [], {}
    for m in materias:
        clase = m.clase_de_hoy()
        if clase is None:
            estado, presentes = "Sin abrir", None
        else:
            estado = "Abierta" if clase["abierta"] else "Cerrada"
            presentes = len(RegistroAsistencia(clase["id"]).presentes())
            if not clase["abierta"]:
                cerradas[clase["id"]] = m.nombre
        filas.append({"materia": m.nombre, "curso": m.curso_comision, "horario": m.dia_horario or None,
                      "estado": estado, "presentes": presentes, "inscriptos": len(m.alumnos())})
    tabla_html(filas, {"materia": "Materia", "curso": "Curso", "horario": "Horario", "estado": "Estado",
                       "presentes": "Presentes", "inscriptos": "Inscriptos"}, vacio="No hay materias activas.")
    if cerradas:
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        elegida = c1.selectbox("PDF de asistencia de una clase cerrada hoy", list(cerradas), format_func=cerradas.get,
                               key="pre_pdf")
        c2.download_button("Descargar PDF", lambda: pdf_reporte_clase(elegida), file_name=nombre_reporte_clase(elegida),
                           mime="application/pdf", width="stretch", icon=":material/download:", key="pre_pdf_dl")


# ---------------------------------------------------------------- consulta
def _consultar_persona(institucion: Institucion) -> None:
    st.caption("Buscá a un alumno o docente para ver su asistencia, separada por materia y clase.")
    tipo = st.radio("Historial de", ["Alumno", "Docente"], horizontal=True, key="pre_consultar_rol")
    busqueda = st.text_input("Buscar por DNI o apellido", key="pre_buscar").strip()
    if len(busqueda) < 2:
        st.caption("Escribí al menos 2 letras o números del DNI o del apellido.")
        return
    if tipo == "Alumno":
        personas = institucion.personas("estudiante")
    else:
        personas = asistencia_docente.plantel_historico(institucion.id)
    opciones = personal.opciones_personas(personal.filtrar_personas(personas, busqueda))
    if not opciones:
        st.info("No se encontraron personas para esa búsqueda.")
        return
    elegido = st.selectbox("Persona", list(opciones), format_func=opciones.get, key="pre_persona_historial")
    if tipo == "Alumno":
        _historial_alumno(institucion, elegido)
    else:
        _historial_docente(institucion, elegido)


def _historial_alumno(institucion: Institucion, estudiante_id: int) -> None:
    materias = Materia.de_estudiante(estudiante_id, institucion.id, incluir_archivadas=True)
    df = Materia.registros_df([m.id for m in materias], estudiante_id=estudiante_id)
    filas = []
    for materia in materias:
        sub = df[df["materia_id"] == materia.id]
        pct = 100 * sub["presente"].mean() if len(sub) else 0.0
        condicion = materia.condicion(pct) if len(sub) else "Sin clases"
        filas.append({"materia": materia.nombre,
                      "asistencia": mini_barra(pct, tono_porcentaje(pct, materia.umbral)) if len(sub) else None,
                      "clases": f"{int(sub['presente'].sum())}/{len(sub)}",
                      "condicion": estado_html(condicion, COLORES_CONDICION.get(condicion, "#6B7280"))})
    tabla_html(filas, {"materia": "Materia", "asistencia": "Asistencia", "clases": "Clases", "condicion": "Condición"},
               vacio="No hay materias registradas en la institución.")
    if not df.empty:
        nombres = {m.id: m.nombre for m in materias}
        materia_id = st.selectbox("Historial de la materia", list(nombres), format_func=nombres.get, key="pre_hist_al_mat")
        registros = df.loc[df["materia_id"] == materia_id, ["fecha", "tema", "estado", "metodo"]].copy()
        umbral = next(m.umbral for m in materias if m.id == materia_id)
        g1, g2 = st.columns(2)
        with g1:
            graficos.trayectoria(registros, f"Recorrido en {nombres[materia_id]}", umbral)
        with g2:
            graficos.estados_por_periodo(df, "Todas sus materias, semana a semana")
        st.caption("Izquierda: cómo fue cambiando su asistencia acumulada, con cada clase pintada según su estado. "
                   "Derecha: cuántas clases tuvo con cada estado en cada semana.")
        registros = registros.sort_values("fecha", ascending=False)
        registros["fecha"] = pd.to_datetime(registros["fecha"]).dt.strftime("%d/%m/%Y")
        registros["estado"] = registros["estado"].map(NOMBRE_ESTADO)
        registros["metodo"] = registros["metodo"].map(
            lambda m: METODOS_REGISTRO.get(m, str(m).replace("_", " ").capitalize()) if isinstance(m, str) else None)
        tabla_html(registros.to_dict("records"),
                   {"fecha": "Fecha", "tema": "Tema", "estado": "Estado", "metodo": "Cómo se registró"},
                   clave=f"pre_hist_al_{estudiante_id}_{materia_id}")


def _historial_docente(institucion: Institucion, docente_id: int) -> None:
    st.markdown("##### Asistencia docente")
    historial = asistencia_docente.historial(institucion.id, docente_id)
    if historial.empty:
        st.caption("Todavía no hay registros de asistencia docente.")
    else:
        g1, g2 = st.columns(2)
        with g1:
            graficos.trayectoria(historial, "Asistencia del docente, registro a registro",
                                 etiqueta="Asistencia acumulada del docente")
        with g2:
            graficos.estados_por_periodo(historial, "Registros por semana", unidad="registros")
        historial = historial.copy()
        historial["fecha"] = pd.to_datetime(historial["fecha"]).dt.strftime("%d/%m/%Y")
        historial["estado"] = historial["estado"].map(NOMBRE_ESTADO)
        tabla_html(historial.to_dict("records"), {"fecha": "Fecha", "materia": "Materia", "estado": "Estado"},
                   clave=f"pre_hist_doc_{docente_id}")
    materias = {m.id: m for m in Materia.de_docente(docente_id, institucion.id, incluir_archivadas=True)}
    if materias:
        materia_id = st.selectbox("Historial de clases por materia", list(materias), key="pre_hist_doc_mat",
                                  format_func=lambda i: materias[i].nombre)
        clases = materias[materia_id].clases()
        if clases.empty:
            st.caption("Esta materia todavía no tiene clases registradas.")
        else:
            with st.container():
                graficos.clase_a_clase(graficos.presencia_por_clase(Materia.registros_df([materia_id])),
                                       f"Presencia clase a clase · {materias[materia_id].nombre}",
                                       materias[materia_id].umbral)
            with st.container():
                clases["estado"] = clases["abierta"].map({1: "Abierta", 0: "Cerrada"})
                clases["fecha"] = pd.to_datetime(clases["fecha"]).dt.strftime("%d/%m/%Y")
                tabla_html(clases.to_dict("records"),
                           {"fecha": "Fecha", "tema": "Tema", "presentes": "Presentes", "estado": "Estado"},
                           clave=f"pre_clases_{materia_id}")
