"""Plantilla ESTÁNDAR de solicitud de actualización de cuentas en SISCOM.

Zona estándar (la lee la herramienta, por NOMBRE de columna):
  CUENTA | DIRECCIÓN ACTUAL | DIRECCIÓN NUEVA | ESTADO CUENTA | ESTADO COBRO | CLASE USO | ESTRATO | UR | UNR |
  PUERTA A PUERTA | OTRO CAMPO 1 | NUEVO VALOR 1 | OTRO CAMPO 2 | NUEVO VALOR 2 | OBSERVACIÓN
Luego una columna separadora (▌) y la ZONA LIBRE: columnas que el solicitante agrega para su propio control
(origen de la visita, responsable, fotos...). La herramienta NO lee nada a la derecha del separador.
"""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ESTANDAR = [
    # (título, ancho, ayuda)
    ("CUENTA", 21, "OBLIGATORIA (o la dirección actual si es cuenta nueva y no tiene número)"),
    ("DIRECCIÓN ACTUAL", 30, "Solo si NO hay número de cuenta: dirección como está hoy"),
    ("DIRECCIÓN NUEVA", 30, "Solo si cambia la dirección. Ej: KR 135 NO 172 12 MZ 13 CA 12"),
    ("ESTADO CUENTA", 10, "S / N"),
    ("ESTADO COBRO", 10, "S / N"),
    ("CLASE USO", 26, "Escoja de la lista"),
    ("ESTRATO", 9, "1 a 6"),
    ("UR", 7, "Total de unidades residenciales que debe quedar"),
    ("UNR", 7, "Total de unidades NO residenciales que debe quedar"),
    ("PUERTA A PUERTA", 11, "S / N"),
    ("OTRO CAMPO 1", 22, "Si cambia otro dato: escójalo de la lista"),
    ("NUEVO VALOR 1", 16, "Valor nuevo de ese campo"),
    ("OTRO CAMPO 2", 22, "Segundo dato distinto (opcional)"),
    ("NUEVO VALOR 2", 16, "Valor nuevo"),
    ("OBSERVACIÓN", 34, "Aclaraciones para quien carga (no se carga a SISCOM)"),
]
SEPARADOR = "▌"
LIBRES = ["(columna libre)", "(columna libre)", "(columna libre)"]

# "OTRO CAMPO": título que ve el usuario -> campo del plano de SISCOM (modulos.siscom.COLS)
OTROS_CAMPOS = {
    "NOMBRE SUSCRIPTOR": "NOMBRE", "TELÉFONO FIJO": "TEL", "CELULAR": "CEL", "TIPO AFORO": "TIPO AFORO",
    "VOLUMEN": "VOLUMEN", "DENSIDAD": "DENSIDAD", "UR DESOCUPADAS": "UR DESOC", "UNR DESOCUPADAS": "UNR DESOC",
    "PERIODOS DESOCUPADO": "PERIODOS DESOC", "USO ESPECIAL": "USO ESPECIAL", "TIPO POBLACIÓN": "TIPO POBLACION",
    "TIPO TARIFA": "TIPO TARIFA", "CARACTERÍSTICA": "CARACTERISTICA", "CICLO": "CICLO",
    "TIPO FACTURACIÓN": "TIPO FACTURACION", "LOCALIDAD": "LOCALIDADES", "NRO PREDIAL": "PREDIAL",
}
MOTIVOS = ["Facturas devueltas (dirección)", "Activación de cuentas (estado y cobro)",
           "Censo (unidades y clase de uso)", "Puerta a puerta", "Inactivación de cuentas (duplicados)", "Otro"]

FILA_TITULOS = 8
FILA_AYUDA = 9
PRIMERA_FILA = 10
FILAS_FORMATO = 500

OSCURO = PatternFill("solid", start_color="1F3864")
AZUL = PatternFill("solid", start_color="2F5597")
CELESTE = PatternFill("solid", start_color="DDEBF7")
GRIS = PatternFill("solid", start_color="EDEDED")
AMARILLO = PatternFill("solid", start_color="FFF2CC")
BLANCO = Font(name="Arial", bold=True, color="FFFFFF", size=10)
NEGRITA = Font(name="Arial", bold=True, size=10)
NORMAL = Font(name="Arial", size=10)
AYUDA = Font(name="Arial", italic=True, size=8, color="595959")
FINO = Side(style="thin", color="BFBFBF")
BORDE = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)


def clases_para_lista(clases):
    """{"12": "Residencial Estrato 2", ...} (homologación) -> [("012", "Residencial Estrato 2"), ...]"""
    return [("0" + k, v) for k, v in sorted(clases.items(), key=lambda kv: int(kv[0]))]


