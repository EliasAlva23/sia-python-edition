"""Justificativos de inasistencia: presentación (alumnos y docentes), revisión (Preceptoría y docentes) y consulta.

Preceptoría y el panel docente usan la misma lista: Apellido y nombre, DNI, si es estudiante o docente, materia
y período, estado y adjunto, con un botón «ojito» que abre el detalle y el comprobante.
"""
from __future__ import annotations

from datetime import timedelta
from html import escape

import pandas as pd
import streamlit as st

from core.tiempo import hoy
from models import justificativo as jus
from models.asistencia_docente import plantel_historico
from models.institucion import Institucion
from models.materia import Materia
from views.personal import filtrar_personas, opciones_personas
from views.styles import ESTADO, estado_html, mostrar_errores

COLOR_ESTADO = {"pendiente": ESTADO["advertencia"], "aprobado": ESTADO["bueno"], "rechazado": ESTADO["critico"]}
TIPOS = {"estudiante": "Estudiante", "docente": "Docente"}
POR_PAGINA = 10


def _periodo(fila) -> str:
    desde, hasta = (pd.to_datetime(fecha).strftime("%d/%m/%Y") for fecha in (fila["fecha_desde"], fila["fecha_hasta"]))
    return desde if desde == hasta else f"{desde} al {hasta}"


def _estado(fila) -> str:
    if fila["estado"] == "pendiente":
        return "Pendiente · ya visto" if pd.notna(fila["visto_en"]) else "Pendiente · sin ver"
    return {"aprobado": "Aprobado", "rechazado": "Rechazado"}.get(fila["estado"], str(fila["estado"]).capitalize())


@st.dialog("Detalle del justificativo", width="large")
def _ver_detalle(fila: dict) -> None:
    st.markdown(f"#### {escape(fila['alumno'])}")
    st.markdown(estado_html(_estado(fila), COLOR_ESTADO.get(fila["estado"], "#6B7280")), unsafe_allow_html=True)
    st.caption(f"{TIPOS.get(fila['rol'], fila['rol'])} · DNI {fila['dni']} · {fila['materia']} · {_periodo(fila)}")
    st.caption(f"Presentado el {pd.Timestamp(fila['creado_en']):%d/%m/%Y a las %H:%M}")
    if pd.notna(fila["visto_en"]):
        st.caption(f"Visto por primera vez el {pd.Timestamp(fila['visto_en']):%d/%m/%Y a las %H:%M}")
    st.markdown("**Motivo**")
    st.text(fila["motivo"])
    if fila.get("observacion"):
        st.markdown(f"**Observación de la revisión:** {escape(str(fila['observacion']))}")
    archivo = jus.archivo(int(fila["id"]))
    if archivo is None:
        st.info("No se adjuntó un PDF ni otro archivo a este justificativo.", icon=":material/attach_file_off:")
        return
    nombre, contenido, mime = archivo
    if mime == "application/pdf" and contenido.startswith(b"%PDF-"):
        try:
            st.pdf(contenido, height=480)
        except Exception:  # noqa: BLE001 - si el visor falla, igual se puede descargar
            st.caption("No se pudo mostrar el PDF acá; descargalo para verlo.")
    elif mime.startswith("image/"):
        try:
            st.image(contenido, width="stretch")
        except (ValueError, OSError):
            st.warning("No se pudo mostrar la imagen; descargala para verla.")
    st.download_button("Descargar comprobante", contenido, file_name=nombre, mime=mime,
                       icon=":material/download:", key=f"dl_comprobante_{fila['id']}")


