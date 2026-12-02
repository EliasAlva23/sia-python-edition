"""Envío de correos (accesos, restablecimientos, avisos) por SMTP.

Se configura con Secrets de Streamlit (o variables de entorno). Ejemplo con Gmail y una «contraseña de aplicación»
(Cuenta de Google → Seguridad → Verificación en dos pasos → Contraseñas de aplicaciones):

    SIA_SMTP_HOST     = "smtp.gmail.com"
    SIA_SMTP_PORT     = "587"            # 465 = SSL directo; 587 = STARTTLS
    SIA_SMTP_USER     = "asistencia.instituto@gmail.com"
    SIA_SMTP_PASSWORD = "<contraseña de aplicación de 16 letras>"
    SIA_SMTP_FROM     = "SIA · Asistencia <asistencia.instituto@gmail.com>"   # opcional

Sin esa configuración el correo NO se pierde: queda en la bandeja de salida (registro de actividad) como
«simulado», con destinatario, asunto y texto completos. Así la demostración muestra cada correo que el sistema
enviaría, y la institución puede copiarlo a mano mientras activa el envío real.
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from core import validaciones as val
from core.security import config_valor
from models import actividad


@dataclass(frozen=True)
class ResultadoCorreo:
    ok: bool
    simulado: bool
    mensaje: str


def correo_configurado() -> bool:
    return all(config_valor(k) for k in ("SIA_SMTP_HOST", "SIA_SMTP_USER", "SIA_SMTP_PASSWORD"))


def remitente() -> str:
    return config_valor("SIA_SMTP_FROM") or formataddr(("SIA · Asistencia", config_valor("SIA_SMTP_USER") or ""))


def _mensaje(destinatario: str, asunto: str, texto: str, html: str | None) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = remitente()
    msg["To"] = destinatario
    msg["Subject"] = asunto
    msg["Message-ID"] = make_msgid(domain="sia.local")
    msg.set_content(texto)
    if html:
        msg.add_alternative(html, subtype="html")
    return msg


def _enviar_smtp(msg: EmailMessage) -> None:
    host = config_valor("SIA_SMTP_HOST")
    puerto = int(config_valor("SIA_SMTP_PORT", "587") or 587)
    usuario, clave = config_valor("SIA_SMTP_USER"), config_valor("SIA_SMTP_PASSWORD")
    contexto = ssl.create_default_context()
    if puerto == 465:
        with smtplib.SMTP_SSL(host, puerto, context=contexto, timeout=20) as servidor:
            servidor.login(usuario, clave)
            servidor.send_message(msg)
        return
    with smtplib.SMTP(host, puerto, timeout=20) as servidor:
        servidor.starttls(context=contexto)
        servidor.login(usuario, clave)
        servidor.send_message(msg)


def enviar(destinatario: str, asunto: str, texto: str, *, html: str | None = None, institucion_id: int | None = None,
           usuario_id: int | None = None) -> ResultadoCorreo:
    """Envía el correo (o lo deja simulado en la bandeja de salida) y lo anota en el registro de actividad."""
    destinatario = (destinatario or "").strip()
    error = val.error_email(destinatario) if destinatario else "La persona no tiene un correo cargado."
    detalle = f"Para: {destinatario or '—'}\nAsunto: {asunto}\n\n{texto}"
    if error:
        actividad.registrar("correo", f"Correo no enviado: {asunto}", f"{error}\n\n{detalle}", "error",
                            institucion_id=institucion_id, usuario_id=usuario_id)
        return ResultadoCorreo(False, False, error)
    if not correo_configurado():
        actividad.registrar("correo", f"Correo a {destinatario}: {asunto}", detalle, "simulado",
                            institucion_id=institucion_id, usuario_id=usuario_id)
        return ResultadoCorreo(True, True, f"Modo demostración: el correo a {destinatario} quedó en la bandeja de "
                                           "salida (Rectoría → Actividad). El envío real se activa cargando el "
                                           "servidor de correo en la configuración de la app.")
    try:
        _enviar_smtp(_mensaje(destinatario, asunto, texto, html))
    except smtplib.SMTPAuthenticationError:
        mensaje = "El servidor de correo rechazó el usuario o la contraseña (en Gmail, usá una contraseña de aplicación)."
    except (smtplib.SMTPException, OSError) as exc:
        mensaje = f"No se pudo enviar el correo ({type(exc).__name__}). Reintentá en unos minutos."
    else:
        actividad.registrar("correo", f"Correo a {destinatario}: {asunto}", detalle, "ok",
                            institucion_id=institucion_id, usuario_id=usuario_id)
        return ResultadoCorreo(True, False, f"Correo enviado a {destinatario}.")
    logging.getLogger("sia").warning("Fallo SMTP hacia %s: %s", destinatario, mensaje)
    actividad.registrar("correo", f"Correo fallido a {destinatario}: {asunto}", f"{mensaje}\n\n{detalle}", "error",
                        institucion_id=institucion_id, usuario_id=usuario_id)
    return ResultadoCorreo(False, False, mensaje)
