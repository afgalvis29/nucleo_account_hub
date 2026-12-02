"""Menú: seguimiento de cuentas (Regional A y Regional B) — beta 11-11-2026."""
import runpy
import sys
from pathlib import Path

AQUI = Path(__file__).parent
OPCIONES = [
    ("", "REGIONAL_A", None),
    ("1", "Importar los cargues hechos en SISCOM (act_csv) a la base — córrelo después de cada cargue",
     "op1_importar_cargues.py"),
    ("2", "LUNES: cruce semanal directas vs conjuntas (descarga antes el catastro al día)", "op2_cruce_semanal.py"),
    ("", "REGIONAL_B", None),
    ("3", "DÍA 15: usuarios nuevos del mes anterior -> archivo para SisRegional + correo a Facturación",
     "op3_regional_b_usuarios_nuevos.py"),
    ("4", "Registrar cuántos liquidó SisRegional (después del 20)", "op4_regional_b_respuesta_sisregional.py"),
    ("", "CONSULTAS", None),
    ("5", "Historia de una cuenta o IDU", "op5_consultar_cuenta.py"),
    ("6", "Consulta SQL libre (solo lectura, con ejemplos)", "op6_sql.py"),
    ("7", "Excel de consulta para el equipo", "op7_tablero_excel.py"),
]


def main():
    while True:
        print("\n" + "=" * 70)
        print(" SEGUIMIENTO DE CUENTAS — Regional A y Regional B (beta)")
        print("=" * 70)
        for k, t, s in OPCIONES:
            print(f"\n {t}" if not k else f"  {k}. {t}")
        print("\n  S. Salir")
        e = input("\n¿Qué quieres correr? ").strip().upper()
        if e == "S":
            return
        s = next((s for k, _, s in OPCIONES if k and k == e), None)
        if not s:
            print("Opción no válida.")
            continue
        try:
            runpy.run_path(str(AQUI / s), run_name="__main__")
        except SystemExit as x:
            if x.code not in (None, 0):
                print(x.code)
        except Exception as x:
            print(f"\n❌ {x}")
        input("\n(Enter para volver al menú)")


if __name__ == "__main__":
    sys.path.insert(0, str(AQUI))
    main()
