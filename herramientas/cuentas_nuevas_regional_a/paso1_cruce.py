"""CUENTAS NUEVAS REGIONAL_A - PASO 1: estandarizar, cruzar con catastro y preparar la solicitud a Operaciones.

Entrada: el Excel de cuentas nuevas que manda Desarrollo (hoja del mes de "Control Cuentas Nuevas"), con columnas
  CONJUNTO, Nombre suscriptor, Dirección predio, Dirección correspondencia, Clase de uso, Estrato, UR, UNR, URD, UNRD.
  Arrástralo sobre ejecutar_paso1.bat (o déjalo en <mes>\\1_entrada).

Qué hace:
  1. Estandariza cada dirección: KR 67 183 21 T3 AP 101 (si la del predio no trae torre/apto, usa la de
     correspondencia).
  2. Busca cada unidad en catastro (misma vía + torre + apto/local, sin importar cómo esté escrita) y decide:
       CREAR ............... no existe en catastro -> va a Operaciones y luego a Proveedor TI
       ACTUALIZAR A S/S .... existe pero no está activa para cobro -> txt para SISCOM
       YA ACTIVA ........... existe y ya cobra (S/S) -> no se hace nada (se le informa a Desarrollo)
       REPETIDA ............ la misma unidad viene dos veces en el Excel de Desarrollo -> revisar
  3. Deja en <mes>\\:
       1 Cruce catastro.xlsx        (resumen por conjunto + detalle de las 500 + repetidas + formato del catastro)
       2 Datos operativos para Operaciones.xlsx  (solo las CREAR, en el formato que llena Operaciones)
       3 Actualizar SS.txt          (cuentas para SISCOM, formato 'cuenta|')
  4. Crea el borrador del correo a Operaciones (lo abre para que lo revises).
"""
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

import config
from modulos import catastro
from modulos.direcciones import estandarizar, llave

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]
COLS_OPERACIONES = ["CUENTA_CONTRATO", "Direccion", "Micro_recoleccion", "Micro_recoleccion_No_Pico", "Dias_recoleccion",
               "Micro_barrido", "Micro_contenerización", "Micro_contenerización_Pico", "Frecuencia_de_Barrido",
               "Coordenadas_X", "Coordenadas_Y", "Chip", "MANZANA", "LOTE", "CODIGO_BARRIO"]


def leer_entrada(ruta):
    x = pd.ExcelFile(ruta)
    hoja = max(x.sheet_names, key=lambda h: len(x.parse(h)))
    d = x.parse(hoja, dtype=str)
    d.columns = [str(c).strip() for c in d.columns]
    falta = [c for c in ("CONJUNTO", "Dirección predio") if c not in d.columns]
    if falta:
        sys.exit(f"❌ El Excel no tiene las columnas {falta}. Columnas: {list(d.columns)}")
    d = d[d["Dirección predio"].notna() | d.get("Dirección correspondencia", pd.Series(dtype=str)).notna()].copy()
    for c in ("CONJUNTO", "Clase de uso", "Nombre suscriptor"):
        if c in d:
            d[c] = d[c].fillna("").str.strip()
    return d, hoja


def unidades(r):
    """(ocupada/desocupada, residencial/no) según las columnas UR/UNR/URD/UNRD de Desarrollo."""
    v = {k: str(r.get(k) or "").strip() not in ("", "0", "nan") for k in ("UR", "UNR", "URD", "UNRD")}
    if v["URD"]:
        return "Desocupada", "UR"
    if v["UNRD"]:
        return "Desocupada", "UNR"
    if v["UNR"]:
        return "Ocupada", "UNR"
    return "Ocupada", "UR"