def crear(ruta, clases):
    """clases = [(codigo, descripcion)] de la homologación (para la lista de CLASE USO)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Solicitud"
    n = len(ESTANDAR)
    col_sep = n + 1
    ultima = col_sep + len(LIBRES)

    # --- encabezado ---
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    ws["A1"] = "SOLICITUD DE ACTUALIZACIÓN DE CUENTAS — SISCOM"
    ws["A1"].font = Font(name="Arial", bold=True, size=14, color="1F3864")
    for fila, etiqueta in ((2, "Solicitado por:"), (3, "Área / proceso:"), (4, "Fecha de la solicitud:"),
                           (5, "Motivo:")):
        ws.cell(fila, 1, etiqueta).font = NEGRITA
        ws.merge_cells(start_row=fila, start_column=2, end_row=fila, end_column=4)
        c = ws.cell(fila, 2)
        c.fill, c.border = AMARILLO, BORDE
        for j in range(2, 5):
            ws.cell(fila, j).border = BORDE
    ws["B4"].number_format = "dd/mm/yyyy"
    ws.merge_cells(start_row=6, start_column=1, end_row=6, end_column=n)
    ws["A6"] = ("Una fila por cuenta. Llene SOLO las columnas de lo que cambia: lo que quede vacío NO se modifica "
                "en SISCOM. No cambie los títulos de la zona azul. A la derecha de ▌ puede agregar las columnas "
                "que quiera para su control.")
    ws["A6"].font = Font(name="Arial", italic=True, size=9, color="C00000")
    ws["A6"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[6].height = 28

    # --- zonas ---
    ws.merge_cells(start_row=7, start_column=1, end_row=7, end_column=n)
    ws["A7"] = "ZONA ESTÁNDAR — la lee la herramienta"
    ws["A7"].font, ws["A7"].fill = BLANCO, OSCURO
    ws["A7"].alignment = Alignment(horizontal="center")
    ws.merge_cells(start_row=7, start_column=col_sep + 1, end_row=7, end_column=ultima)
    z = ws.cell(7, col_sep + 1, "ZONA LIBRE — para su control (no se carga)")
    z.font, z.fill = NEGRITA, GRIS
    z.alignment = Alignment(horizontal="center")

    # --- títulos y ayuda ---
    for j, (titulo, ancho, ayuda) in enumerate(ESTANDAR, 1):
        c = ws.cell(FILA_TITULOS, j, titulo)
        c.font, c.fill, c.border = BLANCO, AZUL, BORDE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        a = ws.cell(FILA_AYUDA, j, ayuda)
        a.font, a.fill, a.border = AYUDA, CELESTE, BORDE
        a.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(j)].width = ancho
    ws.cell(FILA_TITULOS, 1).fill = PatternFill("solid", start_color="C00000")     # CUENTA en rojo: obligatoria
    for fila in (7, FILA_TITULOS, FILA_AYUDA):
        ws.cell(fila, col_sep, SEPARADOR if fila == FILA_TITULOS else None).fill = OSCURO
    ws.cell(FILA_TITULOS, col_sep).font = BLANCO
    ws.column_dimensions[get_column_letter(col_sep)].width = 2.5
    for k, t in enumerate(LIBRES, col_sep + 1):
        c = ws.cell(FILA_TITULOS, k, t)
        c.font, c.fill, c.border = Font(name="Arial", italic=True, size=9, color="595959"), GRIS, BORDE
        c.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(k)].width = 18
    ws.row_dimensions[FILA_TITULOS].height = 30
    ws.row_dimensions[FILA_AYUDA].height = 36

    # --- filas de datos con formato ---
    fin = PRIMERA_FILA + FILAS_FORMATO - 1
    for r in range(PRIMERA_FILA, fin + 1):
        for j in range(1, n + 1):
            c = ws.cell(r, j)
            c.border, c.font = BORDE, NORMAL
            c.number_format = "@"                          # texto: no se pierden ceros (012) ni se dañan fechas
        ws.cell(r, col_sep).fill = OSCURO
    ws.freeze_panes = ws.cell(PRIMERA_FILA, 2)

    # --- listas desplegables (hoja oculta) ---
    li = wb.create_sheet("Listas")
    listas = {"SN": ["S", "N"], "CLASE": [f"{c} - {d}" for c, d in clases] or ["012 - Residencial Estrato 2"],
              "ESTRATO": ["1", "2", "3", "4", "5", "6"], "OTRO": list(OTROS_CAMPOS), "MOTIVO": MOTIVOS}
    rangos = {}
    for k, (nombre, valores) in enumerate(listas.items(), 1):
        li.cell(1, k, nombre)
        for i, v in enumerate(valores, 2):
            li.cell(i, k, v)
        L = get_column_letter(k)
        rangos[nombre] = f"Listas!${L}$2:${L}${len(valores) + 1}"
    li.sheet_state = "hidden"

    def lista(nombre, rango_celdas, titulo):
        dv = DataValidation(type="list", formula1=rangos[nombre], allow_blank=True, showErrorMessage=True,
                            errorTitle=titulo, error="Escoja un valor de la lista.")
        ws.add_data_validation(dv)
        dv.add(rango_celdas)
    col = {t: get_column_letter(j) for j, (t, _, _) in enumerate(ESTANDAR, 1)}
    for t in ("ESTADO CUENTA", "ESTADO COBRO", "PUERTA A PUERTA"):
        lista("SN", f"{col[t]}{PRIMERA_FILA}:{col[t]}{fin}", t)
    lista("CLASE", f"{col['CLASE USO']}{PRIMERA_FILA}:{col['CLASE USO']}{fin}", "CLASE USO")
    lista("ESTRATO", f"{col['ESTRATO']}{PRIMERA_FILA}:{col['ESTRATO']}{fin}", "ESTRATO")
    for t in ("OTRO CAMPO 1", "OTRO CAMPO 2"):
        lista("OTRO", f"{col[t]}{PRIMERA_FILA}:{col[t]}{fin}", t)
    lista("MOTIVO", "B5", "Motivo")

    # --- instrucciones ---
    ins = wb.create_sheet("Instrucciones", 0)
    textos = [
        ("CÓMO DILIGENCIAR LA SOLICITUD DE ACTUALIZACIÓN (SISCOM)", "titulo"),
        ("", ""),
        ("1. Llene arriba: quién solicita, área, fecha y motivo.", ""),
        ("2. Una fila por cuenta. La CUENTA es obligatoria. Si es una cuenta nueva sin número, escriba la "
         "DIRECCIÓN ACTUAL y nosotros ubicamos la cuenta.", ""),
        ("3. Llene SOLO la columna de lo que cambia. Una celda vacía significa \"no se modifica\".", ""),
        ("4. Si cambia un dato que no tiene columna propia, use OTRO CAMPO (escoja de la lista) y NUEVO VALOR.", ""),
        ("5. No cambie los títulos ni el orden de la zona azul. A la derecha de la columna ▌ puede agregar todas "
         "las columnas que necesite para su control: no se leen ni se cargan.", ""),
        ("", ""),
        ("EJEMPLOS", "titulo"),
        ("Facturas devueltas:      CUENTA + DIRECCIÓN NUEVA", ""),
        ("Activar cuentas nuevas:  CUENTA (o DIRECCIÓN ACTUAL) + ESTADO CUENTA = S + ESTADO COBRO = S", ""),
        ("Censo:                   CUENTA + UR + UNR (+ CLASE USO si cambia)", ""),
        ("Puerta a puerta:         CUENTA + PUERTA A PUERTA = S", ""),
        ("Inactivar (duplicada):   CUENTA + ESTADO CUENTA = N + ESTADO COBRO = N (en OBSERVACIÓN: la cuenta que queda)", ""),
        ("Cambio de estrato:       CUENTA + ESTRATO (+ CLASE USO residencial del mismo estrato)", ""),
        ("Otro dato (ej. celular): CUENTA + OTRO CAMPO 1 = CELULAR + NUEVO VALOR 1 = 3001234567", ""),
        ("", ""),
        ("Si todas las cuentas llevan el MISMO cambio (ej. 60 cuentas a puerta a puerta), basta con la columna "
         "CUENTA y el cambio en cada fila; también pueden enviar solo la lista de cuentas indicando en el correo "
         "qué cambia.", ""),
    ]
    for i, (t, tipo) in enumerate(textos, 1):
        c = ins.cell(i, 1, t)
        c.font = Font(name="Arial", bold=True, size=13, color="1F3864") if tipo == "titulo" else NORMAL
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ins.column_dimensions["A"].width = 120
    wb.active = 1
    wb.save(ruta)


def escribir_solicitud(destino, clases, solicitante, area, motivo, filas):
    """Crea la plantilla estándar YA DILIGENCIADA. filas = [{"CUENTA": ..., "UR": ..., ...}] con títulos estándar."""
    from datetime import date
    import openpyxl
    crear(destino, clases)
    wb = openpyxl.load_workbook(destino)
    ws = wb["Solicitud"]
    ws["B2"], ws["B3"], ws["B4"], ws["B5"] = solicitante, area, date.today(), motivo
    col = {ws.cell(FILA_TITULOS, j).value: j for j in range(1, ws.max_column + 1)}
    for i, fila in enumerate(filas):
        for campo, valor in fila.items():
            if valor not in (None, ""):
                ws.cell(PRIMERA_FILA + i, col[campo], valor)
    wb.save(destino)
    return destino
