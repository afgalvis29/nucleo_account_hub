"""Piezas compartidas: módulos de auto_actualizaciones (una sola fuente), Excel de salida y borradores de Outlook."""
import importlib.util
from datetime import datetime
from pathlib import Path

import config


def modulo_actualizaciones(nombre):
    """Carga direcciones.py / siscom.py de auto_actualizaciones (así la regla de direcciones vive en un solo lugar)."""
    ruta = config.HERRAMIENTA_ACTUALIZACIONES / "modulos" / f"{nombre}.py"
    spec = importlib.util.spec_from_file_location(f"act_{nombre}", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def ruta_libre(ruta):
    ruta, n = Path(ruta), 2
    base = ruta
    while ruta.exists():
        ruta = base.with_name(f"{base.stem}_{n}{base.suffix}")
        n += 1
    return ruta


def excel(ruta, hojas):
    """hojas = {"Nombre": DataFrame}. Títulos en negrita, filtro y ancho automático."""
    import pandas as pd
    from openpyxl.styles import Font, PatternFill
    ruta = ruta_libre(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(ruta, engine="openpyxl") as w:
        for nombre, df in hojas.items():
            df = df if len(df.columns) else pd.DataFrame({"(sin datos)": []})
            df.to_excel(w, sheet_name=nombre[:31], index=False)
            ws = w.sheets[nombre[:31]]
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", start_color="2F6F4F")
            ws.auto_filter.ref = ws.dimensions
            ws.freeze_panes = "A2"
            for col in ws.columns:
                ancho = max((len(str(c.value or "")) for c in list(col)[:300]), default=8) + 2
                ws.column_dimensions[col[0].column_letter].width = min(ancho, 60)
    return ruta


def borrador_outlook(para, cc, asunto, html, adjuntos=()):
    """Crea el borrador y lo ABRE en pantalla. Nunca lo envía."""
    import win32com.client
    ol = win32com.client.Dispatch("Outlook.Application")
    m = ol.CreateItem(0)
    m.To = "; ".join(para)
    m.CC = "; ".join(cc)
    m.Subject = asunto
    m.Display()                      # primero se muestra para que Outlook ponga la firma
    m.HTMLBody = html + m.HTMLBody
    for a in adjuntos:
        m.Attachments.Add(str(a))
    m.Save()
    return m
