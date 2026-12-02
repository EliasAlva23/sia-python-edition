"""Pestaña «Actividad»: estado del correo, de Google Drive y del respaldo, más el registro de todo lo que hizo
el sistema (ingresos, altas, correos enviados o simulados, envíos a Drive, respaldos).

En la institución de demostración permite mostrar cada acción aunque no estén configurados el correo ni Drive:
los correos quedan «simulados» con su texto completo (bandeja de salida).
"""
from __future__ import annotations

from datetime import datetime
from html import escape

import streamlit as st

from core import correo, respaldo
from core.database import usa_postgres
from core.drive import drive_configurado
from models import actividad
from models.persona import Persona

_ICONOS_ESTADO = {"ok": "✅", "simulado": "🧪", "error": "⚠️"}


def _fecha(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return iso or ""


def _estado_datos() -> tuple[str, str, str, str]:
    if usa_postgres():
        return ("Base de datos", "PostgreSQL", "Base externa permanente: los reinicios de la nube no borran nada.",
                "verde")
    ultimo = respaldo.ESTADO.get("ultimo_respaldo")
    if respaldo.activo():
        return ("Respaldo de datos", "Activo",
                f"Último: {datetime.fromtimestamp(ultimo):%d/%m %H:%M}." if ultimo else "Se sube solo cuando hay cambios.",
                "verde")
    return ("Respaldo de datos", "Inactivo", "Sin Drive ni PostgreSQL, un reinicio de la nube borra los datos nuevos.",
            "rojo")


def _estado_servicios(es_admin: bool) -> None:
    servicios = [
        ("Correo", "Envío real" if correo.correo_configurado() else "Modo demostración",
         "SMTP configurado." if correo.correo_configurado() else "Los correos quedan en la bandeja de salida, abajo.",
         "verde" if correo.correo_configurado() else "ambar"),
        ("Google Drive", "Conectado" if drive_configurado() else "Sin conectar",
         "Reportes y respaldo en la carpeta institucional." if drive_configurado()
         else "En la demo los envíos se simulan y quedan registrados.",
         "verde" if drive_configurado() else "ambar"),
        _estado_datos(),
    ]
    st.markdown('<div class="sia-servicios">' + "".join(
        f'<div class="sia-servicio {tono}"><b>{escape(nombre)}</b><strong>{escape(valor)}</strong>'
        f'<span>{escape(detalle)}</span></div>' for nombre, valor, detalle, tono in servicios) + "</div>",
        unsafe_allow_html=True)
    if respaldo.ESTADO.get("restaurado") and es_admin:
        st.caption(respaldo.ESTADO["restaurado"])
    if respaldo.ESTADO.get("ultimo_error") and es_admin:
        st.warning(f"Último problema con el respaldo: {respaldo.ESTADO['ultimo_error']}")
    if not (correo.correo_configurado() and drive_configurado() and usa_postgres()):
        with st.expander("¿Cómo se activan el correo real y Google Drive?", icon=":material/help:"):
            st.markdown(
                "Quien administra la app carga estos datos en **Streamlit Cloud → la app → Settings → Secrets** "
                "(el detalle está en `.streamlit/secrets.toml.example`):\n\n"
                "- **Correo (Gmail):** `SIA_SMTP_HOST = \"smtp.gmail.com\"`, `SIA_SMTP_PORT = \"587\"`, "
                "`SIA_SMTP_USER` (la cuenta) y `SIA_SMTP_PASSWORD` (una *contraseña de aplicación* de Google, no la "
                "contraseña normal).\n"
                "- **Google Drive:** `SIA_DRIVE_FOLDER_ID` y las credenciales (`SIA_DRIVE_CLIENT_ID`, "
                "`SIA_DRIVE_CLIENT_SECRET`, `SIA_DRIVE_REFRESH_TOKEN`, que se obtienen una vez con "
                "`python scripts/drive_autorizar.py`).\n"
                "- **Datos permanentes:** `SIA_DATABASE_URL` con la cadena de conexión de PostgreSQL (por ejemplo, "
                "Supabase). Sin ella, la base es un archivo que la nube borra al reiniciar la app; con Drive conectado "
                "se activa un **respaldo automático** de ese archivo como alternativa.")


def _acciones(persona: Persona, institucion_id: int | None, es_admin: bool) -> None:
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Enviarme un correo de prueba", key=f"act_prueba_{institucion_id}", icon=":material/mail:",
                     width="stretch", help=f"Se envía a {persona.email or 'tu correo'}."):
            resultado = correo.enviar(
                persona.email, "Correo de prueba de SIA",
                f"Hola, {persona.nombre}:\n\nEste es un correo de prueba de SIA · Sistema de Asistencia Inteligente. "
                "Si lo recibiste, el envío de correos está funcionando.\n\nSaludos.",
                institucion_id=institucion_id, usuario_id=persona.id)
            (st.success if resultado.ok and not resultado.simulado else st.info if resultado.ok else st.error)(
                resultado.mensaje)
    with c2:
        if es_admin and not usa_postgres() and st.button("Respaldar los datos ahora", key="act_respaldo", icon=":material/cloud_upload:",
                                  width="stretch", disabled=not respaldo.activo(),
                                  help="Sube ya mismo una copia de la base a Google Drive."):
            ok, mensaje = respaldo.respaldar_ahora()
            actividad.registrar("respaldo", "Respaldo manual de la base", mensaje, "ok" if ok else "error",
                                usuario_id=persona.id)
            (st.success if ok else st.error)(mensaje)


