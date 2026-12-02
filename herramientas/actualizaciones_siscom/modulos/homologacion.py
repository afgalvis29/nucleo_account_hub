"""Lee homologacion_actualizaciones.xlsx: clases de uso válidas y localidades (para validar antes de cargar)."""
import openpyxl


def leer(ruta):
    clases, localidades = {}, {}
    try:
        ws = openpyxl.load_workbook(ruta, read_only=True, data_only=True).active
        filas = list(ws.iter_rows(values_only=True))
    except Exception as e:
        print(f"⚠ No pude leer la homologación ({e}). Se sigue sin validar clases de uso.")
        return clases, localidades
    for i, fila in enumerate(filas):
        if fila and "CLASEUSO" in [str(v).strip().upper() for v in fila if v is not None]:
            enc = [str(v or "").strip().upper() for v in fila]
            c_cu, c_desc = enc.index("CLASEUSO"), enc.index("CLAU_DESCRIPCION")
            c_alc, c_no = enc.index("LOCALIDAD"), enc.index("NO")
            for f in filas[i + 1:]:
                if f[c_cu] not in (None, ""):
                    clases[str(int(f[c_cu]))] = str(f[c_desc]).strip()
                if f[c_no] not in (None, ""):
                    localidades[str(int(f[c_no]))] = str(f[c_alc]).strip()
            break
    return clases, localidades


def es_no_residencial(clase):
    """201-203, 501-503, 801-803, 2021..., 5011... (las residenciales son 11-16 y 71-76)."""
    c = clase.lstrip("0")
    return bool(c) and c[0] in "258"
