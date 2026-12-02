"""Panel del Estudiante: dar presente (QR/PIN), unirse a materias, Mi historial, justificativos y credencial."""
from __future__ import annotations

import hashlib
import time
from html import escape

import pandas as pd
import streamlit as st

from core.reportes import METODOS_REGISTRO, excel_bytes
from models.asistencia import RegistroAsistencia, ResultadoMarcado
from models.institucion import opcion
from models.materia import Materia
from models.persona import Estudiante
from models.predictor_ia import PredictorRiesgoIA
from utils.qr import contenido_credencial, credencial_png, decodificar_qr, interpretar_codigo
from views import graficos
from views.escaner import escaner_qr
from views.justificativos import formulario_personal
from views.styles import (
    TONOS,
    alerta,
    aviso_camara,
    banner_riesgo,
    chips,
    encabezado,
    grilla_historial,
    kpi_grid,
    leyenda_historial,
    tabla_html,
    tarjeta_materia,
    tema,
    tono_porcentaje,
)

ESTADOS = {"presente": "Presente", "tarde": "Tarde", "justificado": "Justificado", "ausente": "Ausente"}
MINUTOS_ENLACE = 10


def _metodo(metodo) -> str | None:
    """«qr_clase» → «QR de clase», etc. Sin registro (ausente) queda vacío."""
    return METODOS_REGISTRO.get(metodo, str(metodo).replace("_", " ").capitalize()) if isinstance(metodo, str) else None
AVISO_CAMARA_PIN = ("Si el navegador pide permiso, elegí «Permitir». Si en el celular no abre, "
                    "usá el PIN de 6 dígitos que muestra tu docente.")
AVISO_CAMARA_CODIGO = ("Si el navegador pide permiso, elegí «Permitir». Si en el celular no abre, "
                       "ingresá el código de la materia en el formulario de arriba.")


def _institucion_id() -> int:
    return st.session_state["institucion_id"]


def render(estudiante: Estudiante) -> None:
    encabezado(f"Hola, {estudiante.nombre}", "Panel de estudiante: tu asistencia, tus materias y tu credencial")
    _procesar_accion_pendiente(estudiante)
    _mostrar_resultado_guardado()
    materias = Materia.de_estudiante(estudiante.id, _institucion_id())
    df = Materia.registros_df([m.id for m in materias], estudiante_id=estudiante.id)
    _banner_riesgo(materias, df)
    _resumen(materias, df)

    nombres = ["Dar presente", "Unirme a una materia", "Mi historial", "Mi credencial"]
    if opcion("justificativos_alumnos"):
        nombres.insert(3, "Justificativos")
    tabs = dict(zip(nombres, st.tabs(nombres, key="alu_tabs", on_change="rerun", bind="query-params"), strict=True))
    # Solo se dibuja la pestaña abierta: así nunca hay dos lectores QR pidiendo la cámara a la vez (en muchos
    # celulares la segunda solicitud falla con «cámara en uso») y la página carga más rápido.
    contenido = {
        "Dar presente": lambda: _tab_presente(estudiante, materias),
        "Unirme a una materia": lambda: _tab_unirme(estudiante, materias),
        "Mi historial": lambda: _tab_historial(materias, df, estudiante),
        "Justificativos": lambda: formulario_personal(_institucion_id(), estudiante.id, materias, "estudiante"),
        "Mi credencial": lambda: _tab_credencial(estudiante),
    }
    for nombre, tab in tabs.items():
        if getattr(tab, "open", True):
            with tab:
                contenido[nombre]()


# ---------------------------------------------------------------- lógica de códigos
def procesar_entrada(texto: str, estudiante: Estudiante) -> ResultadoMarcado:
    """Interpreta lo escaneado/tipeado: QR dinámico de clase (o su URL), PIN o código de inscripción."""
    texto = interpretar_codigo(texto)
    if texto.upper().startswith("SIA:C:"):
        clase_id, error = RegistroAsistencia.validar_token_clase(texto)
        if error:
            return ResultadoMarcado(False, "error", error)
        return marcar_con_autoinscripcion(clase_id, estudiante)
    if len(texto) == 6 and texto.isdigit():
        return RegistroAsistencia.procesar_pin(texto, estudiante)
    if texto.upper().startswith("SIA:STUDENT:"):
        return ResultadoMarcado(False, "error", "Ese es un QR de credencial: lo escanea el docente.")
    if not texto:
        return ResultadoMarcado(False, "error", "Ingresá un código o PIN.")
    materia = Materia.por_codigo(texto)
    if materia is None:
        return ResultadoMarcado(False, "error", "Código no reconocido o inválido. Revisá que sea el código o QR vigente.")
    ok, mensaje = materia.inscribir(estudiante.id)
    return ResultadoMarcado(True, "registrado" if ok else "duplicado", mensaje)


