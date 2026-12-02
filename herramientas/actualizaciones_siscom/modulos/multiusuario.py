"""Cuentas MULTIUSUARIO: no se actualizan por el cargue masivo (SISCOM responde "La cuenta es multiusuario").

Cómo se reconocen: en el plano del catastro, DESCRIPCION_TIPOPRODUCTOR empieza por "Multiusuario"
(ej. "Multiusuario Residencial Estrato 4", "Multiusuario No Residencial Comercial").
Verificado 10-11-2026 con el lote 1 de direcciones: 60 de 60 multiusuario marcadas y 0 de las otras 940.
(CODIGO_MULTI no sirve: viene vacío en 7 de esas 60.)

Qué hace: las saca de la solicitud y deja en cuentas_notes\\multiusuario:
  - multiusuario_<solicitud>_<fecha>.xlsx  -> qué se le debe cambiar a cada una (documento origen + razón)
  - cuentas_multiusuario_<solicitud>_<fecha>.txt -> CUENTA| (por si el otro proceso pide el txt)
"""
import bz2
import io
from datetime import date

import openpyxl

from .catastro_plano import ultimo_plano
from .excel_util import libro_control, norm
from .siscom import escribir_cuentas, ruta_libre

COLUMNAS = ["CUENTA_CONTRATO", "SUSCRIPTOR", "DESCRIPCION_TIPOPRODUCTOR", "TIPO_PRODUCTOR", "CODIGO_MULTI",
            "PORCENTAJE_MULTI", "DIRECCION", "UH", "UNH", "ESTRATO", "ESTADO", "ESTADO_COBRO", "PUERTAAPUERTA",
            "NOMBRE", "CICLO"]
# campo de la solicitud (SISCOM) -> columna del catastro, para mostrar el valor de hoy
VALOR_HOY = {"DIR PREDIO": "DIRECCION", "UR": "UH", "UNR": "UNH", "ESTRATO": "ESTRATO", "CLASE USO": "TIPO_PRODUCTOR",
             "ESTADO CUENTA": "ESTADO", "ESTADO COBRO": "ESTADO_COBRO", "PUERTA PUERTA": "PUERTAAPUERTA",
             "NOMBRE": "NOMBRE"}
NOMBRE_CAMPO = {"DIR PREDIO": "Dirección (predio y envío)"}


def es_multi(info):
    return "multiusuario" in (info.get("DESCRIPCION_TIPOPRODUCTOR") or "").lower()


def _abrir(ruta):
    if ruta.suffix.lower() == ".bz2":
        return io.TextIOWrapper(bz2.open(ruta), encoding="latin-1", errors="replace")
    return open(ruta, encoding="latin-1", errors="replace")


def leer_catastro(carpeta, cuentas):
    """-> ({cuenta: {columna: valor}}, nombre del plano) solo para las cuentas pedidas. (None, None) si no hay plano."""
    ruta = ultimo_plano(carpeta)
    if ruta is None:
        return None, None
    buscadas = {c.lstrip("0") for c in cuentas}
    datos = {}
    with _abrir(ruta) as f:
        titulos = [t.strip().upper() for t in f.readline().rstrip("\r\n").split("|")]
        if "DESCRIPCION_TIPOPRODUCTOR" not in titulos:
            raise RuntimeError(f"El plano {ruta.name} no trae la columna DESCRIPCION_TIPOPRODUCTOR")
        pos = {c: titulos.index(c) for c in COLUMNAS if c in titulos}
        llave = pos.get("CUENTA_CONTRATO", pos.get("SUSCRIPTOR"))
        for linea in f:
            p = linea.rstrip("\r\n").split("|")
            if llave >= len(p):
                continue
            c = p[llave].strip().lstrip("0")
            if c in buscadas:
                datos[c] = {k: p[j].strip() for k, j in pos.items() if j < len(p)}
    return datos, ruta.name


def motivo_solicitud(ruta_sol):
    """Lee la fila 'Motivo:' de la solicitud (si la tiene)."""
    try:
        wb = openpyxl.load_workbook(ruta_sol, read_only=True, data_only=True)
        ws = wb["Solicitud"] if "Solicitud" in wb.sheetnames else wb.active
        for f in ws.iter_rows(max_row=15, values_only=True):
            textos = [norm(v) for v in f]
            if "motivo" in textos:
                j = textos.index("motivo")
                return str(f[j + 1] or "").strip() if j + 1 < len(f) else ""
    except Exception:
        pass
    return ""


def separar(ruta_sol, datos, carpeta_catastro, carpeta_destino=None):
    """Quita de `datos` las cuentas multiusuario.
    Si se da carpeta_destino, deja ahí el Excel (qué cambiar) y el txt de esas cuentas.
    -> (datos_sin_multi, multis {cuenta: info catastro}, ruta_excel | None, aviso | None)"""
    cat, plano = leer_catastro(carpeta_catastro, list(datos))
    if cat is None:
        return datos, {}, None, (f"sin plano del catastro en {carpeta_catastro}: NO se revisaron multiusuario "
                                 "(SISCOM las rechazará al cargar)")
    multis = {c: cat[c.lstrip("0")] for c in datos if c.lstrip("0") in cat and es_multi(cat[c.lstrip("0")])}
    resto = {c: d for c, d in datos.items() if c not in multis}
    if not multis or carpeta_destino is None:
        return resto, multis, None, None

    carpeta_destino.mkdir(parents=True, exist_ok=True)
    motivo = motivo_solicitud(ruta_sol)
    filas = []
    for c in multis:
        info = multis[c]
        for campo, nuevo in datos[c]["pedido"].items():
            filas.append([c, ruta_sol.name, motivo or "(la solicitud no trae motivo)",
                          NOMBRE_CAMPO.get(campo, campo), info.get(VALOR_HOY.get(campo, ""), ""), nuevo,
                          info.get("DESCRIPCION_TIPOPRODUCTOR", ""), info.get("CODIGO_MULTI", ""),
                          info.get("PORCENTAJE_MULTI", ""), info.get("UH", ""), info.get("UNH", ""),
                          info.get("CICLO", ""), datos[c].get("nota") or ""])
    hoy = f"{date.today():%d_%m_%Y}"
    ruta_xlsx = ruta_libre(carpeta_destino / f"multiusuario_{ruta_sol.stem}_{hoy}.xlsx")
    libro_control({
        "Multiusuario": (["CUENTA", "Documento origen", "Razón de la modificación", "Qué se cambia",
                          "Valor hoy (catastro)", "Valor nuevo", "Tipo productor", "Cuenta matriz (CODIGO_MULTI)",
                          "% multiusuario", "UH", "UNH", "Ciclo", "Nota de la solicitud"], filas),
        "Datos": (["Dato", "Valor"], [["Documento origen", ruta_sol.name], ["Razón", motivo],
                                      ["Cuentas multiusuario", str(len(multis))],
                                      ["Plano del catastro", plano], ["Fecha", f"{date.today():%d/%m/%Y}"],
                                      ["Regla", "DESCRIPCION_TIPOPRODUCTOR empieza por 'Multiusuario'"],
                                      ["Qué falta", "Se actualizan por el proceso de multiusuario (no por el "
                                                    "cargue masivo)"]]),
    }, ruta_xlsx)
    escribir_cuentas(list(multis), ruta_libre(carpeta_destino / f"cuentas_multiusuario_{ruta_sol.stem}_{hoy}.txt"))
    return resto, multis, ruta_xlsx, None
