"""Gráficos analíticos con un estilo único y sobrio (Plotly).

Reglas: una sola escala por gráfico; una serie -> el color institucional; varias series -> paleta categórica
validada en orden fijo y leyenda; colores de estado solo para riesgo y condición (siempre con leyenda o
etiqueta); umbrales como línea continua fina con su etiqueta; tooltips con formato propio.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from views.styles import (
    COLORES_CONDICION,
    COLORES_NIVEL,
    ESTADO,
    color_serie_unica,
    estilo_plotly,
    linea_referencia,
    modo_oscuro,
    series,
)

_CONFIG = {"displayModeBar": False, "responsive": True}
ORDEN_NIVEL = ["ALTO", "MEDIO", "BAJO"]
NOMBRE_NIVEL = {"ALTO": "Riesgo alto", "MEDIO": "Riesgo medio", "BAJO": "Sin riesgo"}
ORDEN_CONDICION = ["Promociona", "Regular", "Libre"]
ESTADOS_ASISTENCIA = {"presente": "Presente", "tarde": "Tarde", "justificado": "Justificado", "ausente": "Ausente"}
COLORES_ESTADO_ASISTENCIA = {"Presente": ESTADO["bueno"], "Tarde": ESTADO["advertencia"],
                             "Justificado": COLORES_CONDICION["Regular"], "Ausente": ESTADO["critico"]}
SIN_DATOS = "Todavía no hay datos para este gráfico."


def partir(texto, ancho: int = 20) -> str:
    """Parte etiquetas largas en renglones (<br>) para que los ejes no se corten en pantallas angostas."""
    renglones, actual = [], ""
    for palabra in str(texto).split():
        if actual and len(actual) + 1 + len(palabra) > ancho:
            renglones.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    renglones.append(actual)
    return "<br>".join(renglones[:3]) + ("…" if len(renglones) > 3 else "")


def mostrar(fig, alto: int = 320, titulo: str | None = None, despues=None) -> None:
    fig = estilo_plotly(fig, alto, titulo)
    if despues is not None:
        despues(fig)  # ajustes que el estilo general pisaría (tamaño de burbujas, leyenda de la dona)
    st.plotly_chart(fig, width="stretch", config=_CONFIG, theme=None)


def _separador() -> str:
    """Color de la superficie: separa segmentos apilados con un hueco de 2 px."""
    return "#0E1116" if modo_oscuro() else "#F6F7F9"


def tendencia(df: pd.DataFrame, x: str, y: str, serie: str | None = None, umbral: float | None = None,
              titulo: str = "", etiqueta_y: str = "% asistencia") -> None:
    """Evolución en el tiempo (líneas finas, marcadores, una sola escala 0-100)."""
    if df.empty:
        st.caption("Todavía no hay datos para este gráfico.")
        return
    fig = px.line(df, x=x, y=y, color=serie, markers=True,
                  color_discrete_sequence=series() if serie else [color_serie_unica()],
                  labels={x: "", y: etiqueta_y, **({serie: ""} if serie else {})})
    fig.update_traces(hovertemplate="%{x|%d/%m/%Y}<br><b>%{y:.0f}%</b><extra>%{fullData.name}</extra>")
    if umbral is not None:
        linea_referencia(fig, umbral, f"Regularidad {umbral:.0f}%")
    fig.update_yaxes(range=[0, 104], ticksuffix="%")
    fechas = pd.to_datetime(df[x], errors="coerce")
    if fechas.notna().all():
        fig.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m/%Y")
        if fechas.nunique() == 1:  # un solo punto: rango de una semana alrededor para que el eje no muestre horas
            fig.update_xaxes(range=[fechas.min() - pd.Timedelta(days=4), fechas.min() + pd.Timedelta(days=4)],
                             dtick=86400000 * 2)
    mostrar(fig, titulo=titulo)


def barras(df: pd.DataFrame, x: str, y: str, titulo: str = "", sufijo: str = "%", umbral: float | None = None,
           horizontal: bool = False, alto: int | None = None) -> None:
    """Magnitud de una sola serie: todas las barras con el color institucional."""
    if df.empty:
        st.caption("Todavía no hay datos para este gráfico.")
        return
    if horizontal:
        df = df.sort_values(y).assign(**{x: lambda d: d[x].map(partir)})
        fig = px.bar(df, x=y, y=x, orientation="h", color_discrete_sequence=[color_serie_unica()],
                     labels={x: "", y: ""})
        fig.update_traces(hovertemplate=f"%{{y}}<br><b>%{{x:.0f}}{sufijo}</b><extra></extra>")
        fig.update_xaxes(ticksuffix=sufijo, range=[0, 104] if sufijo == "%" else None)
        if umbral is not None:
            linea_referencia(fig, umbral, f"{umbral:.0f}%", eje="x")
    else:
        fig = px.bar(df, x=x, y=y, color_discrete_sequence=[color_serie_unica()], labels={x: "", y: ""})
        fig.update_traces(hovertemplate=f"%{{x}}<br><b>%{{y:.0f}}{sufijo}</b><extra></extra>")
        fig.update_yaxes(ticksuffix=sufijo, range=[0, 104] if sufijo == "%" else None)
        if umbral is not None:
            linea_referencia(fig, umbral, f"{umbral:.0f}%")
    mostrar(fig, alto or (max(280, 30 * len(df) + 90) if horizontal else 300), titulo)


def ranking_riesgo(prediccion: pd.DataFrame, etiqueta: str, umbral: float, titulo: str = "") -> None:
    """Asistencia por alumno, coloreada por nivel de riesgo (estado + leyenda con nombre del nivel)."""
    if prediccion.empty:
        return
    datos = prediccion.assign(Nivel=prediccion["nivel"].map(NOMBRE_NIVEL)).sort_values("pct_asistencia")
    fig = px.bar(datos, x="pct_asistencia", y=etiqueta, orientation="h", color="Nivel",
                 color_discrete_map={NOMBRE_NIVEL[k]: v for k, v in COLORES_NIVEL.items()},
                 category_orders={"Nivel": [NOMBRE_NIVEL[n] for n in ORDEN_NIVEL]},
                 labels={"pct_asistencia": "", etiqueta: ""}, custom_data=["motivos"])
    fig.update_traces(hovertemplate="%{y}<br><b>%{x:.0f}%</b><br>%{customdata[0]}<extra>%{fullData.name}</extra>")
    fig.update_xaxes(ticksuffix="%", range=[0, 104])
    fig.update_yaxes(categoryorder="array", categoryarray=list(datos[etiqueta]))
    linea_referencia(fig, umbral, f"Regularidad {umbral:.0f}%", eje="x")
    mostrar(fig, max(300, 26 * len(datos) + 100), titulo)


def mapa_asistencia(df: pd.DataFrame, etiqueta: str, titulo: str = "") -> None:
    """Presencia por alumno y clase: presente en azul claro, ausente en rojo (con leyenda propia)."""
    if df.empty:
        return
    mapa = df.pivot_table(index=etiqueta, columns="fecha", values="presente", aggfunc="max")
    mapa = mapa.loc[mapa.mean(axis=1).sort_values(ascending=False).index]
    presente = "#86b6ef" if not modo_oscuro() else "#256abf"
    fig = go.Figure(go.Heatmap(
        z=mapa.values, x=[pd.to_datetime(c).strftime("%d/%m") for c in mapa.columns], y=list(mapa.index),
        colorscale=[[0, ESTADO["critico"]], [0.5, ESTADO["critico"]], [0.5, presente], [1, presente]],
        zmin=0, zmax=1, showscale=False, xgap=2, ygap=2,
        customdata=[[("Presente" if v == 1 else "Ausente" if v == 0 else "Sin inscripción") for v in fila] for fila in mapa.values],
        hovertemplate="%{y}<br>%{x}: <b>%{customdata}</b><extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=False, type="category")
    mostrar(fig, max(260, 24 * len(mapa) + 90), titulo)
    st.markdown('<div class="sia-leyenda"><span><span class="sia-marca presente">P</span>Presente (incluye tarde y '
                'justificado)</span><span><span class="sia-marca ausente">A</span>Ausente</span>'
                '<span>Vacío: sin inscripción en esa fecha</span></div>', unsafe_allow_html=True)


def condicion_apilada(conteos: pd.DataFrame, grupo: str, titulo: str = "") -> None:
    """Distribución de condición (Promociona / Regular / Libre) por grupo, en porcentaje (barras apiladas 100%)."""
    if conteos.empty:
        st.caption("Todavía no hay datos para este gráfico.")
        return
    largo = conteos.melt(id_vars=[grupo], value_vars=[c for c in ORDEN_CONDICION if c in conteos],
                         var_name="Condición", value_name="alumnos")
    totales = largo.groupby(grupo)["alumnos"].transform("sum").replace(0, 1)
    largo["pct"] = 100 * largo["alumnos"] / totales
    largo[grupo] = largo[grupo].map(partir)
    fig = px.bar(largo, x="pct", y=grupo, color="Condición", orientation="h", barmode="stack",
                 color_discrete_map=COLORES_CONDICION, category_orders={"Condición": ORDEN_CONDICION},
                 labels={"pct": "", grupo: ""}, custom_data=["alumnos"])
    fig.update_traces(marker_line_width=2, marker_line_color=_separador(),
                      hovertemplate="%{y}<br>%{fullData.name}: <b>%{x:.0f}%</b> (%{customdata[0]} alumnos)<extra></extra>")
    fig.update_xaxes(ticksuffix="%", range=[0, 100])
    mostrar(fig, max(240, 36 * conteos[grupo].nunique() + 110), titulo)


def importancias(df: pd.DataFrame, titulo: str = "Peso de cada factor en la predicción") -> None:
    if df.empty:
        return
    fig = px.bar(df, x="importancia", y="feature", orientation="h", color_discrete_sequence=[color_serie_unica()],
                 labels={"importancia": "", "feature": ""})
    fig.update_traces(hovertemplate="%{y}<br><b>%{x:.0%}</b><extra></extra>")
    fig.update_xaxes(tickformat=".0%")
    mostrar(fig, 280, titulo)


# ---------------------------------------------------------------- proporciones, distribución, relación y comparación
def _tinta() -> str:
    return "#EEF0EC" if modo_oscuro() else "#142033"


def dona(valores: dict[str, float], colores: dict[str, str], titulo: str = "", centro: str | None = None,
         detalle: str = "", unidad: str = "") -> None:
    """Proporciones de un total (estados, condición): anillo con el dato principal en el centro."""
    datos = {k: float(v) for k, v in valores.items() if v and v > 0}
    if not datos:
        st.caption(SIN_DATOS)
        return
    total = sum(datos.values())
    principal = max(datos, key=datos.get)
    centro = centro or f"{100 * datos[principal] / total:.0f}%"
    detalle = detalle or principal.lower()
    unidad = f" {unidad}" if unidad else ""
    fig = go.Figure(go.Pie(
        labels=list(datos), values=list(datos.values()), hole=0.64, sort=False, direction="clockwise",
        marker=dict(colors=[colores.get(k, "#6B7280") for k in datos], line=dict(color=_separador(), width=3)),
        textinfo="percent", textposition="outside", texttemplate="%{percent:.0%}",
        hovertemplate=f"%{{label}}: <b>%{{value:,.0f}}</b>{unidad} (%{{percent:.0%}})<extra></extra>",
    ))

    def ajustar(f):
        f.update_layout(showlegend=True, margin=dict(l=8, r=8, t=56 if titulo else 16, b=52))
        f.update_traces(textfont=dict(color=_tinta(), size=13))
        f.add_annotation(text=f"<b>{centro}</b><br>{detalle}", x=0.5, y=0.5, xref="paper", yref="paper",
                         showarrow=False, font=dict(size=15, color=_tinta()))
    mostrar(fig, 330, titulo, ajustar)


def _rangos(valores: pd.Series, ancho: int = 10) -> pd.DataFrame:
    cortes = list(range(0, 100, ancho))
    indice = (valores.clip(0, 100) // ancho).clip(upper=len(cortes) - 1).astype(int)
    conteo = indice.value_counts().reindex(range(len(cortes)), fill_value=0)
    return pd.DataFrame({"desde": cortes, "cantidad": conteo.values, "eje": [str(a) for a in cortes],
                         "rango": [f"{a}% a {a + ancho - 1 if a + ancho < 100 else 100}%" for a in cortes]})


def histograma(valores, umbral: float, promocion: float | None = None, titulo: str = "",
               unidad: str = "alumnos") -> None:
    """Cómo se reparten los porcentajes de asistencia: cuántos hay en cada franja de 10 puntos.

    Cada franja toma el color de la condición que le corresponde (libre, regular o promociona)."""
    valores = pd.Series(valores, dtype="float64").dropna()
    if valores.empty:
        st.caption(SIN_DATOS)
        return
    datos = _rangos(valores)
    tope = promocion if promocion is not None else 101

    def condicion(desde: int) -> str:
        if desde + 10 <= umbral:
            return "Libre"
        return "Promociona" if desde >= tope else "Regular"
    datos["condicion"] = datos["desde"].map(condicion)
    fig = go.Figure()
    for nombre in ORDEN_CONDICION:
        sub = datos[datos["condicion"] == nombre]
        if sub.empty:
            continue
        fig.add_bar(x=sub["eje"], y=sub["cantidad"], name=nombre, marker_color=COLORES_CONDICION[nombre],
                    customdata=sub[["rango"]],
                    hovertemplate=f"De %{{customdata[0]}} de asistencia<br><b>%{{y}} {unidad}</b><extra>{nombre}</extra>")
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=list(datos["eje"]), tickangle=0,
                     title_text="Franja de asistencia (desde %)")
    fig.update_yaxes(title_text=unidad.capitalize(), rangemode="tozero")

    def ajustar(f):
        f.update_layout(bargap=0.06, barmode="overlay", margin_b=84 if len(f.data) > 1 else 50)
    mostrar(fig, 330, titulo, ajustar)
    st.caption(f"Cada barra agrupa a quienes tienen esa franja de asistencia. Debajo de {umbral:.0f}% se queda libre.")


def dispersion(df: pd.DataFrame, x: str, y: str, *, nombre: str, color: str | None = None,
               colores: dict | None = None, orden: list[str] | None = None, titulo: str = "", etiqueta_x: str = "",
               etiqueta_y: str = "", sufijo_y: str = "", tamano: str | None = None,
               umbral_x: float | None = None, ayuda: str = "", guia: bool = False) -> None:
    """Relación entre dos datos (un punto por alumno o docente) para detectar patrones de un vistazo.

    El eje x siempre es un porcentaje de asistencia; el tamaño del punto puede representar un tercer dato."""
    datos = df.dropna(subset=[x, y]).copy()
    if datos.empty:
        st.caption(SIN_DATOS)
        return
    borde = "#0E1116" if modo_oscuro() else "#ffffff"
    grupos = [(None, datos)] if not color else [
        (g, datos[datos[color] == g]) for g in (orden or sorted(datos[color].unique())) if (datos[color] == g).any()]
    maximo = max(1.0, float(datos[tamano].max())) if tamano else 1.0
    fig = go.Figure()
    if guia and len(datos) >= 2:
        _linea_guia(fig, datos, x, y)
    for grupo, sub in grupos:
        tamanos = (10 + 24 * sub[tamano] / maximo).tolist() if tamano else 12
        fig.add_scatter(
            x=sub[x], y=sub[y], mode="markers", name=grupo or "", showlegend=grupo is not None,
            marker=dict(color=(colores or {}).get(grupo, color_serie_unica()), size=tamanos, opacity=0.85,
                        line=dict(width=1, color=borde)),
            customdata=sub[[nombre]].astype(str),
            hovertemplate=f"<b>%{{customdata[0]}}</b><br>{etiqueta_x}: %{{x:.0f}}%<br>{etiqueta_y}: "
                          f"%{{y:.0f}}{sufijo_y}<extra>{grupo or ''}</extra>",
        )
    fig.update_xaxes(title_text=etiqueta_x, ticksuffix="%", range=[max(-3, float(datos[x].min()) - 8), 103])
    if sufijo_y == "%":
        fig.update_yaxes(title_text=etiqueta_y, ticksuffix="%", range=[max(-3, float(datos[y].min()) - 8), 103])
    else:
        fig.update_yaxes(title_text=etiqueta_y, rangemode="tozero", tickformat="d",
                         dtick=max(1, int(datos[y].max() // 5) or 1))
    if umbral_x is not None:
        linea_referencia(fig, umbral_x, f"Regularidad {umbral_x:.0f}%", eje="x")
    tamanos_fijos = None if tamano else 12

    def ajustar(f):
        f.update_layout(margin_b=84 if sum(1 for t in f.data if t.showlegend) > 1 else 50)
        puntos = [t for t in f.data if t.mode == "markers"]
        if tamanos_fijos:
            for traza in puntos:
                traza.marker.size = tamanos_fijos
        else:
            for traza, (_g, sub) in zip(puntos, grupos, strict=False):
                traza.marker.size = (10 + 24 * sub[tamano] / maximo).tolist()
        f.update_traces(selector=dict(mode="lines"), line_width=2)
    mostrar(fig, 340, titulo, ajustar)
    if ayuda:
        st.caption(ayuda)


def comparativa_periodos(df: pd.DataFrame, grupo: str, actual: str, anterior: str, titulo: str = "",
                         nombre_actual: str = "Período elegido", nombre_anterior: str = "Período anterior",
                         umbral: float | None = None) -> None:
    """Dos períodos por grupo (carrera, materia): un punto por período unido por una línea.

    La distancia entre los puntos muestra de un vistazo qué subió, qué bajó y qué requiere atención."""
    datos = df.dropna(subset=[actual]).copy()
    if datos.empty:
        st.caption(SIN_DATOS)
        return
    datos = datos.sort_values(actual)
    datos["etiqueta"] = datos[grupo].map(partir)
    gris = "#7D8796" if modo_oscuro() else "#A3ACB9"
    fig = go.Figure()
    for fila in datos.itertuples():
        previo, ahora = getattr(fila, anterior), getattr(fila, actual)
        if pd.notna(previo):
            fig.add_scatter(x=[previo, ahora], y=[fila.etiqueta] * 2, mode="lines", showlegend=False, hoverinfo="skip",
                            line=dict(color=ESTADO["bueno"] if ahora >= previo else ESTADO["critico"], width=3))
    fig.add_scatter(x=datos[anterior], y=datos["etiqueta"], mode="markers", name=nombre_anterior,
                    marker=dict(color=gris, size=11), customdata=datos[[grupo]],
                    hovertemplate=f"%{{customdata[0]}}<br>{nombre_anterior}: <b>%{{x:.0f}}%</b><extra></extra>")
    fig.add_scatter(x=datos[actual], y=datos["etiqueta"], mode="markers", name=nombre_actual,
                    marker=dict(color=series()[0], size=15), customdata=datos[[grupo]],
                    hovertemplate=f"%{{customdata[0]}}<br>{nombre_actual}: <b>%{{x:.0f}}%</b><extra></extra>")
    minimo = float(pd.concat([datos[actual], datos[anterior]]).min())
    fig.update_xaxes(ticksuffix="%", range=[max(-3, minimo - 10), 104])
    fig.update_yaxes(categoryorder="array", categoryarray=list(datos["etiqueta"]), showgrid=False)
    if umbral is not None:
        fig.add_vline(x=umbral, line_width=1, line_color="#9FAABB" if modo_oscuro() else "#5A6475")

    def ajustar(f):
        f.update_traces(selector=dict(mode="lines"), line_width=3)
        f.update_traces(selector=dict(name=nombre_anterior), marker_size=11)
        f.update_traces(selector=dict(name=nombre_actual), marker_size=15)
    mostrar(fig, max(250, 46 * len(datos) + 110), titulo, ajustar)
    linea = f" La línea vertical marca la regularidad ({umbral:.0f}%)." if umbral is not None else ""
    st.caption(f"Punto gris: {nombre_anterior.lower()} · punto de color: {nombre_actual.lower()}. El tramo es verde si "
               f"la asistencia subió y rojo si bajó.{linea}")


def _linea_guia(fig, datos: pd.DataFrame, x: str, y: str) -> None:
    """Recta de tendencia (mínimos cuadrados) que une la nube de puntos: muestra hacia dónde va la relación."""
    xs, ys = datos[x].astype(float), datos[y].astype(float)
    if xs.nunique() < 2:
        return
    pendiente = ((xs - xs.mean()) * (ys - ys.mean())).sum() / ((xs - xs.mean()) ** 2).sum()
    origen = ys.mean() - pendiente * xs.mean()
    extremos = [float(xs.min()), float(xs.max())]
    fig.add_scatter(x=extremos, y=[origen + pendiente * v for v in extremos], mode="lines", name="Tendencia general",
                    line=dict(color="#9FAABB" if modo_oscuro() else "#7A8494", width=2, dash="dot"),
                    hoverinfo="skip")


# ---------------------------------------------------------------- evolución clase a clase y por estados
def clase_a_clase(clases: pd.DataFrame, titulo: str = "", umbral: float | None = None) -> None:
    """Presencia de cada clase en orden cronológico (área con línea): cómo fue fluyendo la cursada.

    `clases` necesita las columnas fecha, tema, presentes, inscriptos y pct."""
    if clases.empty:
        st.caption(SIN_DATOS)
        return
    datos = clases.sort_values("fecha").copy()
    datos["fecha"] = pd.to_datetime(datos["fecha"])
    datos["tema"] = datos["tema"].fillna("").astype(str).replace("", "Sin tema")
    color = color_serie_unica()
    fig = go.Figure(go.Scatter(
        x=datos["fecha"], y=datos["pct"], mode="lines+markers", name="Presencia", fill="tozeroy",
        line=dict(color=color, width=2.5, shape="spline", smoothing=0.6), marker=dict(color=color, size=8),
        fillcolor=f"rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.16)",
        customdata=datos[["tema", "presentes", "inscriptos"]],
        hovertemplate="%{x|%d/%m/%Y} · %{customdata[0]}<br><b>%{y:.0f}%</b> "
                      "(%{customdata[1]} de %{customdata[2]} presentes)<extra></extra>",
    ))
    if umbral is not None:
        linea_referencia(fig, umbral, f"Regularidad {umbral:.0f}%")
    fig.update_yaxes(range=[0, 104], ticksuffix="%")
    fig.update_xaxes(tickformat="%d/%m")

    def ajustar(f):
        f.update_traces(marker_size=8, line_width=2.5)
    mostrar(fig, 300, titulo, ajustar)


def trayectoria(registros: pd.DataFrame, titulo: str = "", umbral: float | None = None,
                etiqueta: str = "Asistencia acumulada") -> None:
    """Asistencia acumulada clase a clase, con cada punto pintado según el estado de esa clase.

    `registros` necesita fecha y estado (presente, tarde, justificado o ausente)."""
    if registros.empty:
        st.caption(SIN_DATOS)
        return
    datos = registros.sort_values("fecha").copy()
    datos["fecha"] = pd.to_datetime(datos["fecha"])
    datos["Estado"] = datos["estado"].map(ESTADOS_ASISTENCIA).fillna("Ausente")
    datos["acumulado"] = 100 * datos["Estado"].ne("Ausente").expanding().mean()
    fig = go.Figure(go.Scatter(x=datos["fecha"], y=datos["acumulado"], mode="lines", name=etiqueta, showlegend=False,
                               line=dict(color="#9FAABB" if modo_oscuro() else "#7A8494", width=2), hoverinfo="skip"))
    for estado, color in COLORES_ESTADO_ASISTENCIA.items():
        sub = datos[datos["Estado"] == estado]
        if sub.empty:
            continue
        fig.add_scatter(x=sub["fecha"], y=sub["acumulado"], mode="markers", name=estado,
                        marker=dict(color=color, size=11, line=dict(width=1, color=_separador())),
                        hovertemplate=f"%{{x|%d/%m/%Y}}: <b>{estado}</b><br>{etiqueta}: %{{y:.0f}}%<extra></extra>")
    if umbral is not None:
        linea_referencia(fig, umbral, f"Regularidad {umbral:.0f}%")
    fig.update_yaxes(range=[0, 104], ticksuffix="%")
    fig.update_xaxes(tickformat="%d/%m")

    def ajustar(f):
        f.update_traces(selector=dict(mode="markers"), marker_size=11)
    mostrar(fig, 300, titulo, ajustar)


def estados_por_periodo(registros: pd.DataFrame, titulo: str = "", unidad: str = "clases") -> None:
    """Cuántas clases fueron presente, tarde, justificado o ausente en cada semana (o mes), en áreas apiladas."""
    if registros.empty:
        st.caption(SIN_DATOS)
        return
    datos = registros.copy()
    datos["fecha"] = pd.to_datetime(datos["fecha"])
    mensual = (datos["fecha"].max() - datos["fecha"].min()).days > 150
    datos["periodo"] = datos["fecha"].dt.to_period("M" if mensual else "W-SUN").dt.start_time
    datos["Estado"] = datos["estado"].map(ESTADOS_ASISTENCIA).fillna("Ausente")
    tabla = (datos.groupby(["periodo", "Estado"]).size().unstack(fill_value=0)
             .reindex(columns=list(COLORES_ESTADO_ASISTENCIA), fill_value=0))
    fig = go.Figure()
    for estado, color in COLORES_ESTADO_ASISTENCIA.items():
        if not tabla[estado].any():
            continue
        fig.add_scatter(x=tabla.index, y=tabla[estado], name=estado, mode="lines", stackgroup="uno",
                        line=dict(color=color, width=1.5, shape="spline", smoothing=0.5),
                        hovertemplate=("Mes de %{x|%m/%Y}" if mensual else "Semana del %{x|%d/%m}")
                        + f": <b>%{{y}} {unidad}</b><extra>{estado}</extra>")
    fig.update_yaxes(title_text=unidad.capitalize(), rangemode="tozero")
    fig.update_xaxes(tickformat="%m/%Y" if mensual else "%d/%m")

    def ajustar(f):
        f.update_traces(line_width=1.5)
        f.update_layout(hovermode="x unified", margin_b=84)
    mostrar(fig, 300, titulo, ajustar)


def presencia_por_clase(registros: pd.DataFrame) -> pd.DataFrame:
    """De registros_df (alumno x clase) a una fila por clase: presentes, inscriptos y % de presencia."""
    columnas = ["clase_id", "fecha", "tema", "presentes", "inscriptos", "pct"]
    if registros.empty:
        return pd.DataFrame(columns=columnas)
    tabla = (registros.groupby("clase_id")
             .agg(fecha=("fecha", "first"), tema=("tema", "first"), presentes=("presente", "sum"),
                  inscriptos=("presente", "size")).reset_index())
    tabla["presentes"] = tabla["presentes"].astype(int)
    tabla["pct"] = 100 * tabla["presentes"] / tabla["inscriptos"].clip(lower=1)
    return tabla[columnas]