def marcar_con_autoinscripcion(clase_id: int, estudiante: Estudiante) -> ResultadoMarcado:
    """Registra el presente con un QR de clase válido; si el alumno aún no está inscripto y la opción está activa,
    lo inscribe antes (el QR rota cada 30 s: escanearlo prueba que está en el aula)."""
    registro = RegistroAsistencia(clase_id)
    materia = Materia.obtener(registro.materia_id() or 0)
    if materia is None:
        return ResultadoMarcado(False, "error", "La clase del QR ya no existe.")
    nueva_inscripcion = False
    if not materia.esta_inscripto(estudiante.id):
        if not opcion("autoinscripcion_qr"):
            return ResultadoMarcado(False, "error", f"No estás inscripto/a en {materia.nombre}. Pedile el código a tu docente.")
        nueva_inscripcion, mensaje = materia.inscribir(estudiante.id)
        if not nueva_inscripcion:
            return ResultadoMarcado(False, "error", mensaje)
    resultado = registro.marcar(estudiante.id, "qr_clase", estudiante.id)
    if nueva_inscripcion and resultado.estado == "registrado":
        return ResultadoMarcado(True, "registrado", f"Te inscribimos en {materia.nombre} y registramos tu presente.",
                                resultado.estudiante)
    return resultado


def _procesar_accion_pendiente(estudiante: Estudiante) -> None:
    accion = st.session_state.pop("accion_pendiente", None)
    if not accion:
        return
    if accion.get("error"):
        resultado = ResultadoMarcado(False, "error", accion["error"])
    elif time.time() - accion["capturado"] > MINUTOS_ENLACE * 60:
        resultado = ResultadoMarcado(False, "error", "El enlace escaneado venció. Volvé a escanear el QR.")
    elif accion["tipo"] == "asistencia":
        resultado = marcar_con_autoinscripcion(accion["clase_id"], estudiante)
    else:
        resultado = procesar_entrada(accion["codigo"], estudiante)
    _guardar_resultado(resultado)


def _guardar_resultado(resultado: ResultadoMarcado) -> None:
    st.session_state["resultado_alumno"] = resultado
    st.session_state["mostrar_resultado_alumno"] = True


def _mostrar_resultado_guardado() -> None:
    resultado = st.session_state.get("resultado_alumno")
    if resultado is None or not st.session_state.pop("mostrar_resultado_alumno", False):
        return
    if resultado.estado == "registrado":
        st.success(resultado.mensaje)
    elif resultado.estado == "duplicado":
        st.info(resultado.mensaje)
    else:
        st.error(resultado.mensaje)


_CAMARA_ACTIVA = "_camara_activa"  # un solo lector encendido a la vez («presente» o «unirme»)


