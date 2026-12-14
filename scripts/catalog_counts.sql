-- Row counts of the eight catalog tables.
-- Run against production (read-only) and against the scratch restore of
-- database/archive/catalog-snapshot-*.sql. The two outputs must be identical.
SELECT 'alergenos' AS tabla, COUNT(*) AS filas FROM alergenos
UNION ALL SELECT 'bubbletea', COUNT(*) FROM bubbletea
UNION ALL SELECT 'bubbletea_alergeno', COUNT(*) FROM bubbletea_alergeno
UNION ALL SELECT 'bubbletea_tamano', COUNT(*) FROM bubbletea_tamano
UNION ALL SELECT 'categoria', COUNT(*) FROM categoria
UNION ALL SELECT 'tamano', COUNT(*) FROM tamano
UNION ALL SELECT 'tipo_leche', COUNT(*) FROM tipo_leche
UNION ALL SELECT 'topping', COUNT(*) FROM topping;
