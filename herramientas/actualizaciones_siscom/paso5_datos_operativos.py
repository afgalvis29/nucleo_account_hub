"""PASO D — Datos operativos (microrutas y frecuencias) -> plano para 'modificar_datosoperativos' en SISCOM.

1. Escoges de dónde salen las cuentas:
     1) un archivo en datos_operativos\\insumos (Excel/csv/txt con una columna de cuentas;
        si trae columnas con el nombre de la plantilla, ej. Micro_barrido, ese valor manda)
     2) las escribes / pegas aquí. Te pregunta si quieres un VALOR FIJO para todas (ej. Micro_barrido=0):
        así se CAMBIA un dato que ya existe, y solo ese campo (lo demás queda igual)
     3) que la herramienta busque en el catastro las cuentas activas SIN datos operativos
     4) que la herramienta busque en el catastro las RURALES que tienen microruta de barrido
2. A cada cuenta le pone los datos de las DEMÁS unidades del mismo predio (mismo conjunto).
   Nunca pisa un dato que ya existe. Rurales: sin microruta de barrido; si una rural la tiene, se le pone 0.
3. Deja en datos_operativos\\planos:
     - <nombre>.csv  -> el plano LISTO (títulos, separado por |, vacío = no cambia)
     - <nombre>.xlsx -> control: Cargue, Detalle (antes/después y de dónde salió), Revisar (amarillo:
                        NO va en el plano), No encontradas
"""
import sys
from datetime import datetime

import pandas as pd

import config
from modulos import datos_operativos as do
from modulos import excel_util


SOLO_CAMPOS = []          # si das valores fijos en la opción 2, SOLO se cambian esos campos


def _valores_fijos():
    """Opción 2: 'Micro_barrido=0' (o varios: 'Micro_barrido=0, Frecuencia_de_Barrido=0') -> {campo: valor}.
    Sirve para CAMBIAR un dato que ya existe (la herramienta normalmente solo llena lo vacío)."""
    nombres = {c.lower(): c for c in config.COLUMNAS_DATOS_OPERATIVOS if c != "CUENTA_CONTRATO"}
    while True:
        t = input("¿Poner un valor fijo a todas? (ej. Micro_barrido=0 · Enter = completar con los datos del predio): ")
        t = t.strip()
        if not t:
            return {}
        fijos, malos = {}, []
        for par in t.replace(";", ",").split(","):
            if "=" not in par:
                malos.append(par.strip())
                continue
            campo, valor = (x.strip() for x in par.split("=", 1))
            if campo.lower() in nombres and valor != "":
                fijos[nombres[campo.lower()]] = valor
            else:
                malos.append(par.strip())
        if not malos:
            SOLO_CAMPOS[:] = list(fijos)
            print(f"  Solo se cambia: {', '.join(f'{c} = {v}' for c, v in fijos.items())} (lo demás queda igual)")
            return fijos
        print(f"  No reconozco: {', '.join(malos)}. Campos: {', '.join(nombres.values())}")


def _fuente():
    print("\n¿De dónde salen las cuentas?")
    print("  1. Archivo en datos_operativos\\insumos")
    print("  2. Escribirlas / pegarlas aquí")
    print("  3. Buscar en el catastro las cuentas activas SIN datos operativos")
    print("  4. Buscar en el catastro las RURALES que tienen microruta de barrido (se les pone 0)")
    op = input("Opción (Enter = 1): ").strip() or "1"
    if op == "1":
        ruta = excel_util.elegir(config.CARPETA_DO_INSUMOS, "*.*", "archivos de cuentas")
        return do.leer_cuentas(ruta), ruta.stem
    if op == "2":
        print("Pega las cuentas (separadas por espacio, coma o una por línea). Línea vacía para terminar:")
        texto = []
        while (l := input()).strip():
            texto.append(l)
        cuentas = [c for c in " ".join(texto).replace(",", " ").replace(";", " ").split() if c.isdigit()]
        df = pd.DataFrame({"CUENTA_CONTRATO": list(dict.fromkeys(cuentas))})
        fijos = _valores_fijos()
        for campo, valor in fijos.items():
            df[campo] = valor
        return df, "manual" + "".join(f"_{c}_{v}" for c, v in fijos.items())
    if op == "3":
        return None, "faltantes"
    if op == "4":
        return None, "rurales_sin_barrido"
    raise RuntimeError("Opción no válida")


