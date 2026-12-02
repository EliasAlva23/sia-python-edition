"""Panel del Docente: materias, clase en vivo, lector QR, historial y estadísticas, justificativos."""
from __future__ import annotations

import base64
import json
import time
from datetime import date, timedelta
from html import escape

import pandas as pd
import streamlit as st

from core.reportes import clave_alfabetica, nombre_reporte_clase, pdf_reporte_clase
from models.asistencia import VENTANA_SEGUNDOS, RegistroAsistencia, ResultadoMarcado
from models.institucion import Institucion, opcion
from models.materia import RESULTADOS, Materia
from models.persona import Docente
from models.predictor_ia import ETIQUETAS_FEATURES, PredictorRiesgoIA
from utils.qr import contenido_asistencia, contenido_inscripcion, generar_qr_png, interpretar_codigo, url_publica
from views import auth, graficos
from views.escaner import escaner_qr
from views.exportar import exportaciones, planilla_asistencia
from views.formulario_materia import (
    abrir_desplegable,
    campos_materia,
    confirmacion_creada,
    registrar_creada,
    validar_programa,
)
from views.justificativos import bandeja, formulario_personal
from views.styles import (
    COLORES_CONDICION,
    COLORES_NIVEL,
    alerta,
    aviso_camara,
    chips,
    encabezado,
    estado_html,
    grilla_historial,
    kpi_grid,
    leyenda_historial,
    mini_barra,
    mostrar_errores,
    tabla_html,
    tono_porcentaje,
)

DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre",
         "Octubre", "Noviembre", "Diciembre")
TAB_HISTORIAL = "Historial y estadísticas"
ESTADOS = {"presente": "Presente", "tarde": "Tarde", "justificado": "Justificado", "ausente": "Ausente"}
METODOS = {"qr_credencial": "QR credencial", "qr_clase": "QR de clase", "pin": "PIN", "manual": "Manual",
           "preceptoria": "Preceptoría", "justificativo": "Justificativo"}
AVISO_CAMARA = ("Si el navegador pide permiso, elegí «Permitir». Con varias cámaras, elegí la correcta en la lista. "
                "Si no funciona, pasá a «Manual» e ingresá el DNI del alumno.")


def _institucion() -> Institucion:
    return Institucion.obtener(st.session_state["institucion_id"])


def render(docente: Docente, lateral=None) -> None:
    """lateral: contenedor arriba de la barra lateral (lo crea app.py) para la carrera y la materia activa."""
    institucion = _institucion()
    carreras = institucion.carreras_de_docente(docente.id)
    materias_activas = Materia.de_docente(docente.id, institucion.id)
    lateral = lateral if lateral is not None else st.sidebar
    with lateral:
        st.markdown('<div class="sia-lateral-titulo">Trabajando en</div>', unsafe_allow_html=True)
    materias = _filtrar_por_carrera(materias_activas, carreras, lateral)
    materia = _selector_materia(materias, lateral)
    titulo, aviso = st.columns([10, 2.2], vertical_alignment="center")
    with titulo:
        encabezado("Panel docente", " · ".join(n for _, n in carreras) or "Tus materias, tus clases y la asistencia")
    with aviso:
        _alerta_riesgo(materias)

    tabs = st.tabs(["Materias", "Clase en vivo", "Lector QR", TAB_HISTORIAL, "Justificativos"],
                   key="doc_tabs", on_change="rerun", bind="query-params")
    if tabs[0].open:
        with tabs[0]:
            _tab_materias(docente, institucion, materias, carreras)
    if tabs[4].open:
        with tabs[4]:
            formulario_personal(institucion.id, docente.id, materias_activas, "docente")
            st.divider()
            st.markdown("### Justificativos de mis alumnos")
            st.caption("Los que presentaron tus alumnos para tus materias. Tocá el ojito para ver el comprobante.")
            bandeja(institucion, docente.id, docente_id=docente.id, clave="doc")
    if tabs[3].open:
        with tabs[3]:
            _exportar_asistencia(Materia.de_docente(docente.id, institucion.id, incluir_archivadas=True), materia)
            if materia is not None:
                _tab_historial(materia, materias)
    for tab, vista in zip(tabs[1:3], (_tab_clase, _tab_lector), strict=True):
        if tab.open:
            with tab:
                if materia is None:
                    st.info("Creá tu primera materia en la pestaña **Materias** para comenzar.")
                else:
                    vista(docente, materia)


def _filtrar_por_carrera(materias: list[Materia], carreras: list[tuple[int, str]], columna) -> list[Materia]:
    opciones = [None] + [c for c, _ in carreras]
    nombres = dict(carreras)
    elegida = columna.selectbox("Carrera", opciones, key="filtro_carrera", disabled=len(carreras) < 2,
                                format_func=lambda c: "Todas mis carreras" if c is None else nombres[c],
                                help="Filtra las materias de una sola carrera." if len(carreras) > 1 else
                                     "Tenés una sola carrera asignada (o ninguna).")
    return materias if elegida is None else [m for m in materias if m.carrera_id == elegida]


