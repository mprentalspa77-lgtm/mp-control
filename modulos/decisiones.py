"""Decisiones pendientes (gerencia): todo lo que espera una decisión, ordenado de lo que más plata detiene a lo que se puede esperar."""
import streamlit as st
from core import calculos as c, db
from core.ui import html, esc, ahora, a_fecha, dia_corto, dinero, tag, ir_a, R, A, V, N
from modulos._comun import mostrar_flash, llamar, pie_exportar

LIVE = True


def _seccion(clave: str, titulo: str, n: int, ayuda: str):
    cont = st.container(key=f"card_dec_{clave}")
    with cont:
        html(f'<h3>{esc(titulo)} <span class="m" style="font-size:14px">({n})</span></h3><p class="help">{esc(ayuda)}</p>')
    return cont


def _fila(izq_html: str, botones: list[tuple[str, str, object]], ancho: tuple = (6, 2.6)) -> None:
    a, b = st.columns(list(ancho), vertical_alignment="center")
    a.markdown(izq_html, unsafe_allow_html=True)
    cols = b.columns(len(botones)) if botones else []
    for col, (texto, key, accion) in zip(cols, botones):
        if col.button(texto, key=key, type="primary" if botones.index((texto, key, accion)) == 0 else "secondary", width="stretch"):
            accion()


