"""NÚCLEO — Núcleo Único de Cuentas: Lotes, Estandarización y Operación.   (la Empresa, beta 11-11-2026)

Una sola puerta para todo lo que es CREAR, ACTUALIZAR y SEGUIR cuentas (Regional A y Regional B).
Vive en OneDrive\\nucleo (al lado de regional_a y regional_b):
  · herramientas\\actualizaciones_siscom ... motor de cargues SISCOM (Regional A)
  · herramientas\\cuentas_nuevas_regional_a ... Desarrollo Estratégico -> Operaciones -> Proveedor TI
  · herramientas\\seguimiento ............. base de datos, duplicados del lunes, Regional B día 15
  · base\\ ................................ seguimiento.db y reportes
(Si las carpetas aún no se han movido, usa las ubicaciones viejas de regional_a\\herramientas.)
Cada herramienta sigue funcionando sola con su propio menú. NÚCLEO las corre una por una, cada una en su carpeta,
y limpia lo cargado entre una y otra (las tres tienen su propio config.py y su carpeta modulos).
"""
import os
import runpy
import sqlite3
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def _raiz():
    for p in AQUI.parents:
        if p.name.lower().startswith("onedrive"):
            return p
    return AQUI.parent


def _elegir(*opciones):
    for o in opciones:
        if Path(o).exists():
            return Path(o)
    return Path(opciones[0])


RAIZ = _raiz()
H = RAIZ / "nucleo" / "herramientas"
VIEJAS = RAIZ / "regional_a" / "herramientas"
ACT = _elegir(H / "actualizaciones_siscom", VIEJAS / "auto_actualizaciones")
NUE = _elegir(H / "cuentas_nuevas_regional_a", VIEJAS / "auto_nuevas_regional_a")
SEG = _elegir(H / "seguimiento", VIEJAS / "seguimiento_cuentas")
BASE = _elegir(RAIZ / "nucleo" / "base", RAIZ / "seguimiento")
PRONTO = None          # opción mapeada, todavía sin desarrollar

# (tecla, texto, carpeta, script, pide_archivo).  ✋ = paso tuyo en SISCOM
MENU = [
    ("1 · CREAR CUENTAS Y USUARIOS NUEVOS", None),
    ("  REGIONAL_A — cuentas nuevas de Desarrollo Estratégico (Desarrollo, mensual)", None),
    ("N1", "Excel de Desarrollo -> cruce con catastro: YA existen (S/N→S/S, sigue en A0) · NUEVAS -> correo a Operaciones ✋",
     NUE, "paso1_cruce.py", True),
    ("N2", "Respuesta de Operaciones -> archivo y correo a Proveedor TI ✋ (Proveedor TI crea las cuentas)", NUE,
     "paso2_proveedor.py", True),
    ("N3", "Registrar las cuentas que creó Proveedor TI y responder a Desarrollo Estratégico  [próximamente]", PRONTO, None, False),
    ("  REGIONAL_B — usuarios nuevos del consolidado de Gerencia", None),
    ("S3", "DÍA 15: usuarios con inicio de operación el mes anterior -> archivo para SisRegional ✋ + correo a Facturación ✋", SEG,
     "op3_regional_b_usuarios_nuevos.py", False),
    ("S4", "Después del 20: registrar cuántos liquidó SisRegional", SEG, "op4_regional_b_respuesta_sisregional.py", False),
    ("2 · ACTUALIZAR CUENTAS (Regional A, SISCOM)", None),
    ("  Preparar la solicitud", None),
    ("A5", "Plantilla estándar en blanco para enviar a las áreas", ACT, "generar_plantilla.py", False),
    ("AA", "Adaptar el Excel que mandó un área (censo, devoluciones, cualquier formato)", ACT, "paso0b_adaptar_excel.py", False),
    ("A0", "Lista de cuentas con el MISMO cambio (S/S de Desarrollo, puerta a puerta, inactivar, S/N de duplicados)", ACT,
     "paso0_cambio_masivo.py", False),
    ("A4", "Buscar cuentas por dirección (catastro)", ACT, "paso4_buscar_cuentas.py", False),
    ("  Cargar en SISCOM (siempre en este orden)", None),
    ("A1", "Txt de cuentas para consultar en SISCOM      -> ✋ SISCOM: descargar NoveActMasivas", ACT, "paso1_cuentas.py", False),
    ("A2", "Respuesta de SISCOM -> archivo de cargue     -> ✋ SISCOM: cargar el CSV  -> luego S1", ACT, "paso2_procesar.py", False),
    ("AB", "SISCOM rechazó ciclos bloqueados -> sacarlas a pendientes", ACT, "paso3b_sacar_bloqueados.py", False),
    ("A3", "Pendientes por ciclo: recargar las liberadas", ACT, "paso3_pendientes.py", False),
    ("  Estandarización interna (sin solicitud)", None),
    ("S2", "LUNES: duplicados directa vs conjunta -> txt de directas a S/N (sigue en A0)", SEG, "op2_cruce_semanal.py", False),
    ("E1", "Direcciones al formato Comercializadora (para llegar al 100 %)  [próximamente]", PRONTO, None, False),
    ("M1", "Multiusuario (uno por uno en SISCOM)  [próximamente]", PRONTO, None, False),
    ("3 · SEGUIMIENTO (base de datos)", None),
    ("S1", "Registrar en la base los cargues hechos en SISCOM (después de cada ✋ cargue)", SEG, "op1_importar_cargues.py", False),
    ("S5", "Historia de una cuenta o IDU", SEG, "op5_consultar_cuenta.py", False),
    ("S6", "Consulta SQL libre", SEG, "op6_sql.py", False),
    ("S7", "Excel de consulta para el equipo", SEG, "op7_tablero_excel.py", False),
]


