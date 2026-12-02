"""Buscar la cuenta contrato de una dirección en el catastro, por niveles (del más seguro al menos seguro).

Por qué no sirve un BUSCARV/BUSCARX directo: el catastro escribe "KR 50 NO 104 B  68 AP 101" (dos espacios
antes de la placa) y las solicitudes llegan como "KR 50 NO 104 B 68 AP 101", "KR 53B NO 104 B   15  TO 1 PI 2
AP 202" o con "UL CS 12". En una prueba real un cruce exacto encontró muy pocas direcciones;
normalizando, 113; y comparando el predio y la unidad por separado, casi 900 quedaron con respuesta.

Niveles:
  1. Exacta (normalizada)                 -> misma dirección completa
  2. Misma unidad, complemento distinto   -> mismo predio y mismo AP/casa/local ("TO 1 PI 3 AP 301" = "AP 301")
  2. Predio en una sola cuenta            -> el catastro tiene el conjunto completo en una cuenta
  4. Probable (letra/BIS distinta)        -> igual al 2 pero la vía o generadora difiere en una letra/BIS
  -. Varias posibles                      -> la unidad está en varias torres/interiores: no se adivina
  -. Predio existe, unidad no registrada  -> se listan las unidades que sí existen
  5. No está                              -> se dice si la cuadra tiene usuarios de la Empresa o no
"""
import bz2
import collections
from pathlib import Path

import pandas as pd

from .direcciones import clave, clave_suelta, complemento, formato_catastro, partes, principal

UNIDAD = {"AP", "CA", "CS", "LC", "OF", "IN", "CN", "DP", "SS", "BG", "AD", "PT", "AM", "PH", "ST", "GA"}
GRUPO = {"TO", "BQ", "ET", "MZ", "IN"}
NO_VALOR = {"PI", "UL", "CE", "CO", "ED", "UN"}
FAMILIA = {"AP": "AP", "CA": "CASA", "CS": "CASA", "IN": "CASA", "LC": "LC", "OF": "OF", "CN": "CN",
           "DP": "DP", "SS": "SS", "BG": "BG", "AD": "AD", "PT": "PT", "AM": "AM", "PH": "AP", "ST": "AP", "GA": "GA"}


def leer_plano(ruta):
    """PlanoCatastro*.bz2 / .txt (separado por |) -> DataFrame (todo como texto)."""
    ruta = Path(ruta)
    abrir = bz2.open if ruta.suffix.lower() == ".bz2" else open
    with abrir(ruta, "rb") as f:
        crudo = f.read()
    try:
        texto = crudo.decode("utf-8")
    except UnicodeDecodeError:
        texto = crudo.decode("latin-1")
    from io import StringIO
    return pd.read_csv(StringIO(texto), sep="|", dtype=str, keep_default_na=False)


def unidad(comp):
    """'TO 1 PI 3 AP 301' -> (('301', 'AP'), {'TO': '1'})"""
    t = comp.split()
    grupos, uni, tipo = {}, "", ""
    for i, x in enumerate(t):
        if i + 1 < len(t) and t[i + 1] not in UNIDAD | GRUPO | NO_VALOR:
            v = t[i + 1]
            if x in ("TO", "BQ", "ET", "MZ"):
                grupos[x] = v
            elif x in UNIDAD:
                if x == "IN" and any(y in ("AP", "CA", "CS", "LC") for y in t[i + 2:]):
                    grupos["IN"] = v
                else:
                    uni, tipo = v, FAMILIA.get(x, x)
    return (uni, tipo), grupos


