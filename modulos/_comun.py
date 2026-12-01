"""Piezas compartidas por las pantallas: mensajes de resultado, botón de exportar, ejecución segura de funciones SQL."""
from __future__ import annotations
import streamlit as st
from core import db, reportes

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def flash(msg: str, tipo: str = "ok") -> None:
    """Deja un mensaje para mostrarlo después del próximo `st.rerun()`."""
    st.session_state.setdefault("_flash", []).append((tipo, msg))


def mostrar_flash() -> None:
    for tipo, msg in st.session_state.pop("_flash", []):
        (st.success if tipo == "ok" else st.warning if tipo == "aviso" else st.error)(msg)


def llamar(funcion: str, parametros: dict, ok: str | None = None, recargar: bool = True):
    """Ejecuta una función SQL. Si falla muestra el mensaje real; si funciona deja el aviso y recarga la pantalla."""
    try:
        res = db.rpc(funcion, parametros)
    except Exception as e:  # noqa: BLE001
        st.error(db.mensaje_error(e))
        return None
    if ok:
        flash(ok)
    if recargar:
        st.rerun()
    return res


def boton_exportar(clave: str, etiqueta: str = "⬇ Exportar a Excel", key: str | None = None) -> None:
    """Botón de descarga de una sección. El archivo se arma solo al hacer clic y la descarga queda en la bitácora."""
    jefe = st.session_state["usuario"]["jefe"]
    titulo, _, solo_jefe = reportes.REPORTES[clave]
    if solo_jefe and not jefe:
        return
    st.download_button(etiqueta, lambda: reportes.construir(clave, jefe), file_name=reportes.nombre_archivo(clave), mime=MIME_XLSX,
                       key=key or f"exp_{clave}", on_click=lambda: db.bitacora("Exportación", f"Exportó {titulo}", ""))


def pie_exportar(clave: str) -> None:
    """Línea «Descarga los datos de esta sección» con el botón a la derecha, como en el prototipo."""
    a, b = st.columns([5, 1.3], vertical_alignment="center")
    a.markdown('<div style="text-align:right;color:#A9B4CF;font-size:12px">Descarga los datos de esta sección</div>', unsafe_allow_html=True)
    with b:
        boton_exportar(clave, key=f"pie_{clave}")
