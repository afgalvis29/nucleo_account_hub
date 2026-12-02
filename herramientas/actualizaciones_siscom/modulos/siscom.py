"""Leer y escribir los archivos de SISCOM SIN pasar por Excel.

Por qué: Excel daña los datos de SISCOM (0201 -> 201, 01/07/2026 -> 1/07/2026, 8.095 -> 8095, Ñ -> Ã‘).
Aquí todo se maneja como TEXTO, tal cual lo entrega SISCOM.
"""
import os
from pathlib import Path

# Títulos de la plantilla (mismo orden que SISCOM: 34 campos)
TITULOS = ['CUENTA', 'NOMBRE SUSCRIPTOR ', 'BARRIO', 'DIRECCIÓN PREDIO', 'DIRECCIÓN ENVIO', 'TELÉFONO FIJO ',
           'CELULAR', 'CLASE USO', 'ESTRATO', 'UR', 'UNR', 'UR DESOCUPADAS', 'UNR DESOCUPADAS',
           'PERIODOS DESOCUPADO', 'TIPO AFORO ', 'FECHA ULTIMO AFORO ', 'VOLUMEN', 'DENSIDAD', 'ESTADO CUENTA',
           'ESTADO COBRO', 'PUERTA PUERTA', 'USO ESPECIAL', 'TIPO POBLACIÓN', 'TIPO TARIFA', 'CARACTERISTICA',
           'FECHA_CARACTERISTICA', 'CICLO', 'TIPO_FACTURACION', 'LOCALIDADES', 'OBSERVACIONES',
           'CUENTA CONTRATO EFC', 'Nro Predial', 'MANZANA', 'LOTE']
# Nombres cortos que usa el código (mismo orden)
COLS = ["CUENTA", "NOMBRE", "BARRIO", "DIR PREDIO", "DIR ENVIO", "TEL", "CEL", "CLASE USO", "ESTRATO", "UR", "UNR",
        "UR DESOC", "UNR DESOC", "PERIODOS DESOC", "TIPO AFORO", "FECHA AFORO", "VOLUMEN", "DENSIDAD",
        "ESTADO CUENTA", "ESTADO COBRO", "PUERTA PUERTA", "USO ESPECIAL", "TIPO POBLACION", "TIPO TARIFA",
        "CARACTERISTICA", "FECHA CARACTERISTICA", "CICLO", "TIPO FACTURACION", "LOCALIDADES", "OBSERVACIONES",
        "CUENTA EFC", "PREDIAL", "MANZANA", "LOTE"]


def leer_txt(ruta):
    """NoveActMasivasActivas_*.txt -> lista de dicts (todo como texto). Avisa si una línea no trae 34 campos."""
    filas, errores = [], []
    texto = Path(ruta).read_text(encoding="utf-8-sig", errors="replace")
    for n, linea in enumerate(texto.splitlines(), 1):
        if not linea.strip():
            continue
        partes = linea.split("|")
        if len(partes) != len(COLS):
            errores.append(f"línea {n}: trae {len(partes)} campos y deben ser {len(COLS)}")
            continue
        filas.append(dict(zip(COLS, (p.strip() for p in partes))))
    return filas, errores


def escribir_cargue(filas, ruta):
    """Archivo listo para SISCOM: separado por |, SIN títulos, UTF-8 con BOM y saltos CRLF.
    Se escribe primero un temporal y luego se renombra (nunca queda a medias)."""
    ruta = Path(ruta)
    tmp = ruta.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="\r\n") as f:
        for fila in filas:
            f.write("|".join(fila[c] for c in COLS) + "\n")
    os.replace(tmp, ruta)
    return ruta


def escribir_cuentas(cuentas, ruta):
    """El txt que se le manda a SISCOM para pedir la información: una cuenta por línea, 'CUENTA|'."""
    with open(ruta, "w", encoding="ascii", newline="\r\n") as f:
        for c in cuentas:
            f.write(f"{c}|\n")
    return ruta


def ruta_libre(ruta):
    """Si el archivo ya existe, devuelve nombre_2, nombre_3... (nunca se pisa nada)."""
    ruta, n = Path(ruta), 2
    nueva = ruta
    while nueva.exists():
        nueva = ruta.with_name(f"{ruta.stem}_{n}{ruta.suffix}")
        n += 1
    return nueva
