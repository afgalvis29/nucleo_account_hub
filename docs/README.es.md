# NÚCLEO: Núcleo Único de Cuentas — Lotes, Estandarización y Operación

![Antes y después del proceso](portada.png)

> **In short (EN):** One menu to create, update and track customer accounts for a regulated services company.
> It turns update requests from different areas into files ready for the billing system's bulk upload (applying every
> rule the system enforces), standardizes addresses to the registry format, prepares the monthly new-account requests,
> and keeps a SQLite database with the before/after of every change. A weekly job cross-checks direct vs. joint billing
> to catch double charges, and a read-only SQL console lets the team query the history. Data and credentials are not
> included.

---

## Impacto

| Indicador | Resultado |
|---|---|
| Herramientas unificadas | **3 → 1** menú |
| Propuestas de dirección estandarizada que pasan la revisión | **99,9 %** |
| Proceso mensual replicado frente al manual | **100 %** de coincidencia |
| Historia de cambios | **Antes y después** de cada campo en SQLite (9 tablas) |
| Control de duplicados | **Semanal**, en 4 clases (DOBLE_COBRO, REVISAR, MIGRADA, SIN_COBRO) |
| Pruebas automáticas | **3** |

## Sirve para cualquier empresa

- Cualquier empresa con un maestro de clientes y cargues masivos (CRM, ERP, facturación)
- Equipos de gobierno de datos que necesitan trazabilidad de cada cambio
- Detección de clientes duplicados entre dos canales o sistemas

---

## El problema

Las cuentas de los usuarios cambian todo el tiempo: llegan conjuntos nuevos, otras áreas piden corregir direcciones o
activar cobros, y la empresa de energía incorpora cuentas a la facturación conjunta. Cada flujo vivía aparte:

- los cargues masivos se armaban **editando txt** en Excel y en el Bloc de notas,
- las **direcciones** se escribían de muchas formas (`CARRERA`, `KR`, `CRA`, `NO.`, `#`), y eso escondía duplicados,
- un usuario podía quedar con **dos cobros** (directo y conjunto) sin que nadie lo notara,
- y no quedaba **historia** de qué se cambió, cuándo y por qué.

## La solución

`NUCLEO.bat` abre un menú con tres grupos. Por dentro llama a tres herramientas que también funcionan solas.

```mermaid
flowchart LR
    A[Solicitudes de las áreas<br/>Excel propio o plantilla] --> B[Adaptar + reglas<br/>del sistema]
    C[Respuesta del sistema<br/>datos actuales] --> B
    B --> D[Archivo listo<br/>para cargue masivo]
    D --> E[(seguimiento.db<br/>antes y después)]
    F[Catastro al día] -->|lunes| G[Cruce directa<br/>vs conjunta]
    G --> E
    H[Conjuntos nuevos] --> I[Cuentas nuevas<br/>solicitud y formato]
    E --> J[Consultas SQL<br/>solo lectura]
```

| Grupo | Opciones | Qué hace |
|---|---|---|
| 1 · Crear | N1, N2 · S3, S4 | Cruza los conjuntos nuevos con el catastro (crear o activar), arma la solicitud y el archivo para el proveedor; en la otra regional, prepara los usuarios nuevos del mes |
| 2 · Actualizar | A5, AA, A0, A4, A1 → A2, AB, A3 | Plantilla para las áreas o adaptación de su propio Excel; txt de consulta; archivo de cargue con todas las reglas; búsqueda de cuentas por dirección; pendientes por ciclo bloqueado |
| 3 · Seguir | S1, S2, S5, S6, S7 | Importa cada cargue a la base, cruce semanal de doble cobro, historia de una cuenta, SQL libre de solo lectura y tablero en Excel |

## Resultados

- **Archivos de cargue sin edición manual.** Cada regla queda escrita en el código y cada cambio sale en una hoja con el
  antes y el después.
- **Doble cobro detectado cada semana**, clasificado en `DOBLE_COBRO`, `REVISAR`, `MIGRADA` y `SIN_COBRO`, con el txt de
  las cuentas a suspender listo.
- **Historia completa en SQLite**: qué se cargó, cuándo y con qué valor anterior.
- **Aprender SQL sobre datos propios**: `consultas/ejemplos.sql` trae 11 consultas comentadas.

## Decisiones técnicas que vale la pena mirar

- **Una sola clave de dirección** (`modulos/direcciones.py`): abreviaturas oficiales (`CASA` → `CA`, `TORRE` → `TO`),
  letras separadas y la placa normalizada. La usan el cargue, el cruce semanal y la búsqueda por dirección.
- **Solo cambia lo que se pide** (`modulos/reglas.py`): todo lo demás queda como lo entrega el sistema. Campos que el
  sistema vacía si llegan en blanco se tratan aparte.
- **Excepciones fuera del lote**: cuentas multiusuario o en ciclo de liquidación se separan con su propio archivo en
  vez de hacer fallar el cargue completo.
- **SQLite incluido en Python**: no hay que instalar un motor de base de datos; la consola SQL abre la base en modo solo lectura.
- **Las herramientas encuentran sus carpetas solas**, con la estructura nueva o la anterior.

## Estructura

```
├── NUCLEO.bat / nucleo.py               menú único
├── herramientas/
│   ├── actualizaciones_siscom/          motor de cargues masivos y direcciones
│   ├── cuentas_nuevas_regional_a/       cruce de conjuntos nuevos y solicitud
│   └── seguimiento/                     base SQLite, cruce semanal, consultas
│       └── consultas/ejemplos.sql       11 consultas de ejemplo
├── tests/                               pruebas unitarias (pytest)
└── instalar.bat
```

## Cómo usarlo

Requiere Windows. Outlook de escritorio para los borradores.

1. En cada herramienta copia `config_ejemplo.py` como `config.py`.
2. Ejecuta `instalar.bat` y abre `NUCLEO.bat`.
3. Prueba de solo lectura: grupo 3 → S5 (consultar una cuenta).

Pruebas: `python -m pytest tests`

## Lo que sigue

Plantilla única de solicitudes para todas las áreas, cargue de datos operativos y acceso multiusuario a la base.

## Sobre los datos

El repositorio no incluye datos de clientes, bases, planos, plantillas Word, rutas, correos ni credenciales de la empresa.
Los nombres de personas, empresas aliadas, sistemas internos y lugares se reemplazaron por roles o nombres genéricos
(`Regional A`, `Comercializadora`, `SISCOM`, `jefe@empresa.com`). Las cuentas y números que aparecen en el código y en las
pruebas son inventados.

---

**Andrés Felipe Galvis** · Ingeniero industrial · Analista de datos y automatización de procesos
[GitHub](https://github.com/afgalvis29)