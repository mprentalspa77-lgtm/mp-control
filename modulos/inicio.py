"""Pantalla «Pulso de la operación» — réplica del prototipo HTML, ahora con datos reales de Supabase."""
import streamlit as st
from core import calculos as c
from core.ui import (html, esc, dinero, tag, barra, duracion, estampa, ahora, a_fecha, ir_a, R, A, V)

LIVE = True  # se refresca sola cada 30 s


def render() -> None:
    d = c.cargar()
    jefe = st.session_state["usuario"]["jefe"]
    now = ahora()

    # ---- aviso de mantenciones ----
    am = c.alertas_mantencion(d)
    if am:
        with st.container(key="card_alerta_mant"):
            izq, der = st.columns([4, 1], vertical_alignment="center")
            n = len(am)
            partes = [f"{x['f']['codigo_equipo']} (" + (f"faltan {int(x['p']['resto'])} h" if x["p"]["resto"] > 0 else f"pasado por {int(-x['p']['resto'])} h") + ")" for x in am[:4]]
            extra = f" · y {n - 4} más" if n > 4 else ""
            izq.markdown(f"**{n} equipo{'s' if n > 1 else ''} necesita{'n' if n > 1 else ''} mantención pronto**")
            izq.caption(" · ".join(partes) + extra)
            if der.button("Ver próximas mantenciones", key="ir_prox", type="primary", width="stretch"):
                ir_a("proximas")
        st.write("")

    # ---- dinero en juego / decisión sugerida ----
    sin = sorted([e for e in d.equipos if e["ubicacion"] == "patio-sin"], key=lambda e: a_fecha(e.get("patio_sin_desde")) or now)
    dias_de = lambda e: int((now - (a_fecha(e.get("patio_sin_desde")) or now)).total_seconds() // 86400)
    dias = sum(dias_de(e) for e in sin)
    monto = sum(dias_de(e) * e["tarifa_diaria_clp"] for e in sin if e.get("tarifa_diaria_clp"))
    sin_tarifa = len([e for e in sin if not e.get("tarifa_diaria_clp")])

    col1, col2 = st.columns([1.3, 1])
    with col1.container(key="card_dinero"):
        html('<div class="m" style="font-weight:700;letter-spacing:.08em;font-size:12px">DINERO EN JUEGO HOY</div>'
             f'<div class="d" style="font-size:48px;margin:8px 0">{dias} días <span class="g" style="font-size:20px">de arriendo sin respaldo</span></div>')
        if sin:
            html(f'<p style="margin:0 0 8px;font-weight:700">Monto potencial a conciliar: <span class="g">{dinero(monto) if monto else "sin tarifa cargada"}</span>'
                 + (f' <span class="m" style="font-weight:400;font-size:12px">· falta tarifa en {sin_tarifa} equipo{"s" if sin_tarifa > 1 else ""}</span>' if sin_tarifa and monto else "") + "</p>")
            nombres = ", ".join(e["codigo_equipo"] for e in sin)
            html(f'<p class="m" style="line-height:1.6;margin:0">{esc(nombres)} {"están" if len(sin) > 1 else "está"} en el patio sin registrarse. '
                 'No es pérdida confirmada: es lo que podría cobrarse de más si no se verifica la devolución contra el contrato.</p>')
            if st.button("Registrar ahora", key="ir_recep", type="primary"):
                ir_a("recepcion")
        else:
            html('<p class="m" style="line-height:1.6;margin:0">Todo el patio está registrado. No hay arriendo en riesgo.</p>')

    with col2.container(key="card_decision"):
        html('<div class="m" style="font-weight:700;letter-spacing:.08em;font-size:12px">DECISIÓN SUGERIDA</div>')
        bajos = c.bajo_minimo(d)
        if bajos:
            low = bajos[0]
            id_r, proy = low["id_repuesto"], c.proyectado(d, low)
            viernes = "viernes" if (now.weekday() + 1) % 7 < 5 else "lunes"
            ot = next((o for o in d.ordenes if o["estado"] != "Completada" and o["id_repuesto"] == id_r and low["stock_actual"] < c.falta_ot(d, o)), None)
            cam = c.en_camino(d, id_r)
            html(f'<h3 style="font-size:19px;margin:10px 0">Compra {c.sugerido(d, low)} × {esc(low["nombre"].lower())} antes del {viernes}</h3>'
                 f'<p class="m" style="line-height:1.5;margin:0">'
                 + (f'La orden {esc(ot["ot"])} necesita {c.falta_ot(d, ot)} y actualmente solo hay {low["stock_actual"]}. ' if ot else "")
                 + f'Hoy hay {low["stock_actual"]}, las mantenciones programadas consumirán {c.consumo_programado(d, id_r)}'
                 + (f' y vienen {cam} en camino' if cam else "")
                 + f': quedarías en {proy} con mínimo {low["stock_minimo"]}.</p>')
            if c.compra_pendiente(d, id_r):
                if st.button("Ya está en Compras · ver orden", key="ir_comp1", width="stretch"):
                    ir_a("compras")
            elif st.button("Derivar a Compras", key="ir_comp2", type="primary", width="stretch"):
                # El módulo Compras (Persona B) crea la orden: exige elegir proveedor (regla ck_compras_proveedor).
                st.session_state["compra_sugerida"] = {"id_repuesto": id_r, "cantidad": c.sugerido(d, low),
                                                      "origen": "Alerta de mínimo", "detalle": f"Proyectado {proy} · mínimo {low['stock_minimo']}"}
                ir_a("compras")
        else:
            html('<h3 style="font-size:19px;margin:10px 0">Sin compras urgentes</h3>'
                 '<p class="m">Ningún repuesto quedará bajo su mínimo con las mantenciones programadas.</p>')

    # ---- decisiones pendientes (solo gerencia) ----
    if jefe:
        n = c.total_decisiones(c.decisiones(d))
        if n:
            st.write("")
            with st.container(key="card_decisiones"):
                izq, der = st.columns([4, 1], vertical_alignment="center")
                izq.markdown(f"**Tienes {n} {'decisiones pendientes' if n > 1 else 'decisión pendiente'}**")
                izq.caption("Devoluciones sin registrar, compras por aprobar, equipos en revisión y diferencias de inventario.")
                if der.button("Abrir decisiones pendientes", key="ir_dec", type="primary", width="stretch"):
                    ir_a("decisiones")

    # ---- reloj del patio / radar de stock ----
    st.write("")
    izq, der = st.columns(2)
    reloj = [(e, "sin", None) for e in sin] + [(e, "rev", None) for e in d.equipos if e["ubicacion"] == "revision"]
    for r in d.recepciones[:2]:
        e = d.equipo(r["codigo_equipo"])
        if e and e["ubicacion"] != "revision":
            reloj.append((e, "ok", a_fecha(r["fecha_registro"])))

    with izq.container(key="card_reloj"):
        html('<h3>Reloj del patio</h3><p class="help">Rojo = urgente · ámbar = en curso · verde = al día. Siempre con texto.</p>')
        if not reloj:
            html('<p class="m">No hay equipos esperando en el patio.</p>')
        filas = ""
        for e, t, ts in reloj:
            ct = d.contrato_vigente(e["codigo_equipo"])
            cli = f" · {esc(ct['cliente'])}" if ct and ct.get("cliente") and t == "sin" else ""
            if t == "ok":
                sub = "registrado " + estampa(ts)
            elif t == "rev":
                sub = "espera decisión del jefe"
            else:
                sub = duracion(now - (a_fecha(e.get("patio_sin_desde")) or now)) + " en patio"
            etiqueta = tag("SIN REGISTRO", R) if t == "sin" else tag("EN REVISIÓN", "#E58E26") if t == "rev" else tag("REGISTRADO", V)
            filas += f'<div class="row"><div><b>{esc(e["codigo_equipo"])}</b><div class="m" style="font-size:12px">{sub}{cli}</div></div>{etiqueta}</div>'
        if filas:
            html(filas)

    with der.container(key="card_radar"):
        html('<h3>Radar de stock vs. mínimo</h3><p class="help">La línea clara marca el mínimo de cada repuesto.</p>')
        items = c.stock_controlado(d)
        if items:
            mx = max([i["stock_actual"] for i in items] + [i["stock_minimo"] for i in items]) * 1.1
            html("".join(f'<div style="margin-bottom:14px"><div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:5px">'
                         f'<span>{esc(i["nombre"])}</span><span class="m">{i["stock_actual"]} de mín. {i["stock_minimo"]}</span></div>'
                         f'{barra(i["stock_actual"], i["stock_minimo"], mx)}</div>' for i in items))
        else:
            html('<p class="m">Aún no hay repuestos con stock controlado.</p>')
