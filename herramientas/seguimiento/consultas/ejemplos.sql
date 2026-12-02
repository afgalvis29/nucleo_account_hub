-- Ejemplos de SQL para la base del seguimiento (SQLite = el mismo SQL de siempre, en un solo archivo).
-- Úsalos en el menú, opción 6 (escribe el número), o en "DB Browser for SQLite".
-- Cada ejemplo empieza con "-- N." y termina con ;

-- 1. ¿Qué tablas hay y cuántas filas tiene cada una?
SELECT 'cargues' AS tabla, COUNT(*) AS filas FROM cargues
UNION ALL SELECT 'cargue_cuentas', COUNT(*) FROM cargue_cuentas
UNION ALL SELECT 'cambios', COUNT(*) FROM cambios
UNION ALL SELECT 'no_cargadas', COUNT(*) FROM no_cargadas
UNION ALL SELECT 'unidades', COUNT(*) FROM unidades
UNION ALL SELECT 'cruces', COUNT(*) FROM cruces;

-- 2. Cuentas cargadas en SISCOM por tipo de actualización (WHERE + GROUP BY)
SELECT tipo, COUNT(*) AS cuentas, COUNT(DISTINCT cuenta) AS distintas
FROM cargue_cuentas
GROUP BY tipo
ORDER BY cuentas DESC;

-- 3. Cargues por mes y solicitante (JOIN entre dos tablas)
SELECT substr(g.fecha_archivo, 1, 7) AS mes, cc.solicitante, COUNT(*) AS cuentas
FROM cargue_cuentas cc
JOIN cargues g ON g.id = cc.cargue_id
GROUP BY mes, cc.solicitante
ORDER BY mes DESC, cuentas DESC;

-- 4. Qué campos se cambian más
SELECT campo, COUNT(*) AS veces
FROM cambios
GROUP BY campo
ORDER BY veces DESC;

-- 5. Cuentas que se han actualizado más de una vez (HAVING = filtro después de agrupar)
SELECT cuenta, COUNT(*) AS cargues
FROM cargue_cuentas
GROUP BY cuenta
HAVING COUNT(*) > 1
ORDER BY cargues DESC
LIMIT 50;

-- 6. Cambios de dirección del predio de los lotes de estandarización (LIKE = contiene)
SELECT c.cuenta, c.antes, c.despues, g.archivo
FROM cambios c
JOIN cargues g ON g.id = c.cargue_id
WHERE c.campo = 'DIR PREDIO' AND g.archivo LIKE 'act_1%_11_2026%'
LIMIT 50;

-- 7. Pendientes que no entraron por el masivo
SELECT motivo, COUNT(*) AS cuentas
FROM no_cargadas
WHERE resuelta IS NULL
GROUP BY motivo;

-- 8. Duplicados del último lunes que hay que gestionar (subconsulta)
SELECT tipo, cuenta_directa, cuenta_conjunta, estado_directa, ur_unr_directa, direccion_directa
FROM cruces
WHERE corte = (SELECT MAX(corte) FROM cruces)
  AND tipo IN ('DOBLE_COBRO', 'REVISAR')
  AND gestion = 'PENDIENTE'
ORDER BY tipo, direccion_directa;

-- 9. Evolución semanal de los duplicados
SELECT corte, tipo, COUNT(DISTINCT cuenta_directa) AS directas
FROM cruces
GROUP BY corte, tipo
ORDER BY corte DESC, tipo;

-- 10. Regional B: usuarios nuevos por mes y municipio
SELECT periodo, municipio, COUNT(*) AS usuarios
FROM unidades
WHERE sede = 'REGIONAL_B'
GROUP BY periodo, municipio
ORDER BY periodo DESC, municipio;

-- 11. Regional B: lo que se le reportó a SisRegional vs lo que liquidó
SELECT periodo, incorporados, liquidados, incorporados - liquidados AS faltan, nota
FROM envios_sisregional
ORDER BY periodo DESC;
