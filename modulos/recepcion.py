"""Recepción de equipos: registrar (foto, estado, horómetro validado, hora real de llegada) y editar registros con trazabilidad."""
from datetime import datetime, time
import pandas as pd
import streamlit as st
from core import calculos as c, db, fotos, validaciones as val
from core.ui import html, esc, ahora, a_fecha, duracion, dia_corto, dinero, TZ

LIVE = False  # formulario: no se refresca solo para no borrar lo que se está escribiendo


def _salidas() -> dict:
    """Horómetro con el que salió cada contrato (si la migración del Hito final aún no se ejecutó, devuelve vacío)."""
    try:
        return {x["num_contrato"]: x["horometro_salida_h"] for x in db.tabla("contratos", "num_contrato,horometro_salida_h")}
    except Exception:  # noqa: BLE001
        return {}


def _etiqueta(d, e) -> str:
    ct = d.contrato_vigente(e["codigo_equipo"])
    txt = f"{e['codigo_equipo']} · {e['nombre']}" + (f" · {ct['cliente']}" if ct and ct.get("cliente") else "")
    if e["ubicacion"] == "patio-sin":
        txt += f" · {duracion(ahora() - (a_fecha(e.get('patio_sin_desde')) or ahora()))} en patio"
    return txt


def _selector_hora(prefijo: str, por_defecto: datetime):
    """Fecha y hora real de llegada. Devuelve un datetime con zona horaria."""
    a, b = st.columns(2)
    f = a.date_input("Fecha de llegada", value=por_defecto.date(), max_value=ahora().date(), key=f"{prefijo}_f", format="DD/MM/YYYY")
    h = b.time_input("Hora de llegada", value=time(por_defecto.hour, por_defecto.minute), key=f"{prefijo}_h", step=300)
    return datetime.combine(f, h).replace(tzinfo=TZ)


def _estado_mensaje(txt: str) -> None:
    if txt:
        st.markdown(f":red[{txt}]")