def _selector_materia(materias: list[Materia], columna) -> Materia | None:
    if not materias:
        columna.selectbox("Materia activa", ["Todavía no tenés materias"], disabled=True, key="materia_activa_vacia")
        return None
    por_id = {m.id: m for m in materias}
    nueva = st.session_state.pop("_materia_nueva", None)
    if nueva in por_id:
        st.session_state["materia_activa"] = nueva
    elif "materia_activa" in st.session_state and st.session_state["materia_activa"] not in por_id:
        del st.session_state["materia_activa"]  # materia archivada o de otra carrera: vuelve a la primera
    # Ligada a la dirección de la página: al recargar o volver atrás se sigue en la misma materia.
    seleccion = columna.selectbox(
        "Materia activa", list(por_id), key="materia_activa", bind="query-params",
        format_func=lambda i: f"{por_id[i].nombre} · {por_id[i].curso_comision}".rstrip(" ·"),
        help="La materia con la que trabajás en «Clase en vivo», «Lector QR» e «Historial».",
    )
    return por_id.get(seleccion, materias[0])


def _chips_materia(materia: Materia, carreras: dict[int, str] | None = None) -> str:
    return chips([
        (carreras or {}).get(materia.carrera_id, ""),
        materia.curso_comision, f"Turno {materia.turno}" if materia.turno else "", materia.dia_horario,
        f"Regulariza {materia.umbral:.0f}% · Promociona {materia.umbral_promocion:.0f}%",
    ])


# ---------------------------------------------------------------- Alerta de riesgo (automática)
def _riesgo_materia(materia: Materia) -> pd.DataFrame:
    df = Materia.registros_df([materia.id])
    if df.empty:
        return pd.DataFrame()
    prediccion = PredictorRiesgoIA(umbral=materia.umbral).predecir(df)
    return prediccion[prediccion["nivel"] == "ALTO"]


def _alerta_riesgo(materias: list[Materia]) -> None:
    """Ícono de alerta arriba a la derecha: al tocarlo muestra quiénes pueden perder la regularidad."""
    items = [(f.alumno, m.nombre, f.motivos) for m in materias for f in _riesgo_materia(m).itertuples()]
    etiqueta = f"{len(items)} en riesgo" if items else ""
    icono = ":material/warning:" if items else ":material/notifications:"
    # Con alumnos en riesgo el ícono va en rojo (ver .st-key-sia_alerta_riesgo en views/styles.py).
    with st.popover(etiqueta, icon=icono, help="Riesgo de regularidad de tus alumnos", width="stretch",
                    key="sia_alerta_riesgo" if items else "sia_alerta_ok"):
        if not items:
            st.markdown("**Riesgo de regularidad**")
            st.caption("Por ahora ningún alumno está en riesgo de perder la regularidad.")
            return
        st.markdown(f"**{len(items)} alumno(s) pueden perder la regularidad**")
        for alumno, materia, motivos in items[:10]:
            st.markdown(f"- **{escape(alumno)}** · {escape(materia)}: {escape(motivos)}")
        if len(items) > 10:
            st.caption(f"…y {len(items) - 10} más. Mirá el detalle en «{TAB_HISTORIAL}».")


# ---------------------------------------------------------------- Materias
def _tab_materias(docente: Docente, institucion: Institucion, materias: list[Materia],
                  carreras: list[tuple[int, str]]) -> None:
    with st.expander("Nueva materia", icon=":material/add:", **abrir_desplegable("doc", not materias)):
        if confirmacion_creada("doc"):
            enviar = False
        else:
            with st.form("form_materia", clear_on_submit=False):
                datos, programa = campos_materia("nueva", institucion, carreras)
                enviar = st.form_submit_button("Crear materia", type="primary")
        if enviar:
            contenido, error = validar_programa(programa)
            try:
                if error:
                    raise ValueError(error)
                nueva = Materia.crear(docente.id, institucion.id, **datos)
                if contenido:
                    nueva.guardar_programa(programa.name, contenido)
            except ValueError as exc:
                mostrar_errores(str(exc).split("\n"))
            else:
                registrar_creada("doc", nueva, "nueva")
                st.session_state["_materia_nueva"] = nueva.id
                st.toast(f"Materia creada · código {nueva.codigo_clase}")
                st.rerun()

    nombres_carrera = {int(r.id): r.nombre for r in institucion.carreras(solo_activas=False).itertuples()}
    for materia in materias:
        _tarjeta_materia(materia, institucion, carreras, nombres_carrera)


def _tarjeta_materia(materia: Materia, institucion: Institucion, carreras: list[tuple[int, str]],
                     nombres_carrera: dict[int, str]) -> None:
    with st.container(border=True):
        izquierda, derecha = st.columns([3, 1.2])
        alumnos = materia.alumnos()
        clases = materia.clases()
        en_riesgo = len(_riesgo_materia(materia))
        with izquierda:
            st.markdown(f"#### {escape(materia.nombre)}")
            st.markdown(_chips_materia(materia, nombres_carrera), unsafe_allow_html=True)
            if materia.descripcion:
                st.caption(materia.descripcion)
            kpi_grid([
                ("Alumnos", len(alumnos), "inscriptos", "neutro"),
                ("Clases", len(clases), "dictadas", "neutro"),
                ("En riesgo", en_riesgo, "pueden quedar libres", "rojo" if en_riesgo else "verde",
                 100 * en_riesgo / len(alumnos) if len(alumnos) else 0),
            ])
            b1, b2, b3 = st.columns(3)
            if b1.button("Regenerar código", key=f"regen_{materia.id}", width="stretch", icon=":material/refresh:",
                         help="Invalida el código y el QR anteriores para nuevas inscripciones."):
                materia.regenerar_codigo()
                st.rerun()
            with b2.popover("Editar materia", width="stretch", icon=":material/edit:"):
                _form_edicion(materia, institucion, carreras)
            programa = materia.programa()
            if programa:
                b3.download_button("Programa (PDF)", programa[1], file_name=programa[0], mime="application/pdf",
                                   key=f"prog_{materia.id}", width="stretch", icon=":material/description:")
            else:
                b3.button("Sin programa", key=f"prog_{materia.id}", disabled=True, width="stretch",
                          help="Podés adjuntarlo desde «Editar materia».")
        with derecha:
            contenido = contenido_inscripcion(materia.codigo_clase, materia.firma_inscripcion, materia.payload_inscripcion)
            st.image(generar_qr_png(contenido, box_size=8), caption="QR de inscripción", width="stretch")
            st.markdown(f'<div class="sia-codigo-union"><span>Código para unirse</span>'
                        f'<b>{escape(materia.codigo_clase)}</b></div>', unsafe_allow_html=True)
            st.download_button("Descargar QR", generar_qr_png(contenido, box_size=14),
                               file_name=f"inscripcion_{materia.codigo_clase}.png", mime="image/png",
                               key=f"dl_qr_{materia.id}", width="stretch", icon=":material/download:")
        with st.expander(f"Alumnos inscriptos ({len(alumnos)})"):
            _editor_alumnos(materia, alumnos)