def lista(filas: pd.DataFrame, clave: str, vacio: str) -> None:
    """Listado con «ojito» por fila para ver el detalle y el comprobante adjunto."""
    if filas.empty:
        st.caption(vacio)
        return
    total = len(filas)
    if total > POR_PAGINA:
        paginas = (total - 1) // POR_PAGINA + 1
        pagina = st.selectbox("Página", list(range(1, paginas + 1)), key=f"{clave}_pagina",
                              format_func=lambda p: f"{p} de {paginas}")
        filas = filas.iloc[(pagina - 1) * POR_PAGINA: pagina * POR_PAGINA]
        st.caption(f"{total} justificativos en total")
    anchos = [2.2, 1.1, 1, 2.4, 1.5, 0.9, 0.6]
    encabezados = ["Apellido y nombre", "DNI", "Tipo", "Materia y período", "Estado", "Adjunto", "Ver"]
    with st.container(key=f"sia_jus_cab_{clave}"):
        for columna, texto in zip(st.columns(anchos, vertical_alignment="center"), encabezados, strict=True):
            columna.caption(f"**{texto}**")
    for fila in filas.to_dict("records"):
        with st.container(border=True):
            c = st.columns(anchos, vertical_alignment="center")
            c[0].markdown(f"**{escape(fila['alumno'])}**")
            c[1].markdown(escape(str(fila["dni"])))
            c[2].markdown(TIPOS.get(fila["rol"], fila["rol"]))
            c[3].markdown(f"{escape(fila['materia'])}<br><small>{_periodo(fila)}</small>", unsafe_allow_html=True)
            c[4].markdown(estado_html(_estado(fila), COLOR_ESTADO.get(fila["estado"], "#6B7280")),
                          unsafe_allow_html=True)
            c[5].markdown("Sí" if fila["tiene_archivo"] else "No")
            if c[6].button("", icon=":material/visibility:", key=f"{clave}_ojo_{fila['id']}",
                           help="Ver el detalle y el comprobante"):
                _ver_detalle(fila)


def _filtros(todos: pd.DataFrame, clave: str, *, por_tipo: bool) -> pd.DataFrame:
    columnas = st.columns(3 if por_tipo else 2)
    if por_tipo:
        tipo = columnas[0].selectbox("Estudiante o docente", ["Todos", "Estudiantes", "Docentes"], key=f"{clave}_tipo")
        if tipo != "Todos":
            todos = todos[todos["rol"] == ("estudiante" if tipo == "Estudiantes" else "docente")]
    situacion = columnas[-2].selectbox("Estado pendiente", ["Todos", "Sin ver", "Ya vistos"], key=f"{clave}_visto")
    if situacion == "Sin ver":
        todos = todos[todos["visto_en"].isna()]
    elif situacion == "Ya vistos":
        todos = todos[todos["visto_en"].notna()]
    adjunto = columnas[-1].selectbox("Archivo adjunto", ["Todos", "Con archivo", "Sin archivo"], key=f"{clave}_adj")
    if adjunto != "Todos":
        todos = todos[todos["tiene_archivo"].astype(bool) == (adjunto == "Con archivo")]
    return todos


def bandeja(institucion: Institucion, usuario_id: int, docente_id: int | None = None, clave: str = "jus") -> None:
    """Pendientes de decisión (con filtros y decisión en lote) y resueltos recientemente."""
    filtros = {}
    if docente_id is None:
        c1, c2 = st.columns(2)
        docentes = opciones_personas(plantel_historico(institucion.id))
        alumnos = opciones_personas(institucion.personas("estudiante"))
        filtros["filtro_docente"] = c1.selectbox("Docente (o materias de ese docente)", [None, *docentes],
                                                key=f"{clave}_doc", format_func=lambda i: docentes.get(i, "Todos"))
        filtros["filtro_alumno"] = c2.selectbox("Alumno", [None, *alumnos], key=f"{clave}_alu",
                                               format_func=lambda i: alumnos.get(i, "Todos"))
    todos = jus.listar(institucion.id, docente_id=docente_id, **filtros)
    pendientes = todos[todos["estado"] == "pendiente"]
    pendientes = _filtros(pendientes, f"{clave}_pend", por_tipo=docente_id is None)
    st.markdown(f"#### Pendientes de decisión ({len(pendientes)})")
    lista(pendientes, f"{clave}_pend", "No hay justificativos pendientes para esta selección.")
    opciones = {int(f.id): f"{f.alumno} · {TIPOS[f.rol]} · {f.materia} · {_periodo(f._asdict())}"
                for f in pendientes.itertuples() if f.estudiante_id != usuario_id}
    if opciones:
        with st.form(f"{clave}_lote"):
            st.markdown("##### Decidir")
            elegidos = st.multiselect("Justificativos a resolver", list(opciones), format_func=opciones.get,
                                      placeholder="Elegí uno o más de la lista")
            observacion = st.text_input("Mensaje para la persona (opcional)", max_chars=300,
                                        placeholder="Ej. Falta la firma del médico")
            a1, a2, a3 = st.columns(3)
            visto = a1.form_submit_button("Marcar como vistos", width="stretch",
                                          help="Deja constancia de que lo leíste; la decisión queda pendiente.")
            aprobar = a2.form_submit_button("Aprobar", type="primary", width="stretch")
            rechazar = a3.form_submit_button("Rechazar", width="stretch")
        accion = "visto" if visto else "aprobar" if aprobar else "rechazar" if rechazar else None
        if accion and not elegidos:
            st.error("Elegí al menos un justificativo de la lista.")
        elif accion:
            try:
                cantidad, registros = jus.revisar_lote(elegidos, accion, usuario_id, observacion,
                                                        docente_id=docente_id, institucion_id=institucion.id)
            except ValueError as exc:
                st.error(str(exc))
            else:
                mensajes = {"visto": f"Marcados como vistos: {cantidad}",
                            "aprobar": f"Aprobados: {cantidad}. Clases justificadas: {registros}",
                            "rechazar": f"Rechazados: {cantidad}"}
                st.toast(mensajes[accion])
                st.rerun()
    with st.expander("Resueltos recientemente"):
        resueltos = todos[todos["estado"] != "pendiente"].sort_values("resuelto_en", ascending=False).head(30)
        lista(resueltos, f"{clave}_res", "Todavía no hay justificativos resueltos para esta selección.")


