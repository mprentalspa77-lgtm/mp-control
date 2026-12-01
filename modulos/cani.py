"""Canibalización: retirar una pieza de un equipo (donante) para usarla en otro (receptor). El donante queda «Desmantelado» y se genera la compra de reposición."""
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, ahora, a_fecha, dia_corto, tag, R, A, V, N
from modulos._comun import mostrar_flash, llamar

LIVE = True


def render() -> None:
    mostrar_flash()
    d = c.cargar()
    canib = db.tabla("canibalizaciones", orden="fecha_hora", desc=True)
    provs = [p for p in db.tabla("proveedores", ttl=60) if p.get("activo", "Sí") == "Sí"]
    izq, der = st.columns([1.5, 1])
    with izq.container(key="card_cani_lista"):
        html('<h3>Piezas retiradas</h3><p class="help">Un equipo desmantelado debe recuperar su pieza: después de 7 días sin reponerla pasa a decisiones pendientes.</p>')
        if not canib:
            st.caption("Aún no hay canibalizaciones.")
        for k in canib:
            dias = (ahora() - a_fecha(k["fecha_hora"])).days
            rep = d.repuesto(k["id_repuesto"]) if k.get("id_repuesto") else None
            col = V if k["estado"] == "Pieza repuesta" else A if k["estado"] == "Repuesto recibido" else R if dias >= 7 else A
            a, b = st.columns([4, 1.3], vertical_alignment="center")
            a.markdown(f"**{k['equipo_donante']} → {k['equipo_receptor']}** · {esc(rep['nombre']) if rep else esc(k.get('pieza_otra') or 'pieza')}")
            a.caption(f"{dia_corto(a_fecha(k['fecha_hora']))} · hace {dias} día(s) · {k['registrado_por']}")
            html(tag(k["estado"].upper(), col))
            if k["estado"] != "Pieza repuesta" and b.button("Marcar pieza repuesta", key=f"cani_rep_{k['id_canibalizacion']}"):
                llamar("reponer_pieza", {"p_id": k["id_canibalizacion"]}, ok=f"{k['equipo_donante']} recuperó su pieza y vuelve al patio.")
    with der.container(key="card_cani_form"):
        html('<h3>Registrar canibalización</h3><p class="help">El equipo donante debe estar en el taller o el patio. Se crea la compra de reposición.</p>')
        donantes = [e["codigo_equipo"] for e in d.equipos if e["ubicacion"] not in ("arriendo", "patio-sin", "desm")]
        don = st.selectbox("Equipo donante", donantes, index=None, placeholder="— Elige el equipo —", key="cn_don", format_func=lambda k: f"{k} · {d.equipo(k)['nombre']}")
        rec = st.selectbox("Equipo receptor", [e["codigo_equipo"] for e in d.equipos if e["codigo_equipo"] != don], index=None, placeholder="— Elige el equipo —", key="cn_rec",
                           format_func=lambda k: f"{k} · {d.equipo(k)['nombre']}")
        piezas = [r["id_repuesto"] for r in d.repuestos if r.get("canibalizable") == "Sí"]
        rep = st.selectbox("Pieza (del catálogo)", piezas, index=None, placeholder="— Otra pieza (descríbela abajo) —", key="cn_rep", format_func=lambda k: d.repuesto(k)["nombre"])
        otra = st.text_input("Otra pieza (si no está en el catálogo)", key="cn_otra") if not rep else ""
        cant = st.text_input("Cantidad", value="1", key="cn_cant", max_chars=3)
        prov = st.selectbox("Proveedor de la reposición", [p["id_proveedor"] for p in provs], index=None, placeholder="— Elige el proveedor —", key="cn_prov",
                            format_func=lambda k: next(p["nombre"] for p in provs if p["id_proveedor"] == k))
        if st.button("Registrar canibalización", type="primary", key="cn_ok"):
            r = val.entero(cant, 1)
            errores = [m for ok, m in [(don, "Elige el equipo donante."), (rec, "Elige el equipo receptor."), (rep or otra.strip(), "Elige la pieza o descríbela."),
                                       (r.ok, r.mensaje), (prov, "Elige el proveedor de la reposición.")] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                llamar("registrar_canibalizacion", {"p_donante": don, "p_receptor": rec, "p_id_repuesto": rep, "p_pieza_otra": otra or None,
                                                    "p_cantidad": r.valor, "p_id_proveedor": prov}, ok=f"Canibalización registrada: {don} queda desmantelado y se creó la compra de reposición.")
