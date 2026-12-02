"""Traducción al español de los textos fijos que Streamlit y el navegador muestran en inglés.

Streamlit no permite cambiar el idioma de sus controles («Drag and drop file here», «Browse files», «Choose
options», los meses del calendario, «Show password»…). Este módulo inyecta un script liviano que:
  * marca la página como `lang="es"` (así el navegador no ofrece traducirla ni sugiere autocompletado en inglés);
  * reemplaza esos textos, `placeholder`, `aria-label` y `title` conocidos, también en lo que aparece después
    (menús desplegables, calendarios, ventanas emergentes), con un MutationObserver.
Se instala una sola vez por pestaña del navegador.
"""
from __future__ import annotations

import json

import streamlit as st

TEXTOS = {
    # carga de archivos
    "Drag and drop file here": "Arrastrá y soltá el archivo acá",
    "Drag and drop files here": "Arrastrá y soltá los archivos acá",
    "Browse files": "Elegir archivo",
    "Upload": "Subir archivo",
    "file upload": "Subir archivo",
    "File upload": "Subir archivo",
    "Upload file": "Subir archivo",
    "Upload files": "Subir archivos",
    "Select all": "Seleccionar todo",
    "Deselect all": "Quitar selección",
    "Select All": "Seleccionar todo",
    "Remove file": "Quitar archivo",
    "Delete": "Eliminar",
    # selectores
    "Choose an option": "Elegí una opción",
    "Choose options": "Elegí una o más opciones",
    "Select...": "Elegí…",
    "No results": "Sin resultados",
    "No options to select.": "No hay opciones para elegir.",
    "Clear all": "Borrar todo",
    "Clear value": "Borrar",
    "Clear": "Borrar",
    "Open": "Abrir",
    "Close": "Cerrar",
    "Dismiss": "Cerrar",
    # contraseñas y formularios
    "Show password text": "Mostrar contraseña",
    "Hide password text": "Ocultar contraseña",
    "Show password": "Mostrar contraseña",
    "Hide password": "Ocultar contraseña",
    "Press Enter to submit form": "Presioná Enter para enviar",
    "Press Enter to apply": "Presioná Enter para aplicar",
    "Press ⌘+Enter to apply": "Presioná ⌘+Enter para aplicar",
    "Press Ctrl+Enter to apply": "Presioná Ctrl+Enter para aplicar",
    # cámara
    "Take Photo": "Sacar foto",
    "Take photo": "Sacar foto",
    "Clear photo": "Borrar foto",
    "Switch camera": "Cambiar de cámara",
    "This app would like to use your camera.": "SIA necesita usar tu cámara.",
    "Learn how to allow access.": "Mirá cómo permitir el acceso.",
    "Uploading...": "Subiendo…",
    "Snapshot": "Foto",
    # imágenes, código y descargas
    "Fullscreen": "Pantalla completa",
    "View fullscreen": "Ver en pantalla completa",
    "Exit fullscreen": "Salir de pantalla completa",
    "Copy to clipboard": "Copiar",
    "Copied": "Copiado",
    "Download": "Descargar",
    # calendario
    "Previous month.": "Mes anterior",
    "Next month.": "Mes siguiente",
    "Previous month": "Mes anterior",
    "Next month": "Mes siguiente",
    "Choose a date": "Elegí una fecha",
    "Choose a date.": "Elegí una fecha",
    "Select a date.": "Elegí una fecha",
    "Month": "Mes",
    "Year": "Año",
    "January": "Enero", "February": "Febrero", "March": "Marzo", "April": "Abril", "May": "Mayo",
    "June": "Junio", "July": "Julio", "August": "Agosto", "September": "Septiembre", "October": "Octubre",
    "November": "Noviembre", "December": "Diciembre",
    "Su": "Do", "Mo": "Lu", "Tu": "Ma", "We": "Mi", "Th": "Ju", "Fr": "Vi", "Sa": "Sá",
    # barra lateral y avisos generales
    "Close sidebar": "Cerrar menú",
    "Open sidebar": "Abrir menú",
    "Collapse sidebar": "Ocultar menú",
    "Expand sidebar": "Mostrar menú",
    "Main menu": "Menú",
    "Running...": "Cargando…",
}

