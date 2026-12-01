"""Flota de equipos: lista con filtros, ficha por equipo (historial de trazabilidad, mantención y gasto del mes, próxima mantención, tarifa) y alta de equipos."""
from datetime import timedelta
import pandas as pd
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, ahora, a_fecha, estampa, dia_corto, dinero, tag, MESES, R, A, V, N
from modulos._comun import mostrar_flash, flash, pie_exportar

LIVE = True
AZUL = "#6EA8FF"


def _eventos(d, cod: str, jefe: bool) -> list[tuple]:
    """(fecha, etiqueta, color, título, subtítulo) de todo lo que le pasó al equipo."""
    ev = []
    for r in db.tabla("recepciones", filtros={"codigo_equipo": cod}):
        ev.append((a_fecha(r["fecha_registro"]), "RECEPCIÓN", N, f"Recibido en estado <b>{esc(r['estado_fisico'])}</b> · llegó {estampa(a_fecha(r['fecha_llegada_fisica']))} · {r['horometro_h']} h",
                   f"{estampa(a_fecha(r['fecha_registro']))} · {esc(r['registrado_por'])}" + (f" · editado por {esc(r['modificado_por'])}" if r.get("modificado_por") else "")))
    for o in [x for x in d.ordenes if x["codigo_equipo"] == cod]:
        rep = d.repuesto(o["id_repuesto"])
        ev.append((a_fecha(o["fecha_creacion"]), "OT CREADA", N, f"{esc(o['ot'])} · {esc(o['tipo_trabajo'])} ({o['cantidad_plan']} × {esc(rep['nombre'] if rep else o['id_repuesto'])})", f"{estampa(a_fecha(o['fecha_creacion']))} · {esc(o['creada_por'])}"))
        if o.get("fecha_inicio"):
            ev.append((a_fecha(o["fecha_inicio"]), "MANTENCIÓN", A, f"{esc(o['ot'])} iniciada", f"{estampa(a_fecha(o['fecha_inicio']))} · {esc(o.get('iniciada_por') or '')}"))
        if o.get("fecha_termino"):
            ev.append((a_fecha(o["fecha_termino"]), "MANTENCIÓN", V, f"{esc(o['ot'])} completada", f"{estampa(a_fecha(o['fecha_termino']))} · {esc(o.get('completada_por') or '')}"))
    for u in db.tabla("uso_repuestos", filtros={"codigo_equipo": cod}):
        rep = d.repuesto(u["id_repuesto"])
        ev.append((a_fecha(u["fecha_hora"]), "REPUESTO", N, f"{u['cantidad']} × {esc(rep['nombre'] if rep else u['id_repuesto'])}" + (f" · {esc(u['ot'])}" if u.get("ot") else ""), f"{estampa(a_fecha(u['fecha_hora']))} · {esc(u['registrado_por'])}"))
    for k in [x for x in d.contratos if x["codigo_equipo"] == cod and x["estado"] != "Anulado"]:
        ev.append((a_fecha(k["fecha_salida"]), "SALIDA A ARRIENDO", A, f"{esc(k['num_contrato'])} · {esc(k.get('cliente') or '')} · {esc(k.get('destino') or '')} · hasta {dia_corto(a_fecha(k['termino_actual']))}", f"{estampa(a_fecha(k['fecha_salida']))}"))
    for k in db.tabla("canibalizaciones"):
        if cod in (k["equipo_donante"], k["equipo_receptor"]):
            rol = "donó una pieza a" if k["equipo_donante"] == cod else "recibió una pieza de"
            ev.append((a_fecha(k["fecha_hora"]), "CANIBALIZACIÓN", "#E58E26", f"{esc(cod)} {rol} {esc(k['equipo_receptor'] if k['equipo_donante'] == cod else k['equipo_donante'])}", f"{estampa(a_fecha(k['fecha_hora']))} · {esc(k['registrado_por'])}"))
    return sorted(ev, key=lambda x: x[0], reverse=True)