def _escaner(clave: str, estudiante: Estudiante, aviso: str) -> None:
    """Cámara bajo demanda: escaneo en vivo con selector de cámara; foto como alternativa."""
    if st.session_state.get(_CAMARA_ACTIVA) != clave:
        st.caption("Tocá el botón, permití el uso de la cámara si el navegador lo pregunta y apuntá al QR: "
                   "se lee solo, sin sacar foto.")
        if st.button("Activar cámara", key=f"activar_{clave}", type="primary", icon=":material/photo_camera:",
                     width="stretch"):
            st.session_state[_CAMARA_ACTIVA] = clave
            st.rerun()
        return
    if st.button("Apagar cámara", key=f"apagar_{clave}", icon=":material/videocam_off:"):
        st.session_state.pop(_CAMARA_ACTIVA, None)
        st.rerun()
    aviso_camara(aviso)
    texto = escaner_qr(f"alumno_{clave}", perfil="alumno")
    if texto:
        _guardar_resultado(procesar_entrada(texto, estudiante))
        st.rerun()
    with st.expander("¿No lee en vivo? Sacá una foto del QR"):
        st.caption("Centrá el QR en la imagen, evitá reflejos y tocá «Sacar foto». Si el navegador pregunta, "
                   "tocá «Permitir». Con «Cambiar de cámara» pasás de la frontal a la trasera.")
        foto = st.camera_input("Foto del QR", key=f"cam_{clave}")
        if foto is None:
            return
        huella = hashlib.sha256(foto.getvalue()).hexdigest()
        if st.session_state.get(f"huella_{clave}") == huella:
            return
        st.session_state[f"huella_{clave}"] = huella
        textos = decodificar_qr(foto.getvalue())
        _guardar_resultado(procesar_entrada(textos[0], estudiante) if textos
                           else ResultadoMarcado(False, "error", "No se detectó un QR. Acercate, evitá reflejos y volvé a intentar."))
        st.rerun()


# ---------------------------------------------------------------- resumen y alerta de riesgo
def _situacion(materia: Materia, df: pd.DataFrame) -> tuple[pd.DataFrame, dict, int]:
    sub = df[df["materia_id"] == materia.id].sort_values("fecha")
    features = PredictorRiesgoIA.extraer_features(sub["presente"].tolist())
    faltan = PredictorRiesgoIA.clases_para_recuperar(int(sub["presente"].sum()), len(sub), materia.umbral)
    return sub, features, faltan


def _banner_riesgo(materias: list[Materia], df: pd.DataFrame) -> None:
    altos, medios = [], []
    for materia in materias:
        sub, f, faltan = _situacion(materia, df)
        if sub.empty:
            continue
        if faltan:
            altos.append(f"{materia.nombre}: {f['pct_asistencia']:.0f}% de asistencia (mínimo {materia.umbral:.0f}%). "
                         f"Necesitás asistir a las próximas {faltan} clases seguidas.")
        elif f["racha_actual"] >= 2 or f["max_consecutivas"] >= 3:
            medios.append(f"{materia.nombre}: llevás {f['racha_actual']} faltas seguidas (máximo {f['max_consecutivas']}).")
    if altos:
        banner_riesgo("Podés perder la regularidad", altos + medios)
    elif medios:
        banner_riesgo("Cuidá tu asistencia", medios, nivel="medio")


def _resumen(materias: list[Materia], df: pd.DataFrame) -> None:
    total = len(df)
    presentes = int(df["presente"].sum()) if total else 0
    general = 100 * presentes / total if total else 0.0
    racha = PredictorRiesgoIA.extraer_features(df.sort_values("fecha")["presente"].tolist())["racha_actual"] if total else 0
    kpi_grid([
        ("Asistencia general", f"{general:.0f}%" if total else "—",
         f"{presentes} de {total} clases" if total else "Sin clases todavía",
         tono_porcentaje(general, 75) if total else "neutro"),
        ("Presentes", presentes, "incluye tardes y justificadas", "verde", 100 * presentes / total if total else None),
        ("Ausencias", total - presentes, f"Racha actual: {racha}", "rojo" if racha >= 2 else "neutro",
         100 * (total - presentes) / total if total else None),
        ("Materias", len(materias), tema()["corto"], "neutro"),
    ])


# ---------------------------------------------------------------- dar presente
def _tab_presente(estudiante: Estudiante, materias: list[Materia]) -> None:
    abiertas = [m for m in materias if (c := m.clase_de_hoy()) and c["abierta"]]
    if abiertas:
        st.markdown(chips([f"Clase abierta: {m.nombre}" for m in abiertas]), unsafe_allow_html=True)
    elif materias:
        st.caption("Ninguna de tus materias tiene una clase abierta en este momento.")
    col_cam, col_pin = st.columns([1.3, 1])
    with col_cam:
        with st.container(border=True):
            st.markdown("##### Escanear el QR de la clase")
            st.caption("También podés escanearlo con la cámara del celular: abre la app y registra tu presente.")
            _escaner("presente", estudiante, AVISO_CAMARA_PIN)
    with col_pin:
        with st.form("form_pin", clear_on_submit=True):
            st.markdown("##### Ingresar el PIN")
            pin = st.text_input("PIN de 6 dígitos", max_chars=6, placeholder="000000")
            if st.form_submit_button("Dar presente", type="primary", width="stretch"):
                pin = pin.strip()
                if not pin:
                    st.error("Ingresá el PIN que se muestra debajo del QR.")
                elif not (pin.isdigit() and len(pin) == 6):
                    st.error("El PIN debe tener exactamente 6 números.")
                else:
                    _guardar_resultado(RegistroAsistencia.procesar_pin(pin, estudiante))
                    st.rerun()