def consulta(institucion: Institucion, materias: list[Materia], clave: str = "con") -> None:
    """Preceptoría: ver los justificativos cargados filtrando por materia, docente, alumno y estado."""
    docentes = opciones_personas(plantel_historico(institucion.id))
    alumnos = opciones_personas(institucion.personas("estudiante"))
    nombres = {m.id: m.nombre for m in materias}
    c1, c2, c3, c4 = st.columns(4)
    materia = c1.selectbox("Materia", [None, *nombres], key=f"{clave}_mat", format_func=lambda i: nombres.get(i, "Todas"))
    docente = c2.selectbox("Docente", [None, *docentes], key=f"{clave}_doc", format_func=lambda i: docentes.get(i, "Todos"))
    alumno = c3.selectbox("Alumno", [None, *alumnos], key=f"{clave}_alu", format_func=lambda i: alumnos.get(i, "Todos"))
    estado = c4.selectbox("Estado", [None, "pendiente", "aprobado", "rechazado"], key=f"{clave}_est",
                          format_func=lambda e: "Todos" if e is None else e.capitalize())
    filas = jus.listar(institucion.id, estado, filtro_docente=docente, filtro_alumno=alumno)
    if materia is not None:
        filas = filas[filas["materia_id"] == materia]
    lista(filas, clave, "No hay justificativos cargados para esos filtros.")