def _registrar(d, estados) -> None:
    pendientes = sorted([e for e in d.equipos if e["ubicacion"] in ("arriendo", "patio-sin")], key=lambda e: (e["ubicacion"] != "patio-sin", e["codigo_equipo"]))
    if st.session_state.get("recep_ok"):
        st.success(st.session_state.pop("recep_ok"))
    if st.session_state.get("recep_aviso"):
        st.warning(st.session_state.pop("recep_aviso"))
    por_codigo = {e["codigo_equipo"]: e for e in pendientes}
    izq, der = st.columns([1.3, 1])
    with izq.container(key="card_recep"):
        html('<h3>Registrar equipo</h3><p class="help">Elige el equipo de la lista. Aparecen solo los que están fuera del taller. Foto obligatoria (se comprime y se borra sola a los 14 días).</p>')
        if not pendientes:
            st.info("No hay equipos en arriendo ni en el patio esperando registro.")
            return
        codigo = st.selectbox("Equipo", list(por_codigo), index=None, placeholder="— Elige un equipo —", key="rec_equipo",
                              format_func=lambda k: ("⚠ " if por_codigo[k]["ubicacion"] == "patio-sin" else "") + _etiqueta(d, por_codigo[k]))
        sel = por_codigo.get(codigo)
        minimo, salio = 0, None
        if sel:
            ct = d.contrato_vigente(codigo)
            sal = _salidas().get(ct["num_contrato"]) if ct else None
            minimo = int(sal if sal is not None else sel["horometro_h"])
            if ct:
                fin = a_fecha(ct["termino_actual"])
                st.caption(f"{ct['num_contrato']} · {ct['destino']}. Contrato {'terminó el ' if fin < ahora() else 'vence el '}{dia_corto(fin)}.")
                salio = a_fecha(ct["fecha_salida"])
            st.info(f"Salió {('el ' + dia_corto(salio) + ' ') if salio else ''}con **{minimo} h** de horómetro. Al llegar no puede marcar menos.")
        estado = st.selectbox("Estado físico al llegar", list(estados), index=None, placeholder="— Elige el estado —", key="rec_estado")
        ho_txt = st.text_input("Horómetro de llegada (horas)", key=f"rec_ho_{codigo}", placeholder="Solo números enteros, ej. 1000", max_chars=7)
        ho = val.horometro(ho_txt, minimo) if ho_txt.strip() else None
        if ho is not None and not ho.ok:
            _estado_mensaje(ho.mensaje)
        indicar = st.checkbox("Indicar la hora real de llegada (si el equipo llegó antes de este registro)", key="rec_indicar")
        llegada = None
        if indicar:
            base = (a_fecha(sel.get("patio_sin_desde")) if sel and sel.get("patio_sin_desde") else ahora())
            llegada = _selector_hora("rec_ll", base)
            st.caption("El sistema no puede saber cuándo llegó el equipo: esta hora la declara quien lo recibe. Con ella se mide la demora en registrarlo.")
        foto = st.camera_input("Foto del equipo (obligatoria)", key="rec_cam")
        subida = st.file_uploader("…o sube una foto desde el equipo", type=["jpg", "jpeg", "png", "webp"], key="rec_file")
        obs = st.text_area("Observaciones (opcional)", key="rec_obs")
        en_patio = st.checkbox("Confirmo que el equipo está físicamente en el patio", key="rec_patio")

        if st.button("Registrar recepción", type="primary", key="rec_guardar"):
            archivo = foto or subida
            errores = []
            if not sel: errores.append("Elige el equipo.")
            if not estado: errores.append("Elige el estado físico.")
            if ho is None: errores.append("Escribe el horómetro de llegada.")
            elif not ho.ok: errores.append(ho.mensaje)
            if llegada and llegada > ahora(): errores.append("La hora de llegada no puede estar en el futuro.")
            if llegada and salio and llegada < salio: errores.append("La hora de llegada no puede ser anterior a la salida del equipo.")
            if not archivo: errores.append("La foto es obligatoria.")
            if not en_patio: errores.append("Confirma que el equipo está en el patio.")
            for e in errores:
                st.error(e)
            if not errores:
                ruta = None
                try:
                    ruta = fotos.subir(codigo, archivo)   # se comprime y se guarda en el bucket privado
                    res = db.rpc("registrar_recepcion", {"p_codigo_equipo": codigo, "p_estado_fisico": estado, "p_horometro": ho.valor,
                                                         "p_observaciones": obs or None, "p_foto_url": ruta,
                                                         "p_fecha_llegada": llegada.isoformat() if llegada else None})
                    destino = "queda en revisión: Juan decide" if res.get("requiere_revision") else "queda disponible en el patio"
                    msg = (f"Recepción registrada: {codigo} {destino}. Salió con {res['horometro_salida_h']} h y llegó con {ho.valor} h "
                           f"({res['horas_uso']} h de uso).")
                    if res.get("contrato_cerrado"):
                        msg += f" Contrato {res['contrato_cerrado']} cerrado."
                    aviso = []
                    if res.get("dias_atraso"):
                        cobro = (f" Cobro por atraso: CLP {res['cobro_atraso_clp']:,}.".replace(",", ".") if res.get("tarifa_cargada") else " (el equipo no tiene tarifa cargada)")
                        aviso.append(f"Llegó con {res['dias_atraso']} día(s) de atraso respecto del contrato.{cobro}")
                    if res.get("demora_registro_min", 0) >= 60:
                        aviso.append(f"Se registró {duracion(pd.Timedelta(minutes=res['demora_registro_min']).to_pytimedelta())} después de su llegada.")
                    for k in ("rec_equipo", "rec_estado", "rec_cam", "rec_file", "rec_obs", "rec_patio", "rec_indicar"):
                        st.session_state.pop(k, None)
                    st.session_state["recep_ok"] = msg
                    if aviso:
                        st.session_state["recep_aviso"] = " ".join(aviso)
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    if ruta:
                        fotos.quitar(ruta)   # no dejar una foto huérfana si el registro falló
                    st.error(f"No se pudo registrar: {e if isinstance(e, ValueError) else db.mensaje_error(e)}")

    with der.container(key="card_recep_info"):
        html('<h3>Cómo funciona</h3><p class="help">Un equipo registrado a tiempo es un cobro justo y una decisión a tiempo.</p>')
        html('<div class="m" style="line-height:1.7;font-size:13px">• El horómetro de llegada <b>no puede ser menor</b> al de salida. Solo se aceptan números enteros.<br>'
             '• Si llegó con <b>daño visible</b> o <b>no operativo</b>, pasa a revisión y decide el jefe.<br>'
             '• El contrato vigente se <b>cierra solo</b> y se calculan los <b>días de atraso</b> contra la fecha de término.<br>'
             '• Si te equivocaste, usa «Registros recientes y edición»: queda anotado quién cambió qué y cuándo.</div>')


