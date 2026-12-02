"""REGIONAL_B — Usuarios nuevos del mes (cada día 15) -> archivo para SisRegional + correo a Facturación (SisRegional).

Regla (empalme con Facturación, ACT-EMP-004 §10, y llamada con Gerencia 11-11-2026):
  - Fuente: el consolidado de Gerencia (hoja "Consolidado"). Se alimenta solo; tú dejas una copia en regional_b\\cuentas_nuevas.
  - Se toman los usuarios con "Fecha Inicio de Operación" en el MES ANTERIOR (el 15-nov se incorporan los de octubre).
  - Se quitan los que tienen Desistimientos = SI.
  - En Regional B son USUARIOS (IDU), no cuentas: la cuenta es del predio; los usuarios son sus unidades.
  - SisRegional liquida hasta el día 20: el correo le reporta lo incorporado y le pide cuántos logró liquidar.
Formato del archivo = el de septiembre 2026 (cargue_septiembre.csv): separado por |, UTF-8 con BOM, con títulos.
"""
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pandas as pd

import config
from modulos import base, util

MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE",
         "NOVIEMBRE", "DICIEMBRE"]
TITULOS = ["IDU", "MUNICIPIO", "FECHA_INGRESO", "TIPO_POBLACION", "CLASE SERVICIO", "IND_PREDIODESOCUPADO",
           "ESTRATO", "DIRECCION", "BARRIO", "TIPO_VINCULACION", "Fecha Inicio de Operacion"]
INICIAL = {"COMERCIAL": "C", "INDUSTRIAL": "I", "OFICIAL": "O"}


def fecha_txt(v):
    """9/09/2026 (día sin cero, mes con cero), como el archivo de septiembre."""
    if v is None or pd.isna(v):
        return ""
    d = pd.Timestamp(v)
    return f"{d.day}/{d.month:02d}/{d.year}"


def texto(v):
    return "" if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v)


def clase_y_estrato(clase):
    c = texto(clase).strip()
    if c.upper().startswith("RESIDENCIAL"):
        return "RESIDENCIAL", c.split()[-1]                       # "Residencial Estrato 2" -> 2
    return c, INICIAL.get(c.upper(), c[:1].upper())              # "Comercial " -> Comercial, C


def mes_anterior(hoy):
    y, m = (hoy.year, hoy.month - 1) if hoy.month > 1 else (hoy.year - 1, 12)
    return f"{y}-{m:02d}"


