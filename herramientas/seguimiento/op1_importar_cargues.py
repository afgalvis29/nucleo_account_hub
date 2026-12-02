"""REGIONAL_A — Importar a la base los cargues hechos en SISCOM (act_csv), con el ANTES y el DESPUÉS de cada campo.

Se puede correr cuando quieras (solo importa lo nuevo). Lee:
  - act_csv\\*.csv ............ lo que se cargó (34 campos, sin títulos)
  - siscom_respuestas\\*.txt .... cómo estaba cada cuenta antes (la respuesta de SISCOM más reciente ANTERIOR al cargue)
  - act_pendientes\\*_pendientes.csv y cuentas_notes\\multiusuario\\*.txt ... lo que NO entró por el masivo
"""
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config
from modulos import base, util

RE_OBS = re.compile(r"Actualizaci[oó]n de (.+?) solicitada por (?:Solicita:\s*)?(.+?)(?:,\s*Motivo:\s*(.+))?$", re.I)


def fecha(p):
    return datetime.fromtimestamp(Path(p).stat().st_mtime)


def respuestas_siscom(siscom):
    """[(fecha, nombre, {cuenta: fila})] de la más vieja a la más nueva."""
    out = []
    for p in sorted(config.CARPETA_SISCOM.glob("*.txt"), key=lambda p: p.stat().st_mtime):
        filas, _ = siscom.leer_txt(p)
        out.append((fecha(p), p.name, {f["CUENTA"]: f for f in filas}))
    return out


def antes_de(resps, cuenta, cuando, con):
    """El estado más reciente ANTES del cargue: la respuesta de SISCOM o un cargue anterior nuestro, el más nuevo."""
    desde_siscom = next(((f, nombre, d[cuenta]) for f, nombre, d in reversed(resps) if f <= cuando and cuenta in d), None)
    r = con.execute("SELECT fila, fecha FROM ultimo_cargue WHERE cuenta = ?", (cuenta,)).fetchone()
    desde_cargue = (datetime.strptime(r["fecha"], "%Y-%m-%d %H:%M"), "cargue anterior", json.loads(r["fila"])) \
        if r and r["fecha"] <= f"{cuando:%Y-%m-%d %H:%M}" else None
    opciones = [x for x in (desde_siscom, desde_cargue) if x]
    if not opciones:
        return "", None
    _, nombre, fila = max(opciones, key=lambda x: x[0])
    return nombre, fila


