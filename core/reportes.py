"""Reportes en Excel (pantalla «Exportar a Excel» y botón de cada pantalla). Sin contraseñas ni credenciales; el Operario nunca recibe montos."""
from __future__ import annotations
import pandas as pd
import streamlit as st
from core import calculos as c, db, planillas as pl
from core.ui import ahora

PRECIOS = ("precio_unitario_clp", "tarifa_diaria_clp", "valor_en_stock_clp", "costo_clp", "subtotal_clp", "monto_clp", "gasto_clp")

# clave: (título, descripción, solo gerencia)
REPORTES = {
    "flota": ("Flota de equipos", "Todos los equipos con ubicación, cliente, contrato, horómetro y próxima mantención.", False),
    "contratos": ("Salidas y contratos", "Contratos vigentes, cerrados y anulados, con sus extensiones.", False),
    "recepciones": ("Recepciones de equipos", "Llegada física, hora de registro, demora, estado, horómetro y responsable.", False),
    "ot": ("Órdenes de trabajo", "Todas las OT con su estado, fechas y quién las creó, inició y completó.", False),
    "proximas": ("Próximas mantenciones", "Todos los equipos con su próximo servicio por horómetro y su estado de alerta.", False),
    "inventario": ("Inventario de repuestos", "Stock, mínimos, proyección, sugerido a pedir y conteos físicos.", False),
    "uso": ("Uso de repuestos", "Cada consumo con equipo, OT, responsable y justificación.", False),
    "cani": ("Canibalizaciones", "Piezas retiradas de equipos donantes y estado de su reposición.", False),
    "compras": ("Órdenes de compra", "Solicitudes de compra con origen, estado y monto.", False),
    "decisiones": ("Decisiones pendientes", "Todo lo que hoy espera una decisión de gerencia.", True),
    "informe": ("Informe mensual de costos", "Gasto por equipo y por repuesto del mes elegido en el informe, con detalle.", True),
    "bitacora": ("Bitácora de cambios", "Quién hizo qué y cuándo, más los cambios de datos con su valor anterior.", True),
}


def _df(tabla: str, jefe: bool, **k) -> pd.DataFrame:
    return pl.a_dataframe(db.tabla(tabla, **k), quitar=() if jefe else PRECIOS)


