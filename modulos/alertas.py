"""Alertas de mínimo: repuestos que quedarán bajo su mínimo, con la cantidad sugerida. El mínimo solo lo edita la gerencia."""
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, tag, barra, R, A, V
from modulos._comun import mostrar_flash, llamar

LIVE = True


def render() -> None:
    mostrar_flash()
    d = c.cargar()
    jefe = st.session_state["usuario"]["jefe"]
    provs = [p for p in db.tabla("proveedores", ttl=60) if p.get("activo", "Sí") == "Sí"]
    bajos = c.bajo_minimo(d)
    with st.container(key="card_alertas"):
        html('<h3>Repuestos que quedarán bajo su mínimo</h3><p class="help">Stock de hoy, menos lo que consumirán las órdenes pendientes, más lo que viene en camino. Cantidad sugerida = mínimo − proyectado.</p>')
        if not bajos:
            st.success("Ningún repuesto quedará bajo su mínimo con las mantenciones programadas.")
        for r in bajos:
            proy, sug = c.proyectado(d, r), c.sugerido(d, r)
            pend = c.compra_pendiente(d, r["id_repuesto"])
            a, b = st.columns([4, 2], vertical_alignment="center")
            a.markdown(f"**{r['nombre']}** · hoy {r['stock_actual']} · proyectado {proy} · mínimo {r['stock_minimo']}")
            a.caption(f"Sugerido pedir {sug} " + ("· ya hay una compra pendiente de aprobar" if pend else ""))
            if pend:
                html(tag("COMPRA PENDIENTE", A))
            else:
                prov = b.selectbox("Proveedor", [p["id_proveedor"] for p in provs], index=None, placeholder="Proveedor", key=f"al_prov_{r['id_repuesto']}",
                                   format_func=lambda k: next(p["nombre"] for p in provs if p["id_proveedor"] == k), label_visibility="collapsed")
                if b.button(f"Derivar a Compras ({sug})", type="primary", key=f"al_der_{r['id_repuesto']}"):
                    if not prov:
                        st.error("Elige un proveedor.")
                    else:
                        llamar("crear_compra", {"p_id_repuesto": r["id_repuesto"], "p_cantidad": sug, "p_precio": r.get("precio_unitario_clp"), "p_origen": "Alerta de mínimo",
                                                "p_detalle": f"Proyectado {proy} · mínimo {r['stock_minimo']}", "p_id_proveedor": prov}, ok=f"Compra de {sug} × {r['nombre']} enviada a Compras para aprobación.")
    st.write("")
    with st.container(key="card_minimos"):
        html('<h3>Stock mínimo por repuesto</h3><p class="help">' + ("Solo la gerencia puede cambiar el mínimo." if jefe else "El mínimo lo define la gerencia. Aquí solo puedes verlo.") + '</p>')
        items = c.stock_controlado(d)
        if not jefe:
            html("".join(f'<div class="row"><b>{esc(r["nombre"])}</b><span class="m">mínimo {r["stock_minimo"]} · hoy {r["stock_actual"]}</span></div>' for r in items))
            return
        rep = st.selectbox("Repuesto", [r["id_repuesto"] for r in items], index=None, placeholder="— Elige el repuesto —", key="mn_rep",
                           format_func=lambda k: f"{d.repuesto(k)['nombre']} · mínimo actual {d.repuesto(k)['stock_minimo']}")
        nuevo = st.text_input("Nuevo stock mínimo", key=f"mn_val_{rep}", placeholder="Solo números enteros", max_chars=4)
        if st.button("Guardar mínimo", type="primary", key="mn_ok"):
            r = val.entero(nuevo, 0)
            if not rep: st.error("Elige el repuesto.")
            elif not r.ok: st.error(r.mensaje)
            else:
                try:
                    db.actualizar("repuestos", {"stock_minimo": r.valor}, "id_repuesto", rep)
                    db.bitacora("Bodega", "Cambió stock mínimo", f"{d.repuesto(rep)['nombre']} → {r.valor}")
                    from modulos._comun import flash
                    flash(f"Mínimo de {d.repuesto(rep)['nombre']} actualizado a {r.valor}.")
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(db.mensaje_error(e))
