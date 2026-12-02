"""Historia de una cuenta (Regional A) o un IDU (Regional B): todo lo que la base sabe de ella."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pandas as pd

import config
from modulos import base, util

CONSULTAS = {
    "Cargues en SISCOM": """SELECT g.fecha_archivo AS fecha, g.archivo, cc.tipo, cc.solicitante
                           FROM cargue_cuentas cc JOIN cargues g ON g.id = cc.cargue_id WHERE cc.cuenta = ? ORDER BY 1""",
    "Cambios (antes -> después)": """SELECT g.fecha_archivo AS fecha, c.campo, c.antes, c.despues FROM cambios c
                           JOIN cargues g ON g.id = c.cargue_id WHERE c.cuenta = ? ORDER BY 1, 2""",
    "No cargadas": "SELECT motivo, archivo, fecha, resuelta FROM no_cargadas WHERE cuenta = ?",
    "Cruces directa/conjunta": """SELECT corte, tipo, cuenta_directa, cuenta_conjunta, estado_directa, gestion
                           FROM cruces WHERE ? IN (cuenta_directa, cuenta_conjunta) ORDER BY corte""",
    "Fotos semanales": "SELECT corte, tipo_facturacion, estado, cobro, ciclo, direccion FROM fotos WHERE cuenta = ? ORDER BY corte",
    "Unidades nuevas": """SELECT sede, periodo, municipio, direccion, estado, archivo, fecha_inicio_operacion
                           FROM unidades WHERE identificador = ? ORDER BY periodo""",
}


def main():
    cuenta = input("\nCuenta contrato o IDU: ").strip()
    if not cuenta:
        return
    hojas = {}
    with base.conectar(config.BASE_DATOS) as con:
        for titulo, sql in CONSULTAS.items():
            df = pd.read_sql(sql, con, params=(cuenta,))
            hojas[titulo] = df
            print(f"\n--- {titulo}: {len(df)}")
            if len(df):
                print(df.head(20).to_string(index=False))
    if input("\n¿Guardar en Excel? (s/N): ").strip().lower() == "s":
        print(util.excel(config.CARPETA_REPORTES / f"Historia {cuenta}.xlsx", hojas))


if __name__ == "__main__":
    main()
