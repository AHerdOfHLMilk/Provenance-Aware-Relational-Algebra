-- Sample PostgreSQL queries for the chosen relational algebra subset.
--
-- These queries provide:
--   1. a plain-SQL baseline under bag semantics
--   2. examples of what provenance-aware rewritten SQL looks like
-- Use EXPLAIN ANALYZE around them during performance evaluation.

-- 1. Selection
SELECT tuple_id, a, b
FROM ra_r
WHERE a >= 1;

-- 2. Projection under bag semantics.
-- SQL bags are easiest to observe via GROUP BY + COUNT(*).
SELECT a, b, COUNT(*) AS multiplicity
FROM ra_r
GROUP BY a, b
ORDER BY a, b;

-- 3. Equijoin.
SELECT
    r.tuple_id AS r_tuple_id,
    s.tuple_id AS s_tuple_id,
    r.a,
    r.b,
    s.c
FROM ra_r AS r
JOIN ra_s AS s
    ON r.b = s.b
ORDER BY r.tuple_id, s.tuple_id;

-- 4. Projection after join under bag semantics.
SELECT
    r.a,
    s.c,
    COUNT(*) AS multiplicity
FROM ra_r AS r
JOIN ra_s AS s
    ON r.b = s.b
GROUP BY r.a, s.c
ORDER BY r.a, s.c;

-- 5. Bag union (UNION ALL).
SELECT a, b
FROM ra_r
UNION ALL
SELECT a, b
FROM ra_r_extra;

-- 6. Bag union with visible multiplicities.
SELECT a, b, COUNT(*) AS multiplicity
FROM (
    SELECT a, b FROM ra_r
    UNION ALL
    SELECT a, b FROM ra_r_extra
) AS unioned_rows
GROUP BY a, b
ORDER BY a, b;

-- 7. Combined pipeline similar to the Python benchmark:
--    projection(selection(R)) UNION ALL projection(R_EXTRA)
SELECT a, b, COUNT(*) AS multiplicity
FROM (
    SELECT a, b
    FROM ra_r
    WHERE a >= 1

    UNION ALL

    SELECT a, b
    FROM ra_r_extra
) AS pipeline_output
GROUP BY a, b
ORDER BY a, b;

-- 8. Optional lineage-style debug output.
SELECT
    r.a,
    s.c,
    '(' || r._prov || ' AND ' || s._prov || ')' AS lineage_term
FROM ra_r AS r
JOIN ra_s AS s
    ON r.b = s.b
ORDER BY r.tuple_id, s.tuple_id;

-- 9. Example provenance-aware rewritten projection query.
SELECT
    r.a,
    string_agg(DISTINCT r._prov, ' OR ') AS _prov
FROM ra_r AS r
GROUP BY r.a
ORDER BY r.a;

-- 10. Example provenance-aware rewritten join + projection query.
SELECT
    r.a,
    s.c,
    string_agg(DISTINCT ('(' || r._prov || ' AND ' || s._prov || ')'), ' OR ') AS _prov
FROM ra_r AS r
JOIN ra_s AS s
    ON r.b = s.b
GROUP BY r.a, s.c
ORDER BY r.a, s.c;
