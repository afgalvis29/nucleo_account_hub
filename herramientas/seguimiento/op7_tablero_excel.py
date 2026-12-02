"""Excel de consulta para el equipo (se genera desde la base; nadie edita la base directamente)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pandas as pd

import config
from modulos import base, util

HOJAS = {
    "Cargues SISCOM": """SELECT g.fecha_archivo AS fecha, g.archivo, cc.tipo, cc.solicitante, COUNT(*) AS cuentas
                        FROM cargue_cuentas cc JOIN cargues g ON g.id = cc.cargue_id
                        GROUP BY g.id, cc.tipo, cc.solicitante ORDER BY g.fecha_archivo DESC""",
    "Por tipo y mes": """SELECT substr(g.fecha_archivo,1,7) AS mes, cc.tipo, COUNT(*) AS cuentas,
                        COUNT(DISTINCT cc.cuenta) AS cuentas_distintas FROM cargue_cuentas cc
                        JOIN cargues g ON g.id = cc.cargue_id GROUP BY 1, 2 ORDER BY 1 DESC, 3 DESC""",
    "Pendientes (no cargadas)": "SELECT * FROM no_cargadas WHERE resuelta IS NULL ORDER BY motivo, fecha",
    "Regional B nuevos por mes": """SELECT e.periodo AS prestacion, e.incorporados, e.liquidados, e.fecha_envio,
                        e.fecha_respuesta, e.nota FROM envios_sisregional e ORDER BY 1 DESC""",
    "Cruce último lunes": """SELECT * FROM cruces WHERE corte = (SELECT MAX(corte) FROM cruces)
                        ORDER BY CASE tipo WHEN 'DOBLE_COBRO' THEN 1 WHEN 'REVISAR' THEN 2 WHEN 'MIGRADA' THEN 3 ELSE 4 END""",
    "Cruce por semana": """SELECT corte, tipo, COUNT(DISTINCT cuenta_directa) AS directas FROM cruces
                        GROUP BY 1, 2 ORDER BY 1 DESC, 2""",
}


def main():
    with base.conectar(config.BASE_DATOS) as con:
        hojas = {t: pd.read_sql(sql, con) for t, sql in HOJAS.items()}
    print(util.excel(config.CARPETA_SEGUIMIENTO / "Seguimiento cuentas - consulta.xlsx", hojas))


if __name__ == "__main__":
    main()
