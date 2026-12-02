"""CUENTAS NUEVAS REGIONAL_A - PASO 2: con la respuesta de Operaciones -> Excel para Proveedor TI + borrador del correo.

Entrada: arrastra sobre ejecutar_paso2.bat el correo de Operaciones (.msg) o su Excel ("Datos operativos ...xlsx").
Qué hace:
  1. Toma las unidades de "1 Cuentas a CREAR (n).xlsx" del mes y les pega lo que llenó Operaciones (por dirección,
     sin importar cómo esté escrita).
  2. Revisa que nada quede vacío: manzana, lote, código de barrio, coordenadas, frecuencias y microrutas.
     (Las cuentas que se crean sin parámetros son las que después pide la Auditoría externa, como el 9002.)
  3. Arma "CUENTAS NUEVAS ZONA <Mes> <año>.xlsx" idéntico al de septiembre: mismas 26 columnas, con la C a la G
     ocultas y vacías (a la vista se ven 21).
  4. Deja el borrador del correo a Proveedor TI (lo abre para que lo revises y le des Enviar).
"""
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

import config
from modulos.direcciones import estandarizar, llave
from paso1_cruce import COLS_OPERACIONES, MESES

# Columnas EXACTAS del archivo de septiembre (26). Las de la C a la G van OCULTAS y vacías, como en septiembre:
# por eso a la vista se ven 21.
PLANTILLA = ["Nombre suscriptor ", " Dirección predio", "Dirección correspondencia ", "Teléfono", "Tipo documento ",
             "Número documento", "localidad ", "Barrio ", "Clase de uso ", "Estrato ",
             "Metros para cuentas no residenciales ", "Frecuencia recolección ", "Frecuencia barrido ",
             "Unidades residenciales ", "Unidades no residenciales ", "Tipo aforo para cuentas no residenciales ",
             "Fecha aforo para cuentas no residenciales ", "Longitud (x) ", "Latitud (y) ", "Cedula catastral",
             "Localidad", "ZONA", "CORREO", "linea", "CampoFinal", "CRITERIO"]
OCULTAS = ["C", "D", "E", "F", "G"]
ANCHOS = {"A": 18, "B": 29, "C": 29, "D": 9, "E": 15.9, "F": 19, "G": 9.4, "H": 9.1, "I": 19.4, "J": 7.6, "K": 34.9,
          "L": 21.9, "M": 18, "N": 22.3, "O": 25, "P": 37.6, "Q": 38.9, "R": 12, "S": 10.4, "T": 15, "U": 15,
          "V": 11.4, "W": 13, "X": 13, "Y": 13, "Z": 13}
OBLIGATORIOS = {"MANZANA": "manzana", "LOTE": "lote", "CODIGO_BARRIO": "código de barrio",
                "Coordenadas_X": "coordenada X", "Coordenadas_Y": "coordenada Y",
                "Dias_recoleccion": "frecuencia de recolección", "Frecuencia_de_Barrido": "frecuencia de barrido",
                "Micro_recoleccion": "microruta de recolección", "Micro_recoleccion_No_Pico": "microruta no pico",
                "Micro_barrido": "microruta de barrido"}


def vacio(v):
    return str(v if v is not None else "").strip().lstrip("0") in ("", ".", "nan", "NaN", "None")


def excel_de_operaciones(ruta, carpeta):
    """Del .msg saca el Excel adjunto; si ya es el Excel, lo usa."""
    ruta = Path(str(ruta).strip('"'))
    if ruta.suffix.lower() == ".msg":
        try:
            import extract_msg
        except ImportError:
            sys.exit("❌ Para leer el correo hay que instalar algo nuevo: corre otra vez instalar.bat "
                     "(o arrastra directamente el Excel de Operaciones).")
        m = extract_msg.Message(str(ruta))
        destino = carpeta / "1_entrada"
        destino.mkdir(parents=True, exist_ok=True)
        xs = []
        for a in m.attachments:
            n = a.longFilename or a.shortFilename or ""
            if n.lower().endswith((".xlsx", ".xls")):
                f = destino / f"Respuesta Operaciones - {n}"
                f.write_bytes(a.data)
                xs.append(f)
        m.close()
        if not xs:
            sys.exit("❌ El correo no trae ningún Excel adjunto.")
        return xs[0]
    if ruta.suffix.lower() in (".xlsx", ".xls"):
        destino = carpeta / "1_entrada" / f"Respuesta Operaciones - {ruta.name}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not destino.exists():
            shutil.copy2(ruta, destino)
        return destino
    sys.exit(f"❌ No sé leer {ruta.name}: arrastra el correo de Operaciones (.msg) o su Excel.")


