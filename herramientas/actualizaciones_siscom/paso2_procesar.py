"""PASO 2 — Procesar la respuesta de SISCOM y dejar el archivo LISTO para cargar.

1. Escoges la solicitud y el NoveActMasivasActivas_*.txt que devolvió SISCOM.
2. Lee el txt DIRECTO (sin Excel: no se pierden ceros, fechas, decimales ni la Ñ).
3. Busca cada cuenta de la solicitud por su número y le aplica SOLO lo pedido + las reglas de SISCOM.
4. Te pregunta: quién solicita, y si todo el lote va en Estado cuenta/cobro S/S.
5. Deja:
   - act_excel\\act_dd_mm_aaaa.xlsx  -> control: Cargue (con títulos), Cambios (antes/después), Revisar,
                                       Pendientes y Original SISCOM.
   - act_csv\\act_dd_mm_aaaa.csv     -> LISTO para SISCOM (| sin títulos, UTF-8). Ya no hay que editarlo.
   - act_pendientes\\act_dd_mm_aaaa_pendientes.csv -> las bloqueadas (ciclo / no residencial sin UNR),
                                       en el mismo formato, para cargarlas cuando se pueda.
6. Al final te pregunta qué ciclos rechazó SISCOM: saca esas cuentas del csv y las deja en act_pendientes
   (seguimiento en act_pendientes\\control_pendientes.xlsx; se recargan con la opción 3).
Nunca pisa archivos: si ya existe, crea _2, _3...
"""
import sys
from collections import Counter
from datetime import date

import config
from modulos import catastro_plano, envios, excel_util, homologacion, multiusuario, pendientes as pend_mod, reglas, siscom, solicitud
from modulos.siscom import COLS, TITULOS