def _ficha(d, cod: str, ub: dict, jefe: bool) -> None:
    e = d.equipo(cod)
    ev = _eventos(d, cod, jefe)
    recs = [x for x in ev if x[1] == "RECEPCIÓN"]
    mant_ok = [o for o in d.ordenes if o["codigo_equipo"] == cod and o["estado"] == "Completada"]
    usos = db.tabla("uso_repuestos", filtros={"codigo_equipo": cod})
    donante = [k for k in db.tabla("canibalizaciones") if k["equipo_donante"] == cod]
    izq, der = st.columns([1.55, 1])
    with izq.container(key="card_trazabilidad"):
        html('<h3>Historial de trazabilidad</h3><p class="help">Todo lo que pasó con este equipo, del más reciente al más antiguo, con quién lo registró.</p>')
        if not ev:
            st.caption("Este equipo aún no tiene movimientos.")
        html("".join(f'<div class="row" style="align-items:flex-start"><div>{tag(t, col)}<div style="margin-top:6px">{titulo}</div><div class="m" style="font-size:12px">{sub}</div></div></div>'
                     for _, t, col, titulo, sub in ev[:40]))
    with izq:
        st.write("")
        with st.container(key="card_horometro"):
            html('<h3>Trazabilidad del horómetro</h3><p class="help">Con cuántas horas salió el equipo en cada arriendo y con cuántas volvió. Al llegar no puede marcar menos de lo que tenía al salir.</p>')
            try:
                tr = db.tabla("vista_trazabilidad_horometro", filtros={"codigo_equipo": cod}, orden="fecha_salida", desc=True)
            except Exception:  # noqa: BLE001
                tr = None
            if tr is None:
                st.warning("Falta ejecutar la migración del Hito final en Supabase (mp_control_cambios_hito3.sql).")
            elif not tr:
                st.caption("Este equipo aún no tiene arriendos registrados.")
            else:
                fm = lambda x: a_fecha(x).strftime("%d-%m-%Y %H:%M") if x else "—"
                st.dataframe(pd.DataFrame([{
                    "Contrato": t["num_contrato"], "Cliente": t["cliente"], "Salió": fm(t["fecha_salida"]),
                    "Horómetro de salida (h)": t["horometro_salida_h"] if t["horometro_salida_h"] is not None else "sin dato",
                    "Llegó": fm(t["fecha_llegada"]) if t["fecha_llegada"] else "sigue en arriendo",
                    "Horómetro de llegada (h)": t["horometro_llegada_h"] if t["horometro_llegada_h"] is not None else "—",
                    "Horas de uso": t["horas_uso"] if t["horas_uso"] is not None else "—",
                    "Días de atraso": t["dias_atraso"] if t["dias_atraso"] is not None else "—",
                    "Corregido por": (f"{t['modificado_por']} · {fm(t['fecha_modificacion'])}" if t.get("modificado_por") else "—")} for t in tr]), width="stretch", hide_index=True)
    with der:
        with st.container(key="card_ficha_resumen"):
            color = {"patio-reg": V, "arriendo": A, "patio-sin": R, "revision": "#E58E26", "taller": AZUL, "desm": N}.get(e["ubicacion"], N)
            html(f'<h3 style="font-size:20px">{esc(cod)}</h3><div class="m">{esc(e["nombre"])}</div><div style="margin:8px 0">{tag(ub.get(e["ubicacion"], e["ubicacion"]).upper(), color)}</div>'
                 f'<div class="kpis" style="grid-template-columns:1fr 1fr"><div class="kpi"><b>{len(recs)}</b><span>Recepciones</span></div><div class="kpi"><b>{len(mant_ok)}</b><span>Mantenciones completadas</span></div>'
                 f'<div class="kpi"><b>{sum(u["cantidad"] for u in usos)}</b><span>Repuestos usados</span></div><div class="kpi"><b>{len(donante)}</b><span>Veces donante</span></div></div>'
                 f'<div class="m" style="font-size:12px">Horómetro: <b>{e["horometro_h"]} h</b> · {"Con QR" if e.get("tiene_qr") == "Sí" else "Sin QR"}</div>')
        st.write("")
        with st.container(key="card_ficha_mes"):
            html('<h3>Mantención y gasto del mes</h3><p class="help">Elige el mes para ver qué repuestos usó este equipo y las mantenciones que se le hicieron.</p>')
            meses, m = [], ahora().replace(day=1)
            for _ in range(6):
                meses.append(m); m = (m - timedelta(days=1)).replace(day=1)
            mes = st.selectbox("Mes", meses, format_func=lambda x: f"{MESES[x.month - 1].capitalize()} de {x.year}", key=f"ficha_mes_{cod}")
            en_mes = lambda f: a_fecha(f) and a_fecha(f).year == mes.year and a_fecha(f).month == mes.month
            mm = [o for o in mant_ok if en_mes(o["fecha_termino"])]
            uu = [u for u in usos if en_mes(u["fecha_hora"])]
            st.markdown(f"**Mantenciones en el mes: {len(mm)}**")
            if not mm:
                st.caption("Sin mantenciones completadas en este mes.")
            for o in mm:
                st.caption(f"{o['ot']} · {o['tipo_trabajo']} · {estampa(a_fecha(o['fecha_termino']))}")
            if not uu:
                st.caption("Sin repuestos usados en este mes.")
            for u in uu:
                rep = d.repuesto(u["id_repuesto"])
                st.caption(f"{u['cantidad']} × {rep['nombre'] if rep else u['id_repuesto']}" + (f" · {dinero(u['cantidad'] * (u.get('precio_unitario_clp') or 0)).replace('&#36;', 'CLP ')}" if jefe else ""))
        st.write("")
        with st.container(key="card_ficha_prox"):
            html('<h3>Próxima mantención</h3>')
            if e["ubicacion"] == "desm":
                st.caption("El equipo está desmantelado.")
            else:
                p = c.proxima_mantencion(d, e)
                intervalo = float(d.cfg.get("intervalo_mantencion_h", 240))
                pct = max(0, min(100, (p["est"] - p["hs"]) / intervalo * 100))
                fecha = (ahora() + timedelta(days=p["resto"] / float(d.cfg.get("horas_uso_dia", 8)))) if p["resto"] > 0 else None
                html(f'<div class="bar" style="margin:10px 0"><i style="width:{pct}%;background:{p["color"]}"></i><b style="left:{(intervalo - float(d.cfg.get("umbral_proxima_h", 48))) / intervalo * 100}%"></b><b style="left:99.5%"></b></div>'
                     f'<div class="m" style="font-size:12px;line-height:1.6">Último servicio a las {int(p["hs"])} h · horómetro {p["est"]} h · próxima a las <b>{int(p["n1"])} h</b> '
                     f'({"faltan " + str(int(p["resto"])) + " h" + (" · ≈ " + dia_corto(fecha)) if p["resto"] > 0 else "pasada por " + str(int(-p["resto"])) + " h"}), luego a las {int(p["n2"])} h.</div>'
                     f'<div style="margin-top:8px">{tag(p["estado"], p["color"])}</div>')
        st.write("")
        with st.container(key="card_ficha_tarifa"):
            html('<h3>Tarifa diaria</h3><p class="help">Sirve para calcular el monto potencial a conciliar. La confirma Administración.</p>')
            if jefe:
                t = st.text_input("Tarifa por día (CLP)", value=str(e["tarifa_diaria_clp"]) if e.get("tarifa_diaria_clp") else "", key=f"tarifa_{cod}", placeholder="Sin tarifa cargada", max_chars=9)
                if st.button("Guardar tarifa", type="primary", key=f"tarifa_ok_{cod}"):
                    r = val.entero(t, 0, val.MSG_ENTERO_0)
                    if not r.ok:
                        st.error(r.mensaje)
                    else:
                        try:
                            db.actualizar("equipos", {"tarifa_diaria_clp": r.valor}, "codigo_equipo", cod)
                            db.bitacora("Flota", "Cambió tarifa diaria", f"{cod} → {r.valor}")
                            flash(f"Tarifa de {cod} guardada.")
                            st.rerun()
                        except Exception as ex:  # noqa: BLE001
                            st.error(db.mensaje_error(ex))
            else:
                st.markdown("Sin tarifa cargada" if not e.get("tarifa_diaria_clp") else "Tarifa definida por gerencia")
                st.caption("Solo la gerencia puede cambiar la tarifa.")