def lista_crear():
    """(carpeta del mes, ruta, tabla CREAR). Sirve con el paso 1 nuevo ('1 Cuentas a CREAR (n).xlsx', hoja Crear)
    y con el anterior ('1 Cruce catastro.xlsx', hoja Detalle). Toma el más reciente."""
    candidatos = [p for p in config.CARPETA_TRABAJO.rglob("1 Cuentas a CREAR*.xlsx")] + \
                 [p for p in config.CARPETA_TRABAJO.rglob("1 Cruce catastro*.xlsx")]
    candidatos = [p for p in candidatos if not p.name.startswith("~$") and "1_entrada" not in p.parts]
    if not candidatos:
        sys.exit(f"❌ No encuentro el resultado del paso 1 ('1 Cuentas a CREAR' o '1 Cruce catastro') en "
                 f"{config.CARPETA_TRABAJO}. ¿Ya corriste el paso 1?")
    ruta = max(candidatos, key=lambda p: p.stat().st_mtime)
    hojas = pd.ExcelFile(ruta).sheet_names
    hoja = "Crear" if "Crear" in hojas else "Detalle"
    tabla = pd.read_excel(ruta, sheet_name=hoja, dtype=str)
    return ruta.parent, ruta, tabla


def texto(v):
    s = "" if v is None or str(v) in ("nan", "NaN", "None") else str(v).strip()
    return re.sub(r"\.0$", "", s)


def main():
    print("=" * 70 + "\n CUENTAS NUEVAS REGIONAL_A - PASO 2 - Respuesta de Operaciones -> Proveedor TI\n" + "=" * 70)
    if len(sys.argv) < 2:
        sys.exit("❌ Arrastra el correo de Operaciones (.msg) o su Excel sobre ejecutar_paso2.bat")
    carpeta, ruta_crear, crear = lista_crear()
    m = re.match(r"(\d{4})-\d{2} (.+)", carpeta.name)
    hoy = datetime.now()
    anio, mes = (m.group(1), m.group(2)) if m else (str(hoy.year), MESES[hoy.month - 1])
    print(f"  Mes: {carpeta.name}")
    ruta_cam = excel_de_operaciones(sys.argv[1], carpeta)
    cam = pd.read_excel(ruta_cam, dtype=str)
    cam.columns = [str(c).strip() for c in cam.columns]
    falta = [c for c in COLS_OPERACIONES if c not in cam.columns]
    if falta:
        sys.exit(f"❌ El Excel de Operaciones no tiene las columnas {falta}")
    revisar = crear[crear["Acción"] == "REVISAR"]
    crear = crear[crear["Acción"] == "CREAR"].drop_duplicates("Dirección estandarizada")
    print(f"  {ruta_crear.name}: {len(crear)} a crear" + (f" (+ {len(revisar)} en REVISAR, que no van a Proveedor TI)" if len(revisar) else ""))
    print(f"  Operaciones: {ruta_cam.name}: {len(cam)} filas")

    k = lambda d: tuple(llave(d))
    cam["_k"] = cam["Direccion"].map(k)
    dup = cam[cam["_k"].duplicated(keep=False)]
    por_k = {x["_k"]: x for _, x in cam.drop_duplicates("_k").iterrows()}
    formato = getattr(config, "FORMATO_DIRECCION", "corto")
    filas, problemas = [], []
    usadas = set()
    for _, r in crear.iterrows():
        kk = k(r["Dirección estandarizada"])
        c = por_k.get(kk)
        direccion = estandarizar(r["Dirección estandarizada"], formato=formato)
        if c is None:
            problemas.append((direccion, "Operaciones no devolvió datos para esta dirección"))
            continue
        usadas.add(kk)
        for col, nombre in OBLIGATORIOS.items():
            if vacio(c.get(col)):
                problemas.append((direccion, f"Sin {nombre}" + (" (la Auditoría externa la va a pedir)"
                                                                if col in ("Micro_barrido", "MANZANA", "LOTE") else "")))
        tipo, ocup = r["Tipo unidad"], r["Ocupación"]
        estrato = texto(r["Estrato"])
        clase = texto(r["Clase de uso"])
        clase = f"Residencial estrato {estrato}" if clase.lower().startswith("resid") else \
            config.CLASE_USO_PROVEEDOR.get(clase, clase)            # lo no residencial: tal como lo trae Desarrollo
        nombre = texto(r.get("Nombre suscriptor (Desarrollo)")) or texto(r["Conjunto"])
        fila = dict.fromkeys(PLANTILLA, "")
        fila.update({
            "Nombre suscriptor ": nombre, " Dirección predio": direccion,
            "Barrio ": texto(c["CODIGO_BARRIO"]).lstrip("0"), "Clase de uso ": clase, "Estrato ": estrato,
            "Frecuencia recolección ": texto(c["Dias_recoleccion"]), "Frecuencia barrido ": texto(c["Frecuencia_de_Barrido"]),
            "Unidades residenciales ": "1" if tipo == "UR" else "0",
            "Unidades no residenciales ": "1" if tipo == "UNR" else "0",
            "Longitud (x) ": texto(c["Coordenadas_X"]), "Latitud (y) ": texto(c["Coordenadas_Y"]),
            "Cedula catastral": texto(c["Chip"]), "Localidad": config.LOCALIDAD, "ZONA": config.ZONA,
            "CRITERIO": config.CRITERIO.get(ocup, ""),
        })
        filas.append(fila)
    sobran = cam[~cam["_k"].isin(usadas)]
    for _, x in sobran.iterrows():
        problemas.append((x["Direccion"], "Operaciones la devolvió pero no está en la lista de CREAR"))
    for _, x in dup.iterrows():
        problemas.append((x["Direccion"], "Viene repetida en el Excel de Operaciones"))

    salida = pd.DataFrame(filas, columns=PLANTILLA)
    # como en septiembre: los números van como número (no como texto)
    for col, tipo_num in {"Barrio ": int, "Estrato ": int, "Frecuencia recolección ": int, "Frecuencia barrido ": int,
                          "Unidades residenciales ": int, "Unidades no residenciales ": int, "Longitud (x) ": float,
                          "Latitud (y) ": float, "ZONA": int}.items():
        salida[col] = salida[col].map(lambda v: tipo_num(float(v)) if str(v).strip() not in ("", "nan") else None)
    adj = carpeta / "adjuntos correos"
    adj.mkdir(exist_ok=True)
    ruta = adj / f"CUENTAS NUEVAS ZONA {mes} {anio}.xlsx"
    with pd.ExcelWriter(ruta, engine="openpyxl") as w:              # sin colores ni formato: igual a septiembre
        salida.to_excel(w, sheet_name="Hoja1", index=False)
        from openpyxl.styles import Font
        hoja = w.sheets["Hoja1"]
        for c in hoja[1]:
            c.font = Font(name="Calibri", bold=True)
        for letra, ancho in ANCHOS.items():
            hoja.column_dimensions[letra].width = ancho
        for letra in OCULTAS:
            hoja.column_dimensions[letra].hidden = True

    print(f"\n  Resumen ({len(salida)} cuentas):")
    print("   " + salida.groupby(["Nombre suscriptor ", "CRITERIO"], dropna=False).size().to_string().replace("\n", "\n   "))
    if (salida["Unidades no residenciales "] == "1").any():
        print("  ℹ Hay locales (UNR): la plantilla pide metros, tipo y fecha de aforo para no residenciales. "
              "Quedaron vacíos: llénalos si Desarrollo los tiene.")
    if problemas:
        txt = adj / "REVISAR antes de enviar.txt"
        txt.write_text("\n".join(f"{d}: {p}" for d, p in problemas), encoding="utf-8")
        print(f"\n  ⚠ {len(problemas)} cosas para revisar (también en '{txt.name}'):")
        for d, p in problemas[:25]:
            print(f"     - {d}: {p}")
    else:
        print("\n  ✅ Todas las cuentas tienen manzana, lote, barrio, coordenadas, frecuencias y microrutas.")
    print(f"\n✅ {ruta}")
    borrador_proveedor(ruta, mes, anio, salida)


