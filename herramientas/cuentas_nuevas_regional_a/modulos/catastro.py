"""Lee el plano de catastro de SISCOM (.bz2) y guarda una copia rápida con las llaves de dirección."""
import bz2
from pathlib import Path

import pandas as pd

from .direcciones import llave

COLS = ["CUENTA_CONTRATO", "NOMBRE", "DIRECCION", "BARRIO", "ESTADO", "ESTADO_COBRO", "CICLO", "TIPO_FACTURACION",
        "CUENTA_FAC_CONJUNTA", "FECHA_INGRESO", "UH", "UNH", "UHD", "UNHD", "DESCRIPCION_TIPOPRODUCTOR", "ESTRATO",
        "COORDENADAX", "COORDENADAY"]


def cargar(carpeta: Path, cache: Path):
    planos = sorted([p for p in carpeta.glob("*") if p.is_file() and not p.name.startswith("~$")],
                    key=lambda p: p.stat().st_mtime)
    if not planos:
        raise FileNotFoundError(f"No hay catastro en {carpeta}. Deja ahí el plano de catastro de SISCOM (.bz2).")
    fuente = planos[-1]
    firma = f"{fuente.name}_{fuente.stat().st_size}_{int(fuente.stat().st_mtime)}"
    cache.mkdir(parents=True, exist_ok=True)
    rapida = cache / f"catastro_{firma}.pkl"
    if rapida.exists():
        return pd.read_pickle(rapida), fuente
    print(f"  Leyendo catastro {fuente.name} (1-2 minutos, solo cuando cambia)...")
    abrir = bz2.open if fuente.suffix.lower() == ".bz2" else open
    with abrir(fuente, "rt", encoding="latin-1") as fh:
        c = pd.read_csv(fh, sep="|", dtype=str, keep_default_na=False, usecols=lambda x: x in COLS)
    c = c.apply(lambda s: s.str.strip())
    k = c["DIRECCION"].map(llave)
    c["k_cl"], c["k_to"], c["k_un"] = k.str[0], k.str[1], k.str[2]
    for viejo in cache.glob("catastro_*.pkl"):
        viejo.unlink()
    c.to_pickle(rapida)
    return c, fuente
