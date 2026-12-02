"""Pendientes por ciclos bloqueados + su SEGUIMIENTO (un solo Excel: act_pendientes\\control_pendientes.xlsx).

Flujo:
  1. SISCOM rechaza cuentas porque su ciclo está liquidando -> escribes los ciclos.
  2. sacar_bloqueados(): las quita del csv que generó la herramienta (queda = lo que SÍ entró) y las deja en
     act_pendientes\\<archivo>_pendientes.csv (listas para cargar). En el control quedan como PENDIENTE.
  3. Cuando liberan el ciclo (opción 3): arma un csv con las de esos ciclos -> estado EN CARGUE.
  4. Cargas y confirmas -> EJECUTADA (con fecha y archivo). Las que vuelvan a rechazar siguen PENDIENTE.
"""
import re
from collections import Counter
from datetime import date
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill

from . import siscom

TITULOS = ["CUENTA", "CICLO", "MOTIVO", "ARCHIVO ORIGEN", "FECHA PENDIENTE", "ARCHIVO PENDIENTES", "ESTADO",
           "ARCHIVO REINTENTO", "FECHA EJECUCION"]
PENDIENTE, EN_CARGUE, EJECUTADA = "PENDIENTE", "EN CARGUE", "EJECUTADA"
COLOR = {PENDIENTE: "FFEB3B", EN_CARGUE: "9BC2E6", EJECUTADA: "A9D08E"}


def clave_ciclo(c):
    """'E-07', 'e7', ' E 07 ' -> 'E7'  ·  '050' -> '50'  (para comparar lo que escribes con lo de SISCOM)."""
    t = re.sub(r"[\s\-_]", "", str(c or "").upper())
    m = re.match(r"^([A-Z]*)0*(\d+)$", t)
    return f"{m.group(1)}{int(m.group(2))}" if m else t


def leer_ciclos(texto):
    return {clave_ciclo(x) for x in re.split(r"[,;\s]+", texto or "") if x.strip()}


def hoy():
    return f"{date.today():%d/%m/%Y}"


# ---------------- control (Excel) ----------------
def _ruta_control(carpeta):
    return Path(carpeta) / "control_pendientes.xlsx"


def leer_control(carpeta):
    ruta = _ruta_control(carpeta)
    if not ruta.exists():
        return []
    ws = openpyxl.load_workbook(ruta, data_only=True).active
    filas = list(ws.iter_rows(values_only=True))
    return [{k: ("" if v is None else str(v)) for k, v in zip(TITULOS, f)} for f in filas[1:] if f and f[0]]


def guardar_control(carpeta, registros):
    ruta = _ruta_control(carpeta)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pendientes"
    ws.append(TITULOS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", start_color="4D93D9")
    for r in registros:
        ws.append([r.get(k, "") for k in TITULOS])
        color = COLOR.get(r.get("ESTADO"))
        if color:
            ws.cell(ws.max_row, TITULOS.index("ESTADO") + 1).fill = PatternFill("solid", start_color=color)
    for fila in ws.iter_rows(min_row=2):
        for c in fila:
            c.number_format = "@"
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 2, 45)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    while True:
        try:
            wb.save(ruta)
            return ruta
        except PermissionError:
            input(f"  ⚠ Cierra el Excel '{ruta.name}' y presiona Enter para guardar el seguimiento...")


def registrar(carpeta, filas_con_motivo, archivo_origen, archivo_pendientes):
    """Agrega al control las cuentas que quedaron pendientes (estado PENDIENTE)."""
    registros = leer_control(carpeta)
    for f, motivo in filas_con_motivo:
        registros.append({"CUENTA": f["CUENTA"], "CICLO": f["CICLO"], "MOTIVO": motivo,
                          "ARCHIVO ORIGEN": archivo_origen, "FECHA PENDIENTE": hoy(),
                          "ARCHIVO PENDIENTES": archivo_pendientes, "ESTADO": PENDIENTE})
    return guardar_control(carpeta, registros)


# ---------------- 1. rechazados por SISCOM ----------------
def preguntar_y_sacar(ruta_csv, carpeta_pendientes):
    """Pregunta qué ciclos rechazó SISCOM y los saca del csv. -> n cuentas sacadas."""
    filas, errores = siscom.leer_txt(ruta_csv)
    for e in errores:
        print(f"  ⚠ {e}")
    print("\nCiclos que trae el archivo:")
    for ciclo, n in sorted(Counter(f["CICLO"] for f in filas).items()):
        print(f"   {ciclo:8} {n:5} cuentas")
    texto = input("\nCárgalo en SISCOM. ¿Rechazó cuentas por CICLO BLOQUEADO? Escribe los ciclos (ej. E-07, E-10)\n"
                  "o Enter si todo entró: ").strip()
    if not texto:
        print("✅ Todo entró: no quedan pendientes de este archivo.")
        return 0
    return sacar_bloqueados(ruta_csv, leer_ciclos(texto), carpeta_pendientes, filas)


def sacar_bloqueados(ruta_csv, ciclos, carpeta_pendientes, filas=None):
    ruta_csv = Path(ruta_csv)
    if filas is None:
        filas, _ = siscom.leer_txt(ruta_csv)
    sacar = [f for f in filas if clave_ciclo(f["CICLO"]) in ciclos]
    quedan = [f for f in filas if clave_ciclo(f["CICLO"]) not in ciclos]
    no_estan = ciclos - {clave_ciclo(f["CICLO"]) for f in sacar}
    if no_estan:
        print(f"  ⚠ Estos ciclos no están en el archivo: {', '.join(sorted(no_estan))}")
    if not sacar:
        print("No se sacó ninguna cuenta.")
        return 0
    Path(carpeta_pendientes).mkdir(parents=True, exist_ok=True)
    ruta_pend = siscom.ruta_libre(Path(carpeta_pendientes) / f"{ruta_csv.stem}_pendientes.csv")
    siscom.escribir_cargue(sacar, ruta_pend)          # primero se guardan las pendientes (nada se pierde)
    siscom.escribir_cargue(quedan, ruta_csv)          # el csv queda con lo que SÍ entró
    control = registrar(carpeta_pendientes, [(f, f"Ciclo {f['CICLO']} bloqueado (rechazo SISCOM)") for f in sacar],
                        ruta_csv.name, ruta_pend.name)
    print(f"\n⏸  {len(sacar)} cuentas sacadas -> {ruta_pend}")
    for ciclo, n in sorted(Counter(f["CICLO"] for f in sacar).items()):
        print(f"      ciclo {ciclo}: {n}")
    print(f"✅ {ruta_csv.name} quedó con {len(quedan)} cuentas (las que SÍ entraron).")
    print(f"📋 Seguimiento: {control}")
    return len(sacar)
