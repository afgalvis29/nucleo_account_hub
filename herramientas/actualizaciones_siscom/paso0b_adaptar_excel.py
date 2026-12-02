"""PASO 0B — Adaptar CUALQUIER Excel de solicitud a la plantilla estándar.

Para cuando te mandan su propio Excel (censo del contratista, devueltas, el de cada proceso...).
1. Escoges el Excel en 'solicitudes\\insumos'. La herramienta encuentra la hoja, la fila de títulos y la
   columna de CUENTA.
2. Te pregunta QUÉ CAMBIA (UR, UNR, clase de uso, dirección, estados, puerta a puerta, estrato, otro).
3. Para cada campo te propone la columna del Excel de donde se toma; confirmas con Enter o escoges otra.
   Clase de uso también se puede DEDUCIR (censo): UNR > 0 -> 0201 mixto; UNR = 0 -> 01 + estrato (012...).
4. SIEMPRE pregunta qué cambia y te hace confirmar cada columna. De un formato ya visto solo recuerda
   de qué columna salió cada campo, para SUGERIRLA (tú confirmas con Enter o escoges otra).
5. Deja la solicitud estándar diligenciada en 'solicitudes'. Luego PASO 1 y PASO 2 como siempre.
"""
import json
import re
import sys
from datetime import date

import openpyxl

import config
from modulos import excel_util, homologacion, plantilla, siscom
from modulos.excel_util import norm

PERFILES = config.CARPETA_SOLICITUDES / "insumos" / "_formatos_conocidos.json"
CUENTA = re.compile(r"^\d{6,9}$")

# campo estándar -> títulos típicos (en orden de preferencia; se comparan sin tildes ni mayúsculas)
SINONIMOS = {
    "UR": ["total ur a facturar cuenta principal", "ur a facturar", "ur nueva", "ur"],
    "UNR": ["total unr a facturar - cuenta principal", "total unr a facturar cuenta principal", "unr a facturar",
            "unr nueva", "unr"],
    "CLASE USO": ["clase uso", "clase de uso", "clase uso nueva", "uso"],
    "ESTRATO": ["estrato nuevo", "estrato"],
    "DIRECCIÓN NUEVA": ["direccion nueva", "nueva direccion", "direccion correcta", "direccion a actualizar"],
    "ESTADO CUENTA": ["estado cuenta", "estado de cuenta"],
    "ESTADO COBRO": ["estado cobro", "estado de cobro"],
    "PUERTA A PUERTA": ["puerta a puerta", "puerta puerta"],
    "USO GENERAL": ["uso general del inmueble o actividad observada", "uso general", "uso del inmueble", "uso"],
}
CAMPOS = list(SINONIMOS) + ["OTRO"]


