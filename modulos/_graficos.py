"""Gráficos de barras y líneas con estilo corporativo (sin gráficos circulares)."""
import altair as alt
import pandas as pd
import streamlit as st

ORO, TEXTO, GRIS = "#D9B26A", "#A9B4CF", "rgba(243,238,227,.10)"


def _estilo(ch: alt.Chart) -> alt.Chart:
    return (ch.configure(background="transparent").configure_view(stroke=None)
            .configure_axis(labelColor=TEXTO, titleColor=TEXTO, gridColor=GRIS, domainColor=GRIS, tickColor=GRIS, labelFontSize=12, titleFontSize=12)
            .configure_title(color="#F3EEE3"))


def barras_horizontales(df: pd.DataFrame, categoria: str, valor: str, titulo_eje: str, formato: str = ",.0f", alto: int | None = None) -> None:
    if df.empty:
        st.caption("Sin datos para mostrar.")
        return
    ch = alt.Chart(df).mark_bar(color=ORO, cornerRadiusEnd=3).encode(
        y=alt.Y(f"{categoria}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=230)),
        x=alt.X(f"{valor}:Q", title=titulo_eje, axis=alt.Axis(format=formato)),
        tooltip=[alt.Tooltip(f"{categoria}:N"), alt.Tooltip(f"{valor}:Q", format=formato, title=titulo_eje)],
    ).properties(width="container", height=alto or max(120, 34 * len(df)))
    st.altair_chart(_estilo(ch), theme=None)


def barras_por_mes(df: pd.DataFrame, valor: str, titulo_eje: str, formato: str = ",.0f") -> None:
    ch = alt.Chart(df).mark_bar(color=ORO, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("mes:N", title=None, sort=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{valor}:Q", title=titulo_eje, axis=alt.Axis(format=formato)),
        tooltip=[alt.Tooltip("mes:N", title="Mes"), alt.Tooltip(f"{valor}:Q", format=formato, title=titulo_eje)],
    ).properties(width="container", height=240)
    st.altair_chart(_estilo(ch), theme=None)