def borrador_proveedor(adjunto, mes, anio, salida):
    criterios = set(salida["CRITERIO"])
    parametro = ("predios desocupados" if criterios == {"UHD"} else "predios ocupados" if criterios == {"UH"}
                 else "predios desocupados y ocupados según corresponda")
    html = ("<p>Cordial saludo, estimados PROVEEDOR.</p><p>En línea con las gestiones comerciales de identificación "
            "de nuevos predios en la ZONA, nos permitimos solicitar su amable colaboración para que dichos predios "
            "sean incluidos en el catastro correspondiente.</p><p>Lo anterior, con el fin de que puedan ser "
            f"considerados dentro de la liquidación de este ciclo bajo el parámetro de {parametro}.</p>"
            f"<p>Agradecemos de antemano su valioso apoyo y gestión.</p><p>{config.FIRMA}</p>")
    asunto = f"CUENTAS NUEVAS {mes.upper()} {anio}"
    try:
        import win32com.client as win32
        app = win32.Dispatch("Outlook.Application")
        mail = app.CreateItem(0)
        for c in app.Session.Accounts:
            if (c.SmtpAddress or "").lower() == config.CUENTA_CORREO.lower():
                mail.SendUsingAccount = c
        mail.To, mail.CC = "; ".join(config.PARA_PROVEEDOR), "; ".join(config.CC_PROVEEDOR)
        mail.Subject, mail.HTMLBody = asunto, html
        mail.Attachments.Add(str(adjunto))
        mail.Save()
        mail.Display()
        print("✅ Borrador a Proveedor TI creado y abierto. Revísalo y dale Enviar.")
    except Exception as e:
        print(f"  (No pude crear el borrador en Outlook: {e}. Adjunta '{adjunto.name}' a mano.)")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
