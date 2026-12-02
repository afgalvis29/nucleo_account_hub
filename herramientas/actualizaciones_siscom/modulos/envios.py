"""Índice de direcciones de ENVÍO (regla del 11-11-2026).

El plano del catastro solo trae la dirección del predio. La de envío solo viene en las respuestas de SISCOM
(NoveActMasivas*.txt de siscom_respuestas). Para buscar una dirección:
  1) primero contra el PREDIO (catastro)  -> referencia principal
  2) si no aparece, contra el ENVÍO de las respuestas de SISCOM guardadas -> segunda alternativa
Se usa el txt más reciente de cada cuenta.
"""
from pathlib import Path

from .direcciones import _clave_envio
from .siscom import leer_txt


def indice(carpeta_siscom):
    """-> {clave de envío: {cuentas}} con lo más reciente de cada cuenta en siscom_respuestas."""
    carpeta = Path(carpeta_siscom)
    if not carpeta.exists():
        return {}
    ultimo = {}                                        # cuenta -> dirección de envío más reciente
    for ruta in sorted(carpeta.glob("NoveActMasivas*.txt"), key=lambda p: p.stat().st_mtime):
        filas, _ = leer_txt(ruta)
        for f in filas:
            if f.get("DIR ENVIO", "").strip():
                ultimo[f["CUENTA"]] = f["DIR ENVIO"]
    idx = {}
    for cuenta, d in ultimo.items():
        idx.setdefault(" ".join(_clave_envio(d)), set()).add(cuenta)
    return idx


def buscar(idx, direccion):
    """-> lista de cuentas cuya dirección de envío es la misma (solo cambia la escritura)."""
    return sorted(idx.get(" ".join(_clave_envio(direccion)), set()))