def _form_edicion(materia: Materia, institucion: Institucion, carreras: list[tuple[int, str]]) -> None:
    with st.form(f"edit_{materia.id}"):
        datos, programa = campos_materia(f"edit_{materia.id}", institucion, carreras, materia)
        quitar_programa = materia.tiene_programa() and st.checkbox("Quitar el programa PDF actual")
        archivar = st.checkbox("Archivar materia (deja de mostrarse)")
        enviar = st.form_submit_button("Guardar cambios", type="primary")
    if not enviar:
        return
    if archivar:
        materia.archivar()
        st.rerun()
    contenido, error = validar_programa(programa)
    try:
        if error:
            raise ValueError(error)
        materia.actualizar(**datos)
        if contenido:
            materia.guardar_programa(programa.name, contenido)
        elif quitar_programa:
            materia.borrar_programa()
    except ValueError as exc:
        mostrar_errores(str(exc).split("\n"))
        return
    st.rerun()


def _editor_alumnos(materia: Materia, alumnos: pd.DataFrame) -> None:
    if alumnos.empty:
        st.caption("Todavía no hay inscriptos. Compartí el código o el QR de inscripción.")
        return
    alumnos = alumnos.sort_values("apellido", key=lambda s: s.map(clave_alfabetica))
    opciones = ["en curso", *RESULTADOS]
    with st.form(f"resultados_{materia.id}"):
        st.caption("Resultado final de cada alumno: alimenta el entrenamiento del modelo de IA.")
        elecciones = {}
        for fila in alumnos.itertuples():
            c1, c2 = st.columns([2, 1], vertical_alignment="center")
            c1.markdown(f"**{escape(fila.apellido)}, {escape(fila.nombre)}** · DNI {escape(fila.dni)}")
            actual = fila.resultado if isinstance(fila.resultado, str) else "en curso"
            elecciones[int(fila.id)] = c2.selectbox("Resultado", opciones, index=opciones.index(actual),
                                                    key=f"res_{materia.id}_{fila.id}", label_visibility="collapsed")
        if st.form_submit_button("Guardar resultados"):
            for estudiante_id, resultado in elecciones.items():
                materia.establecer_resultado(estudiante_id, None if resultado == "en curso" else resultado)
            st.success("Resultados guardados.")
    with st.popover("Dar de baja a un alumno"):
        nombres = {int(f.id): f"{f.apellido}, {f.nombre} ({f.dni})" for f in alumnos.itertuples()}
        elegido = st.selectbox("Alumno", list(nombres), format_func=nombres.get, key=f"baja_{materia.id}")
        if st.button("Confirmar baja", key=f"conf_baja_{materia.id}", type="primary"):
            materia.desinscribir(elegido)
            st.rerun()


# ---------------------------------------------------------------- Clase en vivo
def _tab_clase(docente: Docente, materia: Materia) -> None:
    clase = materia.clase_de_hoy()
    if clase is None or not clase["abierta"]:
        st.markdown(f"#### {escape(materia.nombre)}")
        st.markdown(_chips_materia(materia), unsafe_allow_html=True)
        st.caption("Al iniciar la clase podés proyectar el QR y el PIN o abrir «Lector QR» para escanear credenciales.")
        if clase is not None:
            st.info("La clase de hoy está **cerrada**. Si la reabrís, quienes den el presente desde ese momento "
                    "quedan registrados con **llegada tarde**.")
            _boton_pdf(clase["id"], "Descargar PDF de la clase de hoy")
        with st.form(f"abrir_{materia.id}"):
            tema = st.text_input("Tema de la clase (opcional)", value=(clase or {}).get("tema", ""), max_chars=150)
            etiqueta = "Reabrir clase de hoy" if clase else "Iniciar clase de hoy"
            if st.form_submit_button(etiqueta, type="primary"):
                materia.abrir_clase(" ".join(tema.split()))
                st.rerun()
        _historial_clases(materia)
        return

    registro = RegistroAsistencia(clase["id"])
    st.markdown(f"#### Clase en curso · {escape(materia.nombre)} · {pd.to_datetime(clase['fecha']):%d/%m/%Y}"
                + (f" — {escape(clase['tema'])}" if clase["tema"] else ""))
    inst = _institucion()
    if clase.get("reabierta"):
        st.warning("Reabriste la clase: los presentes que se registren ahora quedan como **llegada tarde**.")
    elif materia.hora_inicio:
        st.caption(f"Se registra «tarde» a partir de las {_hora_tarde(materia.hora_inicio, inst.tolerancia_tarde)} "
                   f"(inicio {materia.hora_inicio} + {inst.tolerancia_tarde} min de tolerancia).")
    if url_publica() is None:
        st.caption("La app corre en local: el QR contiene un código SIA firmado que se lee con el escáner de la app. "
                   "Al publicarla, el QR pasa a ser un enlace que funciona con la cámara del celular.")
    col_qr, col_live = st.columns([1.1, 1])
    with col_qr:
        _qr_dinamico(registro.clase_id)
    with col_live:
        _panel_presentes(registro.clase_id, materia.id)
    st.divider()
    _marcado_manual(docente, materia, registro)
    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        _boton_pdf(registro.clase_id, "Descargar PDF para Preceptoría")
    if c2.button("Cerrar clase", type="primary", icon=":material/lock:", width="stretch",
                 help="Deja de aceptar presentes. El PDF lo descargás cuando lo necesites."):
        materia.cerrar_clase(registro.clase_id)
        st.toast("Clase cerrada. El PDF sigue disponible en esta pestaña.")
        st.rerun()


