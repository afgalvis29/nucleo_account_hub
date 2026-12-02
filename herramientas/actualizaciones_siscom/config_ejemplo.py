# ============================================================
# CONFIGURACIÓN — ACTUALIZACIONES MASIVAS SISCOM
# ============================================================
from pathlib import Path

# --- Dónde está cada cosa (sirve con la estructura NUEVA de carpetas y con la VIEJA) ---------------
def _raiz_onedrive():
    """La carpeta OneDrive de la empresa: se busca hacia arriba desde esta herramienta (sirve en cualquier PC)."""
    for p in Path(__file__).resolve().parents:
        if p.name.lower().startswith("onedrive"):
            return p
    return Path(r"C:\Users\usuario\OneDrive - Empresa")


def elegir(*opciones):
    """La primera carpeta/archivo que exista (primero la ubicación nueva, luego la vieja). Si ninguna existe: la nueva."""
    for o in opciones:
        if Path(o).exists():
            return Path(o)
    return Path(opciones[0])


RAIZ = _raiz_onedrive()                       # ...\OneDrive - Empresa

# La herramienta vive en regional_a\herramientas\auto_actualizaciones; el trabajo en regional_a\actualizaciones
BASE = elegir(RAIZ / "regional_a" / "actualizaciones", RAIZ / "Facturacion" / "actualizacion_creacion_cuentas")

CARPETA_SOLICITUDES = BASE / "solicitudes"                          # aquí pones el Excel de la solicitud
CARPETA_CUENTAS = BASE / "cuentas_notes"                            # txt CUENTA| que se le pide a SISCOM
CARPETA_MULTIUSUARIO = CARPETA_CUENTAS / "multiusuario"             # multiusuario: no van por el cargue masivo
CARPETA_SISCOM = BASE / "siscom_respuestas"                           # aquí pones el NoveActMasivasActivas_*.txt
CARPETA_EXCEL = BASE / "actualizaciones_csv" / "act_excel"          # Excel de control (con títulos)
CARPETA_CSV = BASE / "actualizaciones_csv" / "act_csv"              # archivo LISTO para cargar en SISCOM
CARPETA_PENDIENTES = BASE / "actualizaciones_csv" / "act_pendientes"  # bloqueadas, listas para cargar después
HOMOLOGACION = BASE / "homologacion_actualizaciones.xlsx"
# El MISMO catastro del buscador (un solo lugar): regional_a\datos\catastro\actual
CARPETA_CATASTRO = elegir(RAIZ / "regional_a" / "datos" / "catastro" / "actual", RAIZ / "catastro" / "regional_a" / "actual",
                          BASE / "catastro")
CARPETA_BUSQUEDAS = BASE / "busquedas_direcciones"                  # opción 4: Excel con direcciones a buscar

# --- Valores por defecto (el programa te los pregunta igual) ---
SOLICITANTE = "Desarrollo"

# --- Ciclos que SISCOM no deja actualizar (agrega aquí los que vayan apareciendo, quita los liberados) ---
CICLOS_BLOQUEADOS = []

# --- Opción D: datos operativos (plantilla modificar_datosoperativos de SISCOM) ---------------------
CARPETA_DATOS_OPERATIVOS = BASE / "datos_operativos"
CARPETA_DO_INSUMOS = CARPETA_DATOS_OPERATIVOS / "insumos"    # archivo con las cuentas (y valores dados, si hay)
CARPETA_DO_PLANOS = CARPETA_DATOS_OPERATIVOS / "planos"      # plano LISTO (.csv) + control (.xlsx)
MODO_PRUEBA_DATOS_OPERATIVOS = True                          # True = los archivos salen con PRUEBA_

# Columnas de la plantilla, en su orden (así las pide SISCOM)
COLUMNAS_DATOS_OPERATIVOS = ["CUENTA_CONTRATO", "Micro_recoleccion", "Micro_recoleccion_No_Pico", "Dias_recoleccion",
                             "Micro_barrido", "Micro_contenerización", "Micro_contenerización_Pico",
                             "Frecuencia_de_Barrido", "Coordenadas_X", "Coordenadas_Y", "Chip"]
# De qué columna del catastro sale cada una.
# Probado en SISCOM (27-oct, cuenta 80000000): la columna "Micro_recoleccion" de la plantilla llena el campo
# "Micro Ruta Recolección PICO" y "Micro_recoleccion_No_Pico" llena "Micro Ruta Recolección" (la normal).
MAPEO_DATOS_OPERATIVOS = {"Micro_recoleccion": "MICRORECOLECCION_PICO",
                          "Micro_recoleccion_No_Pico": "MICRORECOLECCION",
                          "Dias_recoleccion": "RECOLECCION",
                          "Micro_barrido": "MICROBARRIDO",
                          "Micro_contenerización": "MICROCONTENERIZACION",
                          "Micro_contenerización_Pico": "MICROCONTENERIZACION_PICO",
                          "Frecuencia_de_Barrido": "BARRIDO",
                          "Coordenadas_X": "COORDENADAX", "Coordenadas_Y": "COORDENADAY", "Chip": "CHIP"}
# Lo que la herramienta propone sola (coordenadas y chip solo si vienen en el insumo)
CAMPOS_DATOS_OPERATIVOS = ["Micro_recoleccion", "Micro_recoleccion_No_Pico", "Dias_recoleccion", "Micro_barrido",
                           "Micro_contenerización", "Micro_contenerización_Pico", "Frecuencia_de_Barrido",
                           "Coordenadas_X", "Coordenadas_Y", "Chip"]
CAMPOS_SOLO_SI_VIENEN = ["Coordenadas_X", "Coordenadas_Y", "Chip"]
MIN_REFERENCIAS = 2          # mínimo de unidades del predio con el mismo valor
PORCENTAJE_MINIMO = 0.5      # el valor debe tenerlo al menos la mitad de las unidades de referencia
