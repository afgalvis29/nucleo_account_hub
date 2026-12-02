"""PASO 4 — Buscar la CUENTA CONTRATO de una lista de direcciones (ej. solicitudes de aprovechamiento).

1. Pones el Excel con las direcciones en la carpeta 'busquedas_direcciones'.
2. Pones el plano del catastro más reciente (PlanoCatastro*.bz2, tal cual llega) en la carpeta 'catastro'.
3. Escoges el Excel, la hoja y la columna de las direcciones.
4. Cruza por niveles (no por coincidencia exacta, que casi nunca funciona) y deja
   <nombre>_cuentas.xlsx con: Resumen, Cuentas por dirección (tus columnas + las nuevas) y Análisis.
"""
import sys
from collections import Counter
from datetime import datetime

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

import config
from modulos import catastro_plano, excel_util
from modulos.cruce_direcciones import marcar_cuentas_repetidas
from modulos.direcciones import VIAS, tokens

ORDEN = ["Encontrada", "Encontrada (complemento escrito distinto)", "Predio en una sola cuenta",
         "Probable - verificar letra/BIS", "Varias cuentas posibles", "Predio existe, unidad no registrada",
         "No está en catastro (cuadra atendida por la Empresa)",
         "No está en catastro - posible fuera de la zona de la Empresa"]
QUE_ES = {
    "Encontrada": "Coincide con el catastro una vez normalizada (espacios, NO, 58B → 58 B).",
    "Encontrada (complemento escrito distinto)": "Mismo predio y misma unidad escrita distinto: 'TO 1 PI 3 AP 301' = 'AP 301'; 'UL CS 3' = 'IN 3'.",
    "Predio en una sola cuenta": "El catastro tiene el predio o conjunto completo en una sola cuenta, no la unidad por separado.",
    "Probable - verificar letra/BIS": "Coincide todo menos una letra o BIS ('KR 53B' vs 'KR 53'). Muy probable, confirmar.",
    "Varias cuentas posibles": "La unidad está en varias torres/interiores, o varias direcciones caen en la misma cuenta.",
    "Predio existe, unidad no registrada": "El predio está, esa unidad no (ej. primer piso). En Observación van las unidades que sí existen.",
    "No está en catastro (cuadra atendida por la Empresa)": "La placa no está aunque la cuadra tiene usuarios: predio nuevo o placa distinta.",
    "No está en catastro - posible fuera de la zona de la Empresa": "La cuadra no tiene ningún usuario de la Empresa: probablemente es de otro operador.",
}
COLORES = {"Encontrada": "C6EFCE", "Encontrada (complemento escrito distinto)": "C6EFCE",
           "Predio en una sola cuenta": "DDEBF7", "Probable - verificar letra/BIS": "FFEB9C",
           "Varias cuentas posibles": "FFEB9C", "Predio existe, unidad no registrada": "F8CBAD",
           "No está en catastro (cuadra atendida por la Empresa)": "F8CBAD",
           "No está en catastro - posible fuera de la zona de la Empresa": "D9D9D9"}
NUEVAS = ["Dirección formato catastro", "Cuenta contrato", "Cuentas posibles", "Dirección en catastro",
          "Resultado", "Observación"]


def parece_direccion(v):
    t = tokens(str(v or ""))
    return bool(t) and t[0] in set(VIAS.values()) and sum(x.isdigit() for x in t) >= 3


