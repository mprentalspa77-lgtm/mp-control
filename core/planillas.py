"""Carga de planillas (entrada E1–E4) y descarga de reportes (salida). Misma estructura de columnas en ambos sentidos:
el archivo que se descarga se puede volver a subir (las filas que ya existen se rechazan con un mensaje claro).
Las reglas son las de core/validaciones.py, las mismas de los formularios."""
from __future__ import annotations
import io
import re
from datetime import datetime
from dataclasses import dataclass, field
import pandas as pd
from core import validaciones as val

# Columnas que lee la carga, por hoja (nombres de hoja = nombres del libro Excel / Google Sheets).
COLUMNAS = {
    "Recepciones": ["codigo_equipo", "fecha_llegada_fisica", "estado_fisico", "horometro_h", "observaciones"],
    "Uso_Repuestos": ["fecha_hora", "id_repuesto", "cantidad", "codigo_equipo", "ot", "justificacion"],
    "Compras": ["fecha_hora", "id_repuesto", "cantidad", "precio_unitario_clp", "origen", "detalle", "estado", "ot_origen", "id_proveedor", "nro_factura"],
    "Ajustes_Inventario": ["fecha_hora", "id_repuesto", "stock_contado"],
}
ID_COL = {"Recepciones": "id_recepcion", "Uso_Repuestos": "id_uso", "Compras": "id_compra", "Ajustes_Inventario": "id_ajuste"}
ORIGENES = ["Alerta de mínimo", "Mantención", "Canibalización", "Sugerencia manual"]
ESTADOS_COMPRA_CARGA = ["Pendiente", "Aprobada"]
MAX_FILAS_POR_CARGA = 300
DESCRIPCION_CLAVE = {"Recepciones": "mismo equipo y horómetro", "Uso_Repuestos": "mismo repuesto, equipo, cantidad, orden y fecha",
                     "Compras": "misma fecha, repuesto, cantidad y proveedor", "Ajustes_Inventario": "misma fecha, repuesto y conteo"}


@dataclass
class Catalogos:
    equipos: set = field(default_factory=set)
    repuestos: set = field(default_factory=set)
    ordenes: dict = field(default_factory=dict)        # ot -> id_repuesto
    proveedores: set = field(default_factory=set)
    estados_fisicos: set = field(default_factory=set)
    minimo_horometro: dict = field(default_factory=dict)  # codigo_equipo -> horómetro de salida (o última lectura)
    stock: dict = field(default_factory=dict)          # id_repuesto -> stock actual
    existentes: dict = field(default_factory=dict)     # hoja -> claves de los registros que YA existen (para no duplicar)


@dataclass
class Fila:
    n: int                   # número de fila en la planilla (la 1 es el encabezado)
    hoja: str
    errores: list = field(default_factory=list)   # [(columna, mensaje)]
    payload: dict = field(default_factory=dict)

    @property
    def valida(self) -> bool:
        return not self.errores


def leer(archivo) -> dict[str, pd.DataFrame]:
    """Lee solo las hojas conocidas, con todo como texto para validar nosotros (no que pandas adivine)."""
    todas = pd.read_excel(archivo, sheet_name=None, dtype=object)
    return {h: df for h, df in todas.items() if h in COLUMNAS}


def _v(fila, col):
    x = fila.get(col)
    return None if val.vacio(x) else x


def _num_texto(x):
    """Excel entrega 1000 como 1000 o 1000.0: lo aceptamos si es entero exacto; 1000.5 o '1.000' se rechazan en entero()."""
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return x


def minuto(x) -> str:
    """Fecha → «aaaa-mm-dd hh:mm» en hora de Chile (para comparar la misma fecha venga como texto o como fecha de la base)."""
    if val.vacio(x):
        return ""
    from core.ui import a_fecha
    try:
        return a_fecha(x).strftime("%Y-%m-%d %H:%M")
    except Exception:  # noqa: BLE001
        return str(x)[:16]


def clave(hoja: str, p: dict) -> tuple:
    if hoja == "Recepciones":
        return (p.get("p_codigo_equipo"), p.get("p_horometro"))
    if hoja == "Uso_Repuestos":
        return (p.get("p_id_repuesto"), p.get("p_codigo_equipo"), p.get("p_cantidad"), p.get("p_ot") or "", minuto(p.get("p_fecha_hora")))
    if hoja == "Compras":
        return (minuto(p.get("fecha_hora")), p.get("id_repuesto"), p.get("cantidad"), p.get("id_proveedor"))
    return (minuto(p.get("fecha_hora")), p.get("id_repuesto"), p.get("stock_contado"))