def _alta(d) -> None:
    cats = db.tabla("cat_categorias", ttl=300)
    with st.container(key="card_alta_equipo"):
        html('<h3>Habilitar un equipo nuevo</h3><p class="help">Da de alta un equipo en la flota. Queda disponible en el patio y con su próximo servicio contado desde el horómetro inicial.</p>')
        cat = st.selectbox("Categoría", [x["prefijo"] for x in cats], index=None, placeholder="— Elige la categoría —", key="al_cat", format_func=lambda k: next(x["categoria"] for x in cats if x["prefijo"] == k))
        nums = [int(e["codigo_equipo"].split("-")[1]) for e in d.equipos if cat and e["codigo_equipo"].startswith(cat + "-") and e["codigo_equipo"].split("-")[1].isdigit()]
        codigo = f"{cat}-{(max(nums) if nums else 0) + 1:03d}" if cat else ""
        st.text_input("Código del equipo (automático)", value=codigo, disabled=True, key=f"al_cod_{cat}")
        nombre = st.text_input("Nombre / descripción", key="al_nom", placeholder="Ej. Generador diésel 60 kVA")
        ho = st.text_input("Horómetro inicial (horas)", key="al_ho", placeholder="Solo números enteros", max_chars=7)
        tarifa = st.text_input("Tarifa diaria (CLP, opcional)", key="al_tar", placeholder="Solo números enteros", max_chars=9)
        qr = st.checkbox("El equipo tiene código QR", key="al_qr")
        if st.button("Habilitar equipo", type="primary", key="al_ok"):
            h, t = val.horometro(ho, 0), (val.entero(tarifa, 0, val.MSG_ENTERO_0) if tarifa.strip() else None)
            errores = [m for ok, m in [(cat, "Elige la categoría."), (len(nombre.strip()) >= 3, "Escribe el nombre del equipo."), (h.ok if ho.strip() else False, h.mensaje if ho.strip() else "Escribe el horómetro inicial."),
                                       (t is None or t.ok, t.mensaje if t else "")] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                try:
                    db.insertar("equipos", {"codigo_equipo": codigo, "nombre": nombre.strip(), "id_categoria": cat, "ubicacion": "patio-reg", "horometro_h": h.valor,
                                            "ultimo_servicio_h": h.valor, "tiene_qr": "Sí" if qr else "No", "activo": "Sí", **({"tarifa_diaria_clp": t.valor} if t else {})})
                    db.bitacora("Flota", "Habilitó equipo", f"{codigo} · {nombre.strip()}")
                    for k in ("al_cat", "al_nom", "al_ho", "al_tar", "al_qr"):
                        st.session_state.pop(k, None)
                    flash(f"Equipo {codigo} habilitado: ya está disponible en el patio.")
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(db.mensaje_error(e))


def render() -> None:
    mostrar_flash()
    d = c.cargar()
    jefe = st.session_state["usuario"]["jefe"]
    ub = {u["codigo"]: u["etiqueta"] for u in db.tabla("cat_ubicaciones", ttl=300)}
    pie_exportar("flota")
    tabs = st.tabs(["Flota y ficha"] + (["Habilitar equipo"] if jefe else []))
    with tabs[0]:
        filas = []
        for e in d.equipos:
            ct = d.contrato_vigente(e["codigo_equipo"])
            p = c.proxima_mantencion(d, e) if e["ubicacion"] != "desm" else None
            filas.append({"Equipo": e["codigo_equipo"], "Nombre": e["nombre"], "Ubicación": ub.get(e["ubicacion"], e["ubicacion"]), "Cliente": ct["cliente"] if ct else "—",
                          "Contrato": ct["num_contrato"] if ct else "—", "Horómetro (h)": e["horometro_h"], "Próxima mantención": p["estado"] if p else "—"})
        sel_ubic = st.multiselect("Filtrar por ubicación", sorted({f["Ubicación"] for f in filas}), placeholder="Todas las ubicaciones")
        st.dataframe(pd.DataFrame([f for f in filas if not sel_ubic or f["Ubicación"] in sel_ubic]), width="stretch", hide_index=True)
        cod = st.selectbox("Ver la ficha de un equipo", [e["codigo_equipo"] for e in d.equipos], index=None, placeholder="— Elige un equipo —", key="ficha_equipo",
                           format_func=lambda k: f"{k} · {d.equipo(k)['nombre']}")
        if cod:
            _ficha(d, cod, ub, jefe)
    if jefe:
        with tabs[1]:
            _alta(d)
