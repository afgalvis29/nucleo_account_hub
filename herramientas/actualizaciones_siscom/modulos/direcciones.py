"""Direcciones con el estándar del catastro (estándar de direcciones de oct-2026).

Formato del catastro de la Empresa (así está el 94 % de sus direcciones):
    KR 50 NO 104 B  68 AP 101
    └┬┘└┬┘ └┬┘ └┬┘└┬┘ └─┬──┘
   vía  número  NO  generadora  placa (DOS espacios antes)  complementos
- Tipo de vía y complementos van abreviados (Calle → CL, Apartamento → AP, Torre → TO...).
- Letras separadas del número (58B → 58 B), BIS y cuadrante (SUR, ESTE) donde van.
- Para CRUZAR direcciones se usa `clave()`: quita espacios de más, el NO, guiones y ceros a la izquierda,
  así "KR 53B NO 104 B   15" y "KR 53 B 104 B 15" quedan iguales.
"""
import re

# --- Tablas del estándar (hoja "Estándar") ---------------------------------------
VIAS = {"AUTOPISTA": "AU", "AVENIDA CALLE": "AC", "AVENIDA CARRERA": "AK", "AVENIDA": "AV", "BULEVAR": "BL",
        "CALLE": "CL", "CARRERA": "KR", "CARRETERA": "CT", "CIRCULAR": "CQ", "CIRCUNVALAR": "CV",
        "CUENTAS CORRIDAS": "CC", "DIAGONAL": "DG", "PASAJE": "PJ", "PASEO": "PS", "PEATONAL": "PT",
        "TRANSVERSAL": "TV", "TRONCAL": "TC", "VARIANTE": "VT", "VIA": "VI",
        # formas comunes que no son estándar
        "CRA": "KR", "KRA": "KR", "CR": "KR", "CRR": "KR", "CLL": "CL", "CALL": "CL", "AVDA": "AV", "DIAG": "DG",
        "TRANSV": "TV", "TR": "TV", "AVENIDA CRA": "AK", "AV CALLE": "AC", "AV CARRERA": "AK", "AV CRA": "AK"}
CUADRANTES = {"ESTE", "OESTE", "NORTE", "SUR"}
COMPLEMENTOS = {
    "ADMINISTRACION": "AD", "AGRUPACION": "AG", "ALTILLO": "AL", "APARTAMENTO": "AP", "BARRIO": "BR",
    "BLOQUE": "BQ", "BODEGA": "BG", "CASA": "CA", "CELULA": "CU", "CENTRO COMERCIAL": "CE", "CIUDADELA": "CD",
    "CONJUNTO RESIDENCIAL": "CO", "CONSULTORIO": "CN", "DEPOSITO SOTANO": "DS", "DEPOSITO": "DP",
    "EDIFICIO": "ED", "ENTRADA": "EN", "ESQUINA": "EQ", "ESTACION": "ES", "ETAPA": "ET", "EXTERIOR": "EX",
    "FINCA": "FI", "GARAJE SOTANO": "GS", "GARAJE": "GA", "INTERIOR": "IN", "KILOMETRO": "KM",
    "LOCAL MEZZANINE": "LM", "LOCAL": "LC", "LOTE": "LT", "MANZANA": "MZ", "MEZZANINE": "MN", "MODULO": "MD",
    "OFICINA": "OF", "PARQUEADERO": "PA", "PARQUE": "PQ", "PENT HOUSE": "PH", "PENTHOUSE": "PH", "PISO": "PI",
    "PLANTA": "PL", "PORTERIA": "PR", "PREDIO": "PD", "PUESTO": "PU", "ROUND POINT": "RP", "SECTOR": "SC",
    "SEMISOTANO": "SS", "SOTANO": "SO", "SUITE": "ST", "SUPERMANZANA": "SM", "TERRAZA": "TZ", "TORRE": "TO",
    "UNIDAD RESIDENCIAL": "UL", "UNIDAD": "UN", "URBANIZACION": "UR", "ZONA": "ZN",
    # formas comunes
    "APTO": "AP", "APT": "AP", "APART": "AP", "TORR": "TO", "INT": "IN", "BLQ": "BQ", "MANZ": "MZ", "OFIC": "OF",
}
# El estándar dice Casa = CS, pero el catastro de la Empresa usa CA e IN. Para el cargue se
# deja CA (como el catastro); para CRUZAR, CS, CA e IN de casa se tratan como lo mismo (ver cruce_direcciones).


