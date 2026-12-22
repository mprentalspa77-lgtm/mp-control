"""Compras y sugerencias: indicador de reposición (arriba) y órdenes de compra Pendiente → Aprobada → Recibida, con proveedor y factura."""
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, tag, a_fecha, dia_corto, dinero, R, A, V, N
from modulos._comun import mostrar_flash, llamar, flash
from modulos._indicadores_ui import bloque_reposicion

LIVE = True
COLOR = {"Pendiente": A, "Aprobada": "#6EA8FF", "Recibida": V}


def _fila(d, k, jefe, provs) -> None:
    rep = d.repuesto(k["id_repuesto"])
    prov = next((p["nombre"] for p in provs if p["id_proveedor"] == k.get("id_proveedor")), "—")
    monto = (k.get("precio_unitario_clp") or 0) * k["cantidad"]
    a, b = st.columns([4, 2.2], vertical_alignment="center")
    a.markdown(f"**#{k['id_compra']} · {k['cantidad']} × {rep['nombre'] if rep else k['id_repuesto']}**")
    a.caption(f"{k['origen']}" + (f" · {k['detalle']}" if k.get("detalle") else "") + f" · {prov} · {dia_corto(a_fecha(k['fecha_hora']))}"
              + (f" · {dinero(monto).replace('&#36;', 'CLP ')}" if jefe else "") + (f" · factura {k['nro_factura']}" if k.get("nro_factura") else ""))
    html(tag(k["estado"].upper(), COLOR.get(k["estado"], N)))
    if k["estado"] == "Pendiente":
        if jefe:
            x, y = b.columns(2)
            if x.button("Aprobar", type="primary", key=f"cp_ap_{k['id_compra']}"):
                llamar("aprobar_compra", {"p_id": k["id_compra"], "p_aprobar": True}, ok=f"Compra #{k['id_compra']} aprobada.")
            if y.button("Rechazar", key=f"cp_re_{k['id_compra']}"):
                llamar("aprobar_compra", {"p_id": k["id_compra"], "p_aprobar": False}, ok=f"Compra #{k['id_compra']} rechazada.")
        else:
            b.caption("Espera la aprobación de gerencia")
    elif k["estado"] == "Aprobada":
        fac = b.text_input("N° de factura", key=f"cp_fac_{k['id_compra']}", placeholder="N° de factura", label_visibility="collapsed")
        if b.button("Marcar recibida", type="primary", key=f"cp_rec_{k['id_compra']}"):
            if not fac.strip():
                st.error("El número de factura es obligatorio.")
            else:
                llamar("recibir_compra", {"p_id": k["id_compra"], "p_factura": fac}, ok=f"Compra #{k['id_compra']} recibida: el stock ya se actualizó.")


def render() -> None:
    mostrar_flash()
    bloque_reposicion()
    st.write("")
    d = c.cargar()
    jefe = st.session_state["usuario"]["jefe"]
    provs = [p for p in db.tabla("proveedores", ttl=60) if p.get("activo", "Sí") == "Sí"]
    izq, der = st.columns([1.6, 1])
    with izq.container(key="card_ordenes"):
        html('<h3>Órdenes de compra</h3><p class="help">Una compra nace pendiente, la gerencia la aprueba y, al llegar, se marca recibida con su factura (el stock sube solo).</p>')
        grupos = {"Pendientes": [k for k in d.compras if k["estado"] == "Pendiente"], "Aprobadas": [k for k in d.compras if k["estado"] == "Aprobada"],
                  "Recibidas": sorted([k for k in d.compras if k["estado"] == "Recibida"], key=lambda k: k["fecha_hora"], reverse=True)}
        tabs = st.tabs([f"{n} ({len(v)})" for n, v in grupos.items()])
        for tab, lista in zip(tabs, grupos.values()):
            with tab:
                if not lista:
                    st.caption("No hay órdenes en este estado.")
                if len(lista) > 12:
                    st.caption(f"Se muestran 12 de {len(lista)}; el detalle completo está en Exportar a Excel.")
                for k in lista[:12]:
                    _fila(d, k, jefe, provs)
    with der.container(key="card_nueva_compra"):
        sug = st.session_state.pop("compra_sugerida", None)
        if sug:
            st.session_state["np_rep"], st.session_state["np_cant"] = sug["id_repuesto"], str(sug["cantidad"])
        html('<h3>Nueva compra</h3><p class="help">' + ("Viene sugerida desde una alerta: elige el proveedor y envíala." if sug else "Pide un repuesto. La gerencia la aprueba.") + '</p>')
        rep = st.selectbox("Repuesto", [r["id_repuesto"] for r in d.repuestos], index=None, placeholder="— Elige el repuesto —", key="np_rep", format_func=lambda k: d.repuesto(k)["nombre"])
        cant = st.text_input("Cantidad", key="np_cant", placeholder="Solo números enteros", max_chars=5)
        precio = st.text_input("Precio unitario (CLP, opcional)", key="np_precio", placeholder="Si lo dejas vacío usa el del repuesto", max_chars=9) if jefe else ""
        prov = st.selectbox("Proveedor", [p["id_proveedor"] for p in provs], index=None, placeholder="— Elige el proveedor —", key="np_prov", format_func=lambda k: next(p["nombre"] for p in provs if p["id_proveedor"] == k))
        det = st.text_input("Detalle (opcional)", key="np_det")
        if st.button("Crear compra", type="primary", key="np_ok"):
            r = val.entero(cant, 1)
            p = val.entero(precio, 0, val.MSG_ENTERO_0) if precio.strip() else None
            errores = [m for ok, m in [(rep, "Elige el repuesto."), (r.ok, r.mensaje), (p is None or p.ok, p.mensaje if p else ""), (prov, "Elige el proveedor.")] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                llamar("crear_compra", {"p_id_repuesto": rep, "p_cantidad": r.valor, "p_precio": p.valor if p else None, "p_origen": "Alerta de mínimo" if sug else "Sugerencia manual",
                                        "p_detalle": det or (sug["detalle"] if sug else None), "p_id_proveedor": prov}, ok="Compra creada: queda pendiente de aprobación.")
        if jefe:
            with st.expander("Agregar proveedor"):
                nombre = st.text_input("Nombre del proveedor", key="pv_nombre")
                if st.button("Guardar proveedor", key="pv_ok"):
                    if len(nombre.strip()) < 3:
                        st.error("Escribe el nombre del proveedor.")
                    else:
                        existentes = [int(p["id_proveedor"].split("-")[1]) for p in db.tabla("proveedores", ttl=0) if p["id_proveedor"].startswith("PRV-")]
                        try:
                            db.insertar("proveedores", {"id_proveedor": f"PRV-{(max(existentes) if existentes else 0) + 1:03d}", "nombre": nombre.strip(), "activo": "Sí"})
                            flash(f"Proveedor «{nombre.strip()}» agregado.")
                            st.rerun()
                        except Exception as e:  # noqa: BLE001
                            st.error(db.mensaje_error(e))
