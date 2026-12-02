"""Reglas de depuración para cargar actualizaciones en SISCOM (aprendidas con los rechazos reales de SISCOM).

Cada regla deja constancia: campo, antes, después y por qué. Lo dudoso NO se cambia: queda en 'Revisar'.
Se parte SIEMPRE del txt original de SISCOM: lo que la solicitud no pide y ninguna regla toca, queda igual.
"""
import re
from datetime import date

from . import direcciones
from .homologacion import es_no_residencial

SIEMPRE_VACIOS = ["BARRIO", "CUENTA EFC", "MANZANA", "LOTE"]
# Lo que se puede pedir en la solicitud: columna del Excel de solicitud -> campo SISCOM
CAMPOS_SOLICITUD = {
    "DIRECCION NUEVA": "DIR PREDIO", "DIRECCION ENVIO NUEVA": "DIR ENVIO", "ESTADO CUENTA": "ESTADO CUENTA", "ESTADO COBRO": "ESTADO COBRO",
    "CLASE USO": "CLASE USO", "ESTRATO": "ESTRATO", "UR": "UR", "UNR": "UNR", "PUERTA A PUERTA": "PUERTA PUERTA",
    # (plantilla anterior)
    "NOMBRE": "NOMBRE", "TELEFONO": "TEL", "CELULAR": "CEL",
    "TIPO AFORO": "TIPO AFORO", "VOLUMEN": "VOLUMEN", "DENSIDAD": "DENSIDAD",
}
QUE_CAMBIA = {"DIR PREDIO": "direccion", "DIR ENVIO": "direccion de envio", "NOMBRE": "nombre", "TEL": "telefono", "CEL": "telefono",
              "CLASE USO": "clase de uso", "ESTRATO": "estrato", "UR": "unidades", "UNR": "unidades",
              "TIPO AFORO": "aforo", "VOLUMEN": "aforo", "DENSIDAD": "aforo",
              "ESTADO CUENTA": "estado de cuenta y cobro", "ESTADO COBRO": "estado de cuenta y cobro",
              "PUERTA PUERTA": "puerta a puerta"}
MOJIBAKE = {"Ã‘": "Ñ", "Ã±": "ñ", "Ã\x81": "Á", "Ã‰": "É", "Ã\x8d": "Í", "Ã“": "Ó", "Ãš": "Ú",
            "Ã¡": "á", "Ã©": "é", "Ã\xad": "í", "Ã³": "ó", "Ãº": "ú", "Ãœ": "Ü", "Ã¼": "ü"}


def fecha_siscom(d):
    """SISCOM exige dd/mm/aaaa con dos dígitos (rechazó 1/07/2026)."""
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def leer_fecha(t):
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", (t or "").strip())
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def es_cero(t):
    try:
        return float(str(t).replace(",", ".")) == 0
    except ValueError:
        return str(t).strip() == ""


def fecha_para_aforo(filas, fecha_visita=None, hoy=None):
    """Fecha para cuentas CON volumen y SIN fecha de aforo:
    1) la fecha de la visita, si la dan; 2) la fecha de aforo más reciente del lote, si es de este año;
    3) si no, la fecha de hoy."""
    hoy = hoy or date.today()
    if fecha_visita:
        return fecha_visita, "fecha de la visita"
    fechas = [d for d in (leer_fecha(f.get("FECHA AFORO")) for f in filas) if d and d <= hoy]
    if fechas and max(fechas).year == hoy.year:
        return max(fechas), "fecha de aforo más reciente del lote"
    return hoy, "fecha de ejecución"