def _sin_tildes(t):
    import unicodedata
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


_MULTI = [(re.compile(rf"\b{largo}\b"), corto) for largo, corto in
          sorted({**VIAS, **COMPLEMENTOS}.items(), key=lambda kv: -len(kv[0])) if " " in largo]
_SIMPLE = {**COMPLEMENTOS, **VIAS}


def tokens(texto, cruce=False):
    """Parte la dirección en piezas ya abreviadas: 'Carrera 58B # 147-36 Apto 101' ->
    ['KR', '58', 'B', '147', '36', 'AP', '101'] (sin el NO)."""
    t = " " + _sin_tildes(texto or "").upper() + " "
    if any(c.isalpha() and c.islower() for c in texto or "") or len(t) > 0:
        for patron, corto in _MULTI:                       # nombres de varias palabras primero
            if patron.pattern[2:5] in t:
                t = patron.sub(corto, t)
    t = re.sub(r"\bN[O°º]?\s*\.\s*(?=\d)", " ", t)            # "N. 172", "No. 172"
    t = re.sub(r"[#\-\.,;:]", " ", t)
    t = re.sub(r"\bN[O°º]\b", " ", t)                      # "NO" / "N°" no aportan
    t = re.sub(r"(\d\s+(?:[A-Z]\s+)?(?:BIS\s+)?)N\s+(?=\d)", r"\1", t)   # "CL 20 N 95" -> N = número
    t = re.sub(r"(\d)([A-Z])", r"\1 \2", t)                # 58B -> 58 B
    t = re.sub(r"\b([A-Z]{2,})(\d)", r"\1 \2", t)          # TO2 -> TO 2
    out = []
    for x in t.split():
        x = _SIMPLE.get(x, x)
        if cruce and x.isdigit():
            x = str(int(x))                                # 05 -> 5 (solo para cruzar)
        out.append(x)
    return out


def _posiciones(toks):
    nums = [i for i, x in enumerate(toks) if x.isdigit()]
    return nums if len(nums) >= 3 else None


def formato_catastro(texto):
    """'Carrera 50 # 104B-68 Apto 101' -> 'KR 50 NO 104 B  68 AP 101' (NO y dos espacios antes de la placa)."""
    toks = tokens(texto)
    pos = _posiciones(toks)
    if not pos:
        return " ".join(toks)
    g, p = pos[1], pos[2]
    fin = p + 1
    while fin < len(toks) and toks[fin] in CUADRANTES:     # "68 SUR" va pegado a la placa
        fin += 1
    return " ".join(toks[:g]) + " NO " + " ".join(toks[g:p]) + "  " + " ".join(toks[p:])


def clave(texto):
    """Dirección completa para cruzar (sin NO ni espacios de más)."""
    return " ".join(tokens(texto, cruce=True))


def principal(texto):
    """Solo vía + número + generadora + placa (sin AP/TO/PI...): para saber si el PREDIO existe."""
    toks = tokens(texto, cruce=True)
    pos = _posiciones(toks)
    if not pos:
        return " ".join(toks)
    fin = pos[2] + 1
    while fin < len(toks) and toks[fin] in CUADRANTES:
        fin += 1
    return " ".join(toks[:fin])


def complemento(texto, cruce=True):
    toks = tokens(texto, cruce)
    pos = _posiciones(toks)
    if not pos:
        return ""
    fin = pos[2] + 1
    while fin < len(toks) and toks[fin] in CUADRANTES:
        fin += 1
    return " ".join(toks[fin:])


def partes(texto):
    """Las tres de una vez (más rápido para el catastro completo): (clave, principal, complemento)."""
    toks = tokens(texto, cruce=True)
    pos = _posiciones(toks)
    if not pos:
        return " ".join(toks), " ".join(toks), ""
    fin = pos[2] + 1
    while fin < len(toks) and toks[fin] in CUADRANTES:
        fin += 1
    return " ".join(toks), " ".join(toks[:fin]), " ".join(toks[fin:])


