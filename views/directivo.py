"""Panel de Rectoría / Dirección general: resumen de carreras y docencia, carreras y materias, personal y
políticas académicas (regularidad, promoción y llegadas tarde).

La identidad visual (nombre, colores y logo) la configura la Administración general. El seguimiento detallado
de cada alumno queda en Preceptoría.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core.reportes import clave_alfabetica
from core.tiempo import hoy
from models import asistencia_docente
from models.asistencia_docente import plantel_historico
from models.institucion import NOMBRES_ROL, ROLES_PERSONAL, Institucion, quitar_rol
from models.materia import Materia
from models.persona import Persona
from models.predictor_ia import PredictorRiesgoIA
from views import graficos, personal
from views.actividad import render_actividad
from views.config_institucion import form_umbrales
from views.exportar import exportaciones
from views.formulario_materia import (
    abrir_desplegable,
    campos_materia,
    confirmacion_creada,
    registrar_creada,
    validar_programa,
)
from views.styles import encabezado, kpi_grid, mini_barra, mostrar_errores, tabla_html, tono_porcentaje

# Período → (frecuencia de la tendencia, unidad). «Diario» no tiene tendencia: es un solo día.
PERIODOS = {"Diario": (None, ""), "Semanal": ("D", "día"), "Mensual": ("W-SUN", "semana"), "Anual": ("M", "mes")}
ROLES_DIRECCION = ("preceptor", "directivo")
ESTADOS_DOCENTE = {"presente": "Presentes", "tarde": "Tardes", "ausente": "Ausencias", "justificado": "Justificadas"}


def render(directivo: Persona) -> None:
    inst = Institucion.obtener(st.session_state["institucion_id"])
    encabezado("Panel de Rectoría · Dirección", "Carreras, docencia y políticas académicas de la institución")
    tabs = st.tabs(["Resumen institucional", "Carreras y materias", "Personal", "Políticas académicas", "Actividad"],
                   key="dir_tabs", on_change="rerun", bind="query-params")
    with tabs[0]:
        _resumen(inst)
    with tabs[1]:
        _carreras(inst)
    with tabs[2]:
        _personal(inst, directivo)
    with tabs[3]:
        st.markdown("#### Regularidad, promoción y llegadas tarde")
        st.caption("Estos valores definen cuándo un alumno queda **libre** (pierde la regularidad), cuándo "
                   "**promociona** y desde qué minuto un presente cuenta como **llegada tarde**. "
                   "El nombre, los colores y el logo los configura la Administración general.")
        form_umbrales(inst, "dir")
    with tabs[4]:
        render_actividad(directivo, inst.id, "dir")


# ---------------------------------------------------------------- período
def rango_periodo(periodo: str, referencia: date) -> tuple[date, date]:
    if periodo == "Diario":
        return referencia, referencia
    if periodo == "Semanal":
        desde = referencia - timedelta(days=referencia.weekday())
        return desde, desde + timedelta(days=6)
    if periodo == "Mensual":
        mes = pd.Timestamp(referencia).to_period("M")
        return mes.start_time.date(), mes.end_time.date()
    return date(referencia.year, 1, 1), date(referencia.year, 12, 31)


def periodo_anterior(periodo: str) -> str:
    return {"Diario": "día anterior", "Semanal": "semana anterior", "Mensual": "mes anterior"}.get(periodo, "año anterior")


def _asistencia_por_carrera(rango: tuple[date, date], materias: dict[int, Materia],
                            carreras: dict[int, str]) -> dict[str, float]:
    """Asistencia de alumnos por carrera en otro período (para comparar con el elegido)."""
    df = Materia.registros_df(list(materias), periodo=rango)
    if df.empty:
        return {}
    df = df.assign(carrera=df["materia_id"].map(lambda i: carreras.get(materias[i].carrera_id or 0)))
    return (100 * df.groupby("carrera")["presente"].mean()).to_dict()


def _condiciones(df: pd.DataFrame, materias: dict[int, Materia]) -> pd.DataFrame:
    """Condición de cada cursada (alumno x materia) con los umbrales de su materia."""
    resultados = []
    for materia_id, grupo in df.groupby("materia_id"):
        materia = materias[materia_id]
        prediccion = PredictorRiesgoIA(umbral=materia.umbral).predecir(grupo)
        resultados.append(prediccion.assign(materia_id=materia_id,
                                            condicion=prediccion["pct_asistencia"].map(materia.condicion)))
    columnas = ["materia_id", "estudiante_id", "condicion", "pct_asistencia"]
    return pd.concat(resultados, ignore_index=True)[columnas] if resultados else pd.DataFrame(columns=columnas)


# ---------------------------------------------------------------- resumen
def _resumen(inst: Institucion) -> None:
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    periodo = c1.radio("Período", list(PERIODOS), index=2, horizontal=True, key="dir_periodo")
    referencia = c2.date_input("Fecha de referencia", hoy(), format="DD/MM/YYYY", key="dir_referencia",
                               help="Elegí un día: el resumen muestra el día, la semana, el mes o el año que lo contiene.")
    desde, hasta = rango_periodo(periodo, referencia)
    st.caption(f"Mostrando el {desde:%d/%m/%Y}" if desde == hasta else f"Del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}")

    materias = {m.id: m for m in Materia.de_institucion(inst.id, incluir_archivadas=True)}
    nombres_carrera = {0: "Sin carrera", **{int(r.id): r.nombre for r in inst.carreras(solo_activas=False).itertuples()}}
    nombres_docente = {int(f.id): f"{f.apellido}, {f.nombre}" for f in plantel_historico(inst.id).itertuples()}
    f1, f2 = st.columns(2)
    carrera = f1.selectbox("Carrera", [None, *nombres_carrera], key="dir_res_carrera",
                           format_func=lambda i: "Todas las carreras" if i is None else nombres_carrera[i])
    candidatas = [m for m in materias.values() if carrera is None or (m.carrera_id or 0) == carrera]
    docentes_posibles = sorted({m.docente_id for m in candidatas if m.docente_id in nombres_docente},
                               key=lambda i: clave_alfabetica(nombres_docente[i]))
    if st.session_state.get("dir_res_docente") not in docentes_posibles:
        st.session_state["dir_res_docente"] = None
    docente = f2.selectbox("Docente", [None, *docentes_posibles], key="dir_res_docente",
                           format_func=lambda i: "Todos los docentes" if i is None else nombres_docente[i])
    seleccion = {m.id: m for m in candidatas if docente is None or m.docente_id == docente}

    df = Materia.registros_df(list(seleccion), periodo=(desde, hasta))
    df = df.assign(carrera=df["materia_id"].map(lambda i: nombres_carrera.get(seleccion[i].carrera_id or 0)),
                   docente_id=df["materia_id"].map(lambda i: seleccion[i].docente_id))
    df["docente"] = df["docente_id"].map(nombres_docente)
    registros_doc = asistencia_docente.registros_periodo(inst.id, desde, hasta)
    docentes_alcance = {m.docente_id for m in seleccion.values()} if (carrera or docente) else None
    if docentes_alcance is not None:
        registros_doc = registros_doc[registros_doc["docente_id"].isin(docentes_alcance)]
    if df.empty and registros_doc.empty:
        st.info("No hay clases ni registros de asistencia docente para el período y los filtros elegidos. "
                "Probá con otra fecha de referencia o un período más amplio.")
        return

    cursadas = _condiciones(df, seleccion)
    total_cursadas = len(cursadas)
    libres = int((cursadas["condicion"] == "Libre").sum())
    promocionan = int((cursadas["condicion"] == "Promociona").sum())
    promedio = 100 * df["presente"].mean() if not df.empty else None
    asistencia_doc = (100 * registros_doc["estado"].isin(["presente", "tarde", "justificado"]).mean()
                      if not registros_doc.empty else None)
    kpi_grid([
        ("Asistencia de alumnos", f"{promedio:.1f}%" if promedio is not None else "—", "promedio del período",
         tono_porcentaje(promedio, inst.umbral_regular) if promedio is not None else "neutro"),
        ("Asistencia docente", f"{asistencia_doc:.0f}%" if asistencia_doc is not None else "—",
         f"{len(registros_doc)} registros de Preceptoría" if len(registros_doc) else "sin registros en el período",
         tono_porcentaje(asistencia_doc, 90) if asistencia_doc is not None else "neutro"),
        ("Clases dictadas", df["clase_id"].nunique(), f"en {df['materia_id'].nunique()} materias", "neutro"),
        ("Carreras con clases", df["carrera"].nunique(), f"de {len(nombres_carrera) - 1} carreras", "neutro"),
        ("Cursadas libres", libres, f"de {total_cursadas} cursadas", "rojo" if libres else "verde",
         100 * libres / total_cursadas if total_cursadas else None),
        ("Cursadas que promocionan", promocionan, f"de {total_cursadas} cursadas", "verde",
         100 * promocionan / total_cursadas if total_cursadas else None),
    ])
    st.caption("Una «cursada» es un alumno en una materia. El detalle de cada alumno se sigue desde Preceptoría.")

    por_carrera = _tabla_carreras(df, cursadas)
    por_docente = _tabla_docencia(df, cursadas, registros_doc, nombres_docente, seleccion, nombres_carrera)
    por_materia = _tabla_materias(df, cursadas)

    st.markdown("#### Carreras")
    if not por_carrera.empty:
        g1, g2 = st.columns(2)
        with g1:
            por_condicion = cursadas["condicion"].value_counts()
            sostienen = 100 * (total_cursadas - libres) / total_cursadas if total_cursadas else 0
            graficos.dona({c: int(por_condicion.get(c, 0)) for c in graficos.ORDEN_CONDICION},
                          graficos.COLORES_CONDICION, "Condición de todas las cursadas",
                          centro=f"{sostienen:.0f}%", detalle="sostiene la cursada", unidad="cursadas")
        with g2:
            anterior = _asistencia_por_carrera(rango_periodo(periodo, desde - timedelta(days=1)), seleccion,
                                               nombres_carrera)
            comparacion = por_carrera[["carrera", "asistencia"]].assign(
                anterior=lambda d: d["carrera"].map(anterior))
            graficos.comparativa_periodos(comparacion, "carrera", "asistencia", "anterior",
                                          f"Carreras frente al {periodo_anterior(periodo)}",
                                          umbral=inst.umbral_regular)
        g3, g4 = st.columns(2)
        with g3:
            graficos.histograma(cursadas["pct_asistencia"], inst.umbral_regular, inst.umbral_promocion,
                                "Reparto de la asistencia", unidad="cursadas")
        with g4:
            conteos = (cursadas.assign(carrera=cursadas["materia_id"].map(
                lambda i: nombres_carrera.get(seleccion[i].carrera_id or 0)))
                .groupby(["carrera", "condicion"]).size().unstack(fill_value=0).reset_index())
            graficos.condicion_apilada(conteos, "carrera", "Condición de las cursadas por carrera")
    tabla_html(
        [{"carrera": f.carrera, "materias": f.materias, "docentes": f.docentes, "clases": f.clases,
          "alumnos": f.alumnos, "asistencia": mini_barra(f.asistencia, tono_porcentaje(f.asistencia, inst.umbral_regular)),
          "libres": f.libres, "promocionan": f.promocionan} for f in por_carrera.itertuples()],
        {"carrera": "Carrera", "materias": "Materias", "docentes": "Docentes", "clases": "Clases dictadas",
         "alumnos": "Alumnos", "asistencia": "Asistencia de alumnos", "libres": "Cursadas libres",
         "promocionan": "Promocionan"},
        vacio="No hay clases de alumnos en el período.",
    )

    st.markdown("#### Docencia")
    st.caption("Clases que abrió cada docente, cómo asisten sus alumnos y su propia asistencia (la registra Preceptoría).")
    if len(por_docente) > 1 and por_docente["asistencia"].notna().any():
        con_propia = por_docente["propia"].notna().sum() >= 2
        graficos.dispersion(
            por_docente.assign(clases=por_docente["clases"].astype(float)), "asistencia",
            "propia" if con_propia else "clases", nombre="docente", tamano="clases",
            titulo="Docentes: asistencia de sus alumnos y " + ("su propia asistencia" if con_propia else "clases dictadas"),
            etiqueta_x="Asistencia de sus alumnos", etiqueta_y="Asistencia del docente" if con_propia else "Clases dictadas",
            sufijo_y="%" if con_propia else "", umbral_x=inst.umbral_regular,
            guia=True,
            ayuda="Cada punto es un docente; cuanto más grande, más clases dictó. La línea punteada marca la tendencia "
                  "general: los puntos por encima o por debajo se apartan de ella. A la izquierda de la línea vertical, "
                  "sus alumnos están por debajo de la regularidad.")
    tabla_html(
        [{"docente": f.docente, "carreras": f.carreras or None, "materias": f.materias, "clases": f.clases,
          "asistencia": (mini_barra(f.asistencia, tono_porcentaje(f.asistencia, inst.umbral_regular))
                         if pd.notna(f.asistencia) else None),
          "propia": f.asistencia_docente or None} for f in por_docente.itertuples()],
        {"docente": "Docente", "carreras": "Carreras", "materias": "Materias", "clases": "Clases dictadas",
         "asistencia": "Asistencia de sus alumnos", "propia": "Asistencia del docente"},
        vacio="No hay actividad docente en el período.", clave="dir_docencia",
    )

    frecuencia, unidad = PERIODOS[periodo]
    if frecuencia and not df.empty:
        tendencia = (df.assign(fecha=pd.to_datetime(df["fecha"]).dt.to_period(frecuencia).dt.start_time)
                       .groupby("fecha")["presente"].mean().mul(100).reset_index(name="asistencia"))
        graficos.tendencia(tendencia, "fecha", "asistencia", umbral=inst.umbral_regular,
                           titulo=f"Asistencia de alumnos por {unidad}")

    with st.expander("Detalle por materia"):
        tabla_html(
            [{"materia": f.materia, "carrera": f.carrera, "docente": f.docente,
              "asistencia": mini_barra(f.asistencia, tono_porcentaje(f.asistencia, inst.umbral_regular)),
              "alumnos": f.alumnos, "libres": f.libres, "clases": f.clases}
             for f in por_materia.sort_values("asistencia").itertuples()],
            {"materia": "Materia", "carrera": "Carrera", "docente": "Docente", "asistencia": "Asistencia",
             "alumnos": "Alumnos", "libres": "Libres", "clases": "Clases"},
            vacio="No hay clases de alumnos en el período.", clave="dir_materias",
        )

    st.markdown("#### Reporte institucional")
    st.caption("Incluye las hojas Carreras, Docencia y Materias del período elegido.")
    exportaciones(
        f"reporte_institucional_{inst.slug}_{desde:%Y%m%d}_{hasta:%Y%m%d}",
        {"Carreras": por_carrera.rename(columns=str.capitalize).round(1),
         "Docencia": por_docente.rename(columns={"asistencia": "asistencia_alumnos"}).round(1),
         "Materias": por_materia.drop(columns=["materia_id"]).round(1)},
        "dir_export", incluir_csv=False,
    )


def _tabla_carreras(df: pd.DataFrame, cursadas: pd.DataFrame) -> pd.DataFrame:
    columnas = ["carrera", "materias", "docentes", "clases", "alumnos", "asistencia", "libres", "promocionan"]
    if df.empty:
        return pd.DataFrame(columns=columnas)
    carrera_de = df.drop_duplicates("materia_id").set_index("materia_id")["carrera"]
    cond = cursadas.assign(carrera=cursadas["materia_id"].map(carrera_de))
    tabla = (df.groupby("carrera").agg(materias=("materia_id", "nunique"), docentes=("docente_id", "nunique"),
                                       clases=("clase_id", "nunique"), alumnos=("estudiante_id", "nunique"),
                                       asistencia=("presente", "mean")).reset_index())
    tabla["asistencia"] *= 100
    tabla["libres"] = tabla["carrera"].map(cond[cond["condicion"] == "Libre"].groupby("carrera").size()).fillna(0).astype(int)
    tabla["promocionan"] = tabla["carrera"].map(
        cond[cond["condicion"] == "Promociona"].groupby("carrera").size()).fillna(0).astype(int)
    return tabla[columnas].sort_values("carrera", key=lambda s: s.map(clave_alfabetica))


def _tabla_docencia(df: pd.DataFrame, cursadas: pd.DataFrame, registros_doc: pd.DataFrame,
                    nombres: dict[int, str], materias: dict[int, Materia], carreras: dict[int, str]) -> pd.DataFrame:
    docentes = set(df["docente_id"].dropna().astype(int)) | set(registros_doc["docente_id"].astype(int))
    filas = []
    for docente_id in docentes:
        sub = df[df["docente_id"] == docente_id]
        propias = registros_doc[registros_doc["docente_id"] == docente_id]["estado"].value_counts()
        detalle = " · ".join(f"{ESTADOS_DOCENTE[e]} {int(propias[e])}" for e in ESTADOS_DOCENTE if e in propias)
        suyas = [m for m in materias.values() if m.docente_id == docente_id]
        filas.append({
            "docente": nombres.get(docente_id, f"Docente {docente_id}"),
            "carreras": ", ".join(sorted({carreras.get(m.carrera_id or 0, "") for m in suyas} - {""})),
            "materias": sub["materia_id"].nunique() if not sub.empty else len(suyas),
            "clases": sub["clase_id"].nunique(),
            "asistencia": 100 * sub["presente"].mean() if not sub.empty else None,
            "asistencia_docente": detalle,
            "propia": (100 * propias.reindex(["presente", "tarde", "justificado"]).fillna(0).sum() / propias.sum()
                       if propias.sum() else None),
        })
    tabla = pd.DataFrame(filas, columns=["docente", "carreras", "materias", "clases", "asistencia", "asistencia_docente",
                                         "propia"])
    return tabla.sort_values("docente", key=lambda s: s.map(clave_alfabetica))


def _tabla_materias(df: pd.DataFrame, cursadas: pd.DataFrame) -> pd.DataFrame:
    columnas = ["materia_id", "materia", "carrera", "docente", "asistencia", "clases", "alumnos", "libres"]
    if df.empty:
        return pd.DataFrame(columns=columnas)
    tabla = (df.groupby(["materia_id", "materia", "carrera", "docente"], dropna=False)
               .agg(asistencia=("presente", "mean"), clases=("clase_id", "nunique"),
                    alumnos=("estudiante_id", "nunique")).reset_index())
    tabla["asistencia"] *= 100
    tabla["libres"] = tabla["materia_id"].map(
        cursadas[cursadas["condicion"] == "Libre"].groupby("materia_id").size()).fillna(0).astype(int)
    return tabla[columnas]


# ---------------------------------------------------------------- carreras y materias
def _carreras(inst: Institucion) -> None:
    carreras = inst.carreras(solo_activas=False)
    nombres_pre = {int(f.id): f"{f.apellido}, {f.nombre}" for f in inst.personas("preceptor").itertuples()}
    st.markdown("#### Carreras de la institución")
    tabla_html([{"nombre": f.nombre, "estado": "Activa" if f.activa else "Inactiva",
                 "preceptoria": ", ".join(nombres_pre[i] for i in inst.preceptores_de_carrera(int(f.id))
                                          if i in nombres_pre) or None,
                 "materias": f.materias, "docentes": f.docentes} for f in carreras.itertuples()],
               {"nombre": "Carrera", "estado": "Estado", "preceptoria": "Preceptoría designada",
                "materias": "Materias activas", "docentes": "Docentes"},
               vacio="Todavía no hay carreras cargadas: agregá la primera.")
    with st.expander("Agregar una carrera", icon=":material/add:", expanded=carreras.empty):
        with st.form("form_carrera", clear_on_submit=True):
            nombre = st.text_input("Nombre de la carrera", placeholder="Profesorado de Educación Primaria", max_chars=120,
                                   help="Se guarda con mayúsculas prolijas y los conectores (de, en, y…) en minúscula.")
            if st.form_submit_button("Agregar carrera", type="primary"):
                try:
                    inst.crear_carrera(nombre)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.toast("Carrera agregada")
                    st.rerun()
    if carreras.empty:
        return

    st.markdown("#### Gestionar una carrera")
    st.caption("Elegí una carrera para editar sus datos, designar a Preceptoría y agregar o editar sus materias.")
    por_id = {int(f.id): f for f in carreras.itertuples()}
    elegida = st.selectbox("Carrera", list(por_id), key="dir_car_sel",
                           format_func=lambda i: por_id[i].nombre + ("" if por_id[i].activa else " (inactiva)"))
    fila = por_id[elegida]
    with st.container(border=True):
        c1, c2 = st.columns(2)
        with c1, st.form(f"form_car_editar_{elegida}"):
            st.markdown("##### Datos de la carrera")
            nuevo = st.text_input("Nombre", value=fila.nombre, max_chars=120)
            activa = st.checkbox("Carrera activa", value=bool(fila.activa),
                                 help="Una carrera inactiva no aparece para asignar docentes ni materias nuevas.")
            if st.form_submit_button("Guardar carrera"):
                try:
                    inst.editar_carrera(elegida, nuevo, activa)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.toast("Carrera actualizada")
                    st.rerun()
        with c2:
            _designar_preceptoria(inst, elegida, nombres_pre)
        _materias_de_carrera(inst, elegida, fila.nombre)


def _designar_preceptoria(inst: Institucion, carrera_id: int, nombres_pre: dict[int, str]) -> None:
    with st.form(f"form_car_preceptor_{carrera_id}"):
        st.markdown("##### Preceptoría de la carrera")
        if not nombres_pre:
            st.caption("Todavía no hay personal de Preceptoría. Dalo de alta en la pestaña **Personal**.")
            st.form_submit_button("Guardar designación", disabled=True)
            return
        actuales = [i for i in inst.preceptores_de_carrera(carrera_id) if i in nombres_pre]
        elegidos = st.multiselect("Preceptor/a designado/a", list(nombres_pre), default=actuales,
                                  format_func=nombres_pre.get, placeholder="Elegí una o más personas",
                                  help="Acompaña a los docentes y alumnos de esta carrera.")
        if st.form_submit_button("Guardar designación", type="primary"):
            try:
                inst.designar_preceptores_carrera(carrera_id, elegidos)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.toast("Preceptoría designada")
                st.rerun()


def _materias_de_carrera(inst: Institucion, carrera_id: int, nombre_carrera: str) -> None:
    st.markdown(f"##### Materias de {nombre_carrera}")
    materias = Materia.de_institucion(inst.id, carrera_id=carrera_id, incluir_archivadas=True)
    docentes = {int(f.id): f"{f.apellido}, {f.nombre} · DNI {f.dni}" for f in inst.personas("docente").itertuples()}
    historicos = {int(f.id): f"{f.apellido}, {f.nombre}" for f in plantel_historico(inst.id).itertuples()}
    tabla_html(
        [{"materia": m.nombre, "curso": m.curso_comision or None, "turno": m.turno or None,
          "horario": m.dia_horario or None, "docente": historicos.get(m.docente_id),
          "alumnos": len(m.alumnos()), "estado": "Activa" if m.activa else "Archivada"} for m in materias],
        {"materia": "Materia", "curso": "Curso y comisión", "turno": "Turno", "horario": "Días y horario",
         "docente": "Docente a cargo", "alumnos": "Alumnos", "estado": "Estado"},
        vacio="Esta carrera todavía no tiene materias.", clave=f"dir_car_mat_{carrera_id}",
    )
    carreras = [(int(r.id), r.nombre) for r in inst.carreras().itertuples()]
    a1, a2 = st.columns(2)
    with a1, st.expander("Agregar una materia a esta carrera", icon=":material/add:",
                         **abrir_desplegable(f"dir_{carrera_id}", False)):
        if not docentes:
            st.caption("Primero Preceptoría tiene que dar de alta al menos un docente.")
        else:
            crear = False
            if not confirmacion_creada(f"dir_{carrera_id}"):
                with st.form(f"dir_nueva_materia_{carrera_id}"):
                    docente_id = st.selectbox("Docente a cargo *", list(docentes), format_func=docentes.get,
                                              index=None, placeholder="Elegí el docente",
                                              key=f"dir_nueva_{carrera_id}_docente")
                    datos, programa = campos_materia(f"dir_nueva_{carrera_id}", inst, carreras,
                                                     carrera_por_defecto=carrera_id)
                    crear = st.form_submit_button("Crear materia", type="primary")
            if crear:
                contenido, error = validar_programa(programa)
                try:
                    if docente_id is None:
                        raise ValueError("Elegí el docente a cargo de la materia.")
                    if error:
                        raise ValueError(error)
                    nueva = Materia.crear(docente_id, inst.id, **datos)
                    if contenido:
                        nueva.guardar_programa(programa.name, contenido)
                except ValueError as exc:
                    mostrar_errores(str(exc).split("\n"))
                else:
                    registrar_creada(f"dir_{carrera_id}", nueva, f"dir_nueva_{carrera_id}")
                    st.toast(f"Materia creada · código {nueva.codigo_clase}")
                    st.rerun()
    with a2, st.expander("Editar una materia de esta carrera", icon=":material/edit:"):
        if not materias:
            st.caption("No hay materias para editar.")
            return
        por_id = {m.id: m for m in materias}
        materia_id = st.selectbox("Materia", list(por_id), key=f"dir_ed_mat_{carrera_id}",
                                  format_func=lambda i: f"{por_id[i].nombre} · {por_id[i].curso_comision}".rstrip(" ·"))
        materia = por_id[materia_id]
        opciones_doc = {**({materia.docente_id: historicos.get(materia.docente_id, "Docente actual")}
                           if materia.docente_id not in docentes else {}), **docentes}
        with st.form(f"dir_editar_materia_{materia_id}"):
            docente_id = st.selectbox("Docente a cargo", list(opciones_doc), format_func=opciones_doc.get,
                                      index=list(opciones_doc).index(materia.docente_id))
            datos, programa = campos_materia(f"dir_ed_{materia_id}", inst, carreras, materia)
            estado = st.checkbox("Materia archivada (no se muestra a docentes ni alumnos)", value=not materia.activa)
            guardar = st.form_submit_button("Guardar cambios", type="primary")
        if guardar:
            contenido, error = validar_programa(programa)
            try:
                if error:
                    raise ValueError(error)
                materia.actualizar(**datos)
                if docente_id != materia.docente_id:
                    materia.asignar_docente(docente_id)
                if contenido:
                    materia.guardar_programa(programa.name, contenido)
                if estado and materia.activa:
                    materia.archivar()
                elif not estado and not materia.activa:
                    materia.reactivar()
            except ValueError as exc:
                mostrar_errores(str(exc).split("\n"))
            else:
                st.toast("Materia actualizada")
                st.rerun()


# ---------------------------------------------------------------- personal
def _personal(inst: Institucion, directivo: Persona) -> None:
    plantel = inst.personas()
    plantel = plantel[plantel["rol"].isin(ROLES_PERSONAL)]
    st.markdown("#### Personal de la institución")
    c1, c2 = st.columns([2, 1])
    busqueda = c1.text_input("Buscar personal por DNI o apellido", key="dir_personal_buscar")
    rol = c2.selectbox("Filtrar por rol", [None, *ROLES_PERSONAL],
                       format_func=lambda r: NOMBRES_ROL.get(r, "Todos los roles"), key="dir_personal_rol")
    plantel = personal.filtrar_personas(plantel, busqueda)
    if rol:
        plantel = plantel[plantel["rol"] == rol]
    listado = [{"persona": f"{f.apellido}, {f.nombre}", "dni": f.dni, "email": f.email, "rol": NOMBRES_ROL[f.rol]}
               for f in plantel.itertuples()]
    tabla_html(listado, {"persona": "Apellido y nombre", "dni": "DNI", "email": "Correo electrónico", "rol": "Rol"},
               "No hay personal para los filtros elegidos.", clave="dir_personal")
    personal.tarjeta_credencial("dir_personal")
    c1, c2 = st.columns(2)
    with c1:
        personal.form_alta(inst, ROLES_DIRECCION, "dir_personal", directivo.id,
                           titulo="Dar de alta o asignar un rol (Preceptoría o Dirección)")
        st.caption("A los docentes los da de alta Preceptoría. Si la persona ya tiene cuenta, solo se le suma el rol.")
    with c2:
        gestion = plantel[plantel["rol"].isin(ROLES_DIRECCION)]
        if not gestion.empty:
            with st.form("form_quitar_rol"):
                st.markdown("##### Quitar un rol")
                opciones = [(int(f.id), f.rol) for f in gestion.itertuples()]
                nombres = {(int(f.id), f.rol): f"{f.apellido}, {f.nombre} · {NOMBRES_ROL[f.rol]}" for f in gestion.itertuples()}
                elegido = st.selectbox("Persona y rol", opciones, format_func=nombres.get)
                if st.form_submit_button("Quitar rol"):
                    if elegido == (directivo.id, "directivo"):
                        st.error("No podés quitarte tu propio rol de Dirección.")
                    else:
                        quitar_rol(elegido[0], inst.id, elegido[1])
                        st.toast("Rol quitado")
                        st.rerun()