def validar(hoja: str, df: pd.DataFrame, cat: Catalogos) -> list[Fila]:
    faltan = [c for c in COLUMNAS[hoja] if c not in df.columns and c in _obligatorias(hoja)]
    filas: list[Fila] = []
    vistas: dict = {}
    if faltan:
        f = Fila(1, hoja)
        f.errores.append((", ".join(faltan), "Faltan columnas obligatorias en la hoja."))
        return [f]
    for i, (_, r) in enumerate(df.iterrows()):
        fila = {k: r.get(k) for k in df.columns}
        if all(val.vacio(x) for x in fila.values()):
            continue
        f = Fila(i + 2, hoja)
        idc = ID_COL[hoja]
        if idc in df.columns and not val.vacio(fila.get(idc)):
            f.errores.append((idc, f"Esta fila ya existe (n.º {fila[idc]}): no se vuelve a cargar."))
        _VALIDADORES[hoja](fila, f, cat)
        if f.valida:
            k = clave(hoja, f.payload)
            if k in cat.existentes.get(hoja, set()):
                f.errores.append(("fila", f"Ya existe un registro igual en la base ({DESCRIPCION_CLAVE[hoja]}): no se vuelve a cargar."))
            elif k in vistas:
                f.errores.append(("fila", f"Fila repetida: es igual a la fila {vistas[k]} de este mismo archivo."))
            else:
                vistas[k] = f.n
        filas.append(f)
    return filas


def _obligatorias(hoja):
    return {"Recepciones": ["codigo_equipo", "estado_fisico", "horometro_h"], "Uso_Repuestos": ["id_repuesto", "cantidad", "codigo_equipo"],
            "Compras": ["fecha_hora", "id_repuesto", "cantidad", "origen", "estado", "id_proveedor"], "Ajustes_Inventario": ["id_repuesto", "stock_contado"]}[hoja]


def _chk(f: Fila, col: str, r: val.Resultado):
    if not r.ok:
        f.errores.append((col, r.mensaje))
    return r.valor


def _v_recepcion(fila, f, cat):
    cod = _chk(f, "codigo_equipo", val.lista(fila.get("codigo_equipo"), cat.equipos, "Equipos.codigo_equipo"))
    est = _chk(f, "estado_fisico", val.lista(fila.get("estado_fisico"), cat.estados_fisicos, "Cat_Estados_Fisicos.estado_fisico"))
    minimo = cat.minimo_horometro.get(cod, 0) if cod else 0
    ho = _chk(f, "horometro_h", val.horometro(_num_texto(fila.get("horometro_h")), minimo))
    llegada = None
    if _v(fila, "fecha_llegada_fisica") is not None:
        llegada = _chk(f, "fecha_llegada_fisica", val.fecha_hora(fila.get("fecha_llegada_fisica"), permitir_futuro=False))
    f.payload = {"p_codigo_equipo": cod, "p_estado_fisico": est, "p_horometro": ho, "p_observaciones": _v(fila, "observaciones"),
                 "p_fecha_llegada": llegada.isoformat() if llegada else None, "p_desde_planilla": True}


def _v_uso(fila, f, cat):
    fecha = None
    if _v(fila, "fecha_hora") is not None:
        fecha = _chk(f, "fecha_hora", val.fecha_hora(fila.get("fecha_hora"), permitir_futuro=False))
    rep = _chk(f, "id_repuesto", val.lista(fila.get("id_repuesto"), cat.repuestos, "Repuestos.id_repuesto"))
    cant = _chk(f, "cantidad", val.entero(_num_texto(fila.get("cantidad")), 1))
    eq = _chk(f, "codigo_equipo", val.lista(fila.get("codigo_equipo"), cat.equipos, "Equipos.codigo_equipo"))
    ot = None
    if _v(fila, "ot") is not None:
        ot = _chk(f, "ot", val.lista(fila.get("ot"), cat.ordenes, "Ordenes_Trabajo.ot"))
        if ot and rep and cat.ordenes.get(ot) != rep:
            f.errores.append(("ot", "La orden no usa este repuesto."))
    f.payload = {"p_id_repuesto": rep, "p_cantidad": cant, "p_codigo_equipo": eq, "p_ot": ot, "p_justificacion": _v(fila, "justificacion"),
                 "p_fecha_hora": fecha.isoformat() if fecha else None}


