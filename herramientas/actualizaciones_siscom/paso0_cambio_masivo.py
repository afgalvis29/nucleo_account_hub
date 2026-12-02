"""PASO 0 — Cambio masivo: cuando solo te mandan una LISTA DE CUENTAS y en el correo dicen qué cambiar.

1. Escoges el archivo que te enviaron (Excel, csv o txt) de la carpeta 'solicitudes\\insumos'.
   La herramienta encuentra sola la columna de cuentas (la que se llama "cuenta..." o la que tiene números
   de cuenta). En un txt/csv toma todos los números de cuenta que encuentre.
2. Te pregunta QUÉ cambia (puerta a puerta, estado cuenta y cobro, ...) y a QUÉ valor.
3. Arma la solicitud en la PLANTILLA ESTÁNDAR, ya diligenciada, en la carpeta 'solicitudes'.
4. Sigues normal: PASO 1 (txt de cuentas) y PASO 2 (archivo para cargar).
"""
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import openpyxl

import config
from modulos import excel_util, homologacion, plantilla, siscom
from modulos.excel_util import norm

CAMBIOS = [
    ("Puerta a puerta", [("PUERTA A PUERTA", "S")]),
    ("Estado cuenta y estado cobro (activar cuentas)", [("ESTADO CUENTA", "S"), ("ESTADO COBRO", "S")]),
    ("Solo estado cuenta", [("ESTADO CUENTA", "S")]),
    ("Solo estado cobro", [("ESTADO COBRO", "S")]),
    ("Clase de uso", [("CLASE USO", "")]),
    ("Estrato", [("ESTRATO", "")]),
    ("Otro campo", [("OTRO", "")]),
]
CUENTA = re.compile(r"^\d{6,9}$")


def cuentas_de(ruta):
    """Lista de cuentas (sin repetir, en orden) del archivo que mandaron."""
    if ruta.suffix.lower() in (".txt", ".csv"):
        texto = ruta.read_text(encoding="utf-8-sig", errors="ignore")
        return list(dict.fromkeys(re.findall(r"(?<!\d)\d{6,9}(?!\d)", texto))), "todo el archivo"
    wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    mejor = (0, None, None, None)                      # (cantidad, hoja, columna, fila de títulos)
    for ws in wb.worksheets:
        filas = list(ws.iter_rows(values_only=True))
        if not filas:
            continue
        ancho = max(len(f) for f in filas)
        for j in range(ancho):
            vals = [str(int(f[j]) if isinstance(f[j], float) else f[j]).strip() for f in filas
                    if j < len(f) and f[j] is not None]
            n = sum(1 for v in vals if CUENTA.match(v))
            titulo = next((norm(f[j]) for f in filas[:15] if j < len(f) and f[j] and "cuenta" in norm(f[j])), "")
            puntaje = n + (10000 if "servicio" in titulo else 5000 if titulo else 0) * (n > 0)
            if puntaje > mejor[0]:
                mejor = (puntaje, ws.title, j, titulo)
    if mejor[1] is None:
        return [], "no encontré columna con cuentas"
    ws = wb[mejor[1]]
    j = mejor[2]
    vals = [str(int(f[j]) if isinstance(f[j], float) else f[j]).strip() for f in ws.iter_rows(values_only=True)
            if j < len(f) and f[j] is not None]
    nombre_col = openpyxl.utils.get_column_letter(j + 1)
    return list(dict.fromkeys(v for v in vals if CUENTA.match(v))), \
        f"hoja '{mejor[1]}', columna {nombre_col}" + (f" ('{mejor[3]}')" if mejor[3] else "")


def main():
    print("=" * 70)
    print(" PASO 0 - Cambio masivo (lista de cuentas -> solicitud estándar)")
    print("=" * 70)
    insumos = config.CARPETA_SOLICITUDES / "insumos"
    insumos.mkdir(parents=True, exist_ok=True)
    ruta = excel_util.elegir(insumos, "*.*", "archivos con la lista de cuentas")
    cuentas, origen = cuentas_de(ruta)
    if not cuentas:
        sys.exit(f"❌ No encontré números de cuenta en {ruta.name} ({origen}).")
    print(f"\n{len(cuentas)} cuentas encontradas en {origen}: {', '.join(cuentas[:6])}{' ...' if len(cuentas) > 6 else ''}")

    print("\n¿Qué cambia en TODAS esas cuentas?")
    for i, (t, _) in enumerate(CAMBIOS, 1):
        print(f"  {i}. {t}")
    op = excel_util.preguntar("Opción", "1")
    if not op.isdigit() or not 1 <= int(op) <= len(CAMBIOS):
        sys.exit("Opción no válida.")
    titulo, cambios = CAMBIOS[int(op) - 1]
    fila = {}
    for campo, defecto in cambios:
        if campo == "OTRO":
            lista = list(plantilla.OTROS_CAMPOS)
            for i, t in enumerate(lista, 1):
                print(f"    {i}. {t}")
            k = excel_util.preguntar("  ¿Cuál campo?")
            if not k.isdigit() or not 1 <= int(k) <= len(lista):
                sys.exit("Opción no válida.")
            fila["OTRO CAMPO 1"] = lista[int(k) - 1]
            fila["NUEVO VALOR 1"] = excel_util.preguntar(f"  Valor nuevo de {lista[int(k) - 1]}")
            titulo = lista[int(k) - 1].lower()
        else:
            fila[campo] = excel_util.preguntar(f"  Valor para {campo}", defecto).upper()
    solicitante = excel_util.preguntar("¿Quién lo solicita?", config.SOLICITANTE)
    motivo = excel_util.preguntar("Motivo (va en la solicitud)", titulo)

    destino = config.CARPETA_SOLICITUDES / f"solicitud_{norm(titulo).replace(' ', '_')[:30]}_{date.today():%d_%m_%Y}.xlsx"
    destino = siscom.ruta_libre(destino)
    clases, _ = homologacion.leer(config.HOMOLOGACION)
    plantilla.crear(destino, plantilla.clases_para_lista(clases))
    wb = openpyxl.load_workbook(destino)
    ws = wb["Solicitud"]
    ws["B2"], ws["B3"], ws["B4"], ws["B5"] = solicitante, f"Cambio masivo desde {ruta.name}", date.today(), motivo
    col = {ws.cell(plantilla.FILA_TITULOS, j).value: j for j in range(1, ws.max_column + 1)}
    for i, c in enumerate(cuentas):
        r = plantilla.PRIMERA_FILA + i
        ws.cell(r, col["CUENTA"], c)
        for campo, valor in fila.items():
            ws.cell(r, col[campo], valor)
    wb.save(destino)
    resumen = ", ".join(f"{k} = {v}" for k, v in fila.items())
    print(f"\n✅ Solicitud armada: {destino.name}\n   {len(cuentas)} cuentas | {resumen} | solicitado por {solicitante}")
    print("   Sigue con el PASO 1 (txt de cuentas para SISCOM) escogiendo esta solicitud.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