# ---------------------------------------------------------------- unirme
def _tab_unirme(estudiante: Estudiante, materias: list[Materia]) -> None:
    col_form, col_lista = st.columns([1.2, 1])
    with col_form:
        with st.form("form_codigo_alumno", clear_on_submit=True):
            st.markdown("##### Unirme con el código de la materia")
            entrada = st.text_input("Código de la materia", placeholder="SIA-XXXXXX", max_chars=200)
            if st.form_submit_button("Unirme a la materia", type="primary", width="stretch"):
                if not entrada.strip():
                    st.error("Ingresá el código que te compartió tu docente.")
                else:
                    _guardar_resultado(procesar_entrada(entrada, estudiante))
                    st.rerun()
        with st.container(border=True):
            st.markdown("##### O escaneá el QR de inscripción")
            _escaner("unirme", estudiante, AVISO_CAMARA_CODIGO)
    with col_lista:
        st.markdown("##### Mis materias")
        if not materias:
            st.caption("Todavía no estás inscripto/a en ninguna materia.")
        for materia in materias:
            clase = materia.clase_de_hoy()
            estado = "Clase abierta hoy" if clase and clase["abierta"] else "Sin clase abierta"
            st.markdown(f'<div class="sia-card"><b>{escape(materia.nombre)}</b>'
                        f'{chips([materia.curso_comision, materia.turno, materia.dia_horario])}'
                        f'<span class="muted">{estado}</span></div>', unsafe_allow_html=True)
            programa = materia.programa()
            if programa:
                st.download_button(f"Programa de {materia.nombre}", programa[1], file_name=programa[0],
                                   mime="application/pdf", key=f"prog_alumno_{materia.id}", width="stretch",
                                   icon=":material/description:")


