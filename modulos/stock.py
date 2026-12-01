"""Stock en vivo: stock contra mínimo, stock proyectado, ingreso de repuestos y conteo físico. Se refresca solo cada 30 s."""
import streamlit as st
from core import calculos as c, validaciones as val
from core.ui import html, esc, tag, barra, a_fecha, estampa, R, A, V, N
from modulos._comun import mostrar_flash, llamar, pie_exportar

LIVE = True


def _estado(r):
    s, m = r["stock_actual"], r["stock_minimo"]
    return ("URGENTE", R) if s < m * .6 else ("BAJO MÍNIMO", A) if s < m else ("AL DÍA", V)


def render() -> None:
    mostrar_flash()
    pie_exportar("inventario")
    d = c.cargar()
    items = c.stock_controlado(d)
    izq, der = st.columns([1.8, 1])
    with izq:
        with st.container(key="card_stock_vivo"):
            html('<h3>Stock en vivo</h3><p class="help">Se actualiza solo cada 30 s: cuando bodega registra un uso o un ingreso, aparece aquí. Verde sobre el mínimo, ámbar bajo el mínimo, rojo urgente.</p>')
            if not items:
                st.info("Aún no hay repuestos con stock controlado.")
            mx = max([i["stock_actual"] for i in items] + [i["stock_minimo"] for i in items] + [1]) * 1.1
            for r in items:
                txt, col = _estado(r)
                html(f'<div style="margin-bottom:16px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><b>{esc(r["nombre"])}</b>{tag(txt, col)}</div>'
                     f'{barra(r["stock_actual"], r["stock_minimo"], mx)}<div class="m" style="font-size:12px;margin-top:4px">{r["stock_actual"]} unidades · mínimo {r["stock_minimo"]}</div></div>')
        st.write("")
        with st.container(key="card_stock_proy"):
            html('<h3>Stock proyectado tras las mantenciones</h3><p class="help">Stock de hoy, menos lo que consumirán las órdenes pendientes, más lo que viene en camino (compras aprobadas). La línea clara es el mínimo.</p>')
            for r in items:
                proy, cons, cam = c.proyectado(d, r), c.consumo_programado(d, r["id_repuesto"]), c.en_camino(d, r["id_repuesto"])
                bajo = proy < r["stock_minimo"]
                sug = c.sugerido(d, r)
                html(f'<div style="margin-bottom:16px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><b>{esc(r["nombre"])}</b>'
                     f'{tag("FALTARÁ", R) if bajo else tag("ALCANZA", V)}</div>{barra(max(proy, 0), r["stock_minimo"], mx)}'
                     f'<div class="m" style="font-size:12px;margin-top:4px">{r["stock_actual"]} hoy − {cons} programados + {cam} en camino = {proy} · mínimo {r["stock_minimo"]}'
                     + (f' · sugerido pedir {sug}' if sug else "") + '</div></div>')
    with der:
        opciones = [r["id_repuesto"] for r in items]
        nombre = lambda k: next(r["nombre"] for r in items if r["id_repuesto"] == k)
        with st.container(key="card_ingreso"):
            html('<h3>Ingreso de repuestos</h3><p class="help">Al llegar una compra o entrega, súmala al stock. Si viene de una orden de Compras, usa «Marcar recibida» allá.</p>')
            rep = st.selectbox("Repuesto", opciones, index=None, placeholder="— Elige el repuesto —", key="ing_rep", format_func=nombre)
            cant = st.text_input("Cantidad", key="ing_cant", placeholder="Solo números enteros", max_chars=5)
            if st.button("Registrar ingreso", type="primary", key="ing_ok"):
                r = val.entero(cant, 1)
                if not rep: st.error("Elige el repuesto.")
                elif not r.ok: st.error(r.mensaje)
                else: llamar("ingresar_repuesto", {"p_id_repuesto": rep, "p_cantidad": r.valor}, ok=f"Ingreso registrado: {r.valor} × {nombre(rep)}.")
        st.write("")
        with st.container(key="card_conteo"):
            html('<h3>Conteo físico</h3><p class="help">Cuenta lo que hay en la estantería. Si no calza con el sistema queda una diferencia para que Juan la revise: el stock no cambia hasta que la apruebe.</p>')
            rep2 = st.selectbox("Repuesto", opciones, index=None, placeholder="— Elige el repuesto —", key="con_rep", format_func=nombre)
            cont = st.text_input("Cantidad contada", key="con_cant", placeholder="Solo números enteros", max_chars=5)
            if rep2:
                st.caption(f"Sistema: {next(r['stock_actual'] for r in items if r['id_repuesto'] == rep2)}")
            if st.button("Registrar conteo", type="primary", key="con_ok"):
                r = val.entero(cont, 0)
                if not rep2: st.error("Elige el repuesto.")
                elif not r.ok: st.error(r.mensaje)
                else: llamar("registrar_conteo", {"p_id_repuesto": rep2, "p_contado": r.valor}, ok="Conteo registrado: quedó pendiente de revisión por gerencia.")
            st.caption("Últimos conteos")
            for a in sorted(d.ajustes, key=lambda x: x["fecha_hora"], reverse=True)[:5]:
                rr = d.repuesto(a["id_repuesto"])
                dif = a["stock_contado"] - a["stock_sistema"]
                col = {"Pendiente": A, "Aplicado": V}.get(a["estado"], N)
                html(f'<div class="row"><div><b>{esc(rr["nombre"] if rr else a["id_repuesto"])}</b><div class="m" style="font-size:12px">sistema {a["stock_sistema"]} · contado {a["stock_contado"]} ({dif:+d}) · {estampa(a_fecha(a["fecha_hora"]))} · {esc(a["registrado_por"])}</div></div>{tag(a["estado"].upper(), col)}</div>')