def render_actividad(persona: Persona, institucion_id: int | None, clave: str, es_admin: bool = False) -> None:
    """institucion_id=None muestra toda la plataforma (solo Administración general)."""
    st.markdown("#### Correo, Google Drive y respaldo")
    _estado_servicios(es_admin)
    _acciones(persona, institucion_id, es_admin)
    st.markdown("#### Registro de actividad")
    st.caption("Todo lo que hizo el sistema, del más reciente al más antiguo. «Simulado» significa que el servicio "
               "todavía no está conectado: la acción quedó registrada con su contenido completo.")
    f1, f2 = st.columns([2, 1])
    tipos = f1.pills("Tipo", list(actividad.TIPOS), selection_mode="multi", format_func=actividad.TIPOS.get,
                     key=f"{clave}_act_tipos", help="Sin selección se muestran todos.")
    cantidad = f2.selectbox("Mostrar", [50, 100, 300], key=f"{clave}_act_limite",
                            format_func=lambda n: f"Últimos {n}")
    df = actividad.listar(institucion_id, tipos or None, cantidad)
    if df.empty:
        st.info("Todavía no hay actividad registrada con esos filtros.")
        return
    tabla = df.assign(
        Fecha=df["creado_en"].map(_fecha), Tipo=df["tipo"].map(lambda t: actividad.TIPOS.get(t, t)),
        Resultado=df["estado"].map(lambda e: f"{_ICONOS_ESTADO.get(e, '')} {actividad.ESTADOS.get(e, e)}"),
        Detalle=df["titulo"], Persona=df["persona"], Institución=df["institucion"])
    columnas = ["Fecha", "Tipo", "Detalle", "Resultado", "Persona"] + (["Institución"] if institucion_id is None else [])
    st.dataframe(tabla[columnas], hide_index=True, width="stretch", height=min(420, 38 + 35 * len(tabla)))
    correos = df[df["tipo"] == "correo"].head(10)
    if not correos.empty:
        st.markdown("##### Bandeja de salida (últimos correos)")
        for fila in correos.itertuples():
            with st.expander(f"{_ICONOS_ESTADO.get(fila.estado, '')} {_fecha(fila.creado_en)} · {fila.titulo}"):
                st.markdown(f'<pre class="sia-correo">{escape(fila.detalle)}</pre>', unsafe_allow_html=True)