def _hojas(clave: str, jefe: bool) -> dict[str, pd.DataFrame]:
    if clave == "flota":
        d = c.cargar()
        ub = {u["codigo"]: u["etiqueta"] for u in db.tabla("cat_ubicaciones", ttl=300)}
        filas = []
        for e in d.equipos:
            ct = d.contrato_vigente(e["codigo_equipo"])
            p = c.proxima_mantencion(d, e) if e["ubicacion"] != "desm" else None
            filas.append({"Equipo": e["codigo_equipo"], "Nombre": e["nombre"], "Ubicación": ub.get(e["ubicacion"], e["ubicacion"]),
                          "Cliente": ct["cliente"] if ct else "", "Contrato": ct["num_contrato"] if ct else "", "Horómetro (h)": e["horometro_h"],
                          "Último servicio (h)": e.get("ultimo_servicio_h"), "Próxima mantención": p["estado"] if p else "",
                          **({"Tarifa diaria (CLP)": e.get("tarifa_diaria_clp")} if jefe else {})})
        return {"Flota": pd.DataFrame(filas)}
    if clave == "contratos":
        return {"Contratos": _df("vista_contratos", jefe), "Extensiones": _df("extensiones_contrato", jefe)}
    if clave == "recepciones":
        return {"Recepciones": _df("recepciones", jefe), "Vista_Recepciones": _df("vista_recepciones", jefe)}
    if clave == "ot":
        return {"Ordenes_Trabajo": _df("ordenes_trabajo", jefe)}
    if clave == "proximas":
        d = c.cargar()
        filas = []
        for e in d.equipos:
            if e["ubicacion"] == "desm":
                continue
            p = c.proxima_mantencion(d, e)
            filas.append({"Equipo": e["codigo_equipo"], "Nombre": e["nombre"], "Último servicio (h)": int(p["hs"]), "Horómetro estimado (h)": p["est"],
                          "Próximo servicio (h)": int(p["n1"]), "Faltan (h)": int(p["resto"]), "Estado": p["estado"]})
        return {"Proximas_Mantenciones": pd.DataFrame(sorted(filas, key=lambda r: r["Faltan (h)"]))}
    if clave == "inventario":
        d = c.cargar()
        filas = [{"Repuesto": r["nombre"], "Stock": r.get("stock_actual"), "Mínimo": r.get("stock_minimo"),
                  "Consumo programado": c.consumo_programado(d, r["id_repuesto"]), "En camino": c.en_camino(d, r["id_repuesto"]),
                  "Proyectado": c.proyectado(d, r), "Sugerido a pedir": c.sugerido(d, r)} for r in c.stock_controlado(d)]
        return {"Inventario": pd.DataFrame(filas), "Conteos": _df("ajustes_inventario", jefe)}
    if clave == "uso":
        return {"Uso_Repuestos": _df("uso_repuestos", jefe)}
    if clave == "cani":
        return {"Canibalizaciones": _df("canibalizaciones", jefe)}
    if clave == "compras":
        return {"Compras": _df("compras", jefe)}
    if clave == "decisiones":
        d = c.cargar()
        dec = c.decisiones(d)
        filas = []
        for e in dec["sin"]: filas.append(("Devoluciones sin registrar", e["codigo_equipo"], e["nombre"]))
        for k in dec["venc"]: filas.append(("Contratos vencidos sin devolución", k["codigo_equipo"], f"{k['num_contrato']} · {k['cliente']}"))
        for x in dec["mp"]: filas.append(("Mantenciones por horómetro", x["f"]["codigo_equipo"], x["p"]["estado"]))
        for x in dec["bloq"]: filas.append(("Órdenes de trabajo bloqueadas", x["o"]["ot"], x["motivo"]))
        for r in dec["fal"]: filas.append(("Repuestos que faltarán", r["id_repuesto"], r["nombre"]))
        for a in dec["aju"]: filas.append(("Diferencias de inventario", a["id_repuesto"], f"sistema {a['stock_sistema']} · contado {a['stock_contado']}"))
        for k in dec["des"]: filas.append(("Equipos desmantelados hace 7 días o más", k["equipo_donante"], k["estado"]))
        for k in dec["comp"]: filas.append(("Compras por aprobar", f"#{k['id_compra']}", k["id_repuesto"]))
        for e in dec["rev"]: filas.append(("Equipos en revisión", e["codigo_equipo"], e.get("motivo_revision") or ""))
        return {"Decisiones": pd.DataFrame(filas, columns=["Tipo", "Referencia", "Detalle"])}
    if clave == "informe":
        mes = st.session_state.get("informe_mes")
        out = {}
        for hoja, vista in [("Gasto_por_equipo", "rep_gasto_mensual_equipo"), ("Gasto_por_repuesto", "rep_gasto_mensual_repuesto"),
                            ("Mantenciones", "rep_mantenciones_mes"), ("Compras_por_origen", "rep_compras_mes_origen")]:
            df = pl.a_dataframe(db.tabla(vista))
            out[hoja] = df[df["mes_clave"] == mes] if len(df) and mes else df
        return out
    if clave == "bitacora":
        return {"Bitacora": _df("bitacora", True, orden="fecha_hora", desc=True, limite=3000),
                "Cambios_de_datos": pl.a_dataframe([{**{k: v for k, v in h.items() if k != "cambios"}, "cambios": str(h["cambios"])}
                                                   for h in db.tabla("historial_cambios", orden="fecha_hora", desc=True, limite=3000)])}
    raise KeyError(clave)


def _leeme(titulo: str) -> pd.DataFrame:
    u = st.session_state.get("usuario", {}).get("nombre", "")
    return pd.DataFrame({"Información": [
        f"{titulo} · copia generada por MP Control el {ahora().strftime('%d-%m-%Y %H:%M')} por {u}.",
        "Es una copia de SOLO LECTURA (respaldo o informe). Los datos oficiales están en la base de datos; no se corrigen en este archivo.",
        "No sirve para volver a cargar datos: las filas traen su número de registro y la carga las rechaza como «ya existe» para no duplicar.",
        "Para cargar datos nuevos use la plantilla de «Cargar planilla» (Exportar a Excel → Cargar planilla), solo gerencia.",
        "Lo que se ingresa en los formularios de la app ya queda guardado en la base de datos: no hace falta cargarlo de nuevo."]})


def construir(clave: str, jefe: bool) -> bytes:
    return pl.construir_excel({"LEEME": _leeme(REPORTES[clave][0]), **_hojas(clave, jefe)})


def libro_completo(jefe: bool) -> bytes:
    hojas: dict[str, pd.DataFrame] = {}
    for clave, (_, _, solo_jefe) in REPORTES.items():
        if solo_jefe and not jefe:
            continue
        try:
            for nombre, df in _hojas(clave, jefe).items():
                hojas[nombre[:31]] = df
        except Exception:  # noqa: BLE001  (una hoja que falle no debe tumbar todo el libro)
            continue
    return pl.construir_excel({"LEEME": _leeme("Libro completo"), **hojas})


def nombre_archivo(clave: str) -> str:
    return f"MP_Control_{REPORTES[clave][0].replace(' ', '_')}_{ahora().strftime('%Y%m%d')}.xlsx"