def main():
    siscom = util.modulo_actualizaciones("siscom")
    print("=" * 70)
    print(" REGIONAL_A — Importar cargues de SISCOM a la base")
    print("=" * 70)
    with base.conectar(config.BASE_DATOS) as con:
        hechos = {r["archivo"] for r in con.execute("SELECT archivo FROM cargues")}
        huellas = {r["huella"] for r in con.execute("SELECT huella FROM cargues")}
        nuevos = [p for p in sorted(config.CARPETA_CSV.glob("*.csv"), key=lambda p: p.stat().st_mtime)
                  if p.name not in hechos]
        print(f"\nCargues en act_csv: {len(hechos) + len(nuevos)} | ya en la base: {len(hechos)} | nuevos: {len(nuevos)}")
        resps = respuestas_siscom(siscom) if nuevos else []
        total_c, total_cambios, sin_antes = 0, 0, 0
        for p in nuevos:
            huella = hashlib.sha1(p.read_bytes()).hexdigest()
            if huella in huellas:
                print(f"  = {p.name}: mismo contenido que otro ya importado (se omite)")
                con.execute("INSERT INTO cargues(archivo, fecha_archivo, n_cuentas, huella, importado) VALUES (?,?,?,?,?)",
                            (p.name, f"{fecha(p):%Y-%m-%d %H:%M}", 0, huella + "-dup", util.ahora()))
                continue
            filas, errores = siscom.leer_txt(p)
            cuando = fecha(p)
            cur = con.execute("INSERT INTO cargues(archivo, fecha_archivo, n_cuentas, huella, importado) "
                              "VALUES (?,?,?,?,?)", (p.name, f"{cuando:%Y-%m-%d %H:%M}", len(filas), huella, util.ahora()))
            cid, huellas = cur.lastrowid, huellas | {huella}
            n_cam = n_sin = 0
            for f in filas:
                m = RE_OBS.search(f["OBSERVACIONES"] or "")
                tipo, quien = (m.group(1).strip().lower(), m.group(2).strip()) if m else ("", "")
                resp, antes = antes_de(resps, f["CUENTA"], cuando, con)
                con.execute("INSERT OR REPLACE INTO cargue_cuentas VALUES (?,?,?,?,?,?)",
                            (cid, f["CUENTA"], tipo, quien, f["OBSERVACIONES"], resp))
                con.execute("INSERT OR REPLACE INTO ultimo_cargue VALUES (?,?,?)",
                            (f["CUENTA"], json.dumps(f, ensure_ascii=False), f"{cuando:%Y-%m-%d %H:%M}"))
                if antes is None:
                    sin_antes += 1
                    n_sin += 1
                    continue
                for campo in siscom.COLS:
                    if campo in ("CUENTA", "OBSERVACIONES"):
                        continue
                    a, d = antes[campo], f[campo]
                    if a == d or (d == "" and campo in config.CAMPOS_NO_CAMBIO_SI_VACIO):
                        continue
                    con.execute("INSERT OR REPLACE INTO cambios VALUES (?,?,?,?,?)", (cid, f["CUENTA"], campo, a, d))
                    n_cam += 1
            total_c += len(filas)
            total_cambios += n_cam
            print(f"  + {p.name}: {len(filas)} cuentas, {n_cam} campos cambiados" +
                  (f" ({n_sin} sin el 'antes': no está su respuesta de SISCOM)" if n_sin else "") +
                  (f"  ⚠ {len(errores)} líneas con error" if errores else ""))

        # --- lo que no entró por el masivo ---
        n_nc = 0
        for p in config.CARPETA_PENDIENTES.glob("*_pendientes.csv"):
            filas, _ = siscom.leer_txt(p)
            for f in filas:
                n_nc += con.execute("INSERT OR IGNORE INTO no_cargadas(cuenta, motivo, archivo, fecha) VALUES (?,?,?,?)",
                                    (f["CUENTA"], "CICLO BLOQUEADO", p.name, f"{fecha(p):%Y-%m-%d}")).rowcount
        for p in config.CARPETA_MULTIUSUARIO.glob("cuentas_multiusuario_*.txt"):
            for linea in p.read_text(encoding="utf-8", errors="replace").splitlines():
                c = linea.strip().strip("|").strip()
                if c:
                    n_nc += con.execute("INSERT OR IGNORE INTO no_cargadas(cuenta, motivo, archivo, fecha) "
                                        "VALUES (?,?,?,?)", (c, "MULTIUSUARIO", p.name, f"{fecha(p):%Y-%m-%d}")).rowcount
        # si una cuenta pendiente aparece en un cargue posterior, queda resuelta
        con.execute("""UPDATE no_cargadas SET resuelta = (
                         SELECT MIN(g.fecha_archivo) FROM cargue_cuentas cc JOIN cargues g ON g.id = cc.cargue_id
                         WHERE cc.cuenta = no_cargadas.cuenta AND substr(g.fecha_archivo,1,10) >= no_cargadas.fecha)
                       WHERE resuelta IS NULL""")
        pend = con.execute("SELECT motivo, COUNT(*) n FROM no_cargadas WHERE resuelta IS NULL GROUP BY motivo").fetchall()

        tot = con.execute("SELECT COUNT(*) FROM cargue_cuentas").fetchone()[0]
        dist = con.execute("SELECT COUNT(DISTINCT cuenta) FROM cargue_cuentas").fetchone()[0]
    print(f"\nImportado ahora: {total_c} cuentas, {total_cambios} campos cambiados"
          + (f" ({sin_antes} sin respuesta de SISCOM para ver el antes)" if sin_antes else ""))
    print(f"No cargadas nuevas registradas: {n_nc}. Pendientes hoy: "
          + (", ".join(f"{r['motivo']} {r['n']}" for r in pend) or "ninguna"))
    print(f"En la base: {tot} cuentas cargadas en total ({dist} cuentas distintas).")
    print(f"Base: {config.BASE_DATOS}")


if __name__ == "__main__":
    main()