def clave_suelta(texto_principal):
    """Solo tipo de vía y números: 'CL 148 109 B 34' -> 'CL 148 109 34' (encuentra diferencias de letra/BIS)."""
    t = texto_principal.split()
    return " ".join([t[0]] + [x for x in t[1:] if x.isdigit()]) if t else ""


def normalizar(texto):
    """Para el cargue en SISCOM: formato del catastro."""
    return formato_catastro(texto)


def avisos(nueva, anterior=""):
    """Cosas raras para que una persona las mire (no se cambian solas)."""
    out = []
    toks = tokens(nueva)
    if not _posiciones(toks):
        out.append(f"no tiene vía, generadora y placa ({nueva})")
    if toks and toks[0] not in set(VIAS.values()):
        out.append(f"no empieza por un tipo de vía del estándar ({nueva})")
    comp = lambda d: set(re.findall(r"\b(?:CA|CS|AP|LC|MZ|TO|IN|BQ|OF)\s+\w+", complemento(d)))
    perdidos = comp(anterior) - comp(nueva)
    if anterior and perdidos:
        out.append(f"la dirección nueva pierde {', '.join(sorted(perdidos))} que tenía la anterior ({anterior})")
    return out


# --- Dirección de envío (regla del 11-11-2026) ---------------------------------------------------------
def _clave_envio(texto):
    """Clave para comparar predio y envío: la de cruce, con casa CS = CA y torre T = TO."""
    out = []
    for x in tokens(texto, cruce=True):
        out.append({"CS": "CA", "T": "TO"}.get(x, x))
    return out


def misma_direccion(a, b):
    """True si dos direcciones son la misma y solo cambia la forma de escribirla
    ('KR 92 NO 158 - 04' = 'KR 92 NO 158  04'; 'CL 1 2 3 CS 4' = 'CL 1 NO 2  3 CA 4')."""
    return _clave_envio(a) == _clave_envio(b)


def _esencia(texto):
    """-> (vía + número + generadora, placa, complementos) o None si no se puede leer.
    'CL 153 NO 73  31 TO 2 AP 703' -> (('CL','153','73'), '31', ['TO','2','AP','703'])"""
    toks = _clave_envio(texto)
    pos = _posiciones(toks)
    if not pos:
        return None
    p = pos[2]
    fin = p + 1
    while fin < len(toks) and toks[fin] in CUADRANTES:
        fin += 1
    return tuple(toks[:p]), " ".join(toks[p:fin]), toks[fin:]


_CODIGOS = set(VIAS.values()) | set(COMPLEMENTOS.values()) | CUADRANTES | {"BIS", "CS"}


def _texto_extra(envio, predio):
    """Palabras del envío que no son parte de una dirección (ej. 'ENTREGAR', 'CONTRALOR'): instrucciones de entrega."""
    ya = set(_clave_envio(predio))
    return [x for x in _clave_envio(envio) if x.isalpha() and len(x) > 1 and x not in _CODIGOS and x not in ya]


def envio_se_iguala(envio_actual, predio_actual):
    """La estandarización es SOLO del predio. ¿Se iguala el envío al predio nuevo? (regla 11-11-2026)
    SÍ (es en esencia la misma dirección):
      - envío vacío o igual al predio escrito distinto;
      - misma vía, número y generadora; solo cambia la placa (ej. 73 31 / 73 35: otra puerta del mismo predio)
        o le falta/sobra un complemento.
    NO (se deja como está):
      - otra vía, número o generadora (ej. predio KR 110 B 136 A 54, envío CL 29 C SUR 41 59);
      - envío que no se puede leer como dirección (ej. 'AV EL DORADO 66 63');
      - envío con instrucciones de entrega ('ENTREGAR EN OF. ADMINISTRACION', 'ENTRADA EMPLEADOS')."""
    if not (envio_actual or "").strip() or misma_direccion(envio_actual, predio_actual):
        return True
    e, p = _esencia(envio_actual), _esencia(predio_actual)
    if e is None or p is None or e[0] != p[0]:
        return False
    return not _texto_extra(envio_actual, predio_actual)
