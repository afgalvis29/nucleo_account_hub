"""Configuración de Cuentas nuevas Regional A. Cambia solo las rutas si mueves las carpetas."""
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
ONEDRIVE = RAIZ
CARPETA_CATASTRO = elegir(RAIZ / "regional_a" / "datos" / "catastro" / "actual",       # el plano .bz2 de SISCOM (el mismo del buscador)
                          RAIZ / "catastro" / "regional_a" / "actual")
# Formato de la dirección que va a Operaciones y a Proveedor TI:
#   "catastro" -> KR 83 NO 145 21 TO 1 AP 208   (el que más se usa en el catastro)
#   "corto"    -> KR 83 145 21 T1 AP 208
FORMATO_DIRECCION = "corto"   # lineamiento Proveedor TI (decisión 21/10)
CARPETA_TRABAJO = elegir(RAIZ / "regional_a" / "cuentas_nuevas",
                         RAIZ / "Facturacion" / "actualizacion_creacion_cuentas" / "cuentas_nuevas_dc")

# Correo a Operaciones (datos operativos)
CUENTA_CORREO = "analista@empresa.com"
PARA_OPERACIONES = ["contacto8@empresa.com"]
CC_OPERACIONES = ["jefe@empresa.com", "contacto6@empresa.com", "desarrollo@empresa.com"]
FIRMA = "Cordialmente,<br><br>Analista<br>Profesional Comercial Senior"

# --- PASO 2: correo a Proveedor TI (con la respuesta de Operaciones) ---
PARA_PROVEEDOR = ["contacto@externo.com", "contacto@externo.com", "contacto@externo.com",
                   "contacto@externo.com", "contacto@externo.com", "contacto@externo.com"]
CC_PROVEEDOR = ["jefe@empresa.com", "desarrollo@empresa.com"]
LOCALIDAD = "LOCALIDAD"
ZONA = "5"
# CRITERIO de la plantilla de Proveedor TI: solo existen UH (unidad habitada) y UHD (unidad habitada desocupada).
# Si es residencial o no residencial se marca en las columnas de unidades, no aquí.
CRITERIO = {"Ocupada": "UH", "Desocupada": "UHD"}
# Residencial queda "Residencial estrato N"; lo demás tal como lo trae Desarrollo (aquí se puede cambiar).
CLASE_USO_PROVEEDOR = {}
