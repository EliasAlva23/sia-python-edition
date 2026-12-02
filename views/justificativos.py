"""Carga, consulta y revisión de justificativos de inasistencia."""
from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from core.tiempo import hoy
from models import justificativo as jus
from models.asistencia_docente import plantel_historico
from models.institucion import NOMBRES_ROL, Institucion
from models.materia import Materia
from views.personal import opciones_personas
from views.styles import ESTADO, estado_html, mostrar_errores, tabla_html

COLOR_ESTADO = {"pendiente": ESTADO["advertencia"], "aprobado": ESTADO["bueno"], "rechazado": ESTADO["critico"]}


def _periodo(fila) -> str:
    desde, hasta = (pd.to_datetime(fecha).strftime("%d/%m/%Y") for fecha in (fila.fecha_desde, fila.fecha_hasta))
    return desde if desde == hasta else f"{desde} al {hasta}"


def _estado(fila) -> str:
    return "Visto · pendiente" if fila.estado == "pendiente" and pd.notna(fila.visto_en) else fila.estado.capitalize()


def _detalle(filas, clave: str) -> None:
    if filas.empty:
        return
    opciones = {int(f.id): f"{f.alumno} · {f.materia} · {_periodo(f)}" for f in filas.itertuples()}
    with st.popover("Ver detalle", icon=":material/visibility:", key=f"{clave}_detalle",
                    on_change="rerun") as detalle:
        if not detalle.open:
            return
        elegido = st.selectbox("Justificativo", list(opciones), format_func=opciones.get, key=f"{clave}_ver")
        fila = filas.set_index("id").loc[elegido]
        st.caption(f"{NOMBRES_ROL[fila.rol]} · DNI {fila.dni} · {_estado(fila)}")
        if pd.notna(fila.visto_en):
            st.caption(f"Primera revisión · {pd.Timestamp(fila.visto_en):%d/%m/%Y %H:%M}")
        st.text(fila.motivo)
        if pd.notna(fila.observacion) and fila.observacion:
            st.caption(f"Observación de revisión · {fila.observacion}")
        archivo = jus.archivo(elegido)
        if archivo is None:
            st.caption("Sin comprobante adjunto.")
            return
        nombre, contenido, mime = archivo
        if mime == "application/pdf" and contenido.startswith(b"%PDF-"):
            st.pdf(contenido, height=400, key=f"{clave}_pdf_{elegido}")
        elif mime.startswith("image/"):
            try:
                st.image(contenido, width="stretch")
            except (ValueError, OSError):
                st.warning("No se pudo mostrar la imagen.")
        st.download_button("Descargar comprobante", contenido, file_name=nombre, mime=mime,
                           key=f"{clave}_dl_{elegido}", icon=":material/download:")


def _tabla(filas, vacio: str) -> None:
    tabla_html(
        [{"persona": f.alumno, "rol": NOMBRES_ROL[f.rol], "materia": f.materia, "periodo": _periodo(f),
          "estado": estado_html(_estado(f), COLOR_ESTADO[f.estado]), "obs": f.observacion or None}
         for f in filas.itertuples()],
        {"persona": "Persona", "rol": "Rol", "materia": "Materia", "periodo": "Período",
         "estado": "Estado", "obs": "Observación"},
        vacio=vacio,
    )


