"""Consulta SQL libre (para aprender y para preguntas puntuales). Solo LEE: no deja borrar ni cambiar nada.

Escribe una consulta (puede ser de varias líneas; termina con ; ) o el número de un ejemplo de consultas\\ejemplos.sql.
"""
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pandas as pd

import config
from modulos import base, util

AQUI = Path(__file__).parent


def ejemplos():
    texto = (AQUI / "consultas" / "ejemplos.sql").read_text(encoding="utf-8")
    bloques = re.split(r"\n(?=-- \d+\.)", texto)
    return [(re.sub(r"^\d+\.\s*", "", b.splitlines()[0][3:].strip()), b) for b in bloques if re.match(r"-- \d+\.", b)]


def main():
    with base.conectar(config.BASE_DATOS):
        pass                                             # crea la base y las tablas si no existen
    con = sqlite3.connect(f"file:{config.BASE_DATOS}?mode=ro", uri=True)   # solo lectura
    ej = ejemplos()
    print("\nEjemplos:")
    for i, (t, _) in enumerate(ej, 1):
        print(f"  {i}. {t}")
    print("Tablas: " + ", ".join(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")))
    while True:
        linea = input("\nSQL (número de ejemplo, consulta terminada en ; o Enter para salir): ").strip()
        if not linea:
            break
        if linea.isdigit() and 1 <= int(linea) <= len(ej):
            sql = ej[int(linea) - 1][1]
            print(sql)
        else:
            sql = linea
            while not sql.rstrip().endswith(";"):
                sql += "\n" + input("... ")
        try:
            df = pd.read_sql(sql, con)
        except Exception as e:
            print(f"❌ {e}")
            continue
        print(df.head(40).to_string(index=False) if len(df) else "(sin resultados)")
        print(f"[{len(df)} filas]")
        if len(df) > 40 and input("¿Guardar todo en Excel? (s/N): ").strip().lower() == "s":
            print(util.excel(config.CARPETA_REPORTES / "consulta_sql.xlsx", {"Resultado": df}))
    con.close()


if __name__ == "__main__":
    main()
