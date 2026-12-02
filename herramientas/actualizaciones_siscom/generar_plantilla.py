"""Crea la PLANTILLA ESTÁNDAR en blanco para enviarla a quien solicita actualizaciones.
Queda en plantillas\\plantilla_solicitud_SISCOM.xlsx (con la lista de clases de uso de tu homologación)."""
from pathlib import Path

import config
from modulos import homologacion, plantilla, siscom


def main():
    clases, _ = homologacion.leer(config.HOMOLOGACION)
    destino = siscom.ruta_libre(Path(__file__).parent / "plantillas" / "plantilla_solicitud_SISCOM.xlsx")
    plantilla.crear(destino, plantilla.clases_para_lista(clases))
    print(f"✅ Plantilla en blanco: {destino}")


if __name__ == "__main__":
    main()
