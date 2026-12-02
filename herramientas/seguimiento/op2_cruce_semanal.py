"""REGIONAL_A — Cruce semanal (cada lunes): cuentas directas que ya tienen conjunta (Comercializadora / Comercializadora 2).

Comercializadora y Comercializadora 2 no mandan reporte, pero cada conjunta que incorporan aparece en el CATASTRO AL DÍA de SISCOM.
1. Toma el catastro más reciente de regional_a\\datos\\catastro\\actual (descárgalo el lunes antes de correr).
2. Cruza directas ACTIVAS contra conjuntas ACTIVAS CON COBRO por dirección estandarizada (misma clave que
   la herramienta de actualizaciones: sin espacios de más, sin NO, sin guiones, 05 = 5, CS = CA).
3. Clasifica:  DOBLE_COBRO (directa S/S, con apto/casa/local)  ·  REVISAR (directa S/S sin complemento)
               SIN_COBRO (directa S/N: ya no se cobra doble)   ·  MIGRADA (pasó de directa a conjunta, mismo número)
4. Guarda la foto de la semana y compara con la anterior: qué es NUEVO y qué directas se SUSPENDIERON
   (pasaron de DOBLE_COBRO a S/N) -> esas van en la notificación a Desarrollo Estratégico y Cartera.
5. Deja: Excel del cruce + txt CUENTA| de las directas a suspender (para auto_actualizaciones opción 1).
"""
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pandas as pd

import config
from modulos import base, util

COLS = ["CUENTA_CONTRATO", "TIPO_FACTURACION", "ESTADO", "ESTADO_COBRO", "CICLO", "DIRECCION", "FECHA_INGRESO",
        "NOMBRE", "DESCRIPCION_TIPOPRODUCTOR", "UH", "UNH"]


def ultimo_catastro():
    planos = [p for p in config.CARPETA_CATASTRO_REGIONAL_A.glob("*") if p.suffix.lower() in (".bz2", ".txt", ".csv")
              and "catastro" in p.name.lower()]
    if not planos:
        raise SystemExit(f"❌ No hay plano del catastro en {config.CARPETA_CATASTRO_REGIONAL_A}")
    p = max(planos, key=lambda p: p.stat().st_mtime)
    m = re.search(r"(20\d{2})(\d{2})(\d{2})", p.name)
    corte = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")
    return p, corte


