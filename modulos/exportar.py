"""Exportar a Excel (salida) y Cargar planilla (entrada). Mismas columnas en los dos sentidos y mismas reglas que los formularios."""
import io
import urllib.request
import pandas as pd
import streamlit as st
from core import calculos as c, db, planillas as pl, reportes
from core.ui import html, esc, ahora
from modulos._comun import MIME_XLSX, boton_exportar

LIVE = False


def _catalogos(d) -> pl.Catalogos:
    try:
        salidas = {x["num_contrato"]: x["horometro_salida_h"] for x in db.tabla("contratos", "num_contrato,horometro_salida_h")}
    except Exception:  # noqa: BLE001
        salidas = {}
    minimo = {}
    for e in d.equipos:
        ct = d.contrato_vigente(e["codigo_equipo"])
        sal = salidas.get(ct["num_contrato"]) if ct else None
        minimo[e["codigo_equipo"]] = int(sal if sal is not None else (e.get("horometro_h") or 0))
    try:
        provs = {p["id_proveedor"] for p in db.tabla("proveedores", ttl=60)}
    except Exception:  # noqa: BLE001
        provs = set()
    return pl.Catalogos(equipos={e["codigo_equipo"] for e in d.equipos}, repuestos={r["id_repuesto"] for r in d.repuestos},
                        ordenes={o["ot"]: o["id_repuesto"] for o in d.ordenes}, proveedores=provs,
                        estados_fisicos={x["estado_fisico"] for x in db.tabla("cat_estados_fisicos", ttl=300)},
                        minimo_horometro=minimo, stock={r["id_repuesto"]: r.get("stock_actual") for r in d.repuestos})


def _descargar(jefe: bool) -> None:
    with st.container(key="card_exp_top"):
        html('<h3>Exportar a Excel</h3><p class="help">Descarga los datos de la app en archivos .xlsx, que abren Excel, Google Sheets o LibreOffice. Cada descarga queda registrada en la bitácora. '
             'No se exportan contraseñas ni credenciales. Los operarios tienen su propio botón en cada pantalla, sin montos en pesos.</p>')
        st.download_button("⬇ Descargar libro completo (todas las hojas)", lambda: reportes.libro_completo(jefe), file_name=f"MP_Control_libro_completo_{ahora().strftime('%Y%m%d')}.xlsx",
                           mime=MIME_XLSX, type="primary", key="exp_libro", on_click=lambda: db.bitacora("Exportación", "Exportó el libro completo", ""))
    st.write("")
    claves = [k for k, (_, _, solo) in reportes.REPORTES.items() if jefe or not solo]
    for i in range(0, len(claves), 5):
        cols = st.columns(5)
        for col, clave in zip(cols, claves[i:i + 5]):
            titulo, desc, _ = reportes.REPORTES[clave]
            with col.container(key=f"card_exp_{clave}"):
                html(f'<h3 style="font-size:16px">{esc(titulo)}</h3><p class="help" style="min-height:92px">{esc(desc)}</p>')
                boton_exportar(clave, key=f"expc_{clave}")


def _guardar(filas: list[pl.Fila]) -> tuple[int, list[str]]:
    ok, fallos = 0, []
    usuario = st.session_state["usuario"]["usuario"]
    for f in filas:
        try:
            if f.hoja == "Recepciones":
                db.rpc("registrar_recepcion", f.payload)
            elif f.hoja == "Uso_Repuestos":
                db.rpc("registrar_uso_repuesto", f.payload)
            elif f.hoja == "Compras":
                db.insertar("compras", {k: v for k, v in f.payload.items() if v is not None})
            else:
                db.insertar("ajustes_inventario", {**{k: v for k, v in f.payload.items() if v is not None}, "registrado_por": usuario,
                                                   "fecha_hora": f.payload.get("fecha_hora") or ahora().isoformat()})
            ok += 1
        except Exception as e:  # noqa: BLE001
            fallos.append(f"Fila {f.n} ({f.hoja}): {db.mensaje_error(e)}")
    return ok, fallos


def _cargar(d) -> None:
    cat = _catalogos(d)
    with st.container(key="card_carga"):
        html('<h3>Cargar una planilla</h3><p class="help">Sube el libro con las hojas Recepciones, Uso_Repuestos, Compras o Ajustes_Inventario. '
             'Antes de guardar se revisa fila por fila con las mismas reglas de los formularios; solo se guardan las filas correctas.</p>')
        st.download_button("Descargar plantilla vacía", pl.plantilla(cat), file_name="MP_Control_plantilla_carga.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="carga_plantilla")
        archivo = st.file_uploader("Planilla Excel (.xlsx)", type=["xlsx"], key="carga_archivo")
        origen = archivo
        url = st.secrets.get("SHEETS_URL", "")
        if url and st.button("…o leer la planilla de Google Sheets de MP Rental", key="carga_sheets"):
            try:
                id_hoja = url.split("/d/")[1].split("/")[0]
                with urllib.request.urlopen(f"https://docs.google.com/spreadsheets/d/{id_hoja}/export?format=xlsx", timeout=20) as r:
                    import io
                    origen = io.BytesIO(r.read())
                st.session_state["carga_origen"] = origen
            except Exception:  # noqa: BLE001
                st.error("No se pudo leer la planilla de Google Sheets. Revisa que esté compartida como «Cualquiera con el enlace: lector».")
        origen = origen or st.session_state.get("carga_origen")
        if archivo is None and not st.session_state.get("carga_origen"):
            st.session_state.pop("carga", None)
            return
        try:
            hojas = pl.leer(origen)
        except Exception:  # noqa: BLE001
            st.error("No se pudo leer el archivo. Debe ser un Excel (.xlsx).")
            return
        if not hojas:
            st.warning("El archivo no tiene ninguna hoja conocida (Recepciones, Uso_Repuestos, Compras, Ajustes_Inventario).")
            return
        resultado = {h: pl.validar(h, df, cat) for h, df in hojas.items()}
        todas = [f for fs in resultado.values() for f in fs]
        buenas = [f for f in todas if f.valida]
        st.markdown(f"**{len(todas)} filas leídas · {len(buenas)} correctas · {len(todas) - len(buenas)} con errores**")
        for h, fs in resultado.items():
            st.caption(f"{h}: {len([f for f in fs if f.valida])} de {len(fs)} filas correctas")
        errores = pl.mensajes(todas)
        if errores:
            with st.expander(f"Ver los {len(errores)} errores (corrígelos en la planilla y vuelve a subirla)", expanded=True):
                st.markdown("\n".join(f"- {m}" for m in errores))
        if buenas:
            with st.expander("Vista previa de las filas correctas"):
                st.dataframe(pd.DataFrame([{"Hoja": f.hoja, "Fila": f.n, **{k: v for k, v in f.payload.items() if k != "p_desde_planilla"}} for f in buenas]),
                             width="stretch", hide_index=True)
            if st.button(f"Guardar las {len(buenas)} filas correctas", type="primary", key="carga_guardar"):
                ok, fallos = _guardar(buenas)
                db.bitacora("Exportación", "Cargó planilla", f"{ok} filas guardadas")
                st.session_state.pop("carga_origen", None)
                st.success(f"Se guardaron {ok} filas.")
                for m in fallos:
                    st.error(m)


def render() -> None:
    d = c.cargar()
    jefe = st.session_state["usuario"]["jefe"]
    t1, t2 = st.tabs(["Descargar reportes", "Cargar planilla"])
    with t1:
        _descargar(jefe)
    with t2:
        _cargar(d)