def main():
    print("=" * 70)
    print(" PASO 4 - Buscar cuentas contrato por dirección")
    print("=" * 70)
    for c in (config.CARPETA_BUSQUEDAS, config.CARPETA_CATASTRO):
        c.mkdir(parents=True, exist_ok=True)
    ruta = excel_util.elegir(config.CARPETA_BUSQUEDAS, "*.xls*", "Excel con direcciones")
    wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    # hoja y columna: se propone la que más direcciones tiene
    mejor = None
    for ws in wb.worksheets:
        filas = list(ws.iter_rows(values_only=True))
        for j in range(max((len(f) for f in filas), default=0)):
            n = sum(1 for f in filas if j < len(f) and parece_direccion(f[j]))
            if n and (mejor is None or n > mejor[2]):
                mejor = (ws.title, j, n, filas)
    if not mejor:
        print("❌ No encontré una columna con direcciones en ese Excel.")
        return
    hoja, col, n, filas = mejor
    letra = openpyxl.utils.get_column_letter(col + 1)
    r = excel_util.preguntar(f"Usar hoja '{hoja}', columna {letra} ({n} direcciones)? (s/n)", "s")
    if not r.lower().startswith("s"):
        hoja = excel_util.preguntar("Nombre de la hoja")
        letra = excel_util.preguntar("Letra de la columna").upper()
        col = openpyxl.utils.column_index_from_string(letra) - 1
        filas = list(wb[hoja].iter_rows(values_only=True))
    inicio = next(i for i, f in enumerate(filas) if col < len(f) and parece_direccion(f[col]))
    encabezado = [str(v) if v is not None else f"Col {openpyxl.utils.get_column_letter(i + 1)}"
                  for i, v in enumerate(filas[inicio - 1])] if inicio > 0 else \
        [f"Col {openpyxl.utils.get_column_letter(i + 1)}" for i in range(len(filas[inicio]))]

    cat, plano = catastro_plano.cargar(config.CARPETA_CATASTRO)
    if cat is None:
        print(f"❌ No hay plano del catastro en {config.CARPETA_CATASTRO}. Pon ahí el PlanoCatastro*.bz2.")
        return
    datos = []
    for i, f in enumerate(filas[inicio:], start=inicio + 1):
        d = f[col] if col < len(f) else None
        if not parece_direccion(d):
            continue
        datos.append({"Fila": i, "_orig": list(f), "Dirección solicitada": str(d).strip(), **cat.buscar(str(d))})
    marcar_cuentas_repetidas(datos)
    tabla = Counter(x["Resultado"] for x in datos)

    salida = excel_util.libre_ruta(config.CARPETA_BUSQUEDAS / f"{ruta.stem}_cuentas.xlsx")
    out = openpyxl.Workbook()
    ws = out.active
    ws.title = "Resumen"
    ws.append(["Resultado", "Direcciones", "Qué significa"])
    for k in ORDEN:
        if tabla.get(k):
            ws.append([k, tabla[k], QUE_ES[k]])
    ws.append(["Total", len(datos), f"Catastro usado: {plano.name}  |  {datetime.now():%d/%m/%Y %H:%M}"])
    det = out.create_sheet("Cuentas por dirección")
    det.append(["Fila"] + encabezado + NUEVAS)
    for x in datos:
        det.append([x["Fila"]] + x["_orig"][:len(encabezado)] + [""] * (len(encabezado) - len(x["_orig"]))
                   + [x[c] for c in NUEVAS])
    for hoja_out in out.worksheets:
        for c in hoja_out[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", start_color="1F4E78")
        i_res = [c.value for c in hoja_out[1]].index("Resultado") + 1
        for fila in hoja_out.iter_rows(min_row=2):
            color = COLORES.get(fila[i_res - 1].value)
            for c in fila:
                c.alignment = Alignment(vertical="top", wrap_text=hoja_out.title == "Resumen")
                if color:
                    c.fill = PatternFill("solid", start_color=color)
        for columna in hoja_out.columns:
            hoja_out.column_dimensions[columna[0].column_letter].width = min(
                max(len(str(c.value or "")) for c in columna) + 2, 60)
        hoja_out.freeze_panes = "A2"
    out["Resumen"].column_dimensions["C"].width = 95
    det.auto_filter.ref = det.dimensions
    out.save(salida)

    print(f"\n{len(datos)} direcciones:")
    for k in ORDEN:
        if tabla.get(k):
            print(f"  {tabla[k]:5}  {k}")
    print(f"\n✅ {salida}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
