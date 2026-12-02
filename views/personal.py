"""Altas del personal y credenciales temporales (compartido por Preceptoría, Dirección y Administración general).

Al dar de alta a alguien sin cuenta, el sistema genera:
  * Usuario: su DNI.
  * Clave temporal: su propio DNI; al ingresar, el sistema obliga a cambiarla por una contraseña segura.
  * QR de invitación: un solo uso, vence a las 72 h. Escaneado con el celular abre directo «Creá tu contraseña».
"""
from __future__ import annotations

from html import escape

import streamlit as st

from core import correo
from core import validaciones as val
from core.reportes import clave_alfabetica
from models import actividad, cuentas
from models.institucion import NOMBRES_ROL, Institucion
from models.persona import Persona, RepositorioPersonas
from utils.qr import contenido_invitacion, generar_qr_png, url_app
from views.styles import aviso, mostrar_errores

_CLAVE_CREDENCIAL = "_credencial_{}"


def filtrar_personas(personas, busqueda: str):
    termino = clave_alfabetica(busqueda.strip())
    if not termino:
        return personas
    return personas[personas["dni"].str.contains(termino, regex=False)
                    | personas["apellido"].map(clave_alfabetica).str.contains(termino, regex=False)]


def opciones_personas(personas) -> dict[int, str]:
    return {int(f.id): f"{f.apellido}, {f.nombre} · DNI {f.dni}" for f in personas.itertuples()}


def guardar_credencial(clave: str, persona: Persona, rol: str, temporal: str | None, token: str | None,
                       institucion: Institucion | None, motivo: str = "alta") -> None:
    """Deja la credencial visible hasta que quien la entrega confirme que ya la pasó (sobrevive a otros clics)."""
    st.session_state[_CLAVE_CREDENCIAL.format(clave)] = {
        "nombre": persona.nombre_completo, "dni": persona.dni, "rol": rol, "temporal": temporal, "token": token,
        "institucion": institucion.nombre_corto if institucion else "", "motivo": motivo,
        "email": persona.email, "persona_id": persona.id, "institucion_id": institucion.id if institucion else None,
        "slug": institucion.slug if institucion else "", "nombre_pila": persona.nombre,
    }
    titulo = "Restablecimiento de acceso" if motivo == "restablecer" else "Alta de cuenta"
    actividad.registrar("alta", f"{titulo}: {persona.nombre_completo} ({NOMBRES_ROL.get(rol, rol)})",
                        f"Usuario: DNI {persona.dni}. Clave temporal: su DNI (cambio obligatorio en el primer ingreso)."
                        + (" Se generó un QR de invitación de un solo uso." if token else ""),
                        institucion_id=institucion.id if institucion else None, usuario_id=persona.id)


def _texto_correo_acceso(datos: dict, enlace: str | None) -> tuple[str, str]:
    asunto = f"Tu acceso a SIA · {datos['institucion']}" if datos["institucion"] else "Tu acceso a SIA"
    entrada = enlace or (f"{url_app()}/?i={datos['slug']}" if datos.get("slug") else url_app())
    texto = (
        f"Hola, {datos.get('nombre_pila') or datos['nombre']}:\n\n"
        f"{'Se restableció' if datos['motivo'] == 'restablecer' else 'Se creó'} tu acceso a SIA · Sistema de Asistencia "
        f"Inteligente{' de ' + datos['institucion'] if datos['institucion'] else ''} con el rol "
        f"{NOMBRES_ROL.get(datos['rol'], datos['rol'])}.\n\n"
        f"Usuario: {datos['dni']} (tu DNI)\n"
        "Contraseña inicial: tu DNI\n\n"
        f"Entrá desde este enlace: {entrada}\n"
        + (f"(El enlace es personal, de un solo uso y vence en {cuentas.HORAS_INVITACION} horas.)\n" if enlace else "")
        + "\nEn el primer ingreso el sistema te pide crear una contraseña propia y segura.\n\n"
        "Si no esperabas este correo, avisá a Preceptoría de tu institución.\n"
    )
    return asunto, texto