def _editar(d, estados) -> None:
    filas = db.tabla("recepciones", orden="id_recepcion", desc=True, limite=30)
    if not filas:
        st.info("Aún no hay recepciones registradas.")
        return
    jefe = st.session_state["usuario"]["jefe"]
    tabla = pd.DataFrame([{
        "N°": f["id_recepcion"], "Equipo": f["codigo_equipo"], "Llegó": a_fecha(f["fecha_llegada_fisica"]).strftime("%d-%m-%Y %H:%M"),
        "Registrado": a_fecha(f["fecha_registro"]).strftime("%d-%m-%Y %H:%M"), "Estado": f["estado_fisico"], "Horómetro (h)": f["horometro_h"],
        "Registró": f["registrado_por"],
        "Última modificación": (f"{a_fecha(f['fecha_modificacion']).strftime('%d-%m-%Y %H:%M')} · {f['modificado_por']}" if f.get("fecha_modificacion") else "—")}
        for f in filas])
    st.dataframe(tabla, width="stretch", hide_index=True)
    if st.session_state.get("edit_ok"):
        st.success(st.session_state.pop("edit_ok"))
    por_id = {f["id_recepcion"]: f for f in filas}
    with st.container(key="card_editar"):
        html('<h3>Editar un registro</h3><p class="help">Corrige un dato mal ingresado. No se borra nada: queda guardado quién hizo el cambio, cuándo y qué valor había antes.</p>')
        rid = st.selectbox("Registro a corregir", list(por_id), index=None, placeholder="— Elige una recepción —", key="ed_id",
                           format_func=lambda i: f"N° {i} · {por_id[i]['codigo_equipo']} · {a_fecha(por_id[i]['fecha_registro']).strftime('%d-%m-%Y %H:%M')}")
        if rid is None:
            return
        f = por_id[rid]
        minimo = int(f.get("horometro_previo_h") or 0)
        nombres = list(estados)
        nuevo_estado = st.selectbox("Estado físico", nombres, index=nombres.index(f["estado_fisico"]) if f["estado_fisico"] in nombres else 0, key=f"ed_est_{rid}")
        ho_txt = st.text_input("Horómetro de llegada (horas)", value=str(f["horometro_h"]), key=f"ed_ho_{rid}", max_chars=7)
        ho = val.horometro(ho_txt, minimo)
        if not ho.ok:
            _estado_mensaje(ho.mensaje)
        if minimo:
            st.caption(f"Salió con {minimo} h: el valor nuevo no puede ser menor.")
        base = a_fecha(f["fecha_llegada_fisica"])
        llegada = _selector_hora(f"ed_ll_{rid}", base)
        obs = st.text_area("Observaciones", value=f.get("observaciones") or "", key=f"ed_obs_{rid}")
        if f.get("foto_url"):
            if st.checkbox("Ver la foto de esta recepción", key=f"ed_foto_{rid}"):
                u = fotos.url_firmada(f["foto_url"])
                st.image(u) if u else st.warning("No se pudo abrir la foto.")
        elif f.get("foto_eliminada_el"):
            st.caption(f"La foto se borró el {a_fecha(f['foto_eliminada_el']).strftime('%d-%m-%Y')} para cuidar el espacio de almacenamiento.")
        else:
            st.caption("Este registro no tiene foto (se cargó por planilla).")
        if f.get("fecha_modificacion"):
            st.caption(f"Última modificación: {a_fecha(f['fecha_modificacion']).strftime('%d-%m-%Y %H:%M')} por {f['modificado_por']}.")
        if st.button("Guardar cambios", type="primary", key=f"ed_guardar_{rid}"):
            if not ho.ok:
                st.error(ho.mensaje)
            elif llegada > ahora():
                st.error("La hora de llegada no puede estar en el futuro.")
            else:
                try:
                    db.rpc("editar_recepcion", {"p_id": rid, "p_estado_fisico": nuevo_estado, "p_horometro": ho.valor,
                                                "p_observaciones": obs or None, "p_fecha_llegada": llegada.isoformat()})
                    st.session_state["edit_ok"] = f"Recepción {rid} actualizada. Quedó registrado quién la modificó y cuándo."
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo guardar: {db.mensaje_error(e)}")
        if jefe:
            with st.expander("Historial de cambios de este registro"):
                try:
                    hist = db.tabla("historial_cambios", filtros={"tabla": "recepciones", "id_registro": str(rid)}, orden="fecha_hora", desc=True)
                except Exception:  # noqa: BLE001
                    hist = []
                if not hist:
                    st.caption("Este registro no tiene cambios.")
                for h in hist:
                    cambios = "; ".join(f"{k}: {v.get('antes')} → {v.get('despues')}" for k, v in h["cambios"].items()
                                        if isinstance(v, dict) and k not in ("modificado_por", "fecha_modificacion"))
                    st.markdown(f"**{a_fecha(h['fecha_hora']).strftime('%d-%m-%Y %H:%M')}** · {h['usuario']} — {cambios or 'sin cambios de datos'}")