def main():
    print("=" * 70)
    print(" PASO 2 - Procesar respuesta de SISCOM")
    print("=" * 70)
    for c in (config.CARPETA_EXCEL, config.CARPETA_CSV, config.CARPETA_PENDIENTES, config.CARPETA_SISCOM):
        c.mkdir(parents=True, exist_ok=True)
    ruta_sol = excel_util.elegir(config.CARPETA_SOLICITUDES, "*.xls*", "solicitudes")
    ruta_txt = excel_util.elegir(config.CARPETA_SISCOM, "*.txt", "respuestas de SISCOM")

    solicitante_excel, datos, avisos = solicitud.leer(ruta_sol, catastro_plano.buscador(config.CARPETA_CATASTRO, config.CARPETA_SISCOM))
    filas_siscom, errores = siscom.leer_txt(ruta_txt)
    for a in avisos + errores:
        print(f"  ⚠ {a}")
    datos, multis, _, aviso = multiusuario.separar(ruta_sol, datos, config.CARPETA_CATASTRO)   # no se cargan aquí
    if aviso:
        print(f"  ⚠ {aviso}")
    if multis:
        print(f"  👥 {len(multis)} multiusuario fuera del cargue (están en cuentas_notes\\multiusuario)")
    por_cuenta = {}
    for f in filas_siscom:
        por_cuenta.setdefault(f["CUENTA"], []).append(f)
    clases, localidades = homologacion.leer(config.HOMOLOGACION)

    # --- preguntas ---
    solicitante = excel_util.preguntar("\n¿Quién solicita la actualización?", solicitante_excel or config.SOLICITANTE)
    campos = Counter(QC for d in datos.values() for c in d["pedido"] for QC in [reglas.QUE_CAMBIA.get(c, c.lower())])
    sugerido = " y ".join(dict.fromkeys(c for c, _ in campos.most_common())) or "datos"
    que_cambia = excel_util.preguntar("¿Qué se actualiza? (va en la observación)", sugerido)
    forzar_ss = excel_util.preguntar("¿Dejar TODO el lote en Estado cuenta/cobro S/S? (s/n)", "n").lower().startswith("s")
    visitas = [d["fecha_visita"] for d in datos.values() if d["fecha_visita"]]
    fecha_aforo, motivo = reglas.fecha_para_aforo(filas_siscom, max(visitas) if visitas else None, date.today())
    print(f"Fecha para aforos sin fecha: {reglas.fecha_siscom(fecha_aforo)} ({motivo})")

    ctx = {"solicitante": solicitante, "que_cambia": que_cambia, "forzar_ss": forzar_ss,
           "fecha_aforo": fecha_aforo, "motivo_fecha": motivo, "clases": clases, "localidades": localidades,
           "ciclos_bloqueados": set(config.CICLOS_BLOQUEADOS)}

    cargue, pendientes, log, revisar = [], [], [], []
    for cuenta, d in datos.items():
        encontradas = por_cuenta.get(cuenta, [])
        if len(encontradas) != 1:
            revisar.append([cuenta, "NO SE CARGA: " + ("no viene en el txt de SISCOM" if not encontradas
                                                        else "viene repetida en el txt de SISCOM")])
            continue
        if d["fecha_visita"]:
            ctx_c = dict(ctx, fecha_aforo=d["fecha_visita"], motivo_fecha="fecha de la visita")
        else:
            ctx_c = ctx
        fila, cambios, rev, pendiente = reglas.depurar(encontradas[0], d["pedido"], ctx_c)
        log += [[cuenta, c, a, n, r] for c, a, n, r in cambios]
        revisar += [[cuenta, r] for r in rev]
        if d["nota"]:
            revisar.append([cuenta, f"Nota de la solicitud: {d['nota']}"])
        (pendientes if pendiente else cargue).append((fila, pendiente))
    # direcciones nuevas: ¿ya existen en el catastro en OTRA cuenta? (evita dos cuentas con la misma dirección)
    con_dir = [(f["CUENTA"], f["DIR PREDIO"]) for f, _ in cargue + pendientes
               if "DIR PREDIO" in datos.get(f["CUENTA"], {}).get("pedido", {})]
    if con_dir:
        cat, _ = catastro_plano.cargar(config.CARPETA_CATASTRO)
        if cat is None:
            print(f"  (sin plano del catastro en {config.CARPETA_CATASTRO}: no se revisa si la dirección ya existe)")
        else:
            idx_envio = None
            for cuenta, nueva in con_dir:
                # 1) referencia principal: dirección del PREDIO en el catastro
                otras = [c for c in cat.cuentas_con_direccion(nueva) if c.lstrip("0") != cuenta.lstrip("0")]
                if otras:
                    revisar.append([cuenta, f"La dirección nueva {nueva} ya la tiene en el catastro la(s) cuenta(s) "
                                            f"{', '.join(otras[:5])}"])
                    continue
                # 2) segunda alternativa: dirección de ENVÍO de otras cuentas (respuestas de SISCOM guardadas)
                if idx_envio is None:
                    idx_envio = envios.indice(config.CARPETA_SISCOM)
                otras = [c for c in envios.buscar(idx_envio, nueva) if c.lstrip("0") != cuenta.lstrip("0")]
                if otras:
                    revisar.append([cuenta, f"La dirección nueva {nueva} es la dirección de ENVÍO de la(s) cuenta(s) "
                                            f"{', '.join(otras[:5])}"])
    sobran = sorted(set(por_cuenta) - set(datos))
    if sobran:
        revisar.append(["-", f"{len(sobran)} cuentas vienen en SISCOM pero no en la solicitud (no se cargan): "
                             f"{', '.join(sobran[:10])}"])
    predios = Counter(f["DIR PREDIO"] for f, _ in cargue + pendientes if "DIR PREDIO" in datos.get(f["CUENTA"], {}).get("pedido", {}))
    for f, _ in cargue + pendientes:
        if predios.get(f["DIR PREDIO"], 0) > 1:
            revisar.append([f["CUENTA"], f"Misma dirección nueva que otra cuenta del lote: {f['DIR PREDIO']}"])

    # --- archivos ---
    nombre = f"act_{date.today():%d_%m_%Y}"
    ruta_csv = siscom.ruta_libre(config.CARPETA_CSV / f"{nombre}.csv")
    nombre = ruta_csv.stem                     # si quedó act_..._2, todo usa el mismo nombre
    if cargue:
        siscom.escribir_cargue([f for f, _ in cargue], ruta_csv)
    ruta_pend = None
    if pendientes:
        ruta_pend = siscom.ruta_libre(config.CARPETA_PENDIENTES / f"{nombre}_pendientes.csv")
        siscom.escribir_cargue([f for f, _ in pendientes], ruta_pend)
        pend_mod.registrar(config.CARPETA_PENDIENTES, pendientes, ruta_csv.name, ruta_pend.name)
    ruta_xlsx = siscom.ruta_libre(config.CARPETA_EXCEL / f"{nombre}.xlsx")
    excel_util.libro_control({
        "Cargue": (TITULOS, [[f[c] for c in COLS] for f, _ in cargue]),
        "Cambios": (["CUENTA", "Campo", "Antes (SISCOM)", "Después", "Regla"], log),
        "Revisar": (["CUENTA", "Qué revisar"], revisar),
        "Pendientes": (["Motivo"] + TITULOS, [[m] + [f[c] for c in COLS] for f, m in pendientes]),
        "Original SISCOM": (TITULOS, [[f[c] for c in COLS] for f in filas_siscom]),
        "Datos del lote": (["Dato", "Valor"], [["Solicitud", ruta_sol.name], ["Respuesta SISCOM", ruta_txt.name],
                                               ["Multiusuario (fuera del cargue)", str(len(multis))],
                                               ["Solicitante", solicitante], ["Qué se actualiza", que_cambia],
                                               ["S/S forzado", "Sí" if forzar_ss else "No"],
                                               ["Fecha aforo usada", f"{reglas.fecha_siscom(fecha_aforo)} ({motivo})"],
                                               ["Ciclos bloqueados", ", ".join(config.CICLOS_BLOQUEADOS)]]),
    }, ruta_xlsx)

    print(f"\nCuentas en la solicitud: {len(datos)}  |  para cargar: {len(cargue)}  |  pendientes: {len(pendientes)}"
          f"  |  cambios: {len(log)}  |  para revisar: {len(revisar)}")
    for regla, n in Counter(r for *_, r in log).most_common():
        print(f"   {n:4}  {regla}")
    envio_igual = sum(1 for _, r in revisar if r.startswith("Envío distinto del predio"))
    for c, r in revisar:
        if not r.startswith("Envío distinto del predio"):
            print(f"  🟡 {c}: {r}")
    if envio_igual:
        print(f"  📬 {envio_igual} cuentas con envío distinto del predio: el envío se deja igual "
              f"(lista en la hoja Revisar)")
    print(f"\n📄 Control:     {ruta_xlsx}")
    if cargue:
        print(f"✅ Para cargar: {ruta_csv}")
    if ruta_pend:
        print(f"⏸  Pendientes:  {ruta_pend}")
        for m, n in Counter(m for _, m in pendientes).items():
            print(f"      {n} por: {m}")
    print("\nRevisa la hoja 'Revisar' antes de cargar. Si SISCOM rechaza algo, guarda el mensaje para volverlo regla.")
    if cargue:
        pend_mod.preguntar_y_sacar(ruta_csv, config.CARPETA_PENDIENTES)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ {e}")
        sys.exit(1)
