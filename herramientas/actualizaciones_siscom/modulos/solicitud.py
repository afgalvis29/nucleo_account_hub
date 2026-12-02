"""Lee el Excel de SOLICITUD (plantilla estándar: plantillas\\plantilla_solicitud_SISCOM.xlsx).

- Busca sola la fila de títulos (la que tiene CUENTA) y lee las columnas por su NOMBRE, no por posición.
- Solo lee la zona estándar: se detiene en la columna separadora ▌ (lo de la derecha es control del solicitante).
- Una fila por cuenta. Lo que esté vacío NO se toca en SISCOM.
- Fila sin cuenta pero con DIRECCIÓN ACTUAL: se busca la cuenta en el catastro (si se pasa `buscar_cuenta`).
- Sirve también con la plantilla anterior (CUENTA, DIRECCION NUEVA, NOMBRE, ..., FECHA VISITA, NOTA).
"""
from datetime import date, datetime

import openpyxl

from .excel_util import norm
from .plantilla import OTROS_CAMPOS, SEPARADOR
from .reglas import CAMPOS_SOLICITUD

SI_NO = {"s": "S", "si": "S", "sí": "S", "n": "N", "no": "N"}
CAMPOS_SN = {"ESTADO CUENTA", "ESTADO COBRO", "PUERTA PUERTA"}
OTROS = {norm(k): v for k, v in OTROS_CAMPOS.items()}
OTROS.update({norm(v): v for v in OTROS_CAMPOS.values()})


def a_texto(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y")
    return str(v).strip()


def limpiar(campo, valor):
    """Ajusta lo que escribe la gente al formato de SISCOM."""
    if campo in CAMPOS_SN:
        return SI_NO.get(valor.strip().lower(), valor.strip().upper())
    if campo == "CLASE USO":
        return valor.split("-")[0].strip()              # "012 - Residencial Estrato 2" -> "012"
    return valor


def _fila_titulos(filas):
    for i, f in enumerate(filas[:30]):
        textos = [norm(v) for v in f]
        if "cuenta" in textos and any(t in textos for t in ("direccion actual", "direccion nueva", "ur",
                                                            "puerta a puerta", "estado cuenta")):
            return i
    for i, f in enumerate(filas[:30]):                    # plantilla vieja o Excel con solo CUENTA
        if "cuenta" in [norm(v) for v in f]:
            return i
    return None


def leer(ruta, buscar_cuenta=None):
    """-> (solicitante | None, {cuenta: {"pedido": {campo SISCOM: valor}, "fecha_visita", "nota"}}, avisos)
    buscar_cuenta(direccion) -> (cuenta | None, detalle): para filas que solo traen la dirección actual."""
    wb = openpyxl.load_workbook(ruta, data_only=True)
    ws = wb["Solicitud"] if "Solicitud" in wb.sheetnames else wb.active
    filas = list(ws.iter_rows(values_only=True))
    solicitante = None
    for f in filas[:10]:
        textos = [norm(v) for v in f]
        if "solicitado por" in textos:                    # fila "Solicitado por: | Desarrollo ..."
            j = textos.index("solicitado por")
            solicitante = a_texto(f[j + 1]) if j + 1 < len(f) else None
    inicio = _fila_titulos(filas)
    if inicio is None:
        raise RuntimeError(f"'{ruta.name}': no encontré la fila de títulos con la columna CUENTA")

    col = {}
    for j, v in enumerate(filas[inicio]):
        if str(v or "").strip() == SEPARADOR:            # fin de la zona estándar
            break
        col.setdefault(norm(v), j)                        # si un título se repite, vale el primero
    campos = {norm(k): v for k, v in CAMPOS_SOLICITUD.items()}

    def celda(f, nombre):
        j = col.get(norm(nombre))
        return a_texto(f[j]) if j is not None and j < len(f) else ""

    datos, avisos = {}, []
    for n, f in enumerate(filas[inicio + 1:], start=inicio + 2):
        if not f or not any(v not in (None, "") for v in f):
            continue
        cuenta, dir_actual = celda(f, "CUENTA"), celda(f, "DIRECCIÓN ACTUAL")
        if n == inicio + 2 and not cuenta.isdigit() and not cuenta == "":
            continue                                      # fila de ayuda debajo de los títulos
        if not cuenta and not dir_actual:
            if any(celda(f, k) for k in CAMPOS_SOLICITUD):
                avisos.append(f"fila {n}: tiene cambios pero no trae CUENTA ni DIRECCIÓN ACTUAL")
            continue
        if not cuenta:
            if not buscar_cuenta:
                avisos.append(f"fila {n}: sin cuenta, solo dirección '{dir_actual}' (pon el plano del catastro "
                              "en la carpeta 'catastro' para buscarla)")
                continue
            cuenta, detalle = buscar_cuenta(dir_actual)
            if not cuenta:
                avisos.append(f"fila {n}: no pude ubicar la cuenta de '{dir_actual}': {detalle}")
                continue
            avisos.append(f"fila {n}: '{dir_actual}' -> cuenta {cuenta} ({detalle})")
        if not cuenta.isdigit():
            avisos.append(f"fila {n}: cuenta '{cuenta}' no es un número")
            continue
        pedido = {}
        for nombre_col, j in col.items():
            if nombre_col in campos and j < len(f) and a_texto(f[j]):
                campo = campos[nombre_col]
                pedido[campo] = limpiar(campo, a_texto(f[j]))
        for k in ("1", "2"):                              # OTRO CAMPO k + NUEVO VALOR k
            otro, valor = celda(f, f"OTRO CAMPO {k}"), celda(f, f"NUEVO VALOR {k}")
            if otro or valor:
                campo = OTROS.get(norm(otro))
                if not campo or not valor:
                    avisos.append(f"fila {n}: OTRO CAMPO {k} '{otro}' / valor '{valor}' incompleto o no reconocido")
                else:
                    pedido[campo] = limpiar(campo, valor)
        if cuenta in datos:
            avisos.append(f"fila {n}: la cuenta {cuenta} está repetida en la solicitud (se usa la primera)")
            continue
        fv = None
        j = col.get("fecha visita")
        if j is not None and j < len(f):
            fv = f[j].date() if isinstance(f[j], datetime) else f[j] if isinstance(f[j], date) else None
        nota = celda(f, "OBSERVACIÓN") or celda(f, "NOTA")
        datos[cuenta] = {"pedido": pedido, "fecha_visita": fv, "nota": nota}
    return solicitante, datos, avisos
