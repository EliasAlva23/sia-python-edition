"""Generación y lectura de códigos QR.

Contenido de los QR:
  * Si la app tiene una URL pública (`SIA_PUBLIC_URL` o la URL detectada del navegador),
    el QR es un enlace real: escaneado con la cámara nativa del celular abre la app y
    ejecuta la acción (inscribirse / dar presente) tras iniciar sesión.
      - Inscripción: <url>/?inscribir=<codigo>&f=<firma HMAC>
      - Asistencia:  <url>/?asistencia=<token dinámico firmado>
  * En entornos locales (localhost) el QR contiene el payload `SIA:` firmado, que se lee
    con el escáner integrado en la app.
"""
from __future__ import annotations

import io
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import numpy as np
import qrcode
from PIL import Image, ImageOps
from qrcode.constants import ERROR_CORRECT_M

from core.security import config_valor

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

try:
    from pyzbar import pyzbar
except Exception:  # pyzbar requiere la librería del sistema libzbar0
    pyzbar = None

_HOSTS_LOCALES = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


# ---------------------------------------------------------------- URLs reales
def url_publica() -> str | None:
    """URL base de la app accesible desde un celular, o None si solo corre en local."""
    base = config_valor("SIA_PUBLIC_URL")
    if not base:
        try:
            import streamlit as st

            base = st.context.url
        except Exception:
            return None
    if not base:
        return None
    partes = urlparse(base)
    if not partes.scheme or not partes.hostname or partes.hostname in _HOSTS_LOCALES:
        return None
    return f"{partes.scheme}://{partes.netloc}{partes.path}".rstrip("/")


def url_app() -> str:
    """URL base de la app (pública si existe; si no, la local del navegador) para enlaces de invitación."""
    base = url_publica()
    if base:
        return base
    try:
        import streamlit as st

        partes = urlparse(st.context.url or "")
        if partes.scheme and partes.netloc:
            return f"{partes.scheme}://{partes.netloc}{partes.path}".rstrip("/")
    except Exception:  # fuera de un navegador (pruebas, scripts)
        pass
    return "http://localhost:8501"


def contenido_invitacion(token: str) -> str:
    """Enlace del QR de invitación del personal (un solo uso): abre la app en «Creá tu contraseña»."""
    return f"{url_app()}/?{urlencode({'invitacion': token})}"


def contenido_inscripcion(codigo: str, firma: str, payload: str) -> str:
    base = url_publica()
    return f"{base}/?{urlencode({'inscribir': codigo, 'f': firma})}" if base else payload


def contenido_asistencia(token: str) -> str:
    base = url_publica()
    return f"{base}/?{urlencode({'asistencia': token})}" if base else token


def contenido_credencial(payload: str) -> str:
    """QR de la credencial del alumno: un enlace real a SIA si la app está publicada (cualquier cámara lo abre y
    muestra si la credencial es válida; si lo escanea un docente con una clase abierta, registra el presente).
    En local queda el código firmado, que lee el lector de la app."""
    base = url_publica()
    return f"{base}/?{urlencode({'credencial': payload})}" if base else payload