def texto(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def leer_tabla(ruta):
    """-> (hoja, títulos, filas de datos, índice columna cuenta). Escoge la hoja/columna con más cuentas."""
    wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    mejor = None
    for ws in wb.worksheets:
        filas = [list(f) for f in ws.iter_rows(values_only=True)]
        for i, f in enumerate(filas[:20]):
            enc = [norm(v) for v in f]
            for j, t in enumerate(enc):
                if "cuenta" not in t:
                    continue
                n = sum(1 for g in filas[i + 1:] if j < len(g) and CUENTA.match(texto(g[j])))
                puntaje = n + (0.5 if "servicio" in t else 0) - (0.4 if "asociad" in t or "energia" in t else 0)
                if n and (mejor is None or puntaje > mejor[0]):
                    mejor = (puntaje, ws.title, [texto(v) for v in f], filas[i + 1:], j)
    if not mejor:
        raise RuntimeError("no encontré una columna con títulos 'cuenta' y números de cuenta")
    return mejor[1:]


def firma(titulos):
    return "|".join(sorted(norm(t) for t in titulos if t))


def sugerir(campo, titulos):
    n = [norm(t) for t in titulos]
    for s in SINONIMOS.get(campo, []):
        for j, t in enumerate(n):
            if t == s:
                return j
    for s in SINONIMOS.get(campo, []):
        if len(s) > 4:
            for j, t in enumerate(n):
                if t.startswith(s):
                    return j
    return None


def escoger_columna(campo, titulos, sugerida, opcional=False):
    print(f"\n  ¿De qué columna sale {campo}?")
    for j, t in enumerate(titulos):
        if t:
            print(f"    {j + 1:>3}. {' '.join(t.split())[:70]}" + ("   <-- sugerida" if j == sugerida else ""))
    if not opcional:
        print("    (o escribe = y el valor para ponerlo IGUAL en todas las cuentas, ej.  =S )")
    r = excel_util.preguntar("  Número de columna" + (" (vacío = ninguna)" if opcional else ""),
                             str(sugerida + 1) if sugerida is not None else "")
    if opcional and not r:
        return None
    if r.startswith("=") and len(r) > 1 and not opcional:
        return r.upper()                                   # valor fijo para todas las cuentas
    if not r.isdigit() or not 1 <= int(r) <= len(titulos):
        sys.exit("Columna no válida.")
    return titulos[int(r) - 1]


def main():
    print("=" * 70)
    print(" PASO 0B - Adaptar el Excel del solicitante a la plantilla estándar")
    print("=" * 70)
    insumos = config.CARPETA_SOLICITUDES / "insumos"
    insumos.mkdir(parents=True, exist_ok=True)
    ruta = excel_util.elegir(insumos, "*.xls*", "Excel enviados por los solicitantes")
    hoja, titulos, filas, jc = leer_tabla(ruta)
    print(f"\nHoja '{hoja}' | columna de cuentas: '{titulos[jc]}' | "
          f"{sum(1 for f in filas if jc < len(f) and CUENTA.match(texto(f[jc])))} filas con cuenta")

    # Lo único que se recuerda de un formato ya visto es DE QUÉ COLUMNA salió cada campo (para sugerirla).
    # Qué cambia se pregunta SIEMPRE: el mismo formato puede traer cambios distintos cada vez.
    perfiles = json.loads(PERFILES.read_text(encoding="utf-8")) if PERFILES.exists() else {}
    clave = firma(titulos)
    conocido = perfiles.get(clave, {})
    recordado = conocido.get("columnas", conocido.get("mapeo", {}))
    if conocido:
        print(f"\n(Formato conocido: '{conocido['nombre']}'. Te sugeriré las mismas columnas de la vez pasada.)")

    def sugerencia(campo, sinonimo=None):
        t = recordado.get(campo)
        if t in titulos:
            return titulos.index(t)                       # (los valores fijos "=S" no se sugieren: se escriben cada vez)
        return sugerir(sinonimo or campo, titulos)

    print("\n¿Qué cambia en ESTA solicitud? (números separados por coma, ej. 1,2,3)")
    for i, c in enumerate(CAMPOS, 1):
        print(f"  {i}. {c if c != 'OTRO' else 'Otro campo (nombre, celular, aforo, ciclo...)'}")
    elegidos = [CAMPOS[int(x) - 1] for x in re.findall(r"\d+", excel_util.preguntar("Campos"))
                if 1 <= int(x) <= len(CAMPOS)]
    if not elegidos:
        sys.exit("No escogiste ningún campo.")
    mapeo = {}
    for campo in elegidos:
        if campo == "OTRO":
            lista = list(plantilla.OTROS_CAMPOS)
            for i, t in enumerate(lista, 1):
                print(f"    {i}. {t}")
            k = excel_util.preguntar("  ¿Cuál campo?")
            if not k.isdigit() or not 1 <= int(k) <= len(lista):
                sys.exit("Opción no válida.")
            nombre_otro = lista[int(k) - 1]
            mapeo[f"OTRO:{nombre_otro}"] = escoger_columna(nombre_otro, titulos, sugerencia(f"OTRO:{nombre_otro}"))
            continue
        if campo == "CLASE USO":
            sug = sugerencia("CLASE USO")
            print("\n  CLASE USO: 1 = tomarla de una columna del Excel | "
                  "2 = deducirla de UR/UNR y estrato (censo: UNR>0 -> 0201; UNR=0 -> 01+estrato)")
            defecto = "2" if recordado.get("CLASE USO") == "<deducir>" or sug is None else "1"
            if excel_util.preguntar("  Opción", defecto) == "2":
                mapeo["CLASE USO"] = "<deducir>"
                uso = escoger_columna("el USO del inmueble (Vivienda/Mixto/Comercial: evita pasar a residencial "
                                      "un comercial sin UNR)", titulos,
                                      sugerencia("_USO_PARA_DEDUCIR", "USO GENERAL"), True)
                if uso:
                    mapeo["_USO_PARA_DEDUCIR"] = uso
                if "ESTRATO" not in elegidos:      # se necesita para deducir (NO se actualiza el estrato)
                    mapeo["_ESTRATO_PARA_DEDUCIR"] = escoger_columna(
                        "el ESTRATO (solo para deducir la clase)", titulos,
                        sugerencia("_ESTRATO_PARA_DEDUCIR", "ESTRATO"))
                continue
            mapeo["CLASE USO"] = escoger_columna("CLASE USO", titulos, sug)
            continue
        mapeo[campo] = escoger_columna(campo, titulos, sugerencia(campo))
    if mapeo.get("CLASE USO") == "<deducir>":
        for u in ("UR", "UNR"):
            if u not in mapeo:
                mapeo[f"_{u}_PARA_DEDUCIR"] = escoger_columna(f"{u} (solo para deducir la clase)", titulos,
                                                              sugerencia(f"_{u}_PARA_DEDUCIR", u))
    print("\nResumen de lo que se va a tomar:")
    for campo, origen in mapeo.items():
        origen_txt = f"valor fijo '{origen[1:]}' en todas" if str(origen).startswith("=") else " ".join(str(origen).split())
        print(f"   {campo.replace('OTRO:', ''):<24} <- {origen_txt}")
    if not excel_util.preguntar("¿Correcto? (s/n)", "s").lower().startswith("s"):
        sys.exit("Cancelado: vuelve a correr la opción A.")
    nombre = conocido.get("nombre") or excel_util.preguntar("Nombre para recordar las columnas de este formato",
                                                            ruta.stem[:40])
    perfiles[clave] = {"nombre": nombre, "fecha": f"{date.today():%d/%m/%Y}",
                       "columnas": {**recordado, **mapeo}}
    PERFILES.write_text(json.dumps(perfiles, ensure_ascii=False, indent=1), encoding="utf-8")

    idx = {t: j for j, t in reversed(list(enumerate(titulos)))}      # si un título se repite, vale el primero

    def valor(f, titulo):
        if titulo and str(titulo).startswith("="):         # valor fijo escrito por ti
            return str(titulo)[1:].strip()
        j = idx.get(titulo)
        return texto(f[j]) if j is not None and j < len(f) else ""

    salida, avisos, vistas = [], [], set()
    for f in filas:
        cuenta = texto(f[jc]) if jc < len(f) else ""
        if not CUENTA.match(cuenta):
            continue
        if cuenta in vistas:
            avisos.append(f"cuenta {cuenta} repetida en el Excel (se usa la primera)")
            continue
        vistas.add(cuenta)
        fila, otro = {"CUENTA": cuenta}, 0
        for campo, origen in mapeo.items():
            if campo.startswith("_"):
                continue
            if campo.startswith("OTRO:"):
                otro += 1
                if otro <= 2:
                    fila[f"OTRO CAMPO {otro}"] = campo[5:]
                    fila[f"NUEVO VALOR {otro}"] = valor(f, origen)
                continue
            if origen == "<deducir>":
                ur = valor(f, mapeo.get("UR") or mapeo.get("_UR_PARA_DEDUCIR"))
                unr = valor(f, mapeo.get("UNR") or mapeo.get("_UNR_PARA_DEDUCIR"))
                est = valor(f, mapeo.get("ESTRATO") or mapeo.get("_ESTRATO_PARA_DEDUCIR"))
                try:
                    unr_n = float(unr or 0)
                except ValueError:
                    unr_n = None
                uso = norm(valor(f, mapeo.get("_USO_PARA_DEDUCIR")))
                no_res = any(x in uso for x in ("mixto", "comercial", "industrial", "oficial", "local"))
                if unr_n is None or (unr_n == 0 and not est.isdigit()):
                    avisos.append(f"cuenta {cuenta}: no pude deducir la clase (UNR '{unr}', estrato '{est}')")
                elif unr_n == 0 and no_res:
                    avisos.append(f"cuenta {cuenta}: uso '{valor(f, mapeo['_USO_PARA_DEDUCIR'])}' sin UNR -> "
                                  "NO se incluye (verificar antes de cargar)")
                    fila = None
                    break
                else:
                    fila["CLASE USO"] = "0201" if unr_n > 0 else f"01{est}"
                continue
            fila[campo] = valor(f, origen)
        if fila:
            salida.append(fila)

    for a in avisos:
        print(f"  ⚠ {a}")
    solicitante = excel_util.preguntar("\n¿Quién lo solicita?", config.SOLICITANTE)
    campos_txt = ", ".join(k.replace("OTRO:", "") for k in mapeo if not k.startswith("_"))
    motivo = excel_util.preguntar("Motivo", f"Actualización de {campos_txt.lower()}")
    destino = siscom.ruta_libre(config.CARPETA_SOLICITUDES / f"solicitud_{norm(ruta.stem).replace(' ', '_')[:30]}"
                                                            f"_{date.today():%d_%m_%Y}.xlsx")
    clases, _ = homologacion.leer(config.HOMOLOGACION)
    plantilla.escribir_solicitud(destino, plantilla.clases_para_lista(clases), solicitante,
                                 f"Adaptado desde {ruta.name}", motivo, salida)
    print(f"\n✅ Solicitud estándar: {destino.name}  ({len(salida)} cuentas | {campos_txt})")
    for fila in salida[:5]:
        print("   " + " | ".join(f"{k}: {v}" for k, v in fila.items()))
    if len(salida) > 5:
        print("   ...")
    print("   Revísala si quieres y sigue con el PASO 1 escogiendo esta solicitud.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