def justificacion_manual(institucion: Institucion, preceptor_id: int, clave: str = "man") -> None:
    """Para cuando la persona se acerca a Preceptoría o Secretaría: queda cargado y aprobado en el acto."""
    st.caption("Usalo cuando un alumno o docente se acerca a Preceptoría o Secretaría con su justificativo. "
               "Queda registrado y aprobado en el momento, y las faltas de esas fechas pasan a «justificadas».")
    tipo = st.radio("¿A quién vas a justificar?", ["Alumno", "Docente"], horizontal=True, key=f"{clave}_tipo")
    rol = "estudiante" if tipo == "Alumno" else "docente"
    personas = (institucion.personas("estudiante") if rol == "estudiante" else institucion.personas("docente"))
    personas = personas[personas["id"] != preceptor_id]
    busqueda = st.text_input(f"Buscar {tipo.lower()} por DNI o apellido", key=f"{clave}_buscar")
    opciones = opciones_personas(filtrar_personas(personas, busqueda))
    if not opciones:
        st.info(f"No se encontró ningún {tipo.lower()} con ese DNI o apellido.")
        return
    persona_id = st.selectbox(tipo, list(opciones), format_func=opciones.get, key=f"{clave}_persona")
    if rol == "estudiante":
        materias = Materia.de_estudiante(persona_id, institucion.id)
    else:
        materias = Materia.de_docente(persona_id, institucion.id)
    nombres = {m.id: m.nombre for m in materias}
    general = "Todas sus materias" if rol == "estudiante" else "General (todas sus clases)"
    with st.form(f"{clave}_form_{persona_id}", clear_on_submit=True):
        materia = st.selectbox("Materia", [None, *nombres], format_func=lambda i: nombres.get(i, general))
        c1, c2 = st.columns(2)
        desde = c1.date_input("Desde", value=hoy(), max_value=hoy(), format="DD/MM/YYYY")
        hasta = c2.date_input("Hasta", value=hoy(), max_value=hoy(), format="DD/MM/YYYY")
        motivo = st.text_input("Motivo", max_chars=300, placeholder="Ej. Certificado médico presentado en ventanilla")
        archivo = st.file_uploader("Comprobante escaneado (opcional)", type=["pdf", "png", "jpg", "jpeg", "webp"])
        enviar = st.form_submit_button("Registrar justificación", type="primary")
    if not enviar:
        return
    adjunto = (archivo.name, archivo.getvalue(), archivo.type) if archivo else None
    ids = {"estudiante_ids": [persona_id]} if rol == "estudiante" else {"estudiante_ids": [], "docente_ids": [persona_id]}
    try:
        _, registros = jus.justificar_masivo(institucion.id, materia_id=materia, fecha_desde=desde, fecha_hasta=hasta,
                                             motivo=motivo, resuelto_por=preceptor_id, archivo=adjunto,
                                             observacion="Justificación manual de Preceptoría", **ids)
    except ValueError as exc:
        mostrar_errores(str(exc).split("\n"))
    else:
        st.success(f"Justificación registrada para {opciones[persona_id].split(' · ')[0]}. "
                   f"Clases justificadas: {registros}.")


def formulario_personal(institucion_id: int, persona_id: int, materias: list[Materia], rol: str) -> None:
    docente = rol == "docente"
    clave_envio = f"_jus_enviado_{rol}_{persona_id}"
    with st.form(f"form_justificativo_{rol}", clear_on_submit=True):
        st.markdown("##### Presentar mi justificativo")
        nombres = {m.id: m.nombre for m in materias}
        general = "General (todas mis clases)" if docente else "Todas mis materias"
        materia = st.selectbox("Materia", [None, *nombres], format_func=lambda i: nombres.get(i, general))
        c1, c2 = st.columns(2)
        desde = c1.date_input("Desde", value=hoy(), max_value=hoy(), min_value=hoy() - timedelta(days=90),
                              format="DD/MM/YYYY")
        hasta = c2.date_input("Hasta", value=hoy(), max_value=hoy(), min_value=hoy() - timedelta(days=90),
                              format="DD/MM/YYYY")
        motivo = st.text_area("Motivo", placeholder="Ej. Turno médico, certificado adjunto.", max_chars=400, height=90)
        archivo = st.file_uploader("Comprobante (PDF o imagen, opcional)", type=["pdf", "png", "jpg", "jpeg", "webp"])
        enviar = st.form_submit_button("Enviar justificativo", type="primary")
    if enviar:
        huella = (materia, desde, hasta, motivo.strip())
        if st.session_state.get(clave_envio) == huella:
            st.info("Ese justificativo ya se envió. Podés seguirlo en «Mis justificativos».")
        else:
            try:
                adjunto = (archivo.name, archivo.getvalue(), archivo.type) if archivo else None
                jus.crear(persona_id, institucion_id, materia, desde, hasta, motivo, persona_id, adjunto, rol=rol)
            except ValueError as exc:
                mostrar_errores(str(exc).split("\n"))
            else:
                st.session_state[clave_envio] = huella
                revisor = "Preceptoría" if docente or materia is None else "Preceptoría o el docente de la materia"
                st.success(f"Justificativo enviado. Lo va a revisar {revisor}.")
    filtro = {"titular_docente": persona_id} if docente else {"estudiante_id": persona_id}
    mios = jus.listar(institucion_id, **filtro)
    st.markdown("##### Mis justificativos")
    lista(mios, f"{rol}_mios", "Todavía no presentaste justificativos.")