def credencial_png(contenido: str, nombre: str, dni: str, institucion: str, color: str = "#142033",
                   legajo: str | None = None) -> bytes:
    """Tarjeta de credencial lista para guardar o imprimir: institución, nombre, DNI y QR."""
    from PIL import ImageDraw, ImageFont

    rutas = ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",  # Streamlit Cloud (packages.txt)
             "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
             "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf")
    disponible = next((r for r in rutas if Path(r).exists()), None)

    def fuente(tamano: int):
        if disponible:
            return ImageFont.truetype(disponible, tamano)
        try:
            return ImageFont.load_default(size=tamano)
        except TypeError:  # Pillow antiguo
            return ImageFont.load_default()

    def texto(valor: str) -> str:
        """Sin una fuente con tildes, se quitan para no mostrar cuadraditos."""
        if disponible:
            return valor
        return unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode().replace("N ", "N° ")

    ancho, alto = 720, 1060
    tarjeta = Image.new("RGB", (ancho, alto), "white")
    dibujo = ImageDraw.Draw(tarjeta)
    dibujo.rectangle([0, 0, ancho, 150], fill=color)
    dibujo.text((40, 38), "CREDENCIAL ESTUDIANTIL", fill="white", font=fuente(26))
    dibujo.text((40, 84), texto(institucion[:42]), fill="white", font=fuente(34))
    dibujo.text((40, 190), texto(nombre[:34]), fill="#142033", font=fuente(42))
    linea = f"DNI {dni}" + (f"   ·   Legajo {legajo}" if legajo else "")
    dibujo.text((40, 248), texto(linea), fill="#3B4A5E", font=fuente(30))
    qr = Image.open(io.BytesIO(generar_qr_png(contenido, box_size=14, color="#142033"))).convert("RGB")
    qr = qr.resize((620, 620))
    tarjeta.paste(qr, ((ancho - 620) // 2, 310))
    dibujo.text((40, 958), texto("Mostrala al docente o a Preceptoría para registrar tu presente."), fill="#3B4A5E",
                font=fuente(22))
    dibujo.text((40, 996), "SIA · Sistema de Asistencia Inteligente", fill="#6B7584", font=fuente(20))
    buffer = io.BytesIO()
    tarjeta.save(buffer, format="PNG")
    return buffer.getvalue()


def interpretar_codigo(texto: str) -> str:
    """Normaliza lo leído: convierte URLs de la app al payload `SIA:` equivalente."""
    texto = (texto or "").strip()
    if not texto.lower().startswith(("http://", "https://")):
        return texto
    parametros = parse_qs(urlparse(texto).query)
    if "asistencia" in parametros:
        return parametros["asistencia"][0]
    if "credencial" in parametros:
        return parametros["credencial"][0]
    if "inscribir" in parametros:
        codigo = parametros["inscribir"][0]
        firma = parametros.get("f", [""])[0]
        return f"SIA:ENROLL:{codigo}:{firma}" if firma else codigo
    return texto


# ---------------------------------------------------------------- generación
def generar_qr_png(data: str, box_size: int = 10, color: str = "#0B3D91") -> bytes:
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, box_size=box_size, border=3)
    qr.add_data(data)
    qr.make(fit=True)
    imagen = qr.make_image(fill_color=color, back_color="white").convert("RGB")
    buffer = io.BytesIO()
    imagen.save(buffer, format="PNG")
    return buffer.getvalue()


# ---------------------------------------------------------------- lectura
def _con_opencv(gris: np.ndarray) -> list[str]:
    if cv2 is None:
        return []
    detector = cv2.QRCodeDetector()
    try:
        ok, textos, _, _ = detector.detectAndDecodeMulti(gris)
        if ok:
            encontrados = [t for t in textos if t]
            if encontrados:
                return encontrados
    except cv2.error:
        pass
    texto, _, _ = detector.detectAndDecode(gris)
    return [texto] if texto else []


def _con_pyzbar(gris: np.ndarray) -> list[str]:
    if pyzbar is None:
        return []
    return [r.data.decode("utf-8", errors="ignore") for r in pyzbar.decode(gris) if r.type == "QRCODE"]


def decodificar_qr(imagen_bytes: bytes) -> list[str]:
    """Textos de todos los QR detectados (OpenCV primero, pyzbar como respaldo), ya normalizados."""
    imagen = ImageOps.exif_transpose(Image.open(io.BytesIO(imagen_bytes))).convert("L")
    gris = np.array(imagen)
    variantes = [gris]
    if cv2 is not None:
        variantes.append(cv2.adaptiveThreshold(gris, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 5))
        if max(gris.shape) < 900:
            variantes.append(cv2.resize(gris, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
    for variante in variantes:
        for lector in (_con_opencv, _con_pyzbar):
            textos = lector(variante)
            if textos:
                return list(dict.fromkeys(interpretar_codigo(t) for t in textos))
    return []


def lectores_disponibles() -> list[str]:
    return [nombre for nombre, mod in (("OpenCV", cv2), ("pyzbar", pyzbar)) if mod is not None]
