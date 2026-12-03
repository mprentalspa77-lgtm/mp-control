"""Exportar a Excel (copias de seguridad e informes, de solo lectura) y Cargar planilla (solo gerencia, con controles para no duplicar ni equivocarse).
Regla de oro: lo que se ingresa en los formularios YA queda guardado en la base de datos. La planilla sirve únicamente para cargar datos que
no están en la app (por ejemplo, un lote histórico)."""
import io
import urllib.request
import pandas as pd
import streamlit as st
from core import calculos as c, db, planillas as pl, reportes
from core.ui import html, esc, ahora
from modulos._comun import MIME_XLSX, boton_exportar, flash, mostrar_flash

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
    ex = {
        "Recepciones": {(r["codigo_equipo"], r["horometro_h"]) for r in db.tabla("recepciones", "codigo_equipo,horometro_h", orden="fecha_registro", desc=True, limite=2000)},
        "Uso_Repuestos": {(u["id_repuesto"], u["codigo_equipo"], u["cantidad"], u.get("ot") or "", pl.minuto(u["fecha_hora"]))
                          for u in db.tabla("uso_repuestos", "id_repuesto,codigo_equipo,cantidad,ot,fecha_hora", orden="fecha_hora", desc=True, limite=2000)},
        "Compras": {(pl.minuto(k["fecha_hora"]), k["id_repuesto"], k["cantidad"], k.get("id_proveedor")) for k in d.compras},
        "Ajustes_Inventario": {(pl.minuto(a["fecha_hora"]), a["id_repuesto"], a["stock_contado"]) for a in d.ajustes},
    }
    return pl.Catalogos(equipos={e["codigo_equipo"] for e in d.equipos}, repuestos={r["id_repuesto"] for r in d.repuestos},
                        ordenes={o["ot"]: o["id_repuesto"] for o in d.ordenes}, proveedores=provs,
                        estados_fisicos={x["estado_fisico"] for x in db.tabla("cat_estados_fisicos", ttl=300)},
                        minimo_horometro=minimo, stock={r["id_repuesto"]: r.get("stock_actual") for r in d.repuestos}, existentes=ex)


def _descargar(jefe: bool) -> None:
    with st.container(key="card_exp_top"):
        html('<h3>Exportar a Excel</h3><p class="help">Descarga los datos de la app en archivos .xlsx, que abren Excel, Google Sheets o LibreOffice. Son copias de <b>solo lectura</b>: sirven como respaldo o informe. '
             'Cada descarga queda registrada en la bitácora. No se exportan contraseñas ni credenciales. Los operarios tienen su propio botón en cada pantalla, sin montos en pesos.</p>')
        st.download_button("⬇ Descargar libro completo (todas las hojas)", lambda: reportes.libro_completo(jefe), file_name=f"MP_Control_libro_completo_{ahora().strftime('%Y%m%d')}.xlsx",
                           mime=MIME_XLSX, type="primary", key="exp_libro", on_click=lambda: db.bitacora("Exportación", "Exportó el libro completo", ""))
        st.caption("Lo que se ingresa en la app queda guardado en la base de datos al instante. La app NO escribe en Google Sheets: la planilla de Google no se actualiza sola.")
    st.write("")
    claves = [k for k, (_, _, solo) in reportes.REPORTES.items() if jefe or not solo]
    for i in range(0, len(claves), 5):
        cols = st.columns(5)
        for col, clave in zip(cols, claves[i:i + 5]):
            titulo, desc, _ = reportes.REPORTES[clave]
            with col.container(key=f"card_exp_{clave}"):
                html(f'<h3 style="font-size:16px">{esc(titulo)}</h3><p class="help" style="min-height:92px">{esc(desc)}</p>')
                boton_exportar(clave, key=f"expc_{clave}")


def _guardar(filas: list[pl.Fila]) -> list[tuple]:
    """Guarda fila por fila con las MISMAS funciones de los formularios. Devuelve (hoja, fila, guardada, mensaje)."""
    res = []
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
            res.append((f.hoja, f.n, True, "Guardada"))
        except Exception as e:  # noqa: BLE001
            res.append((f.hoja, f.n, False, db.mensaje_error(e)))
    return res


def _informe_carga(res: list[tuple], errores: list[str]) -> bytes:
    filas = pd.DataFrame([{"Hoja": h, "Fila": n, "Resultado": "Guardada" if ok else "NO guardada", "Mensaje": m} for h, n, ok, m in res])
    rechazadas = pd.DataFrame({"Filas rechazadas antes de guardar": errores}) if errores else pd.DataFrame({"Filas rechazadas antes de guardar": ["Ninguna"]})
    return pl.construir_excel({"Resultado": filas if len(filas) else pd.DataFrame({"Hoja": []}), "Rechazadas": rechazadas})


