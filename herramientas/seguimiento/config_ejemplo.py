# ============================================================
# CONFIGURACIÓN — SEGUIMIENTO DE CUENTAS (Regional A y Regional B)   beta 11-11-2026
# ============================================================
from pathlib import Path


def _raiz_onedrive():
    """La carpeta OneDrive de la empresa: se busca hacia arriba desde esta herramienta (sirve en cualquier PC)."""
    for p in Path(__file__).resolve().parents:
        if p.name.lower().startswith("onedrive"):
            return p
    return Path.home() / "OneDrive - Empresa"


def elegir(*opciones):
    """La primera carpeta que exista (primero la ubicación nueva de NÚCLEO, luego la vieja)."""
    for o in opciones:
        if Path(o).exists():
            return Path(o)
    return Path(opciones[0])


RAIZ = _raiz_onedrive()
NUCLEO = RAIZ / "nucleo"                                          # NÚCLEO vive al lado de regional_a y regional_b

# --- La base de datos (UN solo archivo) y lo que sale de la herramienta ----------------------------
CARPETA_SEGUIMIENTO = elegir(NUCLEO / "base", RAIZ / "seguimiento")
BASE_DATOS = CARPETA_SEGUIMIENTO / "seguimiento.db"
CARPETA_REPORTES = CARPETA_SEGUIMIENTO / "reportes"

# --- Regional A: de dónde lee (las mismas carpetas de auto_actualizaciones) -----------------------------
HERRAMIENTA_ACTUALIZACIONES = elegir(NUCLEO / "herramientas" / "actualizaciones_siscom",          # reusa direcciones.py
                                     RAIZ / "regional_a" / "herramientas" / "auto_actualizaciones")   # y siscom.py
ACT = RAIZ / "regional_a" / "actualizaciones"
CARPETA_CSV = ACT / "actualizaciones_csv" / "act_csv"            # cargues hechos en SISCOM
CARPETA_PENDIENTES = ACT / "actualizaciones_csv" / "act_pendientes"
CARPETA_SISCOM = ACT / "siscom_respuestas"                         # cómo estaba la cuenta ANTES del cargue
CARPETA_MULTIUSUARIO = ACT / "cuentas_notes" / "multiusuario"
CARPETA_CATASTRO_REGIONAL_A = RAIZ / "regional_a" / "datos" / "catastro" / "actual"

# Campos que el cargue manda vacíos por diseño (SISCOM no los cambia): no cuentan como cambio
CAMPOS_NO_CAMBIO_SI_VACIO = {"BARRIO", "CUENTA EFC", "MANZANA", "LOTE"}

# --- Regional B: usuarios nuevos (día 15) ----------------------------------------------------------------
CARPETA_REGIONAL_B_NUEVAS = RAIZ / "regional_b" / "cuentas_nuevas"     # aquí dejas la copia del consolidado de Gerencia
PATRON_CONSOLIDADO = "*consolidado*.xlsx"                         # se toma el más reciente
HOJA_CONSOLIDADO = "Consolidado"
DIA_REGIONAL_B = 15                                                  # día del mes en que se incorporan
# Correo a SisRegional (Facturación) — borrador, nunca se envía solo
PARA_SISREGIONAL = ["❓correo de Facturación (SisRegional)"]                       # <- ponlo aquí
CC_SISREGIONAL = ["jefe@empresa.com", "gerencia@empresa.com"]
PLAZO_SISREGIONAL = 20                                                   # SisRegional liquida hasta el día 20

# --- Cruce semanal (lunes) -------------------------------------------------------------------------------
# Directa activa + conjunta activa con cobro en la MISMA dirección (clave estandarizada)
#   DOBLE_COBRO          directa S/S, la dirección trae apto/casa/local...   -> suspender (S/N)
#   REVISAR              directa S/S, dirección sin complemento (puede ser otro predio en la misma placa)
#   SIN_COBRO            directa S/N: ya no se cobra doble (regla de Analista: S/N es suficiente) -> solo informativo
#   MIGRADA              la cuenta seguida pasó de DIRECTA a CONJUNTA con el mismo número
ESTADO_SUSPENDIDA = "S/N"