# ---------------------------------------------------------------- Mi historial
def _tab_historial(materias: list[Materia], df: pd.DataFrame, estudiante: Estudiante) -> None:
    if not materias:
        st.info("Unite a una materia para ver tu historial de asistencia.")
        return
    if df.empty:
        st.info("Todavía no se dictaron clases en tus materias.")
        return
    st.markdown("##### Tu situación por materia")
    tarjetas, avisos, grupos = [], [], []
    for materia in materias:
        sub, f, faltan = _situacion(materia, df)
        if sub.empty:
            tarjetas.append(tarjeta_materia(materia.nombre, None, 0, 0, materia.umbral, materia.umbral_promocion))
            continue
        p, n = int(sub["presente"].sum()), len(sub)
        pct = 100 * p / n
        condicion = materia.condicion(pct)
        tono = tono_porcentaje(pct, materia.umbral)
        tarjetas.append(tarjeta_materia(materia.nombre, pct, p, n, materia.umbral, materia.umbral_promocion,
                                        condicion))
        grupos.append((materia.nombre, f"{condicion} · {p} de {n} clases", pct, tono,
                       list(zip(sub["fecha"], sub["estado"], strict=True))))
        if faltan:
            avisos.append((f"{materia.nombre}: estás por debajo del umbral",
                           f"Necesitás asistir a las próximas {faltan} clases seguidas para recuperar la regularidad.",
                           TONOS["rojo"]))
        elif f["max_consecutivas"] >= 3 or f["racha_actual"] >= 2:
            avisos.append((f"{materia.nombre}: atención a las faltas seguidas",
                           f"Llevás {f['racha_actual']} ausencias consecutivas (máximo {f['max_consecutivas']}).",
                           TONOS["ambar"]))
    st.markdown(f'<div class="sia-materias">{"".join(tarjetas)}</div>', unsafe_allow_html=True)
    for a in avisos:
        alerta(*a)

    st.markdown("##### Mi historial de asistencia")
    leyenda_historial()
    grilla_historial(grupos)

    serie = df.sort_values("fecha").copy()
    serie["acumulado"] = serie.groupby("materia")["presente"].transform(lambda s: s.expanding().mean() * 100)
    serie["fecha"] = pd.to_datetime(serie["fecha"])
    g1, g2 = st.columns([1.5, 1])
    with g1:
        graficos.tendencia(serie, "fecha", "acumulado", "materia" if serie["materia"].nunique() > 1 else None,
                           min(m.umbral for m in materias), "Evolución de tu asistencia acumulada")
    with g2:
        graficos.estados_por_periodo(df, "Tus clases semana a semana")

    with st.expander("Detalle clase por clase"):
        detalle = df.sort_values("fecha", ascending=False)
        tabla_html(
            [{"fecha": pd.to_datetime(f.fecha).strftime("%d/%m/%Y"), "materia": f.materia,
              "estado": ESTADOS.get(f.estado, f.estado), "metodo": _metodo(f.metodo),
              "hora": f.registrado_en[11:16] if isinstance(f.registrado_en, str) else None} for f in detalle.itertuples()],
            {"fecha": "Fecha", "materia": "Materia", "estado": "Estado", "metodo": "Cómo se registró", "hora": "Hora"},
        )
        exportar = pd.DataFrame({
            "Fecha": pd.to_datetime(detalle["fecha"]).dt.strftime("%d/%m/%Y"), "Materia": detalle["materia"],
            "Tema": detalle["tema"], "Estado": detalle["estado"].map(ESTADOS).fillna(detalle["estado"]),
            "Cómo se registró": detalle["metodo"].map(_metodo), "Hora": detalle["registrado_en"].map(
                lambda v: v[11:16] if isinstance(v, str) else None)})
        c1, c2 = st.columns(2)
        c1.download_button("Mi historial (CSV)", exportar.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"mi_historial_{estudiante.dni}.csv", mime="text/csv", width="stretch",
                           icon=":material/download:")
        c2.download_button("Mi historial (Excel)", excel_bytes({"Mi historial": exportar}),
                           file_name=f"mi_historial_{estudiante.dni}.xlsx", width="stretch", icon=":material/download:",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ---------------------------------------------------------------- credencial
def _tab_credencial(estudiante: Estudiante) -> None:
    contenido = contenido_credencial(estudiante.credencial_qr())
    tarjeta = credencial_png(contenido, estudiante.nombre_completo, estudiante.dni, tema()["nombre"],
                             tema()["primario"], estudiante.legajo)
    col_qr, col_info = st.columns([1, 1.2])
    with col_qr:
        st.image(tarjeta, width="stretch", caption="Tu credencial personal")
    with col_info:
        legajo = f" · Legajo <b>{escape(estudiante.legajo)}</b>" if estudiante.legajo else ""
        st.markdown(
            f'<div class="sia-card"><div class="muted" style="font-weight:600;letter-spacing:.06em;font-size:.74rem">'
            f'CREDENCIAL ESTUDIANTIL · {escape(tema()["corto"].upper())}</div>'
            f'<div style="font-size:1.35rem;font-weight:600;margin:.3rem 0">{escape(estudiante.nombre_completo)}</div>'
            f'<div>DNI <b>{escape(estudiante.dni)}</b>{legajo}</div>'
            f'<div class="muted">{escape(estudiante.email)}</div></div>', unsafe_allow_html=True)
        st.markdown("**¿Para qué sirve?** Mostrale este QR a tu docente (desde «Lector QR») o a Preceptoría y queda "
                    "registrado tu presente en la clase abierta.")
        st.markdown("- Es **tuya y no vence**: no hace falta generarla de nuevo.\n"
                    "- Está **firmada**: si alguien cambia el DNI, deja de valer.\n"
                    "- Si la escaneás con la cámara del celular, abre SIA y muestra que es válida.")
        st.caption("Subí el brillo de la pantalla para que se lea más rápido. Si no se puede escanear, decile tu DNI "
                   "al docente: lo carga a mano.")
        st.download_button("Descargar credencial (imagen)", tarjeta, file_name=f"credencial_sia_{estudiante.dni}.png",
                           mime="image/png", icon=":material/download:", width="stretch")