def render() -> None:
    mostrar_flash()
    pie_exportar("decisiones")
    d = c.cargar()
    dec = c.decisiones(d)
    total = c.total_decisiones(dec)
    now = ahora()
    with st.container(key="card_dec_total"):
        html(f'<div class="d" style="font-size:40px">{total} <span class="g" style="font-size:20px">decisiones pendientes</span></div>'
             '<p class="m" style="margin:6px 0 0">Ordenadas de lo que más plata detiene a lo que se puede esperar. Cada caso tiene un botón de acción.</p>')
    if total == 0:
        st.success("No hay nada pendiente. Todo al día.")

    def sub(txt): return f'<div class="m" style="font-size:12px">{txt}</div>'

    if dec["sin"]:
        with _seccion("sin", "Devoluciones sin registrar", len(dec["sin"]), "Equipos que ya están en el patio pero el sistema sigue contando como arrendados. Confirma la devolución contra el contrato antes de facturar."):
            for e in dec["sin"]:
                dias = int((now - (a_fecha(e.get("patio_sin_desde")) or now)).total_seconds() // 86400)
                ct = d.contrato_vigente(e["codigo_equipo"])
                pot = dias * e["tarifa_diaria_clp"] if e.get("tarifa_diaria_clp") else None
                _fila(f'**{e["codigo_equipo"]}** {esc(e["nombre"])} {tag(f"{dias} DÍAS SIN RESPALDO", R)}' + sub(
                    f'{esc(ct["cliente"]) if ct else "—"} · contrato terminó el {dia_corto(a_fecha(ct["termino_actual"])) if ct else "—"}' + (f' · potencial a conciliar {dinero(pot)}' if pot else " · sin tarifa cargada")),
                    [("Registrar recepción", f"dc_sin_{e['codigo_equipo']}", lambda: ir_a("recepcion"))])
    if dec["venc"]:
        with _seccion("venc", "Contratos vencidos sin devolución", len(dec["venc"]), "El contrato ya terminó y el equipo no volvió. Confirma con el cliente si lo devolvió o si extendió el arriendo."):
            for k in dec["venc"]:
                dias = max(1, (now - a_fecha(k["termino_actual"])).days)
                def ext(k=k): st.session_state["ct_sel"] = k["num_contrato"]; ir_a("contratos")
                _fila(f'**{k["codigo_equipo"]}** {esc(k.get("equipo_nombre") or "")} {tag(f"VENCIDO HACE {dias} DÍAS", R)}' + sub(f'{esc(k["cliente"])} · contrato terminó el {dia_corto(a_fecha(k["termino_actual"]))}'),
                      [("Registrar recepción", f"dc_venc_r_{k['num_contrato']}", lambda: ir_a("recepcion")), ("Extender contrato", f"dc_venc_e_{k['num_contrato']}", ext)])
    if dec["por"]:
        with _seccion("por", "Contratos por vencer", len(dec["por"]), "Vencen en los próximos días: avisa al cliente o extiende."):
            for k in dec["por"]:
                dias = max(0, (a_fecha(k["termino_actual"]) - now).days)
                def ext(k=k): st.session_state["ct_sel"] = k["num_contrato"]; ir_a("contratos")
                _fila(f'**{k["codigo_equipo"]}** {tag(f"VENCE EN {dias} DÍAS", A)}' + sub(f'{esc(k["cliente"])} · termina {dia_corto(a_fecha(k["termino_actual"]))}'), [("Extender contrato", f"dc_por_{k['num_contrato']}", ext)])
    if dec["rev"]:
        with _seccion("rev", "Equipos en revisión", len(dec["rev"]), "Llegaron con daño o no operativos. Decide si quedan disponibles o van al taller."):
            for e in dec["rev"]:
                _fila(f'**{e["codigo_equipo"]}** {esc(e["nombre"])} {tag("EN REVISIÓN", "#E58E26")}' + sub(esc(e.get("motivo_revision") or "sin motivo registrado")),
                      [("Enviar a taller", f"dc_rev_t_{e['codigo_equipo']}", lambda e=e: llamar("resolver_revision", {"p_codigo": e["codigo_equipo"], "p_destino": "taller"}, ok=f"{e['codigo_equipo']} pasó al taller.")),
                       ("Disponible en patio", f"dc_rev_p_{e['codigo_equipo']}", lambda e=e: llamar("resolver_revision", {"p_codigo": e["codigo_equipo"], "p_destino": "patio-reg"}, ok=f"{e['codigo_equipo']} quedó disponible en el patio."))])
    if dec["mp"]:
        with _seccion("mp", "Mantenciones por horómetro", len(dec["mp"]), "Equipos que ya cumplieron o están por cumplir sus horas de servicio y no tienen una orden abierta."):
            for x in dec["mp"]:
                f, p = x["f"], x["p"]
                def crear(f=f): st.session_state["ot_pref"] = f["codigo_equipo"]; ir_a("mant")
                _fila(f'**{f["codigo_equipo"]}** {esc(f["nombre"])} {tag(p["estado"], p["color"])}' + sub(f'horómetro estimado {p["est"]} h · próximo servicio a las {int(p["n1"])} h ({"faltan " + str(int(p["resto"])) if p["resto"] > 0 else "pasado por " + str(int(-p["resto"]))} h)'),
                      [("Crear OT", f"dc_mp_{f['codigo_equipo']}", crear)])
    if dec["bloq"]:
        with _seccion("bloq", "Órdenes de trabajo bloqueadas", len(dec["bloq"]), "No se pueden iniciar: el equipo está fuera del taller o falta el repuesto."):
            for x in dec["bloq"]:
                o = x["o"]
                motivo = "el equipo sigue fuera del taller" if x["motivo"] == "recep" else "falta el repuesto"
                _fila(f'**{o["ot"]}** {esc(o["tipo_trabajo"])} {tag("BLOQUEADA", A)}' + sub(f'{o["codigo_equipo"]} · {motivo}'),
                      [("Ver", f"dc_bloq_{o['ot']}", lambda x=x: ir_a("recepcion" if x["motivo"] == "recep" else "compras"))])
    if dec["comp"]:
        with _seccion("comp", "Compras por aprobar", len(dec["comp"]), "Pedidos que esperan tu visto bueno."):
            for k in dec["comp"]:
                rep = d.repuesto(k["id_repuesto"])
                _fila(f'**#{k["id_compra"]}** {k["cantidad"]} × {esc(rep["nombre"] if rep else k["id_repuesto"])} {tag("PENDIENTE", A)}' + sub(f'{esc(k["origen"])} · {esc(k.get("detalle") or "")}'),
                      [("Aprobar", f"dc_cp_a_{k['id_compra']}", lambda k=k: llamar("aprobar_compra", {"p_id": k["id_compra"], "p_aprobar": True}, ok=f"Compra #{k['id_compra']} aprobada.")),
                       ("Rechazar", f"dc_cp_r_{k['id_compra']}", lambda k=k: llamar("aprobar_compra", {"p_id": k["id_compra"], "p_aprobar": False}, ok=f"Compra #{k['id_compra']} rechazada."))])
    if dec["fal"]:
        with _seccion("fal", "Repuestos que faltarán", len(dec["fal"]), "Quedarán bajo su mínimo con las mantenciones programadas y aún no hay compra."):
            for r in dec["fal"]:
                def der(r=r): st.session_state["compra_sugerida"] = {"id_repuesto": r["id_repuesto"], "cantidad": c.sugerido(d, r), "origen": "Alerta de mínimo", "detalle": f"Proyectado {c.proyectado(d, r)} · mínimo {r['stock_minimo']}"}; ir_a("compras")
                _fila(f'**{esc(r["nombre"])}** {tag("FALTARÁ", R)}' + sub(f'hoy {r["stock_actual"]} · proyectado {c.proyectado(d, r)} · mínimo {r["stock_minimo"]} · sugerido pedir {c.sugerido(d, r)}'), [("Derivar a Compras", f"dc_fal_{r['id_repuesto']}", der)])
    if dec["aju"]:
        with _seccion("aju", "Diferencias de inventario", len(dec["aju"]), "El conteo físico no calza con el sistema. Si lo aplicas, el stock cambia al valor contado."):
            for a in dec["aju"]:
                rep = d.repuesto(a["id_repuesto"])
                dif = a["stock_contado"] - a["stock_sistema"]
                _fila(f'**{esc(rep["nombre"] if rep else a["id_repuesto"])}** {tag(f"{dif:+d}", A)}' + sub(f'sistema {a["stock_sistema"]} · contado {a["stock_contado"]} · {esc(a["registrado_por"])}'),
                      [("Aplicar ajuste", f"dc_aj_a_{a['id_ajuste']}", lambda a=a: llamar("resolver_ajuste", {"p_id": a["id_ajuste"], "p_aplicar": True}, ok="Ajuste aplicado: el stock quedó en el valor contado.")),
                       ("Rechazar", f"dc_aj_r_{a['id_ajuste']}", lambda a=a: llamar("resolver_ajuste", {"p_id": a["id_ajuste"], "p_aplicar": False}, ok="Ajuste rechazado."))])
    if dec["des"]:
        with _seccion("des", "Equipos desmantelados hace 7 días o más", len(dec["des"]), "Entregaron una pieza y aún no la recuperan."):
            for k in dec["des"]:
                dias = (now - a_fecha(k["fecha_hora"])).days
                _fila(f'**{k["equipo_donante"]}** {tag(f"DESMANTELADO HACE {dias} DÍAS", R)}' + sub(f'donó a {k["equipo_receptor"]} · estado {esc(k["estado"])}'), [("Ver canibalización", f"dc_des_{k['id_canibalizacion']}", lambda: ir_a("cani"))])
    if dec["acc"]:
        with _seccion("acc", "Accesos y eliminaciones", dec["acc"], "Solicitudes de acceso o de eliminación esperando respuesta."):
            _fila(f'**{dec["acc"]}** solicitud(es) pendiente(s)', [("Abrir usuarios y accesos", "dc_acc", lambda: ir_a("usuarios"))])
