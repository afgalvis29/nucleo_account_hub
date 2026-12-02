"""PASO 1 — Armar el txt de cuentas para pedirle a SISCOM la información.

1. Escoges el Excel de la solicitud (carpeta 'solicitudes').
2. Crea en 'cuentas_notes' el txt con una cuenta por línea:  80000000|
   Las MULTIUSUARIO se sacan aparte a cuentas_notes\\multiusuario (Excel con qué cambiarles).
3. Ese txt lo cargas en SISCOM y SISCOM te devuelve el NoveActMasivasActivas_*.txt.
   Guárdalo en la carpeta 'siscom_respuestas' y sigue con el PASO 2.
"""
import sys
from datetime import datetime

import config
from modulos import catastro_plano, excel_util, multiusuario, siscom, solicitud


def main():
    print("=" * 70)
    print(" PASO 1 - Txt de cuentas para SISCOM")
    print("=" * 70)
    for c in (config.CARPETA_SOLICITUDES, config.CARPETA_CUENTAS, config.CARPETA_SISCOM):
        c.mkdir(parents=True, exist_ok=True)
    ruta = excel_util.elegir(config.CARPETA_SOLICITUDES, "*.xls*", "solicitudes")
    _, datos, avisos = solicitud.leer(ruta, catastro_plano.buscador(config.CARPETA_CATASTRO, config.CARPETA_SISCOM))
    for a in avisos:
        print(f"  ⚠ {a}")
    if not datos:
        print("❌ La solicitud no trae cuentas.")
        return
    print("\nRevisando multiusuario en el catastro...")
    datos, multis, ruta_mu, aviso = multiusuario.separar(ruta, datos, config.CARPETA_CATASTRO, config.CARPETA_MULTIUSUARIO)
    if aviso:
        print(f"  ⚠ {aviso}")
    if multis:
        print(f"  👥 {len(multis)} multiusuario sacadas (van por otro proceso) -> {ruta_mu}")
    if not datos:
        print("❌ Todas las cuentas son multiusuario: no hay txt para el cargue masivo.")
        return
    destino = siscom.ruta_libre(config.CARPETA_CUENTAS / f"cuentas_{ruta.stem}_{datetime.now():%d_%m_%Y}.txt")
    siscom.escribir_cuentas(list(datos), destino)
    print(f"\n✅ {len(datos)} cuentas -> {destino}")
    print("   Cárgalo en SISCOM, guarda la respuesta en 'siscom_respuestas' y corre el PASO 2.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