def main():
    print("=" * 70 + "\n CUENTAS NUEVAS REGIONAL_A - PASO 1 - Cruce con catastro\n" + "=" * 70)
    hoy = datetime.now()
    carpeta = config.CARPETA_TRABAJO / f"{hoy:%Y-%m} {MESES[hoy.month - 1]}"
    (carpeta / "1_entrada").mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1:
        entrada = Path(sys.argv[1].strip('"'))
        copia = carpeta / "1_entrada" / entrada.name          # copia del Excel de Desarrollo para trazabilidad
        if entrada.resolve().parent != copia.parent.resolve() and not copia.exists():
            import shutil
            shutil.copy2(entrada, copia)
    else:
        xs = sorted((carpeta / "1_entrada").glob("*.xlsx"), key=lambda p: p.stat().st_mtime)
        if not xs:
            sys.exit(f"❌ Arrastra el Excel de Desarrollo sobre ejecutar_paso1.bat o déjalo en {carpeta / '1_entrada'}")
        entrada = xs[-1]
    d, hoja = leer_entrada(entrada)
    print(f"  Entrada: {entrada.name} (hoja {hoja}) -> {len(d)} unidades")
    cat, fuente = catastro.cargar(config.CARPETA_CATASTRO, config.CARPETA_TRABAJO / "_cache")
    print(f"  Catastro: {fuente.name} -> {len(cat):,} cuentas")

    d["Dirección estandarizada"] = [estandarizar(p, c, getattr(config, "FORMATO_DIRECCION", "catastro")) for p, c in
                                    zip(d["Dirección predio"], d.get("Dirección correspondencia", [None] * len(d)))]
    k = d["Dirección estandarizada"].map(llave)
    d["k_cl"], d["k_to"], d["k_un"] = k.str[0], k.str[1], k.str[2]
    ou = d.apply(unidades, axis=1)
    d["Ocupación"], d["Tipo unidad"] = ou.str[0], ou.str[1]
    d["Repetida"] = d.duplicated(["k_cl", "k_to", "k_un"], keep=False)

    idx = cat.groupby(["k_cl", "k_to", "k_un"]).indices
    filas = []
    for _, r in d.iterrows():
        pos = idx.get((r.k_cl, r.k_to, r.k_un))
        m = cat.iloc[pos] if pos is not None else None
        base = {"Conjunto": r["CONJUNTO"], "Dirección Desarrollo": r["Dirección predio"],
                "Dirección correspondencia": r.get("Dirección correspondencia", ""),
                "Dirección estandarizada": r["Dirección estandarizada"], "Clase de uso": r.get("Clase de uso", ""),
                "Estrato": r.get("Estrato", ""), "Ocupación": r["Ocupación"], "Tipo unidad": r["Tipo unidad"],
                "Nombre suscriptor (Desarrollo)": r.get("Nombre suscriptor", "")}
        if not r.k_un:
            base.update({"Acción": "REVISAR", "Detalle": "La dirección no tiene apartamento/local: no se puede cruzar"})
        elif m is None or not len(m):
            base.update({"Acción": "CREAR", "Detalle": "No existe en catastro"})
        else:
            ss_ = m[(m.ESTADO == "S") & (m.ESTADO_COBRO == "S")]
            x = ss_.iloc[0] if len(ss_) else m.iloc[0]          # si alguna ya cobra, NO se activa otra (doble cobro)
            activa = len(ss_) > 0
            base.update({"Cuenta catastro": x.CUENTA_CONTRATO, "Dirección catastro": x.DIRECCION,
                         "Nombre catastro": x.NOMBRE, "Estado/cobro": f"{x.ESTADO}/{x.ESTADO_COBRO}",
                         "Tipo facturación": x.TIPO_FACTURACION, "Fecha ingreso": x.FECHA_INGRESO,
                         "Acción": "YA ACTIVA" if activa else "ACTUALIZAR A S/S",
                         "Detalle": ("Ya factura" + (" conjunta con Comercializadora" if x.TIPO_FACTURACION == "CONJUNTA" else "")
                                     if activa else f"Existe con estado {x.ESTADO}/{x.ESTADO_COBRO}") +
                                    (f" ({len(m)} cuentas con esta dirección)" if len(m) > 1 else "")})
        if r["Repetida"]:
            base["Detalle"] += " | REPETIDA en el Excel de Desarrollo"
        filas.append(base)
    out = pd.DataFrame(filas)

    out["Repetida en Excel Desarrollo"] = d["Repetida"].map({True: "SÍ", False: ""}).values
    resumen = out.pivot_table(index="Conjunto", columns="Acción", values="Dirección estandarizada", aggfunc="count",
                              fill_value=0, margins=True, margins_name="Total").reset_index()
    rep = out[out["Repetida en Excel Desarrollo"] == "SÍ"]
    cols_crear = ["Conjunto", "Dirección Desarrollo", "Dirección correspondencia", "Dirección estandarizada", "Clase de uso",
                  "Estrato", "Ocupación", "Tipo unidad", "Nombre suscriptor (Desarrollo)", "Acción", "Detalle",
                  "Repetida en Excel Desarrollo"]
    # REVISAR va arriba en el archivo de crear: nunca se pierde una unidad sin que la mires
    tabla_crear = pd.concat([out[out["Acción"] == "REVISAR"], out[out["Acción"] == "CREAR"]])[cols_crear]
    crear = out[out["Acción"] == "CREAR"].drop_duplicates("Dirección estandarizada")
    tabla_ss = out[out["Acción"].isin(["ACTUALIZAR A S/S", "YA ACTIVA"])].copy()
    tabla_ss["Acción"] = tabla_ss["Acción"].replace({"YA ACTIVA": "YA ESTABA ACTIVA"})
    tabla_ss = tabla_ss.sort_values(["Conjunto", "Acción", "Dirección estandarizada"])
    cuentas_ss = tabla_ss.drop_duplicates("Cuenta catastro")
    n_act = (cuentas_ss["Acción"] == "ACTUALIZAR A S/S").sum()
    n_ya = len(cuentas_ss) - n_act

    ruta_crear = carpeta / f"1 Cuentas a CREAR ({len(crear)}).xlsx"
    with pd.ExcelWriter(ruta_crear, engine="openpyxl") as w:
        tabla_crear.to_excel(w, sheet_name="Crear", index=False)
        resumen.to_excel(w, sheet_name="Resumen", index=False)
    formatear(ruta_crear)
    ruta_ss = carpeta / f"2 Cuentas a ACTUALIZAR SS ({len(cuentas_ss)}).xlsx"
    with pd.ExcelWriter(ruta_ss, engine="openpyxl") as w:
        tabla_ss.to_excel(w, sheet_name="Actualizar SS", index=False)
        resumen.to_excel(w, sheet_name="Resumen", index=False)
    formatear(ruta_ss)
    ruta_txt = carpeta / f"3 Actualizar SS SISCOM ({len(cuentas_ss)} cuentas).txt"
    with open(ruta_txt, "w", newline="") as fh:
        fh.write("".join(f"{x}|\r\n" for x in cuentas_ss["Cuenta catastro"]))

    adj = carpeta / "adjuntos correos"
    adj.mkdir(exist_ok=True)
    cam = pd.DataFrame({c: "" for c in COLS_OPERACIONES}, index=range(len(crear)))
    cam["Direccion"] = crear["Dirección estandarizada"].values
    ruta_cam = adj / f"Datos operativos para Operaciones {hoy:%d-%m-%Y}.xlsx"
    cam.to_excel(ruta_cam, index=False)
    formatear(ruta_cam)

    print("\n" + resumen.to_string(index=False))
    print(f"\n  1) CREAR: {len(crear)} unidades" + (f"  (+ {(out['Acción'] == 'REVISAR').sum()} por REVISAR, arriba en naranja)"
                                                if (out['Acción'] == 'REVISAR').any() else ""))
    print(f"  2) ACTUALIZAR SS: {len(cuentas_ss)} cuentas = {n_act} por activar + {n_ya} que ya estaban activas (azul)")
    print(f"     El txt de SISCOM lleva las {len(cuentas_ss)} (a las activas no les cambia nada)")
    if len(rep):
        print(f"  ⚠ {len(rep)} filas REPETIDAS en el Excel de Desarrollo (columna 'Repetida en Excel Desarrollo')")
    print(f"\n✅ Archivos en {carpeta}")
    borrador_operaciones(ruta_cam, crear)


