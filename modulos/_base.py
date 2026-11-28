"""Pieza común de las pantallas que aún están en construcción."""
import pandas as pd
import streamlit as st
from core import db
from core.ui import html, esc


def en_construccion(titulo: str, que_hara: list[str], tablas: list[tuple[str, str]], orden: tuple | None = None) -> None:
    with st.container(key="card_construccion"):
        html(f'<h3>{esc(titulo)}</h3><p class="help">Esta pantalla está en construcción. Va a permitir:</p>')
        html('<div class="m" style="line-height:1.8">' + "".join(f"• {esc(t)}<br>" for t in que_hara) + "</div>")
    for tabla, nombre in tablas:
        st.write("")
        st.caption(f"Vista provisoria · {nombre} (datos reales de Supabase)")
        try:
            filas = db.tabla(tabla, orden=orden[0] if orden else None, desc=bool(orden and orden[1]), limite=200)
            st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)
        except Exception as e:  # noqa: BLE001
            st.warning(f"No se pudo leer «{tabla}»: {db.mensaje_error(e)}")


def solo_gerencia() -> None:
    with st.container(key="card_solo_jefe"):
        html('<h3>Acceso solo para gerencia</h3><p class="m" style="line-height:1.6">Esta sección corresponde a Juan o al dueño. '
             'Si necesitas corregir algo, usa «Pedir eliminación» y él lo revisa.</p>')
