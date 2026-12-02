"""La base de datos del seguimiento (SQLite: un solo archivo, sin servidor; se consulta con SQL normal).

Tablas (una fila es...):
  cargues          un archivo cargado en SISCOM (act_*.csv)                       -> Regional A
  cargue_cuentas   una cuenta dentro de un cargue (con su tipo y solicitante)      -> Regional A
  cambios          una cuenta x un campo que cambió (antes -> después)            -> Regional A
  no_cargadas      una cuenta que NO entró por el masivo (multiusuario, ciclo bloqueado)
  unidades         un usuario/unidad nueva que se incorpora (Regional B: IDU; Regional A: cuentas nuevas DE)
  envios_sisregional      lo que se reportó a SisRegional cada día 15 y cuántos liquidó          -> Regional B
  fotos            el estado de cada cuenta directa en cada corte semanal          -> Regional A
  cruces           un posible duplicado directa/conjunta encontrado un lunes        -> Regional A
"""
import sqlite3
from contextlib import contextmanager

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cargues (
    id            INTEGER PRIMARY KEY,
    sede          TEXT NOT NULL DEFAULT 'REGIONAL_A',
    archivo       TEXT NOT NULL UNIQUE,      -- act_11_11_2026_2.csv
    fecha_archivo TEXT,                      -- AAAA-MM-DD HH:MM (cuando se generó)
    n_cuentas     INTEGER,
    huella        TEXT,                      -- para no importar dos veces el mismo contenido con otro nombre
    importado     TEXT
);
CREATE TABLE IF NOT EXISTS cargue_cuentas (
    cargue_id     INTEGER NOT NULL REFERENCES cargues(id),
    cuenta        TEXT NOT NULL,
    tipo          TEXT,                      -- direccion, estado de cuenta y cobro, unidades y clase de uso...
    solicitante   TEXT,
    observacion   TEXT,
    respuesta_siscom TEXT,                    -- archivo NoveActMasivas con el "antes" (vacío si no se encontró)
    PRIMARY KEY (cargue_id, cuenta)
);
CREATE TABLE IF NOT EXISTS cambios (
    cargue_id     INTEGER NOT NULL REFERENCES cargues(id),
    cuenta        TEXT NOT NULL,
    campo         TEXT NOT NULL,
    antes         TEXT,
    despues       TEXT,
    PRIMARY KEY (cargue_id, cuenta, campo)
);
CREATE TABLE IF NOT EXISTS ultimo_cargue (
    cuenta        TEXT PRIMARY KEY,          -- cómo quedó la cuenta después de su último cargue (34 campos)
    fila          TEXT NOT NULL,             -- JSON
    fecha         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS no_cargadas (
    cuenta        TEXT NOT NULL,
    motivo        TEXT NOT NULL,             -- MULTIUSUARIO / CICLO BLOQUEADO
    archivo       TEXT NOT NULL,
    fecha         TEXT,
    resuelta      TEXT,                      -- fecha en que se cargó por fin (vacío = pendiente)
    PRIMARY KEY (cuenta, archivo)
);
CREATE TABLE IF NOT EXISTS unidades (
    id                     INTEGER PRIMARY KEY,
    sede                   TEXT NOT NULL,    -- REGIONAL_B / REGIONAL_A
    periodo                TEXT NOT NULL,    -- mes de prestación AAAA-MM (Regional B) o mes de la solicitud (Regional A)
    identificador          TEXT NOT NULL,    -- IDU (Regional B) o cuenta contrato (Regional A)
    municipio              TEXT,
    direccion              TEXT,
    barrio                 TEXT,
    clase_uso              TEXT,
    estrato                TEXT,
    zona                   TEXT,
    tipo_vinculacion       TEXT,
    fecha_ingreso          TEXT,
    fecha_inicio_operacion TEXT,
    estado                 TEXT,             -- INCORPORADA / LIQUIDADA / CREADA / VINCULADA_CONJUNTA / SUSPENDIDA
    archivo                TEXT,             -- archivo con el que se cargó
    cuenta_conjunta        TEXT,
    fecha_conjunta         TEXT,
    creado                 TEXT,
    UNIQUE (sede, identificador, periodo)
);
CREATE TABLE IF NOT EXISTS envios_sisregional (
    periodo        TEXT PRIMARY KEY,         -- mes de prestación AAAA-MM
    archivo        TEXT,
    incorporados   INTEGER,
    fecha_envio    TEXT,
    liquidados     INTEGER,                  -- lo que responde SisRegional
    fecha_respuesta TEXT,
    nota           TEXT
);
CREATE TABLE IF NOT EXISTS fotos (
    corte          TEXT NOT NULL,            -- AAAA-MM-DD del catastro
    cuenta         TEXT NOT NULL,
    tipo_facturacion TEXT, estado TEXT, cobro TEXT, ciclo TEXT, direccion TEXT,
    PRIMARY KEY (corte, cuenta)
);
CREATE TABLE IF NOT EXISTS cruces (
    corte             TEXT NOT NULL,
    cuenta_directa    TEXT NOT NULL,
    cuenta_conjunta   TEXT NOT NULL,         -- en MIGRADA es la misma cuenta
    tipo              TEXT NOT NULL,         -- DOBLE_COBRO / REVISAR / SIN_COBRO / MIGRADA
    nuevo             INTEGER,               -- 1 = no estaba en el corte anterior
    estado_directa    TEXT,
    ur_unr_directa    TEXT,                  -- UR/UNR de la directa (si es >1 puede ser la matriz del conjunto)
    direccion_directa TEXT,
    direccion_conjunta TEXT,
    ingreso_conjunta  TEXT,
    gestion           TEXT DEFAULT 'PENDIENTE',   -- PENDIENTE / SUSPENDIDA / DESCARTADO / NOTIFICADA
    fecha_gestion     TEXT,
    nota              TEXT,
    PRIMARY KEY (corte, cuenta_directa, cuenta_conjunta)
);
CREATE INDEX IF NOT EXISTS ix_cc_cuenta ON cargue_cuentas(cuenta);
CREATE INDEX IF NOT EXISTS ix_cambios_cuenta ON cambios(cuenta);
CREATE INDEX IF NOT EXISTS ix_fotos_cuenta ON fotos(cuenta);
CREATE INDEX IF NOT EXISTS ix_cruces_directa ON cruces(cuenta_directa);
CREATE INDEX IF NOT EXISTS ix_unidades_id ON unidades(identificador);
"""


@contextmanager
def conectar(ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