# Textos con partes variables (ej. «Limit 200MB per file • PDF»).
PATRONES = [
    (r"^Limit (\d+)\s?([KMG]B) per file(.*)$", "Máx. $1 $2 por archivo$3"),
    (r"^(\d+)\s?([KMG]B) per file(.*)$", "Máx. $1 $2 por archivo$3"),
    (r"^Limit (\d+)\s?([KMG]B)(.*)$", "Máx. $1 $2$3"),
    (r"^Uploading\.*$", "Subiendo…"),
    (r"^Showing (\d+) of (\d+)$", "Mostrando $1 de $2"),
    (r"^(\d+) selected$", "$1 elegidos"),
    (r"^Help for (.+)$", "Ayuda sobre $1"),
    (r"^day, (.+)$", "día, $1"),
    (r"^month, (.+)$", "mes, $1"),
    (r"^year, (.+)$", "año, $1"),
    (r"^(\d+) of (\d+)$", "$1 de $2"),
]

_SCRIPT = """
<script>
(function () {
  // Siempre el documento propio: en Streamlit Cloud la app corre dentro de un iframe de otro dominio y leer
  // window.parent.document lanza un error de seguridad que cortaba el script antes de traducir.
  const raiz = document;
  try { document.documentElement.lang = 'es'; } catch (e) {}
  const vista = window;
  if (vista.__siaTraduccion) return;
  vista.__siaTraduccion = true;
  const TEXTOS = __TEXTOS__;
  const PATRONES = __PATRONES__.map(([p, r]) => [new RegExp(p), r]);
  const ATRIBUTOS = ['placeholder', 'aria-label', 'title'];
  const traducir = (texto) => {
    if (!texto) return null;
    const limpio = texto.trim();
    if (Object.prototype.hasOwnProperty.call(TEXTOS, limpio)) return texto.replace(limpio, TEXTOS[limpio]);
    for (const [patron, reemplazo] of PATRONES) {
      if (patron.test(limpio)) return texto.replace(limpio, limpio.replace(patron, reemplazo));
    }
    return null;
  };
  const revisar = (nodo) => {
    if (nodo.nodeType === 3) {
      const nuevo = traducir(nodo.nodeValue);
      if (nuevo !== null && nuevo !== nodo.nodeValue) nodo.nodeValue = nuevo;
      return;
    }
    if (nodo.nodeType !== 1 || nodo.tagName === 'SCRIPT' || nodo.tagName === 'STYLE') return;
    for (const atributo of ATRIBUTOS) {
      const valor = nodo.getAttribute && nodo.getAttribute(atributo);
      const nuevo = traducir(valor);
      if (nuevo !== null && nuevo !== valor) nodo.setAttribute(atributo, nuevo);
    }
    if (nodo.tagName === 'INPUT' && nodo.type === 'password') nodo.setAttribute('autocomplete',
      nodo.getAttribute('autocomplete') || 'current-password');
    for (const hijo of nodo.childNodes) revisar(hijo);
  };
  revisar(raiz.body);
  new vista.MutationObserver((cambios) => {
    for (const cambio of cambios) {
      if (cambio.type === 'characterData') revisar(cambio.target);
      else if (cambio.type === 'attributes') revisar(cambio.target);
      else cambio.addedNodes.forEach(revisar);
    }
  }).observe(raiz.body, { childList: true, subtree: true, characterData: true, attributes: true,
                          attributeFilter: ATRIBUTOS });
})();
</script>
"""


def traducir_interfaz() -> None:
    """Inyecta el traductor (idempotente: el script se instala una sola vez por pestaña)."""
    script = (_SCRIPT.replace("__TEXTOS__", json.dumps(TEXTOS, ensure_ascii=False))
              .replace("__PATRONES__", json.dumps(PATRONES, ensure_ascii=False)))
    st.html(script, unsafe_allow_javascript=True)
