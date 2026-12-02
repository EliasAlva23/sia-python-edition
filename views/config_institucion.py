"""Formularios de configuración de una institución (identidad visual y umbrales académicos)."""
from __future__ import annotations

from html import escape

import streamlit as st

from core.validaciones import TOLERANCIAS_TARDE
from models.institucion import Institucion
from views.styles import (
    MARINO,
    PALETAS,
    acento_tema,
    configurar_tema,
    contraste,
    mostrar_errores,
)

ACTUALES = "Colores actuales"
PERSONALIZADA = "Personalizada"


def _muestra(modo: str, primario: str, secundario: str) -> str:
    """Tarjeta de vista previa de los colores tal como se verán en modo claro u oscuro."""
    oscuro = modo == "oscuro"
    fondo, texto, apagado = ("#142033", "#EEF0EC", "#B8C7D5") if oscuro else ("#E6EBE1", MARINO, "#405365")
    acento, tinta = acento_tema(primario, oscuro)
    apoyo = acento_tema(secundario, oscuro)[0]
    ratio = min(contraste(acento, tinta), contraste(acento, fondo))
    ajustado = acento.upper() != primario.upper()
    estado = ("Se lee bien" if ratio >= 4.5 else "Contraste bajo") + f" ({ratio:.1f}:1)"
    nota = "El tono se ajustó solo para que se lea bien." if ajustado else "Se usa el tono exacto elegido."
    return (
        f'<div class="sia-muestra" style="background:{fondo};color:{texto};border-color:{apoyo}">'
        f'<span class="modo" style="color:{apagado}">Modo {modo}</span>'
        f'<div class="fila"><span class="boton" style="background:{acento};color:{tinta}">Botón principal</span>'
        f'<span class="pestana" style="border-bottom-color:{acento}">Pestaña activa</span>'
        f'<span class="detalle" style="background:{apoyo}"></span></div>'
        f'<small style="color:{apagado}">{escape(estado)} · {escape(nota)}</small></div>'
    )


def selector_colores(clave: str, primario: str, secundario: str, *, actuales: bool = False) -> tuple[str, str]:
    """Paleta de la institución, fuera de cualquier formulario para que los cambios se vean al instante.

    Devuelve (color principal, color secundario) ya resueltos según la opción elegida."""
    opciones = ([ACTUALES] if actuales else []) + [*PALETAS, PERSONALIZADA]
    with st.container(border=True, key=f"sia_colores_{clave}"):
        st.markdown("##### Colores de la institución")
        paleta = st.radio(
            "Paleta de colores", opciones, horizontal=True, key=f"{clave}_paleta",
            help="Elegí una combinación lista o «Personalizada» para usar los colores de tu institución.")
        if paleta == PERSONALIZADA:
            st.caption("Tocá cada cuadrado para elegir el color (o escribí su código, por ejemplo #2E5772). "
                       "El **principal** se usa en botones, pestaña activa y panel de acceso; el **secundario**, en "
                       "detalles y acentos. Los cambios se ven abajo al instante, en modo claro y en modo oscuro.")
            c1, c2 = st.columns(2)
            primario = c1.color_picker("Color principal", primario, key=f"{clave}_primario")
            secundario = c2.color_picker("Color secundario", secundario, key=f"{clave}_secundario")
        elif paleta != ACTUALES:
            primario, secundario = PALETAS[paleta]
        st.markdown(f'<div class="sia-muestras">{_muestra("claro", primario, secundario)}'
                    f'{_muestra("oscuro", primario, secundario)}</div>', unsafe_allow_html=True)
    return primario, secundario


def form_identidad(inst: Institucion, clave: str, permitir_slug: bool = False) -> None:
    """Nombre, colores y logo (white-label). Los colores se eligen arriba y se previsualizan en ambos modos."""
    primario, secundario = selector_colores(f"{clave}_id", inst.color_primario, inst.color_secundario, actuales=True)
    with st.form(f"{clave}_identidad"):
        c1, c2 = st.columns([2, 1])
        nombre = c1.text_input("Nombre completo", value=inst.nombre, max_chars=150)
        corto = c2.text_input("Nombre corto", value=inst.nombre_corto, max_chars=40)
        slug = inst.slug
        if permitir_slug:
            slug = st.text_input("Identificador del enlace", value=inst.slug, max_chars=31,
                                 help="Minúsculas, números y guiones. El enlace queda …/?i=" + inst.slug)
        logo = st.file_uploader("Logo (PNG, JPG o WEBP, hasta 2 MB)", type=["png", "jpg", "jpeg", "webp"], key=f"{clave}_logo")
        st.caption("Al guardar se aplican también los colores elegidos arriba.")
        guardar = st.form_submit_button("Guardar identidad", type="primary")
    if not guardar:
        return
    try:
        inst.actualizar(nombre=nombre, nombre_corto=corto, slug=slug.strip().lower(), color_primario=primario,
                        color_secundario=secundario)
        if logo is not None:
            inst.guardar_logo(logo.getvalue(), logo.type)
    except ValueError as exc:
        mostrar_errores(str(exc).splitlines())
        return
    st.session_state.pop(f"{clave}_id_paleta", None)  # vuelve a «Colores actuales», que ya son los guardados
    if st.session_state.get("institucion_id") == inst.id:
        configurar_tema(inst)
    st.toast(f"Identidad de {escape(inst.nombre_corto)} actualizada")
    st.rerun()


def form_umbrales(inst: Institucion, clave: str) -> None:
    """Porcentajes institucionales para regularizar y promocionar y tolerancia de llegada tarde.

    (El antiguo «código de alta docente» ya no se usa: los docentes los da de alta Preceptoría con un QR.)"""
    with st.form(f"{clave}_umbrales"):
        u1, u2 = st.columns(2)
        regular = u1.slider("Asistencia mínima para regularizar (%)", 50, 100, int(inst.umbral_regular), step=5)
        promocion = u2.slider("Asistencia mínima para promocionar (%)", 50, 100, int(inst.umbral_promocion), step=5)
        tolerancia = st.selectbox("Tolerancia para registrar «tarde»", TOLERANCIAS_TARDE,
                                  index=TOLERANCIAS_TARDE.index(inst.tolerancia_tarde) if inst.tolerancia_tarde in TOLERANCIAS_TARDE else 1,
                                  format_func=lambda m: "Sin tolerancia" if m == 0 else f"{m} minutos",
                                  help="Pasado el inicio de la materia más esta tolerancia, el presente por QR o PIN "
                                       "se registra como «tarde».")
        aplicar = st.checkbox("Aplicar también los umbrales a todas las materias activas",
                              help="Si no se marca, rigen solo para las materias nuevas.")
        guardar = st.form_submit_button("Guardar configuración académica", type="primary")
    if not guardar:
        return
    try:
        inst.actualizar(umbral_regular=regular, umbral_promocion=promocion, tolerancia_tarde=tolerancia)
    except ValueError as exc:
        mostrar_errores(str(exc).split("\n"))
        return
    cantidad = inst.aplicar_umbrales_a_materias() if aplicar else 0
    st.toast("Configuración guardada" + (f" · {cantidad} materias actualizadas" if aplicar else ""))
    st.rerun()
