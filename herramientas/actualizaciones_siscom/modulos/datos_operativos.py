"""Datos operativos (microrutas y frecuencias) para la plantilla 'modificar_datosoperativos' de SISCOM.

Regla (Facturación, 27-oct-2026): a una cuenta sin datos operativos se le ponen los de las DEMÁS unidades del
mismo predio (mismo conjunto). Aquí además:
  - Solo se usan unidades del mismo tipo de población (urbano con urbano, rural con rural). Si no hay
    suficientes, se usan todas las del predio (menos para microruta de barrido).
  - Las cuentas RURALES no llevan microruta de barrido. Si una rural la TIENE, se le pone 0 (regla de Analista,
    09-11-2026: "toda cuenta rural no debería tener código de microbarrido"). Es la única excepción a "no pisar".
  - Nunca se pisa un dato que ya existe: solo se llena lo que hoy está vacío o en 0.
  - Si el insumo trae un valor (ej. confirmado por Operaciones), ese manda.
  - Lo que no es seguro queda en la hoja 'Revisar' (amarillo) y NO entra al plano.
"""
import bz2
import io
import re
from collections import Counter
from pathlib import Path

import pandas as pd

# ------------------------------------------------------------ lectura
def ultimo_plano(carpeta):
    carpeta = Path(carpeta)
    planos = [p for p in carpeta.iterdir() if p.is_file() and "catastro" in p.name.lower()
              and p.suffix.lower() in (".bz2", ".txt", ".csv", "")] if carpeta.exists() else []
    return max(planos, key=lambda p: p.stat().st_mtime) if planos else None


def leer_catastro(ruta):
    ruta = Path(ruta)
    datos = bz2.open(ruta, "rb").read() if ruta.suffix.lower() == ".bz2" else ruta.read_bytes()
    for enc in ("utf-8-sig", "latin-1"):
        try:
            texto = datos.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    df = pd.read_csv(io.StringIO(texto), sep="|", dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].str.strip()
    df["_PREDIO"] = df["DIRECCION"].map(clave_predio)
    df["_RURAL"] = df["TIPO_POBLACION"].str.upper().str.startswith("RUR")
    return df


