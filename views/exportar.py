"""Botones de exportación: descarga CSV/Excel/PDF y envío a Google Drive."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.drive import drive_configurado, subir_archivo
from core.reportes import excel_bytes

_AYUDA_DRIVE = ("Para habilitarlo, quien administra la app debe cargar las credenciales de Google Drive en los "
                "Secrets (ver docs/ARQUITECTURA.md, sección Google Drive).")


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


def boton_drive(nombre: str, contenido: bytes, clave: str, etiqueta: str = "☁️ Enviar a Google Drive") -> None:
    if not drive_configurado():
        st.button(etiqueta, key=clave, disabled=True, width="stretch", help=_AYUDA_DRIVE)
        return
    if st.button(etiqueta, key=clave, width="stretch", help="Guarda una copia en la carpeta institucional de Drive."):
        with st.spinner("Enviando a Google Drive…"):
            resultado = subir_archivo(nombre, contenido)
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