def main():
    print("=" * 70)
    print(" D - DATOS OPERATIVOS (microrutas y frecuencias)")
    print("=" * 70)
    for c in (config.CARPETA_DO_INSUMOS, config.CARPETA_DO_PLANOS):
        c.mkdir(parents=True, exist_ok=True)
    plano = do.ultimo_plano(config.CARPETA_CATASTRO)
    if not plano:
        raise RuntimeError(f"No hay plano del catastro en {config.CARPETA_CATASTRO}")

    cuentas, nombre = _fuente()
    print(f"\nCargando catastro {plano.name}...")
    cat = do.leer_catastro(plano)
    print(f"  {len(cat):,} cuentas".replace(",", "."))
    if cuentas is None and nombre == "rurales_sin_barrido":
        con_cobro = excel_util.preguntar("¿Solo cuentas con cobro S? (s/n)", "s").lower().startswith("s")
        cuentas = do.rurales_con_microbarrido(cat, con_cobro)
        nombre += "_con_cobro" if con_cobro else "_todas"
    if cuentas is None:
        con_cobro = excel_util.preguntar("¿Solo cuentas con cobro S? (s/n)", "s").lower().startswith("s")
        empieza = excel_util.preguntar("¿Solo direcciones que empiecen por...? (ej. CL 235 A 54 52)", "")
        cuentas = do.faltantes(cat, con_cobro, empieza)
        nombre = "faltantes" + ("_con_cobro" if con_cobro else "_todas")
    if cuentas.empty:
        print("❌ No hay cuentas para procesar.")
        return
    print(f"  {len(cuentas)} cuentas a revisar")

    cargue, detalle, revisar, no_encontradas = do.proponer(
        cat, cuentas, config.MAPEO_DATOS_OPERATIVOS, SOLO_CAMPOS or config.CAMPOS_DATOS_OPERATIVOS,
        config.MIN_REFERENCIAS, config.PORCENTAJE_MINIMO, config.CAMPOS_SOLO_SI_VIENEN)

    pref = "PRUEBA_" if config.MODO_PRUEBA_DATOS_OPERATIVOS else ""
    base = f"{pref}datos_operativos_{nombre}_{datetime.now():%d_%m_%Y}"
    ruta_plano = excel_util.libre_ruta(config.CARPETA_DO_PLANOS / f"{base}.csv")
    do.escribir_plano(cargue, config.COLUMNAS_DATOS_OPERATIVOS, ruta_plano)

    cols = config.COLUMNAS_DATOS_OPERATIVOS
    hojas = {"Cargue": (cols, [[f.get(c, "") for c in cols] for f in cargue])}
    for nom, df in (("Detalle", detalle), ("Revisar", revisar)):
        hojas[nom] = (list(df.columns), df.values.tolist()) if not df.empty else (["(vacío)"], [])
    hojas["No encontradas"] = (["Cuenta", "Motivo"], [[c, "No está en el catastro actual"] for c in no_encontradas])
    ruta_xlsx = excel_util.libro_control(hojas, ruta_plano.with_suffix(".xlsx"))

    print(f"\n✅ Plano: {ruta_plano}")
    print(f"   {len(cargue)} cuentas con datos a cargar")
    if not detalle.empty and "Confianza" in detalle:
        n0 = int((detalle["Confianza"] == "Regla").sum())
        if n0:
            print(f"   ⓘ {n0} rurales tenían microruta de barrido: en el plano llevan Micro_barrido = 0")
    if not revisar.empty:
        print(f"   ⚠ {len(revisar)} datos NO van en el plano (hoja Revisar). Si Operaciones los confirma, ponlos en el")
        print("     insumo con el nombre de la columna de la plantilla (ej. Micro_barrido) y corre otra vez.")
    if no_encontradas:
        print(f"   ⚠ {len(no_encontradas)} cuentas no están en el catastro.")
    print(f"   Control: {ruta_xlsx}")
    if pref:
        print("   (MODO PRUEBA: el nombre empieza por PRUEBA_. Cuando estés seguro, en config.py pon"
              " MODO_PRUEBA_DATOS_OPERATIVOS = False)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