def tarjeta_credencial(clave: str) -> None:
    """Muestra usuario, clave temporal y QR de invitación de la última alta o restablecimiento."""
    datos = st.session_state.get(_CLAVE_CREDENCIAL.format(clave))
    if not datos:
        return
    enlace = contenido_invitacion(datos["token"]) if datos["token"] else None
    with st.container(border=True, key=f"sia_credencial_{clave}"):
        titulo = "Acceso restablecido" if datos["motivo"] == "restablecer" else "Acceso creado"
        st.markdown(f"#### {titulo}: {escape(datos['nombre'])}")
        st.caption(f"{NOMBRES_ROL.get(datos['rol'], datos['rol'])} · {datos['institucion']}. Entregá el QR o el "
                   "enlace en persona o por un medio privado: lo lleva directo a su institución.")
        texto, qr = st.columns([1.3, 1], vertical_alignment="center")
        with texto:
            aviso(f"<b>Usuario:</b> {escape(datos['dni'])} (su DNI)<br>"
                  f"<b>Clave temporal:</b> <span class='sia-code'>{escape(datos['temporal'] or '—')}</span> "
                  "(también su DNI)<br>"
                  "En el primer ingreso el sistema le pide crear una contraseña segura antes de entrar a su panel.")
            if enlace:
                st.caption(f"QR de invitación: un solo uso, vence en {cuentas.HORAS_INVITACION} horas. "
                           "Al escanearlo con el celular entra directo a crear su contraseña.")
                st.caption("Enlace de invitación (tocá el ícono de copiar para mandarlo por WhatsApp o email):")
                st.code(enlace, language=None, wrap_lines=True)
        if enlace:
            with qr:
                png = generar_qr_png(enlace, box_size=9, color="#142033")
                st.image(png, caption="QR de invitación", width=220)
                st.download_button("Descargar QR", png,
                                   file_name=f"invitacion_{datos['dni']}.png", mime="image/png",
                                   key=f"dl_inv_{clave}", icon=":material/download:", width="stretch")
        destino = datos.get("email") or ""
        if st.button(f"Enviar el acceso por correo a {destino}" if destino else "Enviar el acceso por correo",
                     key=f"correo_cred_{clave}", icon=":material/forward_to_inbox:", disabled=not destino,
                     help=None if destino else "La persona no tiene un correo cargado."):
            asunto, texto = _texto_correo_acceso(datos, enlace)
            resultado = correo.enviar(destino, asunto, texto, institucion_id=datos.get("institucion_id"),
                                      usuario_id=datos.get("persona_id"))
            (st.success if resultado.ok and not resultado.simulado else st.info if resultado.ok else st.error)(
                resultado.mensaje)
        if st.button("Listo, ya lo entregué", key=f"cerrar_cred_{clave}", icon=":material/check:"):
            st.session_state.pop(_CLAVE_CREDENCIAL.format(clave), None)
            st.rerun()


def form_alta(institucion: Institucion, roles: tuple[str, ...], clave: str, creado_por: int | None,
              titulo: str = "Dar de alta", boton: str = "Dar de alta y generar invitación") -> None:
    """Alta con DNI. Si la persona ya tiene cuenta (por ejemplo, en otra institución) solo se le asigna el rol."""
    with st.form(f"form_alta_{clave}"):
        st.markdown(f"##### {escape(titulo)}")
        st.caption("Si la persona ya tiene cuenta alcanza con el DNI. Si no, completá sus datos: el sistema crea "
                   "su usuario y su clave temporal (ambos son su DNI) y un QR de invitación.")
        f1 = st.columns(2)
        dni = f1[0].text_input("DNI *", max_chars=10, help="Solo números, sin puntos.")
        if len(roles) > 1:
            rol = f1[1].selectbox("Rol que va a cumplir *", roles, format_func=NOMBRES_ROL.get)
        else:
            rol = roles[0]
            f1[1].text_input("Rol (fijo)", value=NOMBRES_ROL[rol], disabled=True,
                             help="Desde acá solo se dan de alta personas con este rol.")
        f2 = st.columns(2)
        nombre = f2[0].text_input("Nombre")
        apellido = f2[1].text_input("Apellido")
        email = st.text_input("Correo electrónico", placeholder="nombre@correo.com")
        enviar = st.form_submit_button(boton, type="primary", width="stretch")
    if not enviar:
        return
    errores = val.requeridos({"DNI": dni})
    if not errores and (e := val.error_dni(dni)):
        errores.append(e)
    if errores:
        mostrar_errores(errores)
        return
    if RepositorioPersonas.por_dni(dni) is None:
        errores = val.requeridos({"Nombre": nombre, "Apellido": apellido, "Correo electrónico": email})
        errores += [e for e in (val.error_nombre(nombre, "Nombre"), val.error_nombre(apellido, "Apellido"),
                                val.error_email(email)) if e]
        if errores:
            mostrar_errores(["No hay una cuenta con ese DNI: completá nombre, apellido y email.", *errores])
            return
    try:
        alta = cuentas.crear_o_asignar(institucion.id, rol, dni, val.limpiar(nombre), val.limpiar(apellido),
                                       email.strip(), creado_por=creado_por)
    except ValueError as exc:
        mostrar_errores([str(exc)])
        return
    if alta.clave_temporal:
        guardar_credencial(clave, alta.persona, rol, alta.clave_temporal, alta.invitacion, institucion)
        st.rerun()
    elif alta.rol_nuevo:
        st.success(f"{alta.persona.nombre_completo} ya tenía cuenta: ahora también es {NOMBRES_ROL[rol]} en "
                   f"{institucion.nombre_corto}. Ingresa con su DNI y su contraseña de siempre.")
    else:
        st.info(f"{alta.persona.nombre_completo} ya era {NOMBRES_ROL[rol]} en {institucion.nombre_corto}.")
