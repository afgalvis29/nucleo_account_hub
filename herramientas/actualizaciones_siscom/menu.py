"""Menú: escoge qué paso correr."""
import runpy
import sys
from pathlib import Path

AQUI = Path(__file__).parent
OPCIONES = [
    ("0", "Cambio masivo: lista de cuentas -> solicitud estándar (ej. puerta a puerta)", "paso0_cambio_masivo.py"),
    ("A", "Adaptar el Excel del solicitante (censo, devueltas, cualquier formato) -> solicitud estándar",
     "paso0b_adaptar_excel.py"),
    ("1", "Armar txt de cuentas para pedirle a SISCOM", "paso1_cuentas.py"),
    ("2", "Procesar respuesta de SISCOM -> archivo listo para cargar", "paso2_procesar.py"),
    ("B", "SISCOM rechazó ciclos bloqueados en un archivo ya generado -> sacarlas a pendientes",
     "paso3b_sacar_bloqueados.py"),
    ("3", "Pendientes por ciclos: recargar los liberados y seguimiento (PENDIENTE/EJECUTADA)", "paso3_pendientes.py"),
    ("4", "Buscar cuentas contrato por dirección (contra el catastro)", "paso4_buscar_cuentas.py"),
    ("5", "Generar la plantilla estándar en blanco (para enviar a los solicitantes)", "generar_plantilla.py"),
    ("D", "Datos operativos (microrutas y frecuencias) -> plano para modificar_datosoperativos",
     "paso5_datos_operativos.py"),
]


def main():
    while True:
        print("\n" + "=" * 70)
        print(" ACTUALIZACIONES MASIVAS SISCOM")
        print("=" * 70)
        for k, t, _ in OPCIONES:
            print(f"  {k}. {t}")
        print("  S. Salir")
        e = input("\n¿Qué quieres correr? ").strip()
        if e.upper() == "S":
            return
        s = next((s for k, _, s in OPCIONES if k == e.upper()), None)
        if not s:
            print("Opción no válida.")
            continue
        try:
            runpy.run_path(str(AQUI / s), run_name="__main__")
        except SystemExit:
            pass
        input("\n(Enter para volver al menú)")


if __name__ == "__main__":
    sys.path.insert(0, str(AQUI))
    main()