def depurar(original, pedido, ctx):
    """original: fila del txt de SISCOM. pedido: {campo SISCOM: valor nuevo} de la solicitud.
    ctx: solicitante, que_cambia, forzar_ss, fecha_aforo, motivo_fecha, fecha_visita, clases, localidades,
         ciclos_bloqueados.
    Devuelve (fila, cambios, revisar, pendiente)."""
    f = dict(original)
    cambios, revisar, pendiente = [], [], None

    def poner(campo, nuevo, regla):
        nuevo = "" if nuevo is None else str(nuevo)
        if f[campo] != nuevo:
            cambios.append((campo, f[campo], nuevo, regla))
            f[campo] = nuevo

    # 0. lo que pide la solicitud
    for campo, valor in pedido.items():
        if campo == "DIR PREDIO":
            nueva = direcciones.normalizar(valor)
            for a in direcciones.avisos(nueva, original["DIR PREDIO"]):
                revisar.append(f"Dirección: {a}")
            poner("DIR PREDIO", nueva, "Solicitud: dirección nueva (formato catastro)")
        else:
            poner(campo, valor, "Solicitud")
    # 1. dirección de envío (regla 11-11-2026): la estandarización es solo del predio.
    #    El envío se iguala al predio nuevo si es en esencia la misma dirección (misma vía, número y generadora;
    #    puede cambiar la placa o un complemento). Si es otra dirección o trae instrucciones de entrega, se deja igual.
    if "DIR PREDIO" in pedido and "DIR ENVIO" not in pedido:
        if direcciones.envio_se_iguala(original["DIR ENVIO"], original["DIR PREDIO"]):
            poner("DIR ENVIO", f["DIR PREDIO"], "Dirección de envío = dirección del predio (en esencia la misma)")
        else:
            revisar.append(f"Envío distinto del predio: se deja igual ({original['DIR ENVIO']})")
    # 2. texto dañado por Excel (Ã‘ -> Ñ)
    for c in ("NOMBRE", "DIR PREDIO", "DIR ENVIO"):
        nuevo = f[c]
        for malo, bueno in MOJIBAKE.items():
            nuevo = nuevo.replace(malo, bueno)
        poner(c, nuevo, "Texto dañado por Excel (Ã‘ → Ñ)")
    # 3. campos que siempre van vacíos
    for c in SIEMPRE_VACIOS:
        poner(c, "", "Siempre vacío en el cargue")
    # 4. clase de uso: siempre con 0 al inicio (12 -> 012, 201 -> 0201, 5012 -> 05012)
    cu = f["CLASE USO"]
    if cu.isdigit() and not cu.startswith("0"):
        poner("CLASE USO", "0" + cu, "Clase de uso con 0 al inicio")
    cu_num = f["CLASE USO"].lstrip("0")
    if ctx["clases"] and cu_num and cu_num not in ctx["clases"]:
        revisar.append(f"Clase de uso {f['CLASE USO']} no está en la homologación")
    if cu_num in [str(x) for x in range(11, 17)] and f["ESTRATO"] and f["ESTRATO"] != cu_num[-1]:
        revisar.append(f"Clase residencial {f['CLASE USO']} no coincide con estrato {f['ESTRATO']}")
    if ctx["localidades"] and f["LOCALIDADES"] and f["LOCALIDADES"].lstrip("0") not in ctx["localidades"]:
        revisar.append(f"Localidad {f['LOCALIDADES']} no está en la homologación")
    # 5. fechas: dd/mm/aaaa
    for c in ("FECHA AFORO", "FECHA CARACTERISTICA"):
        d = leer_fecha(f[c])
        if d:
            poner(c, fecha_siscom(d), "Fecha dd/mm/aaaa (dos dígitos)")
        elif f[c]:
            revisar.append(f"{c} con formato desconocido: {f[c]}")
    # 6. aforo: volumen, densidad y fecha van juntos
    if f["TIPO AFORO"] == "3" and not es_cero(f["VOLUMEN"]):
        revisar.append(f"Sin aforo (3) con volumen {f['VOLUMEN']}: SISCOM exige volumen 0; revisa el tipo de aforo")
    if es_cero(f["VOLUMEN"]):
        if f["TIPO AFORO"] == "3":
            poner("VOLUMEN", "0", "Sin aforo (3): volumen = 0")
        if f["DENSIDAD"] and not es_cero(f["DENSIDAD"]):
            poner("DENSIDAD", "", "Volumen 0: densidad mayor a 0 se borra")
        poner("FECHA AFORO", "", "Volumen 0: sin fecha de aforo")
    elif not f["FECHA AFORO"]:
        poner("FECHA AFORO", fecha_siscom(ctx["fecha_aforo"]), f"Volumen sin fecha de aforo: {ctx['motivo_fecha']}")
    # 7. estados (solo si se pidió S/S para todo el lote)
    if ctx["forzar_ss"]:
        poner("ESTADO CUENTA", "S", "Se pidió S/S para el lote (cobro directo)")
        poner("ESTADO COBRO", "S", "Se pidió S/S para el lote (cobro directo)")
    # 8. observación obligatoria
    poner("OBSERVACIONES", f"Actualizacion de {ctx['que_cambia']} solicitada por {ctx['solicitante']}",
          "Observación obligatoria")
    # 9. lo que SISCOM no deja cargar -> pendientes
    if f["CICLO"] in ctx["ciclos_bloqueados"]:
        pendiente = f"Ciclo {f['CICLO']} bloqueado por revisión de liquidación"
    elif es_no_residencial(f["CLASE USO"]) and es_cero(f["UNR"]):
        pendiente = "No residencial sin UNR"
    return f, cambios, revisar, pendiente
