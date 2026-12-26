-- godot-weak-probes/v2: match probes to independently logged creations.
WITH journal AS (
    SELECT session, token,
           CASE WHEN CAST(created_cycle AS INTEGER) >= 0
                     AND CAST(created_cycle AS TEXT) = CAST(CAST(created_cycle AS INTEGER) AS TEXT)
                THEN CAST(created_cycle AS INTEGER) END AS born
    FROM creations
),
expected AS (
    SELECT c.session, c.cycle, COUNT(*) AS logged,
           COUNT(DISTINCT CASE
               WHEN j.born IS NOT NULL AND TRIM(j.token) <> '' AND EXISTS (
                   SELECT 1 FROM probes AS p
                   WHERE p.session = c.session AND p.cycle = c.cycle
                     AND p.token = j.token AND CAST(p.weak_alive AS TEXT) IN ('0', '1')
               ) THEN j.token END) AS verified
    FROM checkpoints AS c
    JOIN journal AS j ON j.session = c.session
         -- An undated creation makes the entire session's roster uncertain.
         AND (j.born IS NULL OR j.born <= CAST(c.cycle AS INTEGER))
    GROUP BY c.session, c.cycle
),
roster AS (
    SELECT session, cycle, COUNT(*) AS observations,
           SUM(CASE WHEN CAST(weak_alive AS TEXT) = '1' THEN 1 ELSE 0 END) AS alive
    FROM probes
    GROUP BY session, cycle
)
SELECT c.series, c.session, CAST(c.cycle AS INTEGER) AS cycle,
       c.checkpoint, c.phase, c.source_path,
       CAST(c.path_cached AS INTEGER) AS path_cached,
       CAST(c.expected_tokens AS INTEGER) AS expected_tokens,
       COALESCE(r.observations, 0) AS observed_tokens,
       -- Equal row counts and that many distinct valid matches prove exact membership.
       CASE WHEN CAST(c.expected_tokens AS TEXT) = CAST(COALESCE(r.observations, 0) AS TEXT)
                 AND COALESCE(e.logged, 0) = COALESCE(r.observations, 0)
                 AND COALESCE(e.verified, 0) = COALESCE(r.observations, 0)
            THEN COALESCE(r.alive, 0) END AS live_clones,
       CAST(c.resource_count AS INTEGER) AS resource_count,
       CAST(c.node_count AS INTEGER) AS node_count,
       CAST(c.orphan_count AS INTEGER) AS orphan_count
FROM checkpoints AS c
LEFT JOIN expected AS e ON e.session = c.session AND e.cycle = c.cycle
LEFT JOIN roster AS r ON r.session = c.session AND r.cycle = c.cycle
ORDER BY c.series, c.session, CAST(c.cycle AS INTEGER);
