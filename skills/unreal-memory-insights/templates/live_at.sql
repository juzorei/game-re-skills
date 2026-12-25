-- unreal-lifetimes/v1: validated text tables, one warm baseline per session.
-- A zero is meaningful only for a complete export of the selected buckets.
WITH markers AS (
    SELECT session, series, CAST(cycle AS INTEGER) AS cycle, checkpoint,
           CAST(at_us AS INTEGER) AS t
    FROM checkpoints
), buckets AS (
    SELECT DISTINCT tag, callsite FROM allocations
)
SELECT m.series, m.session, m.cycle, m.checkpoint, k.tag, k.callsite,
       COUNT(a.lifetime) AS live_count,
       COALESCE(SUM(CAST(a.size_bytes AS INTEGER)), 0) AS live_bytes,
       SUM(CASE WHEN CAST(a.alloc_us AS INTEGER) > baseline.t
                THEN CAST(a.size_bytes AS INTEGER) ELSE 0 END) AS new_live_bytes
FROM markers AS m
JOIN markers AS baseline ON baseline.session = m.session AND baseline.cycle = 0
CROSS JOIN buckets AS k
LEFT JOIN allocations AS a
       ON a.session = m.session AND a.tag = k.tag AND a.callsite = k.callsite
      AND CAST(a.alloc_us AS INTEGER) <= m.t
      AND (a.free_us = 'open' OR CAST(a.free_us AS INTEGER) > m.t)
GROUP BY m.series, m.session, m.cycle, m.checkpoint, k.tag, k.callsite
ORDER BY m.series, m.session, m.cycle, k.tag, k.callsite;