def _hora_tarde(hora_inicio: str, tolerancia: int) -> str:
    h, m = map(int, hora_inicio.split(":"))
    total = h * 60 + m + tolerancia
    return f"{total // 60 % 24:02d}:{total % 60:02d}"


def _boton_pdf(clase_id: int, etiqueta: str, clave: str = "") -> None:
    """El PDF se arma recién al tocar el botón, con la asistencia de ese momento (no se guarda al cerrar)."""
    st.download_button(etiqueta, lambda: pdf_reporte_clase(clase_id), file_name=nombre_reporte_clase(clase_id),
                       mime="application/pdf", key=f"pdf_clase_{clase_id}{clave}", width="stretch",
                       icon=":material/picture_as_pdf:",
                       help="Reporte con la lista de presentes, tardes y ausentes para presentar en Preceptoría.")


VENTANAS_ADELANTADAS = 4  # QR y PIN que se mandan por adelantado al navegador (≈ 40 s)


@st.fragment(run_every=timedelta(seconds=VENTANA_SEGUNDOS * (VENTANAS_ADELANTADAS - 1)))
def _qr_dinamico(clase_id: int) -> None:
    """QR y PIN cambian juntos cada 10 s, con una cuenta regresiva 10, 9, 8… debajo.

    El servidor manda por adelantado los QR y PIN de las próximas ventanas y el navegador los va mostrando según
    la hora (corregida con la del servidor). Así no hay parpadeo: la imagen solo se cambia, no se recarga, y la
    cuenta regresiva queda sincronizada con el cambio real del código."""
    auth.registrar_actividad()  # proyectar el QR cuenta como actividad del docente
    registro = RegistroAsistencia(clase_id)
    instante = time.time()
    primera = int(instante // VENTANA_SEGUNDOS)
    imagenes, pines = [], []
    for n in range(VENTANAS_ADELANTADAS):
        momento = (primera + n) * VENTANA_SEGUNDOS + 0.5
        png = generar_qr_png(contenido_asistencia(registro.generar_token(momento)), box_size=10)
        imagenes.append("data:image/png;base64," + base64.b64encode(png).decode())
        pines.append(registro.generar_pin(momento))
    with st.container(border=True, key="sia_qr_clase"):
        st.markdown("**QR de asistencia para proyectar**")
        st.caption("Quien todavía no tiene cuenta puede crear su acceso al escanearlo.")
        st.html(_HTML_QR.replace("__ID__", f"sia-qr-{clase_id}-{primera}")
                .replace("__DATOS__", json.dumps({"inicio": primera, "ventana": VENTANA_SEGUNDOS,
                                                  "servidor": instante * 1000, "imagenes": imagenes, "pines": pines}))
                .replace("__QR0__", imagenes[0]).replace("__PIN0__", pines[0]),
                unsafe_allow_javascript=True)


_HTML_QR = """
<div id="__ID__" class="sia-qr-vivo">
  <img class="qr" src="__QR0__" alt="QR de asistencia de la clase">
  <div class="cuenta" role="timer" aria-live="off">Cambia en <b class="seg">10</b> s</div>
  <div class="barra"><span></span></div>
  <div class="etiqueta">PIN para quienes no pueden usar la cámara</div>
  <div class="sia-code sia-pin pin">__PIN0__</div>
</div>
<script>
(function () {
  const datos = __DATOS__;
  const raiz = document.getElementById('__ID__');
  if (!raiz) return;
  const desfase = datos.servidor - Date.now();
  const img = raiz.querySelector('.qr'), pin = raiz.querySelector('.pin');
  const seg = raiz.querySelector('.seg'), barra = raiz.querySelector('.barra span'), cuenta = raiz.querySelector('.cuenta');
  let mostrada = 0;
  if (window.__siaQrTimer) clearInterval(window.__siaQrTimer);
  const tic = () => {
    if (!document.body.contains(raiz)) { clearInterval(window.__siaQrTimer); return; }
    const t = (Date.now() + desfase) / 1000;
    const indice = Math.floor(t / datos.ventana) - datos.inicio;
    if (indice < 0 || indice >= datos.imagenes.length) { cuenta.textContent = 'Actualizando el código…'; return; }
    if (indice !== mostrada) { img.src = datos.imagenes[indice]; pin.textContent = datos.pines[indice]; mostrada = indice; }
    const resto = datos.ventana - (t % datos.ventana);
    seg.textContent = Math.max(1, Math.ceil(resto));
    barra.style.width = (100 * resto / datos.ventana).toFixed(1) + '%';
  };
  tic();
  window.__siaQrTimer = setInterval(tic, 200);
})();
</script>
"""


def _filas_presentes(presentes: pd.DataFrame) -> list[dict]:
    return [{"hora": f.hora, "alumno": f.alumno, "estado": ESTADOS.get(f.estado, f.estado),
             "metodo": METODOS.get(f.metodo, f.metodo)} for f in presentes.itertuples()]


@st.fragment(run_every=timedelta(seconds=5))
def _panel_presentes(clase_id: int, materia_id: int) -> None:
    materia = Materia.obtener(materia_id)
    presentes = RegistroAsistencia(clase_id).presentes()
    inscriptos = len(materia.alumnos()) if materia else 0
    pct = 100 * len(presentes) / inscriptos if inscriptos else 0
    kpi_grid([
        ("Presentes", f"{len(presentes)}/{inscriptos}", "registrados hoy", "neutro", pct),
        ("Asistencia de hoy", f"{pct:.0f}%", "en tiempo real", tono_porcentaje(pct, materia.umbral if materia else 75)),
    ])
    tabla_html(_filas_presentes(presentes), {"hora": "Hora", "alumno": "Alumno/a", "estado": "Estado", "metodo": "Registro"},
               vacio="Esperando los primeros registros…")


def _marcado_manual(docente: Docente, materia: Materia, registro: RegistroAsistencia) -> None:
    st.markdown("##### Registro manual")
    alumnos = materia.alumnos()
    presentes = registro.presentes()
    if alumnos.empty:
        st.caption("No hay alumnos inscriptos.")
        return
    st.caption("Para quien no pudo escanear el QR ni usar el PIN.")
    ids_presentes = set(presentes["id"].tolist())
    opciones = {int(f.id): f"{f.apellido}, {f.nombre} ({f.dni})" for f in alumnos.itertuples()}
    pendientes = [i for i in opciones if i not in ids_presentes]
    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
    elegidos = c1.multiselect("Alumnos sin registro", pendientes, format_func=opciones.get,
                              key=f"manual_{registro.clase_id}", placeholder="Elegí uno o más alumnos")
    estado = c2.selectbox("Estado", ["presente", "tarde", "justificado"], key=f"estado_{registro.clase_id}",
                          format_func=lambda e: ESTADOS[e])
    if c3.button("Registrar", type="primary", width="stretch", key=f"btn_manual_{registro.clase_id}"):
        if not elegidos:
            st.error("Elegí al menos un alumno para registrar.")
        else:
            for estudiante_id in elegidos:
                registro.marcar(estudiante_id, "manual", docente.id, estado=estado, docente_id=docente.id)
            st.rerun()
    if ids_presentes:
        with st.popover("Corregir o anular un registro"):
            elegido = st.selectbox("Alumno", sorted(ids_presentes), format_func=lambda i: opciones.get(i, str(i)),
                                   key=f"corr_{registro.clase_id}")
            nuevo = st.selectbox("Nuevo estado", ["presente", "tarde", "justificado", "ausente"],
                                 format_func=lambda e: "Anular (ausente)" if e == "ausente" else ESTADOS[e],
                                 key=f"corr_estado_{registro.clase_id}")
            if st.button("Aplicar", key=f"corr_btn_{registro.clase_id}"):
                if nuevo == "ausente":
                    registro.anular(elegido)
                else:
                    registro.actualizar_estado(elegido, nuevo)
                st.rerun()


def _historial_clases(materia: Materia) -> None:
    clases = materia.clases()
    if clases.empty:
        return
    st.markdown("##### Clases anteriores")
    with st.container():
        graficos.clase_a_clase(graficos.presencia_por_clase(Materia.registros_df([materia.id])),
                               "Presencia clase a clase", materia.umbral)
        st.caption("Cada punto es una clase: el porcentaje de alumnos inscriptos que estuvo presente "
                   "(incluye tarde y justificado).")
    with st.container():
        tabla_html(
            [{"fecha": pd.to_datetime(f.fecha).strftime("%d/%m/%Y"), "tema": f.tema or None, "presentes": f.presentes,
              "estado": "Abierta" if f.abierta else "Cerrada"} for f in clases.itertuples()],
            {"fecha": "Fecha", "tema": "Tema", "presentes": "Presentes", "estado": "Estado"},
            clave=f"doc_clases_{materia.id}",
        )
    cerradas = clases[clases["abierta"] == 0]
    if not cerradas.empty:
        opciones = {int(f.id): pd.to_datetime(f.fecha).strftime("%d/%m/%Y") + (f" · {f.tema}" if f.tema else "")
                    for f in cerradas.itertuples()}
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        elegida = c1.selectbox("PDF de asistencia de una clase anterior", list(opciones), format_func=opciones.get,
                               key=f"reporte_hist_{materia.id}")
        with c2:
            _boton_pdf(elegida, "Descargar PDF", clave="_hist")


# ---------------------------------------------------------------- Lector QR
def _mostrar_resultado(resultado: ResultadoMarcado) -> None:
    if resultado.estado == "registrado":
        st.success(resultado.mensaje)
    elif resultado.estado == "duplicado":
        st.info(resultado.mensaje)
    else:
        st.error(resultado.mensaje)


def _tab_lector(docente: Docente, materia: Materia) -> None:
    clase = materia.clase_de_hoy()
    if clase is None or not clase["abierta"]:
        st.warning("Primero iniciá la clase de hoy en **Clase en vivo**.")
        return
    registro = RegistroAsistencia(clase["id"])
    clave_resultados = f"lector_resultados_{clase['id']}"
    st.markdown(f"#### Escanear credenciales · {escape(materia.nombre)}")
    st.caption("Escaneá el QR de la credencial de cada alumno. El QR para proyectar está en «Clase en vivo».")
    col_cam, col_res = st.columns([1.2, 1])
    with col_cam:
        modo = st.radio("Cómo registrar", ["Cámara", "Manual"], horizontal=True,
                        key=f"modo_lector_{clase['id']}", label_visibility="collapsed")
        nuevos: list[ResultadoMarcado] = []
        if modo == "Cámara":
            aviso_camara(AVISO_CAMARA)
            texto = escaner_qr(f"docente_{clase['id']}", perfil="docente")
            if texto:
                nuevos.append(registro.procesar_credencial(interpretar_codigo(texto), docente.id))
        else:
            with st.form(f"form_manual_{clase['id']}", clear_on_submit=True):
                entrada = st.text_input("DNI del alumno", max_chars=200, placeholder="Sin puntos, ej. 40111222",
                                        help="También podés pegar el código de su credencial.")
                if st.form_submit_button("Registrar", type="primary"):
                    entrada = entrada.strip()
                    if not entrada:
                        nuevos = [ResultadoMarcado(False, "error", "Escribí el DNI del alumno.")]
                    elif "SIA:STUDENT:" in interpretar_codigo(entrada).upper():
                        nuevos = [registro.procesar_credencial(interpretar_codigo(entrada), docente.id)]
                    elif not entrada.replace(".", "").isdigit():
                        nuevos = [ResultadoMarcado(False, "error", "El DNI debe contener solo números.")]
                    else:
                        nuevos = [registro.marcar_por_dni(entrada, docente.id)]
        if nuevos:
            st.session_state[clave_resultados] = (nuevos + st.session_state.get(clave_resultados, []))[:5]
        for resultado in st.session_state.get(clave_resultados, []):
            _mostrar_resultado(resultado)
    with col_res:
        presentes = registro.presentes()
        kpi_grid([("Presentes registrados", len(presentes), materia.nombre, "neutro")])
        tabla_html(_filas_presentes(presentes)[:15], {"hora": "Hora", "alumno": "Alumno/a", "metodo": "Registro"},
                   vacio="Todavía no hay registros.")


# ---------------------------------------------------------------- Historial y estadísticas
def _exportar_asistencia(materias: list[Materia], activa: Materia | None) -> None:
    if not materias:
        return
    with st.expander("Exportar planilla de asistencia", key="doc_abrir_planilla", on_change="rerun") as panel:
        if not panel.open:
            return
        nombres = {m.id: f"{m.nombre} · {m.curso_comision}".rstrip(" ·") for m in materias}
        opciones = [None, *nombres]
        materia_id = st.selectbox("Materia para exportar", opciones, index=opciones.index(activa.id) if activa else 0,
                                  format_func=lambda i: nombres.get(i, "Todas las materias"))
        seleccion = [m for m in materias if materia_id is None or m.id == materia_id]
        fechas = sorted({fecha for materia in seleccion for fecha in materia.clases()["fecha"]})
        if not fechas:
            st.caption("Todavía no hay clases registradas para exportar.")
            return
        c1, c2 = st.columns(2)
        anios = sorted({int(fecha[:4]) for fecha in fechas}, reverse=True)
        anio = c1.selectbox("Ciclo lectivo", anios)
        periodo = c2.radio("Período de la planilla", ["Por día", "Por mes", "Ciclo lectivo completo"], horizontal=True)
        prefijo = str(anio)
        if periodo == "Por día":
            dias = [fecha for fecha in reversed(fechas) if fecha.startswith(prefijo)]
            prefijo = st.selectbox("Fecha de clase", dias, format_func=lambda f: pd.Timestamp(f).strftime("%d/%m/%Y"))
        elif periodo == "Por mes":
            meses = sorted({int(fecha[5:7]) for fecha in fechas if fecha.startswith(prefijo)})
            mes = st.selectbox("Mes", list(reversed(meses)), format_func=lambda n: MESES[n - 1])
            prefijo = f"{anio}-{mes:02d}"
        fechas = [fecha for fecha in fechas if fecha.startswith(prefijo)]
        intervalo = (date.fromisoformat(fechas[0]), date.fromisoformat(fechas[-1]))
        df = Materia.registros_df([m.id for m in seleccion], periodo=intervalo)
        planilla = planilla_asistencia(df, fechas, nombres)
        st.caption("Una columna por fecha de clase. P = presente, A = ausente, T = tardanza, J = justificada.")
        nombre = f"asistencia_{materia_id or 'todas'}_{prefijo}"
        exportaciones(nombre, {"Asistencia": planilla}, "doc_planilla", incluir_csv=False)


def _tab_historial(materia: Materia, materias: list[Materia]) -> None:
    alcances = ["Elegir materia", "Todas las materias"]
    alcance = st.radio("Qué materias analizar", alcances, horizontal=True, key="alcance_historial")
    if alcance == alcances[0]:
        por_id = {m.id: m for m in materias}
        elegidas = st.multiselect("Materias", list(por_id), default=[materia.id], key="historial_materias",
                                  format_func=lambda i: f"{por_id[i].nombre} · {por_id[i].curso_comision}".rstrip(" ·"),
                                  placeholder="Elegí una o más materias")
        seleccion = [por_id[i] for i in elegidas]
        if not seleccion:
            st.info("Elegí al menos una materia para ver el historial.")
            return
        materia = seleccion[0] if len(seleccion) == 1 else materia
    else:
        seleccion = materias
    ids = [m.id for m in seleccion]
    multi = len(seleccion) > 1
    df = Materia.registros_df(ids)
    if df.empty:
        st.info("Todavía no hay clases con alumnos inscriptos para analizar.")
        return
    por_id = {m.id: m for m in seleccion}
    resultados: dict[str, str] = {}
    for m in seleccion:
        resultados.update(m.resultados())
    predictor, info, prediccion = _ejecutar_ia(df, resultados, ids, materia.umbral)
    prediccion = prediccion.assign(condicion=[por_id[int(c.split("-")[0])].condicion(p)
                                              for c, p in zip(prediccion["clave"], prediccion["pct_asistencia"], strict=True)])

    promedio = df["presente"].mean() * 100
    condicion = prediccion["condicion"].value_counts()
    kpi_grid([
        ("Asistencia promedio", f"{promedio:.1f}%", f"{df['clase_id'].nunique()} clases dictadas",
         tono_porcentaje(promedio, materia.umbral)),
        ("Promocionan", int(condicion.get("Promociona", 0)), f"≥ {materia.umbral_promocion:.0f}% de asistencia", "verde",
         100 * condicion.get("Promociona", 0) / max(1, len(prediccion))),
        ("Regulares", int(condicion.get("Regular", 0)), f"≥ {materia.umbral:.0f}%", "neutro",
         100 * condicion.get("Regular", 0) / max(1, len(prediccion))),
        ("Libres", int(condicion.get("Libre", 0)), "debajo del umbral", "rojo" if condicion.get("Libre", 0) else "neutro",
         100 * condicion.get("Libre", 0) / max(1, len(prediccion))),
    ])

    if not multi:
        st.markdown(f"#### Historial de asistencia · {escape(materia.nombre)}")
        leyenda_historial()
        grupos = []
        for _clave, sub in sorted(df.groupby("clave"), key=lambda par: clave_alfabetica(par[1]["alumno"].iloc[0])):
            sub = sub.sort_values("fecha")
            pct = 100 * sub["presente"].mean()
            grupos.append((sub["alumno"].iloc[0], f"{materia.condicion(pct)} · {int(sub['presente'].sum())}/{len(sub)} clases",
                           pct, tono_porcentaje(pct, materia.umbral),
                           list(zip(sub["fecha"], sub["estado"], strict=True))))
        grilla_historial(grupos)

    st.markdown("#### Alerta de riesgo")
    _seccion_ia(predictor, info, prediccion)

    st.markdown("#### Estadísticas")
    df = df.copy()
    df["fecha_dt"] = pd.to_datetime(df["fecha"])
    df["semana"] = df["fecha_dt"].dt.to_period("W-SUN").dt.start_time
    etiqueta = "alumno" if not multi else "alumno_materia"
    df["alumno_materia"] = df["alumno"] + " · " + df["materia"]
    ranking = prediccion.assign(alumno_materia=prediccion["alumno"] + " · " + prediccion["materia"])
    c1, c2 = st.columns([1.5, 1])
    with c1:
        semanal = (df.groupby(["semana", "materia"] if multi else ["semana"])["presente"].mean().mul(100)
                   .reset_index(name="asistencia"))
        graficos.tendencia(semanal, "semana", "asistencia", "materia" if multi else None, materia.umbral,
                           "Evolución semanal de la asistencia")
    with c2:
        graficos.estados_por_periodo(df, "Estados por semana", unidad="registros")
    c3, c4 = st.columns(2)
    with c3:
        graficos.histograma(ranking["pct_asistencia"], materia.umbral, materia.umbral_promocion,
                            "Reparto de la asistencia")
    with c4:
        conteos = df.groupby("clave")["estado"]
        ranking = ranking.assign(
            faltas=ranking["clave"].map(conteos.apply(lambda e: int((e == "ausente").sum()))).fillna(0),
            tardanzas=ranking["clave"].map(conteos.apply(lambda e: int((e == "tarde").sum()))).fillna(0),
            Riesgo=ranking["nivel"].map(graficos.NOMBRE_NIVEL))
        graficos.dispersion(
            ranking, "pct_asistencia", "faltas", nombre=etiqueta, color="Riesgo",
            colores={graficos.NOMBRE_NIVEL[k]: v for k, v in COLORES_NIVEL.items()},
            orden=[graficos.NOMBRE_NIVEL[n] for n in graficos.ORDEN_NIVEL],
            titulo="Asistencia y faltas por alumno", etiqueta_x="Asistencia", etiqueta_y="Faltas",
            umbral_x=materia.umbral,
            ayuda="Cada punto es un alumno. Arriba a la izquierda están quienes más faltan y necesitan seguimiento.")
    df["dia"] = df["fecha_dt"].dt.dayofweek
    por_dia = df.groupby("dia")["presente"].mean().mul(100).reindex(range(7)).dropna().reset_index()
    por_dia["dia"] = por_dia["dia"].map(lambda d: DIAS[int(d)])
    if multi:
        c5, c6 = st.columns(2)
        with c5:
            fin = df["fecha_dt"].max()
            recientes = df[df["fecha_dt"] > fin - pd.Timedelta(days=28)]
            previas = df[(df["fecha_dt"] <= fin - pd.Timedelta(days=28)) & (df["fecha_dt"] > fin - pd.Timedelta(days=56))]
            comparacion = (recientes.groupby("materia")["presente"].mean().mul(100).rename("actual").to_frame()
                           .join(previas.groupby("materia")["presente"].mean().mul(100).rename("anterior"))
                           .reset_index())
            graficos.comparativa_periodos(comparacion, "materia", "actual", "anterior",
                                          "Cambio en las últimas 4 semanas",
                                          nombre_actual="Últimas 4 semanas", nombre_anterior="4 semanas anteriores",
                                          umbral=materia.umbral)
        destino = c6
    else:
        destino = st.columns(2)[0]
    with destino:
        graficos.barras(por_dia, "dia", "presente", "Asistencia por día de la semana", umbral=materia.umbral)
    graficos.mapa_asistencia(df, etiqueta, "Asistencia por clase")
    graficos.ranking_riesgo(ranking, etiqueta, materia.umbral, "Asistencia por alumno y nivel de riesgo")

    st.markdown("#### Exportar reportes")
    st.caption("El Excel incluye el historial completo (una columna por clase), la condición y el riesgo de cada alumno.")
    registros = df.drop(columns=["fecha_dt", "semana", "dia", "clave", "alumno_materia"])
    matriz = (df.assign(estado=df["estado"].str.capitalize())
                .pivot_table(index=["materia", "alumno", "dni"], columns="fecha", values="estado", aggfunc="first")
                .reset_index())
    riesgo = prediccion[["nivel", "condicion", "alumno", "dni", "materia", "pct_asistencia", "prob_riesgo", "motivos"]].copy()
    riesgo["pct_asistencia"] = riesgo["pct_asistencia"].round(1)
    riesgo["prob_riesgo"] = (riesgo["prob_riesgo"] * 100).round(0)
    nombre = "historial_" + (materia.codigo_clase if not multi else "todas_mis_materias")
    exportaciones(nombre, {"Registros": registros, "Historial": matriz, "Condición y riesgo": riesgo},
                  f"export_{nombre}", incluir_csv=False)


def _ejecutar_ia(df: pd.DataFrame, resultados: dict, ids: list[int], umbral: float):
    usar_ia = opcion("prediccion_ia")
    huella = (tuple(ids), umbral, usar_ia, tuple(sorted(resultados.items())),
              int(pd.util.hash_pandas_object(df[["clave", "fecha", "presente"]], index=False).sum()))
    cache = st.session_state.get("ia_cache")
    if cache is None or cache["huella"] != huella:
        predictor = PredictorRiesgoIA(umbral=umbral)
        if usar_ia:
            with st.spinner("Entrenando el modelo…"):
                info = predictor.entrenar(df, resultados)
        else:
            info = {"modo": "heuristico", "motivo": "La predicción con IA está desactivada por la administración. "
                                                    "El riesgo se calcula con reglas de asistencia."}
        cache = {"huella": huella, "predictor": predictor, "info": info, "prediccion": predictor.predecir(df)}
        st.session_state["ia_cache"] = cache
    return cache["predictor"], cache["info"], cache["prediccion"]


def _seccion_ia(predictor: PredictorRiesgoIA, info: dict, prediccion: pd.DataFrame) -> None:
    if info["modo"] == "random_forest":
        auc = (f" Precisión estimada (AUC, validación cruzada por alumno): **{info['auc_cv']:.2f}**." if "auc_cv" in info else "")
        st.caption(f"Predicción con IA (Random Forest) entrenada con {info['muestras']} registros de "
                   f"{info['alumnos']} trayectorias, {info['etiquetas_docente']} con resultado final cargado.{auc}")
    else:
        st.caption(f"Análisis por reglas de asistencia — {info.get('motivo', '')}")
    altos = prediccion[prediccion["nivel"] == "ALTO"]
    col_alertas, col_imp = st.columns([1.4, 1])
    with col_alertas:
        if altos.empty:
            st.markdown("No hay alumnos en riesgo alto.")
        for fila in altos.head(8).itertuples():
            alerta(f"{fila.alumno} · {fila.materia}", f"Riesgo {fila.prob_riesgo:.0%} — {fila.motivos}", COLORES_NIVEL["ALTO"])
        if len(altos) > 8:
            st.caption(f"…y {len(altos) - 8} alumnos más en riesgo alto (ver tabla).")
    with col_imp:
        graficos.importancias(predictor.importancias())
    nivel = {"ALTO": "Alto", "MEDIO": "Medio", "BAJO": "Bajo"}
    tono = {"ALTO": "rojo", "MEDIO": "ambar", "BAJO": "verde"}
    tabla_html(
        [{"nivel": estado_html(nivel[f.nivel], COLORES_NIVEL[f.nivel]), "alumno": f.alumno, "materia": f.materia,
          "condicion": estado_html(f.condicion, COLORES_CONDICION[f.condicion]),
          "asistencia": mini_barra(f.pct_asistencia, tono[f.nivel]), "riesgo": f"{f.prob_riesgo:.0%}",
          "consecutivas": f.max_consecutivas, "motivos": f.motivos} for f in prediccion.itertuples()],
        {"nivel": "Riesgo", "alumno": "Alumno/a", "materia": "Materia", "condicion": "Condición",
         "asistencia": "Asistencia", "riesgo": "Prob.", "consecutivas": ETIQUETAS_FEATURES["max_consecutivas"],
         "motivos": "Motivos"},
    )
