"""PASO B — SISCOM rechazó cuentas por ciclo bloqueado en un archivo YA generado.

Escoges el csv de act_csv, escribes los ciclos rechazados y:
  - el csv queda solo con las que SÍ entraron,
  - las rechazadas quedan en act_pendientes\\<archivo>_pendientes.csv (listas para cargar al liberar el ciclo),
  - y en act_pendientes\\control_pendientes.xlsx como PENDIENTE (el seguimiento se hace con la opción 3).
(El PASO 2 ya hace esta pregunta al final; esta opción es para archivos de antes o si respondiste Enter.)
"""
import sys

import config
from modulos import excel_util, pendientes


def main():
    print("=" * 70)
    print(" PASO B - Sacar cuentas de ciclos bloqueados de un archivo ya generado")
    print("=" * 70)
    ruta = excel_util.elegir(config.CARPETA_CSV, "act_*.csv", "archivos de cargue")
    pendientes.preguntar_y_sacar(ruta, config.CARPETA_PENDIENTES)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
