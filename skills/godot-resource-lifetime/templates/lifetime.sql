-- godot-weak-probes/v1 (limited legacy mode): one checkpoint per session/cycle.
-- Counts cannot detect token substitution. Use lifetime_strict.sql with a creation log.
-- Keep a missing or ambiguous roster distinct from a measured zero.
WITH roster AS (
    SELECT session, cycle, COUNT(*) AS observations,
           COUNT(DISTINCT NULLIF(TRIM(token), '')) AS distinct_tokens,
           COUNT(CASE WHEN CAST(weak_alive AS TEXT) IN ('0', '1') THEN 1 END) AS valid,
           SUM(CASE WHEN CAST(weak_alive AS TEXT) = '1' THEN 1 ELSE 0 END) AS alive
    FROM probes
    GROUP BY session, cycle
)
SELECT c.series, c.session, CAST(c.cycle AS INTEGER) AS cycle,
       c.checkpoint, c.phase, c.source_path,
       CAST(c.path_cached AS INTEGER) AS path_cached,
       CAST(c.expected_tokens AS INTEGER) AS expected_tokens,
       COALESCE(r.observations, 0) AS observed_tokens,
       CASE WHEN COALESCE(r.observations, 0) = CAST(c.expected_tokens AS INTEGER)
                 AND COALESCE(r.distinct_tokens, 0) = CAST(c.expected_tokens AS INTEGER)
                 AND COALESCE(r.valid, 0) = CAST(c.expected_tokens AS INTEGER)
            THEN COALESCE(r.alive, 0) END AS live_clones,
       CAST(c.resource_count AS INTEGER) AS resource_count,
       CAST(c.node_count AS INTEGER) AS node_count,
       CAST(c.orphan_count AS INTEGER) AS orphan_count
FROM checkpoints AS c
LEFT JOIN roster AS r ON r.session = c.session AND r.cycle = c.cycle
ORDER BY c.series, c.session, CAST(c.cycle AS INTEGER);
