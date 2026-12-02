"""PASO 3 — Pendientes por ciclos bloqueados: volver a cargarlas y llevar el seguimiento.

Todo se controla en act_pendientes\\control_pendientes.xlsx (una fila por cuenta):
  PENDIENTE (amarillo) -> EN CARGUE (azul) -> EJECUTADA (verde, con fecha y archivo).

1. Si hay cuentas EN CARGUE (se armó el archivo pero no confirmaste), primero pregunta si entraron.
2. Muestra las PENDIENTES por ciclo y pregunta cuáles ciclos ya liberaron.
3. Arma act_csv\\act_reintento_dd_mm_aaaa.csv con esas cuentas (las mismas filas ya depuradas) -> EN CARGUE.
4. Cargas en SISCOM y confirmas: las que entraron -> EJECUTADA; las de ciclos que sigan bloqueados -> PENDIENTE.
"""
import sys
from collections import Counter, defaultdict

import config
from modulos import pendientes as P
from modulos import siscom


def confirmar(registros, archivo):
    """Pregunta si entraron las cuentas EN CARGUE de `archivo` y actualiza estados."""
    lote = [r for r in registros if r["ESTADO"] == P.EN_CARGUE and r["ARCHIVO REINTENTO"] == archivo]
    ciclos = sorted({r["CICLO"] for r in lote})
    r = input(f"\n¿Entraron en SISCOM las {len(lote)} cuentas de {archivo} (ciclos {', '.join(ciclos)})?\n"
              "  s = todas · n = SISCOM rechazó algunos ciclos · Enter = aún no lo cargo: ").strip().lower()
    if not r:
        return False
    rechazados = set()
    if r.startswith("n"):
        rechazados = P.leer_ciclos(input("¿Qué ciclos rechazó otra vez? (ej. E-07): "))
    for x in lote:
        if P.clave_ciclo(x["CICLO"]) in rechazados:
            x["ESTADO"], x["ARCHIVO REINTENTO"] = P.PENDIENTE, ""
        else:
            x["ESTADO"], x["FECHA EJECUCION"] = P.EJECUTADA, P.hoy()
    ok = sum(x["ESTADO"] == P.EJECUTADA for x in lote)
    print(f"  ✅ {ok} EJECUTADAS · ⏸ {len(lote) - ok} siguen PENDIENTES")
    return True


def main():
    print("=" * 70)
    print(" PASO 3 - Pendientes por ciclos bloqueados (seguimiento)")
    print("=" * 70)
    carpeta = config.CARPETA_PENDIENTES
    registros = P.leer_control(carpeta)
    if not registros:
        print("No hay pendientes en el control (act_pendientes\\control_pendientes.xlsx).")
        return

    # 1. confirmar lo que quedó EN CARGUE
    for archivo in sorted({r["ARCHIVO REINTENTO"] for r in registros if r["ESTADO"] == P.EN_CARGUE}):
        if confirmar(registros, archivo):
            P.guardar_control(carpeta, registros)

    # 2. pendientes por ciclo
    pend = [r for r in registros if r["ESTADO"] == P.PENDIENTE]
    print(f"\nResumen: {Counter(r['ESTADO'] for r in registros)}")
    if not pend:
        print("✅ No queda nada pendiente.")
        return
    print("\nPENDIENTES por ciclo:")
    for ciclo, n in sorted(Counter(r["CICLO"] for r in pend).items()):
        print(f"   {ciclo:8} {n:5} cuentas")
    texto = input("\n¿Qué ciclos ya LIBERARON? (ej. E-07, E-10 · T = todos · Enter = salir): ").strip()
    if not texto:
        return
    ciclos = {P.clave_ciclo(r["CICLO"]) for r in pend} if texto.upper() == "T" else P.leer_ciclos(texto)
    elegidas = [r for r in pend if P.clave_ciclo(r["CICLO"]) in ciclos]
    if not elegidas:
        print("Ninguna pendiente es de esos ciclos.")
        return

    # 3. armar el archivo de reintento con las filas guardadas
    por_archivo = defaultdict(set)
    for r in elegidas:
        por_archivo[r["ARCHIVO PENDIENTES"]].add(r["CUENTA"])
    filas, faltan = [], []
    for archivo, cuentas in por_archivo.items():
        leidas, _ = siscom.leer_txt(carpeta / archivo) if (carpeta / archivo).exists() else ([], [])
        encontradas = {f["CUENTA"]: f for f in leidas}
        for c in cuentas:
            (filas.append(encontradas[c]) if c in encontradas else faltan.append(f"{c} ({archivo})"))
    if faltan:
        print(f"  ⚠ No encontré estas cuentas en su archivo de pendientes: {', '.join(faltan[:10])}")
    if not filas:
        return
    ruta = siscom.ruta_libre(config.CARPETA_CSV / f"act_reintento_{P.date.today():%d_%m_%Y}.csv")
    siscom.escribir_cargue(filas, ruta)
    listas = {f["CUENTA"] for f in filas}
    for r in elegidas:
        if r["CUENTA"] in listas:
            r["ESTADO"], r["ARCHIVO REINTENTO"] = P.EN_CARGUE, ruta.name
    P.guardar_control(carpeta, registros)
    print(f"\n✅ {len(filas)} cuentas listas para cargar -> {ruta}")
    print("   (son las mismas filas que se depuraron; si pasó mucho tiempo, mira que no hayan cambiado en SISCOM)")

    # 4. confirmar
    if confirmar(registros, ruta.name):
        P.guardar_control(carpeta, registros)
    else:
        print("   Quedan EN CARGUE: la próxima vez que corras la opción 3 te pregunto si entraron.")
    print(f"📋 Seguimiento: {carpeta / 'control_pendientes.xlsx'}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