def bandeja(institucion: Institucion, usuario_id: int, docente_id: int | None = None, clave: str = "jus") -> None:
    filtros = {}
    if docente_id is None:
        c1, c2 = st.columns(2)
        docentes = opciones_personas(plantel_historico(institucion.id))
        alumnos = opciones_personas(institucion.personas("estudiante"))
        filtros["filtro_docente"] = c1.selectbox("Filtrar por docente", [None, *docentes], key=f"{clave}_doc",
                                                format_func=lambda i: docentes.get(i, "Todos"))
        filtros["filtro_alumno"] = c2.selectbox("Filtrar por alumno", [None, *alumnos], key=f"{clave}_alu",
                                               format_func=lambda i: alumnos.get(i, "Todos"))
    todos = jus.listar(institucion.id, docente_id=docente_id, **filtros)
    pendientes = todos[todos["estado"] == "pendiente"]
    st.markdown(f"#### Pendientes de decisión ({len(pendientes)})")
    _detalle(pendientes, f"{clave}_pend")
    if pendientes.empty:
        st.caption("No hay justificativos pendientes para esta selección.")
    else:
        opciones = {int(f.id): f"{f.alumno} · {NOMBRES_ROL[f.rol]} · {f.materia} · {_periodo(f)} · {_estado(f)}"
                    for f in pendientes.itertuples() if f.estudiante_id != usuario_id}
        if opciones:
            with st.form(f"{clave}_lote"):
                elegidos = st.multiselect("Seleccionar justificativos", list(opciones), format_func=opciones.get)
                observacion = st.text_input("Observación para la persona (opcional)", max_chars=300)
                a1, a2, a3 = st.columns(3)
                visto = a1.form_submit_button("Marcar como vistos", width="stretch",
                                              help="Registra la lectura y deja pendiente la decisión.")
                aprobar = a2.form_submit_button("Aprobar seleccionados", type="primary", width="stretch")
                rechazar = a3.form_submit_button("Rechazar seleccionados", width="stretch")
            accion = "visto" if visto else "aprobar" if aprobar else "rechazar" if rechazar else None
            if accion and not elegidos:
                st.error("Seleccioná al menos un justificativo.")
            elif accion:
                try:
                    cantidad, registros = jus.revisar_lote(elegidos, accion, usuario_id, observacion,
                                                            docente_id=docente_id, institucion_id=institucion.id)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    mensajes = {"visto": f"Marcados como vistos · {cantidad}",
                                "aprobar": f"Aprobados · {cantidad} | Registros justificados · {registros}",
                                "rechazar": f"Rechazados · {cantidad}"}
                    st.toast(mensajes[accion])
                    st.rerun()
    with st.expander("Resueltos recientemente"):
        resueltos = todos[todos["estado"] != "pendiente"].sort_values("resuelto_en", ascending=False).head(30)
        _tabla(resueltos, "Todavía no hay justificativos resueltos para esta selección.")
        _detalle(resueltos, f"{clave}_res")


def formulario_personal(institucion_id: int, persona_id: int, materias: list[Materia], rol: str) -> None:
    docente = rol == "docente"
    with st.form(f"form_justificativo_{rol}", clear_on_submit=True):
        st.markdown("##### Presentar mi justificativo")
        nombres = {m.id: m.nombre for m in materias}
        general = "General" if docente else "Todas mis materias"
        materia = st.selectbox("Materia", [None, *nombres], format_func=lambda i: nombres.get(i, general))
        c1, c2 = st.columns(2)
        desde = c1.date_input("Desde", value=hoy(), max_value=hoy(), min_value=hoy() - timedelta(days=90),
                              format="DD/MM/YYYY")
        hasta = c2.date_input("Hasta", value=hoy(), max_value=hoy(), min_value=hoy() - timedelta(days=90),
                              format="DD/MM/YYYY")
        motivo = st.text_area("Motivo", placeholder="Ej. Turno médico, certificado adjunto.", max_chars=400, height=90)
        archivo = st.file_uploader("Comprobante (PDF o imagen, opcional)", type=["pdf", "png", "jpg", "jpeg", "webp"])
        if st.form_submit_button("Enviar justificativo", type="primary"):
            try:
                adjunto = (archivo.name, archivo.getvalue(), archivo.type) if archivo else None
                jus.crear(persona_id, institucion_id, materia, desde, hasta, motivo, persona_id, adjunto, rol=rol)
            except ValueError as exc:
                mostrar_errores(str(exc).split("\n"))
            else:
                revisor = "Preceptoría" if docente or materia is None else "Preceptoría o el docente de la materia"
                st.success(f"Justificativo enviado. Lo va a revisar {revisor}.")
    filtro = {"titular_docente": persona_id} if docente else {"estudiante_id": persona_id}
    mios = jus.listar(institucion_id, **filtro)
    st.markdown("##### Mis justificativos")
    _tabla(mios, "Todavía no presentaste justificativos.")
    _detalle(mios, f"{rol}_mios")
