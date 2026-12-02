"""Estandariza direcciones.

Formato "catastro" (por defecto, el que predomina en el catastro de Regional A):
    'KR 83 NO 145 21 TO 1 AP 208'   'CL 128 C NO 47 43 AP 202'
    vía KR/CL/AK/AC/DG/TV · 'NO' entre la vía y la placa · letra separada del número ·
    torre 'TO <n>' · apartamento 'AP <n>' · local 'LC <n>' · casa 'CS <n>' · interior 'IN <n>' ·
    sin '#', '-', ',', '.' · siempre UN solo espacio entre palabras.
Formato "corto" (Proveedor TI, como se envió en septiembre): 'KR 67 183 21 T3 AP 101', 'CL 122 45 A 25 T1 AP 101'.
Se elige en config.py (FORMATO_DIRECCION). El cruce con catastro NO depende del formato."""
import re
import unicodedata

VIAS = [(r"AVENIDA\s+CARRERA|AV\.?\s*CRA|AK", "AK"), (r"AVENIDA\s+CALLE|AC", "AC"),
        (r"CARRERA|CRA|KRA|CR|KR", "KR"), (r"CALLE|CLL|CL", "CL"), (r"DIAGONAL|DG", "DG"),
        (r"TRANSVERSAL|TV|TR", "TV")]
UNIDAD = [(r"TORRE|TO|T", "T"), (r"APARTAMENTO|APTO|APT|AP", "AP"), (r"LOCAL|LC|LOC", "LC"),
          (r"CASA|CS|CA", "CS"), (r"OFICINA|OF", "OF"), (r"INTERIOR|INT|IN", "IN"), (r"BLOQUE|BQ", "BQ"),
          (r"MANZANA|MZ", "MZ"), (r"ETAPA|ET", "ET")]


def _base(texto):
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().upper()
    t = t.replace("°", " ").replace("º", " ")
    t = re.sub(r"[#\-,.;:]", " ", t)
    t = re.sub(r"\bN\s?O\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def partes(texto):
    """-> (via_y_placa, [(tipo, valor), ...]) ej. ('KR 55 235 22', [('T','16'), ('AP','604')])"""
    t = _base(texto)
    # separar letra de número pegados en las unidades: TORRE16 -> TORRE 16, AP1008 -> AP 1008, T6 -> T 6
    t = re.sub(r"\b(TORRE|TO|T|APTO|APT|AP|LOCAL|LC|LOC|CASA|CS|OF|INT|IN|BQ|MZ)(\d)", r"\1 \2", t)
    tokens = t.split()
    if not tokens:
        return "", []
    for pat, std in VIAS:
        if re.fullmatch(pat, tokens[0]):
            tokens[0] = std
            break
    base, unidades, i = [], [], 0
    def tipo(tk):
        for pat, std in UNIDAD:
            if re.fullmatch(pat, tk):
                return std
        return None
    while i < len(tokens):
        if i > 0 and tipo(tokens[i]) and i + 1 < len(tokens) and re.match(r"[A-Z]?\d", tokens[i + 1]):
            break
        base.append(tokens[i]); i += 1
    while i < len(tokens):
        tp = tipo(tokens[i])
        if tp and i + 1 < len(tokens) and tipo(tokens[i + 1]) and i + 2 < len(tokens):
            i += 1                                           # 'AP LC 1' (Desarrollo) -> vale el último: LC 1
            continue
        if tp and i + 1 < len(tokens):
            unidades.append((tp, tokens[i + 1])); i += 2
        else:
            if unidades and unidades[-1][0] == "T" and re.fullmatch(r"\d+[A-Z]?", tokens[i]) \
                    and not any(x[0] in ("AP", "LC", "CS", "OF") for x in unidades):
                unidades.append(("AP", tokens[i]))           # 'TO 1 306' -> torre 1, apto 306
            elif unidades:
                unidades[-1] = (unidades[-1][0], unidades[-1][1] + tokens[i])
            i += 1
    b = " ".join(base)
    b = re.sub(r"\b(\d+)([A-Z])\b", r"\1 \2", b)                # '54D 200' -> '54 D 200'
    return b, unidades


def _con_no(b):
    """'KR 83 145 21' -> 'KR 83 NO 145 21'; 'CL 128 C 47 43' -> 'CL 128 C NO 47 43'."""
    tk = b.split()
    if len(tk) < 3 or not tk[1][:1].isdigit():
        return b
    i = 2
    while i < len(tk) and not tk[i][:1].isdigit():   # letras / BIS / SUR / ESTE de la vía
        i += 1
    if i >= len(tk) - 1:                             # no hay placa después: no se pone NO
        return b
    return " ".join(tk[:i] + ["NO"] + tk[i:])


def estandarizar(texto, correspondencia=None, formato="catastro"):
    """Dirección estandarizada. Si la del predio no trae torre/apto y la de correspondencia sí (misma placa),
    toma las unidades de la de correspondencia."""
    b, u = partes(texto)
    if correspondencia and not any(t in ("AP", "LC", "CS", "OF") for t, _ in u):
        b2, u2 = partes(correspondencia)
        if re.sub(r"\W", "", b2) == re.sub(r"\W", "", b) and u2:
            u = u2
    if formato == "corto":
        txt = b                     # letra SEPARADA del número, como en septiembre: 'CL 122 45 A 25', 'KR 54 D 200 54'
        for t, v in u:
            txt += f" T{v}" if t == "T" else f" {t} {v}"
    else:
        txt = _con_no(b)
        for t, v in u:
            txt += f" {'TO' if t == 'T' else t} {v}"
    return re.sub(r"\s+", " ", txt).strip()


def llave(texto):
    """Para comparar con catastro: vía compacta + torre + unidad (sin importar el formato)."""
    b, u = partes(texto)
    clave = re.sub(r"[^A-Z0-9]", "", b)
    clave = re.sub(r"^AC", "CL", clave); clave = re.sub(r"^AK", "KR", clave)
    d = dict(u)
    torre = d.get("T") or d.get("IN") or d.get("BQ") or ""
    tipo = next((t for t in ("AP", "LC", "CS", "OF") if d.get(t)), "")
    unidad = (tipo + d[tipo].lstrip("0")) if tipo else ""
    return clave, torre.lstrip("0"), unidad
