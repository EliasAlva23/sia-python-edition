"""Botones de exportación: descarga CSV/Excel/PDF y envío a Google Drive."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.drive import drive_configurado, subir_archivo
from core.reportes import excel_bytes
from models import actividad, demo

AVISO_DRIVE = (
    "<b>El envío a Google Drive todavía no está activado.</b> Para usarlo, quien administra SIA tiene que vincular "
    "una cuenta de Google de la institución y elegir la carpeta compartida donde se guardarán los reportes. "
    "Mientras tanto, descargá el Excel y subilo a Drive desde tu computadora."
)


def planilla_asistencia(registros: pd.DataFrame, fechas: list[str], materias: dict[int, str]) -> pd.DataFrame:
    """Matriz de asistencia por alumno y materia, con columnas cronológicas de clase."""
    indice = ["materia_id", "alumno", "dni"]
    marcas = {"presente": "P", "ausente": "A", "tarde": "T", "justificado": "J"}
    matriz = (registros.assign(marca=registros["estado"].map(marcas))
             .pivot(index=indice, columns="fecha", values="marca")
             .reindex(columns=fechas).fillna("").reset_index())
    matriz["materia_id"] = matriz["materia_id"].map(materias)
    matriz.columns.name = None
    return matriz.rename(columns={"materia_id": "Materia", "alumno": "Alumno", "dni": "DNI"})


def _en_demo() -> bool:
    inst = demo.institucion()
    return inst is not None and st.session_state.get("institucion_id") == inst.id


def boton_drive(nombre: str, contenido: bytes, clave: str, etiqueta: str = "☁️ Enviar a Google Drive") -> None:
    contexto = {"institucion_id": st.session_state.get("institucion_id"), "usuario_id": st.session_state.get("usuario_id")}
    if not drive_configurado():
        if not _en_demo():
            # Sin tooltip: el motivo se explica en un aviso a todo el ancho debajo de los botones (aviso_drive).
            st.button(etiqueta, key=clave, disabled=True, width="stretch")
            return
        # Demostración: se muestra el paso completo y queda registrado como «simulado» en Actividad.
        if st.button(f"{etiqueta} (demo)", key=clave, width="stretch",
                     help="En la demostración se simula el envío; con Drive conectado el archivo se sube de verdad."):
            actividad.registrar("drive", f"Envío a Drive: {nombre}",
                                f"{len(contenido) // 1024 or 1} KB. Simulado: Google Drive no está conectado.",
                                "simulado", **contexto)
            st.info(f"☁️ Demostración: «{nombre}» se guardaría en la carpeta institucional de Google Drive. "
                    "Quedó registrado en Actividad.")
        return
    if st.button(etiqueta, key=clave, width="stretch", help="Guarda una copia en la carpeta institucional de Drive."):
        with st.spinner("Enviando a Google Drive…"):
            resultado = subir_archivo(nombre, contenido)
        actividad.registrar("drive", f"Envío a Drive: {nombre}", resultado.mensaje + (f"\n{resultado.enlace}" if resultado.enlace else ""),
                            "ok" if resultado.ok else "error", **contexto)
        if resultado.ok:
            enlace = f" [Abrir en Drive]({resultado.enlace})" if resultado.enlace else ""
            st.success(f"☁️ {resultado.mensaje}{enlace}")
        else:
            st.error(f"⛔ {resultado.mensaje}")


def exportaciones(nombre_base: str, hojas: dict[str, pd.DataFrame], clave: str, *, incluir_csv: bool = True) -> None:
    """Ofrece Excel, envío a Drive y, si corresponde, la primera hoja como CSV."""
    xlsx = excel_bytes(hojas)
    columnas = st.columns(3 if incluir_csv else 2)
    if incluir_csv:
        primera = next(iter(hojas.values()))
        columnas[0].download_button("⬇️ CSV", primera.to_csv(index=False).encode("utf-8-sig"),
                                    file_name=f"{nombre_base}.csv", mime="text/csv", key=f"{clave}_csv", width="stretch")
    excel, drive = columnas[-2:]
    excel.download_button("⬇️ Excel", xlsx, file_name=f"{nombre_base}.xlsx", key=f"{clave}_xlsx", width="stretch",
                          mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    with drive:
        boton_drive(f"{nombre_base}.xlsx", xlsx, f"{clave}_drive")
    aviso_drive()


def aviso_drive() -> None:
    """Explica, en una caja a todo el ancho que no se recorta, por qué el envío a Drive no está disponible."""
    if not drive_configurado() and not _en_demo():
        st.markdown(f'<div class="sia-aviso-drive" role="note">{AVISO_DRIVE}</div>', unsafe_allow_html=True)