def leer_cuentas(ruta):
    """Excel / csv / txt con las cuentas. Devuelve DataFrame con CUENTA_CONTRATO + columnas que traiga
    (si trae columnas con el nombre de la plantilla, esos valores se respetan)."""
    ruta = Path(ruta)
    if ruta.suffix.lower().startswith(".xls"):
        df = pd.read_excel(ruta, dtype=str).fillna("")
    else:
        texto = ruta.read_bytes().decode("utf-8-sig", errors="replace")
        primera = texto.splitlines()[0] if texto.strip() else ""
        sep = max(["|", ";", ",", "\t"], key=primera.count)
        df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False)
        if df.columns[0].strip().isdigit():          # sin títulos
            df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False, header=None)
            df.columns = ["CUENTA_CONTRATO"] + [f"col{i}" for i in range(1, len(df.columns))]
    df.columns = [str(c).strip() for c in df.columns]
    col = next((c for c in df.columns if "cuenta" in c.lower()), df.columns[0])
    df = df.rename(columns={col: "CUENTA_CONTRATO"})
    df["CUENTA_CONTRATO"] = df["CUENTA_CONTRATO"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    df = df[df["CUENTA_CONTRATO"].str.fullmatch(r"\d{5,}")]
    return df.drop_duplicates("CUENTA_CONTRATO").reset_index(drop=True)


# ------------------------------------------------------------ reglas
COMPLEMENTOS = r"TO|AP|IN|CA|CS|LC|BQ|MZ|OF|PI|ET|UN|ED|BG|PQ|GA|DP|ST|PH|CN|LT|SO|SS"


def clave_predio(direccion):
    """'CL 235 A NO 54  52 TO 4 AP 304' y 'CL 235 A 54 52 TO 4 AP 304' -> 'CL 235 A 54 52'."""
    d = re.sub(r"\s+", " ", str(direccion or "").upper()).strip()
    d = re.split(rf"\s(?:{COMPLEMENTOS})\s", d + " ", maxsplit=1)[0].strip()
    return " ".join(re.sub(r"\s(NO|#|N°)\s", " ", f" {d} ").replace("-", " ").split())


def vacio(v):
    return str(v if v is not None else "").strip().lstrip("0") in ("", ".", "NAN", "nan", "NONE")


def _moda(serie):
    vals = [str(v).strip() for v in serie if not vacio(v)]
    if not vals:
        return "", 0, 0
    v, n = Counter(vals).most_common(1)[0]
    return v, n, len(vals)


def proponer(cat, cuentas, mapeo, campos, min_ref=2, pct_min=0.5, solo_si_vienen=()):
    """Para cada cuenta pedida: qué se llena, con qué valor y de dónde sale.

    cuentas : DataFrame (CUENTA_CONTRATO + columnas opcionales con nombres de la plantilla)
    mapeo   : {columna plantilla: columna catastro}
    campos  : columnas de la plantilla que la herramienta puede proponer
    Devuelve (cargue, detalle, revisar, no_encontradas)
    """
    pedidas = set(cuentas["CUENTA_CONTRATO"])
    m = cat[cat["CUENTA_CONTRATO"].isin(pedidas)].drop_duplicates("CUENTA_CONTRATO").set_index("CUENTA_CONTRATO")
    no_encontradas = sorted(pedidas - set(m.index))
    dados = cuentas.set_index("CUENTA_CONTRATO")
    por_predio = {k: g for k, g in cat[cat["_PREDIO"].isin(set(m["_PREDIO"]))].groupby("_PREDIO")}
    llave = mapeo.get("Micro_recoleccion", "MICRORECOLECCION")

    cargue, detalle, revisar = [], [], []
    for cuenta in cuentas["CUENTA_CONTRATO"]:
        if cuenta not in m.index:
            continue
        r = m.loc[cuenta]
        predio = por_predio.get(r["_PREDIO"], cat.iloc[0:0])
        ref_todas = predio[~predio["CUENTA_CONTRATO"].isin(pedidas) & ~predio[llave].map(vacio)]
        ref_igual = ref_todas[ref_todas["_RURAL"] == r["_RURAL"]]
        fila = {"CUENTA_CONTRATO": cuenta}
        for campo in campos:
            col = mapeo[campo]
            actual = r.get(col, "")
            dado = str(dados.loc[cuenta].get(campo, "")).strip() if campo in dados.columns else ""
            base = {"Cuenta": cuenta, "Dirección": r["DIRECCION"], "Tipo población": r["TIPO_POBLACION"],
                    "Estado cobro": r["ESTADO_COBRO"], "Campo": campo, "Actual": actual}
            if dado:
                fila[campo] = dado
                detalle.append({**base, "Nuevo": dado, "Fuente": "Dado en el insumo", "Confianza": "Dada"})
                continue
            if col == "MICROBARRIDO" and r["_RURAL"] and not vacio(actual):
                # única excepción a "no pisar": lo rural no lleva barrido -> se pone 0 (09-11-2026)
                fila[campo] = "0"
                detalle.append({**base, "Nuevo": "0", "Fuente": "Rural con microruta de barrido: se pone 0 "
                                "(lo rural no lleva barrido)", "Confianza": "Regla"})
                continue
            if campo in solo_si_vienen or not vacio(actual):
                continue                                   # no se propone / ya tiene dato: no se pisa
            if col == "MICROBARRIDO" and r["_RURAL"]:
                detalle.append({**base, "Nuevo": "", "Fuente": "Rural: no aplica barrido", "Confianza": "-"})
                continue
            if col == "MICROBARRIDO":
                # Regla de Facturación (27-oct-2026): la microruta de barrido del mismo conjunto, la tenga quien la tenga
                ref = predio[~predio["CUENTA_CONTRATO"].isin(pedidas) & ~predio[col].map(vacio)]
                v, n, total = _moda(ref[col])
                fuente = f"Microruta de barrido del conjunto ({n} de {len(ref)} unidades que la tienen)" if v else \
                    "Ninguna unidad del conjunto tiene microruta de barrido"
                seguro = bool(v)
            else:
                ref = ref_igual if len(ref_igual) >= min_ref else ref_todas
                v, n, total = _moda(ref[col])
                tipo = "mismo tipo de población" if ref is ref_igual else "todo el predio"
                fuente = f"{n} de {len(ref)} unidades del predio con datos ({tipo})" if v else \
                    "Ninguna unidad del predio con datos lo tiene"
                seguro = bool(v) and n >= min_ref and n / max(len(ref), 1) >= pct_min
            if not v and col != "MICROBARRIDO":
                # nadie en el predio lo tiene (ej. contenerización): no aplica, se deja igual
                detalle.append({**base, "Nuevo": "", "Fuente": fuente + ": se deja igual", "Confianza": "-"})
                continue
            item = {**base, "Nuevo": v, "Fuente": fuente, "Confianza": "Alta" if seguro else "Revisar"}
            detalle.append(item)
            if seguro:
                fila[campo] = v
            else:
                revisar.append(item)
        if len(fila) > 1:
            cargue.append(fila)
    return cargue, pd.DataFrame(detalle), pd.DataFrame(revisar), no_encontradas


def faltantes(cat, solo_con_cobro=True, empieza_por=""):
    """Cuentas activas sin datos operativos (frecuencia de recolección y microruta de recolección vacías)."""
    c = cat[cat["ESTADO"] == "S"]
    if solo_con_cobro:
        c = c[c["ESTADO_COBRO"] == "S"]
    if empieza_por:
        c = c[c["DIRECCION"].str.upper().str.startswith(empieza_por.upper().strip())]
    c = c[c["RECOLECCION"].map(vacio) & c["MICRORECOLECCION"].map(vacio)]
    return pd.DataFrame({"CUENTA_CONTRATO": c["CUENTA_CONTRATO"].tolist()})


def rurales_con_microbarrido(cat, solo_con_cobro=True):
    """Cuentas activas RURALES que tienen código de microbarrido (no deberían: se les pone 0)."""
    c = cat[(cat["ESTADO"] == "S") & cat["_RURAL"] & ~cat["MICROBARRIDO"].map(vacio)]
    if solo_con_cobro:
        c = c[c["ESTADO_COBRO"] == "S"]
    return pd.DataFrame({"CUENTA_CONTRATO": c["CUENTA_CONTRATO"].tolist()})


def escribir_plano(filas, columnas, ruta):
    """Igual a la plantilla: títulos, separado por |, UTF-8 con BOM, CRLF. Vacío = no se cambia."""
    lineas = ["|".join(columnas)] + ["|".join(str(f.get(c, "")) for c in columnas) for f in filas]
    Path(ruta).write_bytes(("\r\n".join(lineas) + "\r\n").encode("utf-8-sig"))
    return ruta