def _cargar(d) -> None:
    cat = _catalogos(d)
    resultado = st.session_state.pop("carga_resultado", None)
    if resultado:
        ok, mal = sum(1 for r in resultado["res"] if r[2]), sum(1 for r in resultado["res"] if not r[2])
        (st.success if not mal else st.warning)(f"Carga terminada: {ok} fila(s) guardada(s)" + (f" y {mal} no se pudieron guardar (ver el informe)." if mal else "."))
        st.download_button("Descargar el informe de esta carga", _informe_carga(resultado["res"], resultado["errores"]), file_name=f"MP_Control_informe_carga_{ahora().strftime('%Y%m%d_%H%M')}.xlsx",
                           mime=MIME_XLSX, key="carga_informe")
    with st.container(key="card_carga"):
        html('<h3>Cargar una planilla (solo gerencia)</h3><p class="help"><b>Antes de cargar:</b> lo que ya ingresaste en los formularios está guardado; no lo cargues otra vez. '
             'La carga es para datos que NO están en la app. Un archivo exportado desde la app no se puede volver a cargar (se rechaza como «ya existe»).</p>')
        html('<div class="m" style="font-size:13px;line-height:1.7">Controles: 1) revisión fila por fila con las mismas reglas de los formularios · 2) se rechazan filas repetidas o que ya existen · '
             f'3) se rechazan fechas futuras · 4) máximo {pl.MAX_FILAS_POR_CARGA} filas por carga · 5) debes escribir CARGAR para confirmar · 6) queda un informe de la carga y el registro en la bitácora.</div>')
        st.download_button("Descargar plantilla vacía", pl.plantilla(cat), file_name="MP_Control_plantilla_carga.xlsx", mime=MIME_XLSX, key="carga_plantilla")
        archivo = st.file_uploader("Planilla Excel (.xlsx)", type=["xlsx"], key="carga_archivo")
        origen, nombre = archivo, (archivo.name if archivo else "")
        url = st.secrets.get("SHEETS_URL", "")
        if url and st.button("…o leer la planilla de Google Sheets de MP Rental (solo lectura)", key="carga_sheets"):
            try:
                id_hoja = url.split("/d/")[1].split("/")[0]
                with urllib.request.urlopen(f"https://docs.google.com/spreadsheets/d/{id_hoja}/export?format=xlsx", timeout=20) as r:
                    st.session_state["carga_origen"] = io.BytesIO(r.read())
                st.session_state["carga_nombre"] = "Google Sheets"
            except Exception:  # noqa: BLE001
                st.error("No se pudo leer la planilla de Google Sheets. Revisa que esté compartida como «Cualquiera con el enlace: lector».")
        origen = origen or st.session_state.get("carga_origen")
        nombre = nombre or st.session_state.get("carga_nombre", "")
        if archivo is None and not st.session_state.get("carga_origen"):
            return
        try:
            hojas = pl.leer(origen)
        except Exception:  # noqa: BLE001
            st.error("No se pudo leer el archivo. Debe ser un Excel (.xlsx).")
            return
        if not hojas:
            st.warning("El archivo no tiene ninguna hoja conocida (Recepciones, Uso_Repuestos, Compras, Ajustes_Inventario).")
            return
        total_filas = sum(len(df) for df in hojas.values())
        if total_filas > pl.MAX_FILAS_POR_CARGA:
            st.error(f"El archivo tiene {total_filas} filas y el máximo por carga es {pl.MAX_FILAS_POR_CARGA}. Divídelo en partes más pequeñas.")
            return
        resultado_val = {h: pl.validar(h, df, cat) for h, df in hojas.items()}
        todas = [f for fs in resultado_val.values() for f in fs]
        buenas = [f for f in todas if f.valida]
        st.markdown(f"**{len(todas)} filas leídas · {len(buenas)} correctas · {len(todas) - len(buenas)} con errores**")
        for h, fs in resultado_val.items():
            st.caption(f"{h}: {len([f for f in fs if f.valida])} de {len(fs)} filas correctas")
        errores = pl.mensajes(todas)
        if errores:
            with st.expander(f"Ver los {len(errores)} errores (corrígelos en la planilla y vuelve a subirla)", expanded=True):
                st.markdown("\n".join(f"- {m}" for m in errores))
        if not buenas:
            return
        with st.expander("Vista previa de las filas correctas"):
            st.dataframe(pd.DataFrame([{"Hoja": f.hoja, "Fila": f.n, **{k: v for k, v in f.payload.items() if k != "p_desde_planilla"}} for f in buenas]), width="stretch", hide_index=True)
        st.download_button("Descargar un respaldo ANTES de cargar (recomendado)", lambda: reportes.libro_completo(True), file_name=f"MP_Control_respaldo_previo_{ahora().strftime('%Y%m%d_%H%M')}.xlsx",
                           mime=MIME_XLSX, key="carga_respaldo")
        conf = st.text_input(f"Para guardar las {len(buenas)} filas correctas, escribe CARGAR", key="carga_conf", placeholder="CARGAR")
        if st.button(f"Guardar las {len(buenas)} filas correctas", type="primary", key="carga_guardar", disabled=conf.strip().upper() != "CARGAR"):
            res = _guardar(buenas)
            ok = sum(1 for r in res if r[2])
            db.bitacora("Exportación", "Cargó planilla", f"{nombre or 'archivo'}: {ok} guardadas, {len(res) - ok} con error, {len(todas) - len(buenas)} rechazadas")
            try:
                db.insertar("cargas_planilla", {"fecha_hora": ahora().isoformat(), "usuario": st.session_state["usuario"]["usuario"], "archivo": nombre or "archivo",
                                                "filas_leidas": len(todas), "filas_guardadas": ok, "filas_con_error": len(todas) - ok,
                                                "detalle": "; ".join(f"{h}: {sum(1 for r in res if r[0] == h and r[2])}" for h in hojas)})
            except Exception:  # noqa: BLE001
                pass
            st.session_state.pop("carga_origen", None)
            st.session_state["carga_resultado"] = {"res": res, "errores": errores}
            st.rerun()


def render() -> None:
    mostrar_flash()
    jefe = st.session_state["usuario"]["jefe"]
    if not jefe:
        _descargar(False)
        return
    d = c.cargar()
    t1, t2 = st.tabs(["Descargar reportes", "Cargar planilla"])
    with t1:
        _descargar(True)
    with t2:
        _cargar(d)