def main():
    print("=" * 70)
    print(" REGIONAL_B — Usuarios nuevos del mes para SisRegional")
    print("=" * 70)
    defecto = mes_anterior(date.today())
    periodo = input(f"\nMes de PRESTACIÓN a incorporar AAAA-MM (Enter = {defecto}): ").strip() or defecto
    y, m = map(int, periodo.split("-"))
    solo_registrar = input("¿Ese mes YA se cargó en SisRegional y solo quieres registrarlo en la base? (s/N): ").strip().lower() == "s"

    cons = sorted(config.CARPETA_REGIONAL_B_NUEVAS.glob(config.PATRON_CONSOLIDADO), key=lambda p: p.stat().st_mtime)
    if not cons:
        raise SystemExit(f"❌ No encuentro el consolidado ({config.PATRON_CONSOLIDADO}) en {config.CARPETA_REGIONAL_B_NUEVAS}")
    ruta = cons[-1]
    dias = (datetime.now() - datetime.fromtimestamp(ruta.stat().st_mtime)).days
    print(f"\nConsolidado: {ruta.name}" + (f"  ⚠ la copia tiene {dias} días: ¿la actualizaste hoy?" if dias > 2 else ""))
    print("  leyendo (tarda ~1 minuto, es un archivo grande)...")
    df = pd.read_excel(ruta, sheet_name=config.HOJA_CONSOLIDADO, dtype=object)
    df = df[df["IDU (Energia)"].notna() & (df["IDU (Energia)"].astype(str).str.strip() != "0")]
    df["FI"] = pd.to_datetime(df["Fecha Inicio de Operación"], errors="coerce")
    del_mes = df[(df.FI.dt.year == y) & (df.FI.dt.month == m)].copy()
    del_mes["IDU"] = del_mes["IDU (Energia)"].map(lambda v: str(int(float(v))) if str(v).replace(".", "").isdigit() else str(v))
    desist = del_mes[del_mes["Desistimientos"].astype(str).str.strip().str.upper() == "SI"]
    candidatos = del_mes.drop(desist.index)

    with base.conectar(config.BASE_DATOS) as con:
        ya = {r["identificador"]: r["periodo"] for r in con.execute(
            "SELECT identificador, periodo FROM unidades WHERE sede = 'REGIONAL_B' AND periodo <> ?", (periodo,))}
        repetidos = candidatos[candidatos.IDU.isin(ya)]
        dentro_mes = candidatos[candidatos.IDU.duplicated(keep="first")]
        cargar = candidatos.drop(repetidos.index).drop(dentro_mes.index, errors="ignore")

        filas = []
        for r in cargar.itertuples():
            clase, estrato = clase_y_estrato(r[df.columns.get_loc("Clase de Uso") + 1])
            g = lambda col: r[df.columns.get_loc(col) + 1]
            filas.append({"IDU": r.IDU, "MUNICIPIO": texto(g("MUNICIPIO")),
                          "FECHA_INGRESO": fecha_txt(g("Fecha de Vinculacion Empresa")),
                          "TIPO_POBLACION": texto(g("Zona")), "CLASE SERVICIO": clase, "IND_PREDIODESOCUPADO": "",
                          "ESTRATO": estrato, "DIRECCION": texto(g("Dirección")), "BARRIO": texto(g("Barrio")),
                          "TIPO_VINCULACION": texto(g("Tipo de Vinculacion")),
                          "Fecha Inicio de Operacion": fecha_txt(g("Fecha Inicio de Operación"))})
        salida = pd.DataFrame(filas, columns=TITULOS)
        nombre = f"NUEVAS_REGIONAL_B_{MESES[m - 1]}_{y}.csv"
        archivo = None
        if not solo_registrar and len(salida):
            archivo = util.ruta_libre(config.CARPETA_REGIONAL_B_NUEVAS / nombre)
            with open(archivo, "w", encoding="utf-8-sig", newline="\r\n") as f:
                f.write("|".join(TITULOS) + "\n")
                for x in filas:
                    f.write("|".join(x[c].replace("|", " ") for c in TITULOS) + "\n")

        # --- base de datos ---
        for x in filas:
            con.execute("""INSERT OR REPLACE INTO unidades(sede, periodo, identificador, municipio, direccion, barrio,
                           clase_uso, estrato, zona, tipo_vinculacion, fecha_ingreso, fecha_inicio_operacion, estado,
                           archivo, creado) VALUES ('REGIONAL_B',?,?,?,?,?,?,?,?,?,?,?, 'INCORPORADA', ?, ?)""",
                        (periodo, x["IDU"], x["MUNICIPIO"], x["DIRECCION"], x["BARRIO"], x["CLASE SERVICIO"],
                         x["ESTRATO"], x["TIPO_POBLACION"], x["TIPO_VINCULACION"], x["FECHA_INGRESO"],
                         x["Fecha Inicio de Operacion"], archivo.name if archivo else nombre, util.ahora()))
        con.execute("INSERT INTO envios_sisregional(periodo, archivo, incorporados, fecha_envio) VALUES (?,?,?,?) "
                    "ON CONFLICT(periodo) DO UPDATE SET archivo = excluded.archivo, incorporados = excluded.incorporados, "
                    "fecha_envio = excluded.fecha_envio",
                    (periodo, archivo.name if archivo else nombre, len(filas), util.ahora()))

    # --- control ---
    resumen = salida.groupby(["MUNICIPIO", "TIPO_VINCULACION"]).size().reset_index(name="usuarios") if len(salida) \
        else pd.DataFrame()
    fuera = pd.concat([
        desist.assign(Motivo="Desistimiento = SI"),
        repetidos.assign(Motivo=repetidos.IDU.map(lambda n: f"ya se incorporó en {ya[n]}")),
        dentro_mes.assign(Motivo="IDU repetido en el mismo mes"),
    ])[["IDU", "MUNICIPIO", "Dirección", "Fecha Inicio de Operación", "Motivo"]] if len(del_mes) else pd.DataFrame()
    control = util.excel(config.CARPETA_REGIONAL_B_NUEVAS / "control" / f"control_nuevas_{periodo}.xlsx",
                         {"Resumen": resumen, "Cargue": salida, "No van": fuera})

    nombre_mes = f"{MESES[m - 1].capitalize()} {y}"
    print(f"\nPrestación {nombre_mes}: {len(del_mes)} en el consolidado | desistimientos {len(desist)} | "
          f"ya incorporados antes {len(repetidos)} | repetidos {len(dentro_mes)}")
    print(f"✅ A incorporar: {len(salida)}  ({', '.join(f'{k} {v}' for k, v in salida.MUNICIPIO.value_counts().items())})")
    if archivo:
        print(f"Archivo para SisRegional: {archivo}")
    print(f"Control: {control}")
    if solo_registrar:
        print("(Solo se registró en la base: no se creó archivo ni correo.)")
        return
    if not len(salida):
        return

    # --- correo a SisRegional (borrador) ---
    tabla = "".join(f"<tr><td>{r.MUNICIPIO}</td><td>{r.TIPO_VINCULACION}</td><td align='right'>{r.usuarios}</td></tr>"
                    for r in resumen.itertuples())
    hoy = date.today()
    plazo = date(hoy.year, hoy.month, config.PLAZO_SISREGIONAL) if hoy.day <= config.PLAZO_SISREGIONAL else None
    html = (f"<p>Buen día Facturación,</p><p>Te reporto los usuarios nuevos de Regional B con inicio de operación en "
            f"<b>{nombre_mes}</b> que incorporé para la liquidación de este mes: <b>{len(salida)}</b> usuarios "
            f"(adjunto el archivo cargado).</p>"
            f"<table border='1' cellpadding='4' style='border-collapse:collapse'><tr><th>Municipio</th>"
            f"<th>Tipo de vinculación</th><th>Usuarios</th></tr>{tabla}</table>"
            f"<p>Por favor, al terminar la liquidación{f' (plazo {plazo:%d/%m/%Y})' if plazo else ''} nos confirmas "
            f"cuántos de estos usuarios se lograron liquidar y, si alguno no, el motivo.</p><p>Gracias.</p>")
    try:
        util.borrador_outlook(config.PARA_SISREGIONAL, config.CC_SISREGIONAL,
                              f"Usuarios nuevos Regional B - prestación {nombre_mes}", html, [archivo])
        print("✅ Borrador a SisRegional abierto en Outlook. Revísalo y dale Enviar.")
        if any("❓" in p for p in config.PARA_SISREGIONAL):
            print("⚠ Falta el correo de Facturación en config.py (PARA_SISREGIONAL): ponlo a mano en el borrador.")
    except Exception as e:
        print(f"⚠ No pude crear el borrador ({e}). El archivo y el control sí quedaron.")


if __name__ == "__main__":
    main()
