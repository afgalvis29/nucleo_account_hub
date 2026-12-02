"""Ayudas pequeñas: normalizar texto, elegir archivos y armar el Excel de control."""
import unicodedata
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

AZUL = PatternFill("solid", start_color="4D93D9")
AMARILLO = PatternFill("solid", start_color="FFEB3B")


def norm(t):
    """'DIRECCIÓN NUEVA ' -> 'direccion nueva'"""
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode()
    return " ".join(t.lower().replace(":", "").split())


def elegir(carpeta, patron, que):
    """Muestra los archivos (más reciente primero) y pide escoger uno con un número."""
    archivos = sorted(Path(carpeta).glob(patron), key=lambda p: p.stat().st_mtime, reverse=True)
    archivos = [a for a in archivos if not a.name.startswith("~$")]
    if not archivos:
        raise RuntimeError(f"No hay {que} en {carpeta}")
    print(f"\n{que.capitalize()} en {carpeta}:")
    for i, a in enumerate(archivos[:15], 1):
        print(f"  {i}. {a.name}")
    r = input(f"¿Cuál? (Enter = 1): ").strip() or "1"
    if not r.isdigit() or not 1 <= int(r) <= min(15, len(archivos)):
        raise RuntimeError("Opción no válida")
    return archivos[int(r) - 1]


def preguntar(texto, defecto=""):
    r = input(f"{texto}" + (f" (Enter = {defecto})" if defecto else "") + ": ").strip()
    return r or defecto


def libro_control(hojas, ruta):
    """hojas = {nombre: (titulos, filas)}. Todo como TEXTO (para que Excel no le quite ceros ni cambie fechas)."""
    wb = Workbook()
    wb.remove(wb.active)
    for nombre, (titulos, filas) in hojas.items():
        ws = wb.create_sheet(nombre[:31])
        ws.append(titulos)
        for f in filas:
            ws.append(f)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = AZUL
        for fila in ws.iter_rows(min_row=2):
            for c in fila:
                c.number_format = "@"
        if nombre == "Revisar":
            for fila in ws.iter_rows(min_row=2):
                for c in fila:
                    c.fill = AMARILLO
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 2, 60)
        ws.freeze_panes = "A2"
    wb.save(ruta)
    return ruta


def libre_ruta(ruta):
    """Si ya existe, nombre_2, nombre_3... (nunca se pisa nada)."""
    ruta, n, nueva = Path(ruta), 2, Path(ruta)
    while nueva.exists():
        nueva = ruta.with_name(f"{ruta.stem}_{n}{ruta.suffix}")
        n += 1
    return nueva
