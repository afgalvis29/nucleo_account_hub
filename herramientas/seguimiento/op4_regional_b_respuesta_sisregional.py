"""REGIONAL_B — Registrar cuántos usuarios liquidó SisRegional (después del día 20)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config
from modulos import base, util


def main():
    with base.conectar(config.BASE_DATOS) as con:
        filas = con.execute("SELECT * FROM envios_sisregional ORDER BY periodo DESC LIMIT 6").fetchall()
        if not filas:
            print("Todavía no hay envíos a SisRegional registrados (corre primero la opción 3).")
            return
        print("\nMes      Incorporados  Liquidados")
        for r in filas:
            print(f"{r['periodo']}  {r['incorporados']:>12}  {r['liquidados'] if r['liquidados'] is not None else '—':>10}")
        periodo = input(f"\nMes de prestación (Enter = {filas[0]['periodo']}): ").strip() or filas[0]["periodo"]
        r = con.execute("SELECT * FROM envios_sisregional WHERE periodo = ?", (periodo,)).fetchone()
        if not r:
            print("Ese mes no está registrado.")
            return
        n = int(input(f"¿Cuántos liquidó SisRegional de los {r['incorporados']}? ").strip())
        nota = input("Nota (motivo de los no liquidados, opcional): ").strip()
        con.execute("UPDATE envios_sisregional SET liquidados = ?, fecha_respuesta = ?, nota = ? WHERE periodo = ?",
                    (n, util.ahora(), nota, periodo))
        if n == r["incorporados"]:
            con.execute("UPDATE unidades SET estado = 'LIQUIDADA' WHERE sede = 'REGIONAL_B' AND periodo = ?", (periodo,))
    falta = r["incorporados"] - n
    print(f"\n✅ Registrado: {n} de {r['incorporados']} liquidados" + (f" — faltan {falta}: pídele a SisRegional la lista"
                                                                      if falta else " (todos)."))


if __name__ == "__main__":
    main()