def main():
    direcciones = util.modulo_actualizaciones("direcciones")
    codigos_comp = set(direcciones.COMPLEMENTOS.values())

    def clave(d):
        return " ".join("CA" if t == "CS" else t for t in direcciones.tokens(d or "", cruce=True))

    def con_complemento(k):
        """Unidad identificable: dirección urbana (CL/KR/AK/AC/DG/TV/AV + número) con apto/casa/local...
        Las rurales (KM, vereda, finca) van a REVISAR aunque traigan 'KM' (corregido 11-11-2026)."""
        t = k.split()
        urbana = len(t) >= 3 and t[0] in {"CL", "KR", "AK", "AC", "DG", "TV", "AV"} and t[1].isdigit()
        return urbana and any(x in codigos_comp - {"KM"} for x in t[3:])

    print("=" * 70)
    print(" REGIONAL_A — Cruce semanal directas vs conjuntas")
    print("=" * 70)
    ruta, corte = ultimo_catastro()
    dias = (datetime.now() - datetime.fromtimestamp(ruta.stat().st_mtime)).days
    print(f"\nCatastro: {ruta.name} (corte {corte})" + (f"  ⚠ tiene {dias} días: ¿descargaste el de hoy?" if dias > 3 else ""))
    df = pd.read_csv(ruta, sep="|", dtype=str, encoding="latin-1", keep_default_na=False, usecols=COLS)
    df["K"] = df["DIRECCION"].map(clave)
    print(f"  {len(df):,} cuentas leídas".replace(",", "."))

    directas = df[(df.TIPO_FACTURACION == "DIRECTA") & (df.ESTADO == "S")]
    conj = df[(df.TIPO_FACTURACION == "CONJUNTA") & (df.ESTADO == "S") & (df.ESTADO_COBRO == "S")]
    pares = directas.merge(conj, on="K", suffixes=("_d", "_c"))
    pares = pares[pares.K.str.split().str.len() >= 3]          # una clave muy corta no identifica un predio

    def tipo(r):
        if r.ESTADO_COBRO_d == "N":
            return "SIN_COBRO"
        return "DOBLE_COBRO" if con_complemento(r.K) else "REVISAR"
    pares["tipo"] = pares.apply(tipo, axis=1) if len(pares) else []

    with base.conectar(config.BASE_DATOS) as con:
        anterior = con.execute("SELECT MAX(corte) FROM fotos WHERE corte < ?", (corte,)).fetchone()[0]
        if con.execute("SELECT 1 FROM fotos WHERE corte = ? LIMIT 1", (corte,)).fetchone():
            print(f"  (el corte {corte} ya estaba: se rehace)")
            con.execute("DELETE FROM fotos WHERE corte = ?", (corte,))
            con.execute("DELETE FROM cruces WHERE corte = ?", (corte,))

        # --- MIGRADA: era directa en la foto anterior y hoy es conjunta con el mismo número ---
        migradas = pd.DataFrame()
        if anterior:
            antes_dir = {r["cuenta"] for r in con.execute(
                "SELECT cuenta FROM fotos WHERE corte = ? AND tipo_facturacion = 'DIRECTA'", (anterior,))}
            migradas = df[(df.TIPO_FACTURACION == "CONJUNTA") & df.CUENTA_CONTRATO.isin(antes_dir)]

        # --- foto de la semana: todas las directas + todo lo que seguimos en la base ---
        seguidas = {r[0] for r in con.execute("SELECT cuenta FROM cargue_cuentas UNION SELECT identificador FROM "
                                              "unidades WHERE sede = 'REGIONAL_A' UNION SELECT cuenta_directa FROM cruces")}
        foto = df[(df.TIPO_FACTURACION == "DIRECTA") | df.CUENTA_CONTRATO.isin(seguidas)]
        con.executemany("INSERT INTO fotos VALUES (?,?,?,?,?,?,?)",
                        [(corte, r.CUENTA_CONTRATO, r.TIPO_FACTURACION, r.ESTADO, r.ESTADO_COBRO, r.CICLO, r.DIRECCION)
                         for r in foto.itertuples()])

        # --- cruces de la semana (con lo que ya se gestionó antes) ---
        previos = {}
        if anterior:
            for r in con.execute("SELECT cuenta_directa, cuenta_conjunta, tipo, gestion, fecha_gestion, nota "
                                 "FROM cruces WHERE corte = ?", (anterior,)):
                previos[(r[0], r[1])] = r
        filas = [(r.CUENTA_CONTRATO_d, r.CUENTA_CONTRATO_c, r.tipo, f"{r.ESTADO_d}/{r.ESTADO_COBRO_d}",
                  f"{r.UH_d or 0}/{r.UNH_d or 0}", r.DIRECCION_d, r.DIRECCION_c, r.FECHA_INGRESO_c)
                 for r in pares.itertuples()]
        filas += [(r.CUENTA_CONTRATO, r.CUENTA_CONTRATO, "MIGRADA", f"{r.ESTADO}/{r.ESTADO_COBRO}",
                   f"{r.UH or 0}/{r.UNH or 0}", r.DIRECCION, r.DIRECCION, r.FECHA_INGRESO) for r in migradas.itertuples()]
        suspendidas = []
        for d, c, t, est, uu, dd, dc, ing in filas:
            p = previos.get((d, c))
            nuevo = 0 if p else 1
            gestion, fgest, nota = (p["gestion"], p["fecha_gestion"], p["nota"]) if p else ("PENDIENTE", None, None)
            if p and p["tipo"] in ("DOBLE_COBRO", "REVISAR") and t == "SIN_COBRO":
                gestion, fgest = "SUSPENDIDA", corte         # se pasó a S/N entre los dos cortes
                suspendidas.append((d, c, dd, dc, ing))
            con.execute("INSERT INTO cruces(corte, cuenta_directa, cuenta_conjunta, tipo, nuevo, estado_directa, "
                        "ur_unr_directa, direccion_directa, direccion_conjunta, ingreso_conjunta, gestion, fecha_gestion, "
                        "nota) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (corte, d, c, t, nuevo, est, uu, dd, dc, ing, gestion, fgest, nota))
        # las unidades seguidas que ya están en conjunta
        for d, c, *_ in filas:
            con.execute("UPDATE unidades SET estado = 'VINCULADA_CONJUNTA', cuenta_conjunta = ?, fecha_conjunta = ? "
                        "WHERE sede = 'REGIONAL_A' AND identificador = ? AND cuenta_conjunta IS NULL", (c, corte, d))

        res = pd.read_sql("SELECT tipo, COUNT(DISTINCT cuenta_directa) AS directas, COUNT(*) AS pares, "
                          "COUNT(DISTINCT CASE WHEN nuevo = 1 THEN cuenta_directa END) AS directas_nuevas "
                          "FROM cruces WHERE corte = ? GROUP BY tipo", con, params=(corte,))
        det = pd.read_sql("SELECT * FROM cruces WHERE corte = ? ORDER BY tipo, nuevo DESC, direccion_directa",
                          con, params=(corte,))

    # --- salidas ---
    orden = {"DOBLE_COBRO": 1, "REVISAR": 2, "MIGRADA": 3, "SIN_COBRO": 4}
    res = res.sort_values("tipo", key=lambda s: s.map(orden))
    que_hacer = {"DOBLE_COBRO": "Suspender la directa (S/N) y notificar", "REVISAR": "Confirmar: misma unidad, o directa matriz del conjunto (UR>1)",
                 "MIGRADA": "Notificar (pasó a conjunta con el mismo número)", "SIN_COBRO": "Nada (S/N es suficiente)"}
    res["qué se hace"] = res.tipo.map(que_hacer)
    notif = pd.DataFrame(suspendidas, columns=["Cuenta directa", "Cuenta conjunta", "Dirección directa",
                                               "Dirección conjunta", "Ingreso conjunta"])
    if len(notif):
        notif["Suspendida (corte)"] = corte
    hojas = {"Resumen": res}
    for t in ("DOBLE_COBRO", "REVISAR", "MIGRADA", "SIN_COBRO"):
        hojas[t.replace("_", " ").title()] = det[det.tipo == t].drop(columns=["corte", "tipo"])
    hojas["Notificar DE y Cartera"] = notif
    salida = util.excel(config.CARPETA_REPORTES / f"Cruce semanal {corte}.xlsx", hojas)
    a_suspender = det[(det.tipo == "DOBLE_COBRO") & (det.gestion == "PENDIENTE")].cuenta_directa.unique()
    txt = None
    if len(a_suspender):
        txt = util.ruta_libre(config.CARPETA_REPORTES / f"directas_a_suspender_{corte}.txt")
        txt.write_text("".join(f"{c}|\r\n" for c in a_suspender), encoding="ascii")

    print(f"\nDirectas activas: {len(directas):,} | conjuntas activas con cobro: {len(conj):,}".replace(",", "."))
    print("\n" + res.to_string(index=False))
    if not anterior:
        print("\n(Primera foto: desde el próximo lunes se marcan las NUEVAS, las MIGRADAS y las SUSPENDIDAS.)")
    print(f"\nSuspendidas desde el corte anterior (para notificar): {len(notif)}")
    print(f"Excel: {salida}")
    if txt:
        print(f"Para suspender ({len(a_suspender)}): {txt}\n  -> llévalo a auto_actualizaciones (opción 1 -> SISCOM -> "
              f"opción 2 con ESTADO COBRO = N). REVISAR antes: confirmar que es la misma unidad.")


if __name__ == "__main__":
    main()