def tablero():
    """Tres cifras arriba del menú (de la base del seguimiento), para ver de un vistazo cómo vamos."""
    db = BASE / "seguimiento.db"
    if not db.exists():
        print("  (La base aún no existe: corre S1 para crearla.)")
        return
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        q = lambda sql: con.execute(sql).fetchone()
        n, d, ult = q("SELECT COUNT(*), COUNT(DISTINCT cuenta), MAX(g.fecha_archivo) FROM cargue_cuentas cc "
                      "JOIN cargues g ON g.id = cc.cargue_id")
        pend = q("SELECT COUNT(*) FROM no_cargadas WHERE resuelta IS NULL")[0]
        corte = q("SELECT MAX(corte) FROM cruces")[0]
        dob = q("SELECT COUNT(DISTINCT cuenta_directa) FROM cruces WHERE corte = (SELECT MAX(corte) FROM cruces) "
                "AND tipo = 'DOBLE_COBRO' AND gestion = 'PENDIENTE'")[0]
        qui = q("SELECT periodo, incorporados, liquidados FROM envios_sisregional ORDER BY periodo DESC LIMIT 1")
        con.close()
        print(f"  📦 {n:,} cuentas actualizadas ({d:,} distintas) · último cargue {ult or '—'} · "
              f"{pend} por cargar (multiusuario / ciclo)".replace(",", "."))
        print(f"  🔁 Último cruce: {corte or '—'} · {dob} directas con posible doble cobro por gestionar")
        if qui:
            print(f"  🏡 Regional B {qui[0]}: {qui[1]} usuarios a SisRegional · liquidados: "
                  f"{qui[2] if qui[2] is not None else 'pendiente'}")
    except Exception as e:
        print(f"  (No pude leer la base: {e})")


def correr(carpeta, script, archivo=None):
    ruta = carpeta / script
    if not ruta.exists():
        print(f"❌ No encuentro {ruta}")
        return
    cwd, argv, path = os.getcwd(), sys.argv[:], sys.path[:]
    propias = [str(c) for c in (ACT, NUE, SEG)]
    for m, mod in list(sys.modules.items()):     # cada herramienta trae su propio config y modulos: se limpian
        f = getattr(mod, "__file__", None) or ""
        if m == "config" or m == "modulos" or m.startswith("modulos.") or any(f.startswith(c) for c in propias):
            del sys.modules[m]
    try:
        os.chdir(carpeta)
        sys.path.insert(0, str(carpeta))
        sys.argv = [str(ruta)] + ([archivo] if archivo else [])
        runpy.run_path(str(ruta), run_name="__main__")
    except SystemExit as x:
        if x.code not in (None, 0):
            print(x.code)
    except Exception as x:
        print(f"\n❌ {x}")
    finally:
        os.chdir(cwd)
        sys.argv, sys.path[:] = argv, path


def main():
    while True:
        print("\n" + "═" * 78)
        print("  NÚCLEO · Núcleo Único de Cuentas — Lotes, Estandarización y Operación")
        print("═" * 78)
        tablero()
        for item in MENU:
            if item[1] is None:
                print(f"\n  ▸ {item[0]}" if not item[0].startswith("  ") else f"   {item[0].strip()}")
            else:
                print(f"     {item[0]}. {item[1]}")
        print("\n     X. Salir")
        e = input("\n¿Qué quieres correr? ").strip().upper()
        if e == "X":
            return
        op = next((i for i in MENU if i[1] is not None and i[0] == e), None)
        if not op:
            print("Opción no válida.")
            continue
        _, _, carpeta, script, pide = op
        if carpeta is None:
            print("Esta parte está mapeada pero todavía no se ha desarrollado.")
            input("\n(Enter para volver a NÚCLEO)")
            continue
        archivo = None
        if pide:
            archivo = input("Arrastra aquí el archivo (Excel o correo) y Enter: ").strip().strip('"')
            if not archivo:
                continue
        correr(carpeta, script, archivo)
        input("\n(Enter para volver a NÚCLEO)")


if __name__ == "__main__":
    main()