def _panel_fotos() -> None:
    from modulos._comun import flash
    from core import admin
    with st.container(key="card_fotos"):
        html('<h3>Fotos y espacio</h3><p class="help">Las fotos de recepción se guardan comprimidas en un almacenamiento privado de Supabase (plan gratuito: 1 GB) y se borran solas '
             'cuando pasan los días de retención. Así nunca se llena el espacio.</p>')
        e = fotos.espacio()
        mb = e["bytes"] / 1024 / 1024
        pct = e["bytes"] / fotos.LIMITE_BYTES * 100
        dias = db.config().get("dias_retencion_fotos", "14")
        html('<div class="kpis">'
             f'<div class="kpi"><span>Fotos guardadas</span><b>{e["archivos"]}</b></div>'
             f'<div class="kpi"><span>Espacio usado</span><b>{mb:.1f} MB</b><span>{pct:.1f}% de 1 GB</span></div>'
             f'<div class="kpi"><span>Se borran a los</span><b>{esc(dias)} días</b></div></div>')
        if pct >= 70:
            st.warning("Las fotos usan más del 70% del espacio: reduce los días de retención o borra las fotos antiguas ahora.")
        nuevo = st.text_input("Días que se conserva cada foto", value=str(dias), key="fo_dias", max_chars=3)
        a, b = st.columns(2)
        if a.button("Guardar días de retención", key="fo_guardar"):
            r = val.entero(nuevo, 1)
            if not r.ok or r.valor > 90:
                st.error("Escribe un número de días entre 1 y 90.")
            else:
                try:
                    db.actualizar("config", {"valor": str(r.valor)}, "parametro", "dias_retencion_fotos")
                    flash(f"Las fotos se conservarán {r.valor} días.")
                    st.rerun()
                except Exception as ex:  # noqa: BLE001
                    st.error(db.mensaje_error(ex))
        if b.button("Borrar ahora las fotos vencidas", key="fo_borrar", disabled=not admin.disponible()):
            try:
                r = fotos.limpiar()
                db.refrescar()
                db.bitacora("Recepción", "Borró fotos antiguas", f"{r['borradas']} foto(s) con más de {r['dias']} días (manual)")
                flash(f"Se borraron {r['borradas']} foto(s) con más de {r['dias']} días.")
                st.rerun()
            except Exception as ex:  # noqa: BLE001
                st.error(f"No se pudieron borrar: {db.mensaje_error(ex)}")


def render() -> None:
    d = c.cargar()
    jefe = st.session_state["usuario"]["jefe"]
    estados = {x["estado_fisico"]: x["requiere_revision"] for x in db.tabla("cat_estados_fisicos", ttl=300)}
    from modulos._comun import mostrar_flash
    mostrar_flash()
    tabs = st.tabs(["Registrar recepción", "Registros recientes y edición"] + (["Fotos y espacio"] if jefe else []))
    with tabs[0]:
        _registrar(d, estados)
    with tabs[1]:
        _editar(d, estados)
    if jefe:
        with tabs[2]:
            _panel_fotos()