class CatastroDirecciones:
    def __init__(self, df, col_cuenta="CUENTA_CONTRATO", col_dir="DIRECCION", col_estado="ESTADO"):
        df = df[[c for c in (col_cuenta, col_dir, col_estado) if c in df.columns]].copy()
        df.columns = ["cuenta", "dir"] + (["estado"] if col_estado in df.columns else [])
        cache = {d: partes(d) for d in df["dir"].unique()}       # cada dirección distinta se procesa una vez
        df["k"] = df["dir"].map(lambda d: cache[d][0])
        df["princ"] = df["dir"].map(lambda d: cache[d][1])
        df["suelta"] = df["princ"].map(clave_suelta)
        u = df["dir"].map(lambda d: unidad(cache[d][2]))
        df["uni"], df["tipo"], df["grp"] = u.str[0].str[0], u.str[0].str[1], u.str[1]
        self.df = df
        self.g_k, self.g_p, self.g_s = df.groupby("k"), df.groupby("princ"), df.groupby("suelta")
        self.ks, self.ps, self.ss = set(df.k), set(df.princ), set(df.suelta)
        self.generadoras = collections.defaultdict(set)      # (vía, número) -> generadoras con usuarios
        for p in self.ps:
            v = self._vng(p)
            if v:
                self.generadoras[v[:2]].add(v[2])

    @staticmethod
    def _vng(p):
        t = p.split()
        nums = [x for x in t if x.isdigit()]
        return (t[0], int(nums[0]), int(nums[1])) if len(nums) >= 2 else None

    def cuentas_con_direccion(self, direccion):
        """Cuentas que ya tienen EXACTAMENTE esa dirección (normalizada)."""
        k = clave(direccion)
        return list(self.g_k.get_group(k)["cuenta"]) if k in self.ks else []

    def buscar(self, d):
        k, princ = clave(d), principal(d)
        (uni, tipo), grp = unidad(complemento(d))
        r = {"Dirección formato catastro": formato_catastro(d), "Cuenta contrato": "", "Cuentas posibles": "",
             "Dirección en catastro": "", "Resultado": "", "Observación": ""}
        if k in self.ks:
            return self._fin(r, self.g_k.get_group(k), "Encontrada", "")
        for grupo, llave, ok, nota, prefijo in (
                (self.g_p, princ, princ in self.ps, "", ""),
                (self.g_s, clave_suelta(princ), clave_suelta(princ) in self.ss,
                 "la letra o el BIS no coincide con el catastro", "Probable - verificar letra/BIS")):
            if not ok:
                continue
            c = grupo.get_group(llave)
            if uni:
                m = c[(c.uni.map(lambda x: x.lstrip("0") == uni.lstrip("0"))) & (c.tipo == tipo)]
                if grp:
                    m = m[m.grp.map(lambda g: all(g.get(t) == v for t, v in grp.items() if t in g))]
                if len(m) == 1:
                    return self._fin(r, m, prefijo or "Encontrada (complemento escrito distinto)", nota)
                if len(m) > 1:
                    return self._fin(r, m, "Varias cuentas posibles", nota)
            if len(c) == 1 and not c.uni.iloc[0]:
                extra = f"el catastro tiene el predio completo en una sola cuenta (no la unidad {uni})" if uni else ""
                return self._fin(r, c, prefijo or "Predio en una sola cuenta", "; ".join(x for x in (nota, extra) if x))
            unidades = sorted({x for x in c.uni if x}, key=lambda x: (len(x), x))
            r.update({"Resultado": "Predio existe, unidad no registrada", "Dirección en catastro": c["dir"].iloc[0],
                      "Observación": (nota + "; " if nota else "") + f"{len(c)} cuentas en el predio; unidades: "
                      + ", ".join(unidades[:25]) + (" ..." if len(unidades) > 25 else "")})
            return r
        v = self._vng(princ)
        cerca = bool(v) and any(abs(g - v[2]) <= 2 for g in self.generadoras.get(v[:2], ()))
        r["Resultado"] = ("No está en catastro (cuadra atendida por la Empresa)" if cerca
                          else "No está en catastro - posible fuera de la zona de la Empresa")
        return r

    @staticmethod
    def _fin(r, c, resultado, nota):
        r.update({"Resultado": resultado, "Observación": nota})
        if len(c) == 1:
            r.update({"Cuenta contrato": c["cuenta"].iloc[0], "Dirección en catastro": c["dir"].iloc[0]})
        else:
            r.update({"Cuentas posibles": ", ".join(c["cuenta"].head(10)),
                      "Dirección en catastro": " | ".join(c["dir"].head(5))})
        return r


def marcar_cuentas_repetidas(filas):
    """Si una misma cuenta quedó para varias direcciones (el catastro no distingue torre/piso), se avisa."""
    cuenta = collections.Counter(f["Cuenta contrato"] for f in filas if f["Cuenta contrato"])
    for f in filas:
        if f["Cuenta contrato"] and cuenta[f["Cuenta contrato"]] > 1 and f["Resultado"] != "Predio en una sola cuenta":
            f["Observación"] = (f["Observación"] + "; " if f["Observación"] else "") + \
                "OJO: esta cuenta quedó para varias direcciones solicitadas (el catastro no distingue torre/piso)"
            if f["Resultado"] != "Encontrada":
                f["Resultado"] = "Varias cuentas posibles"
    return filas