def borrador_operaciones(adjunto, crear):
    conjuntos = crear["Conjunto"].nunique()
    html = (f"<p>Cordial saludo,</p><p>En línea con las gestiones comerciales en curso, agradezco tu colaboración "
            f"suministrando los datos operativos correspondientes a la relación de usuarios contenida en el archivo "
            f"adjunto. Esta información corresponde a {len(crear)} unidades de {conjuntos} conjuntos residenciales.</p>"
            f"<p>De antemano agradezco tu apoyo y gestión.</p><p>{config.FIRMA}</p>")
    asunto = f"SOLICITUD DATOS OPERATIVOS CUENTAS NUEVAS {datetime.now():%d%m}"
    try:
        import win32com.client as win32
        app = win32.Dispatch("Outlook.Application")
        mail = app.CreateItem(0)
        for c in app.Session.Accounts:
            if (c.SmtpAddress or "").lower() == config.CUENTA_CORREO.lower():
                mail.SendUsingAccount = c
        mail.To, mail.CC, mail.Subject, mail.HTMLBody = "; ".join(config.PARA_OPERACIONES), "; ".join(config.CC_OPERACIONES), asunto, html
        mail.Attachments.Add(str(adjunto))
        mail.Save()
        mail.Display()
        print("✅ Borrador a Operaciones creado y abierto. Revísalo y dale Enviar.")
    except Exception as e:
        print(f"  (No pude crear el borrador en Outlook: {e}. Adjunta '{adjunto.name}' a mano.)")


def formatear(ruta):
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    colores = {"CREAR": "E2EFDA", "ACTUALIZAR A S/S": "FFF2CC", "YA ACTIVA": "DDEBF7", "YA ESTABA ACTIVA": "BDD7EE",
                "REVISAR": "F8CBAD"}
    wb = load_workbook(ruta)
    for ws in wb:
        hdr = [c.value for c in ws[1]]
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF", name="Arial", size=10)
            c.fill = PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for row in ws.iter_rows(min_row=2):
            color = colores.get(row[hdr.index("Acción")].value) if "Acción" in hdr else None
            for c in row:
                c.font = Font(name="Arial", size=10)
                if color:
                    c.fill = PatternFill("solid", fgColor=color)
        for i, col in enumerate(ws.columns, 1):
            ws.column_dimensions[get_column_letter(i)].width = min(45, max(10, max(len(str(x.value or "")) for x in col) + 2))
        ws.freeze_panes = "A2"
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
    wb.save(ruta)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