def _v_compra(fila, f, cat):
    fecha = _chk(f, "fecha_hora", val.fecha_hora(fila.get("fecha_hora"), permitir_futuro=False))
    rep = _chk(f, "id_repuesto", val.lista(fila.get("id_repuesto"), cat.repuestos, "Repuestos.id_repuesto"))
    cant = _chk(f, "cantidad", val.entero(_num_texto(fila.get("cantidad")), 1))
    precio = None
    if _v(fila, "precio_unitario_clp") is not None:
        precio = _chk(f, "precio_unitario_clp", val.entero(_num_texto(fila.get("precio_unitario_clp")), 0, val.MSG_ENTERO_0))
    origen = _chk(f, "origen", val.lista(fila.get("origen"), ORIGENES, "Listas.origen_compra"))
    estado_txt = str(fila.get("estado") or "").strip()
    if estado_txt == "Recibida":
        f.errores.append(("estado", "Las compras Recibidas se registran en la pantalla Compras (así se actualiza el stock)."))
        estado = None
    else:
        estado = _chk(f, "estado", val.lista(fila.get("estado"), ESTADOS_COMPRA_CARGA, "Listas.estado_compra"))
    ot = None
    if _v(fila, "ot_origen") is not None:
        ot = _chk(f, "ot_origen", val.lista(fila.get("ot_origen"), cat.ordenes, "Ordenes_Trabajo.ot"))
    prov = _chk(f, "id_proveedor", val.lista(fila.get("id_proveedor"), cat.proveedores, "Proveedores.id_proveedor"))
    f.payload = {"fecha_hora": fecha.isoformat() if fecha else None, "id_repuesto": rep, "cantidad": cant, "precio_unitario_clp": precio,
                 "origen": origen, "detalle": _v(fila, "detalle"), "estado": estado, "ot_origen": ot, "id_proveedor": prov,
                 "nro_factura": _v(fila, "nro_factura")}


def _v_ajuste(fila, f, cat):
    fecha = None
    if _v(fila, "fecha_hora") is not None:
        fecha = _chk(f, "fecha_hora", val.fecha_hora(fila.get("fecha_hora"), permitir_futuro=False))
    rep = _chk(f, "id_repuesto", val.lista(fila.get("id_repuesto"), cat.repuestos, "Repuestos.id_repuesto"))
    cont = _chk(f, "stock_contado", val.entero(_num_texto(fila.get("stock_contado")), 0, val.MSG_ENTERO_0))
    f.payload = {"fecha_hora": fecha.isoformat() if fecha else None, "id_repuesto": rep, "stock_sistema": cat.stock.get(rep), "stock_contado": cont, "estado": "Pendiente"}


_VALIDADORES = {"Recepciones": _v_recepcion, "Uso_Repuestos": _v_uso, "Compras": _v_compra, "Ajustes_Inventario": _v_ajuste}


def mensajes(filas: list[Fila]) -> list[str]:
    """Errores en el formato del informe: «Fila 4, cantidad: debe ser un número entero válido.»"""
    return [f"Fila {f.n}, {col}: {msg}" for f in filas for col, msg in f.errores]


# ---------------------------------------------------------------- descarga
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


def _fecha_planilla(x):
    if x is None or (not isinstance(x, (str, list, dict)) and pd.isna(x)):
        return None
    if isinstance(x, datetime):
        from core.ui import a_fecha
        return a_fecha(x).strftime("%d-%m-%Y %H:%M")
    if isinstance(x, str) and _ISO.match(x):
        from core.ui import a_fecha
        return a_fecha(x).strftime("%d-%m-%Y %H:%M")
    return x


def a_dataframe(filas: list[dict], columnas: list[str] | None = None, quitar: tuple = ()) -> pd.DataFrame:
    df = pd.DataFrame(filas)
    if columnas:
        for c in columnas:
            if c not in df.columns:
                df[c] = None
        df = df[columnas]
    df = df.drop(columns=[c for c in quitar if c in df.columns])
    return df.apply(lambda col: col.map(_fecha_planilla)) if len(df) else df


def construir_excel(hojas: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for nombre, df in hojas.items():
            (df if len(df.columns) else pd.DataFrame({"sin datos": []})).to_excel(xw, sheet_name=nombre[:31], index=False)
            ws = xw.sheets[nombre[:31]]
            for i, col in enumerate(df.columns, 1):
                ancho = max([len(str(col))] + [len(str(x)) for x in df[col].head(200)]) + 2 if len(df) else len(str(col)) + 2
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(ancho, 45)
    return buf.getvalue()


def plantilla(cat: Catalogos) -> bytes:
    hojas = {h: pd.DataFrame(columns=cols) for h, cols in COLUMNAS.items()}
    mx = max(len(cat.equipos), len(cat.repuestos), len(cat.proveedores), len(ORIGENES), len(cat.estados_fisicos), 1)
    pad = lambda s: (sorted(s) + [""] * mx)[:mx]
    hojas["Listas"] = pd.DataFrame({"equipos": pad(cat.equipos), "repuestos": pad(cat.repuestos), "proveedores": pad(cat.proveedores),
                                    "estado_fisico": pad(cat.estados_fisicos), "origen_compra": pad(ORIGENES), "estado_compra": pad(ESTADOS_COMPRA_CARGA)})
    return construir_excel(hojas)
