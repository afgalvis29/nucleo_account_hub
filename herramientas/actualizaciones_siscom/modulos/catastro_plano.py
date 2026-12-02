"""Encuentra y carga el plano del catastro más reciente (PlanoCatastro*.bz2 o .txt) de la carpeta 'catastro'."""
import time
from pathlib import Path

from .cruce_direcciones import CatastroDirecciones, leer_plano


def ultimo_plano(carpeta):
    carpeta = Path(carpeta)
    if not carpeta.exists():
        return None
    planos = [p for p in carpeta.iterdir() if p.suffix.lower() in (".bz2", ".txt", ".csv")
              and "catastro" in p.name.lower()]
    return max(planos, key=lambda p: p.stat().st_mtime) if planos else None


def cargar(carpeta):
    ruta = ultimo_plano(carpeta)
    if ruta is None:
        return None, None
    print(f"Cargando catastro {ruta.name} (tarda menos de un minuto)...")
    t = time.time()
    cat = CatastroDirecciones(leer_plano(ruta))
    print(f"  {len(cat.df):,} cuentas listas en {time.time() - t:.0f} s".replace(",", "."))
    return cat, ruta


def buscador(carpeta, carpeta_siscom=None):
    """Función para la solicitud: dirección actual -> (cuenta, detalle). El catastro se carga solo si se usa.
    1) busca en la dirección del PREDIO (catastro); 2) si no la encuentra y hay carpeta de respuestas de SISCOM,
    busca en la dirección de ENVÍO (regla 11-11-2026). Solo acepta el envío si lo tiene UNA sola cuenta."""
    estado = {}

    def por_envio(direccion, motivo):
        if not carpeta_siscom:
            return None, motivo
        if "env" not in estado:
            from . import envios
            estado["env"] = envios.indice(carpeta_siscom)
        from . import envios
        cuentas = envios.buscar(estado["env"], direccion)
        if len(cuentas) == 1:
            return cuentas[0], "encontrada por la dirección de ENVÍO (respuestas de SISCOM)"
        if len(cuentas) > 1:
            return None, f"{motivo}; por envío hay varias cuentas: {', '.join(cuentas[:5])}"
        return None, motivo

    def buscar(direccion):
        if "cat" not in estado:
            estado["cat"], _ = cargar(carpeta)
        cat = estado["cat"]
        if cat is None:
            return por_envio(direccion, f"no hay plano del catastro en {Path(carpeta).name}")
        r = cat.buscar(direccion)
        if r["Cuenta contrato"] and r["Resultado"].startswith("Encontrada"):
            return r["Cuenta contrato"], f"{r['Resultado'].lower()}: {r['Dirección en catastro']}"
        posibles = f" (posibles: {r['Cuentas posibles']})" if r["Cuentas posibles"] else ""
        return por_envio(direccion, r["Resultado"] + posibles)
    return buscar
