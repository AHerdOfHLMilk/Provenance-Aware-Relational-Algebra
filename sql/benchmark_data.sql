-- Synthetic PostgreSQL benchmark data generator.
--
-- Run with psql so the \set variable works:
--   psql -d your_database -f sql/schema.sql
--   psql -d your_database -f sql/benchmark_data.sql
--
-- Adjust row_count if needed.

\set row_count 5000

TRUNCATE TABLE ra_r, ra_s, ra_r_extra;

INSERT INTO ra_r (tuple_id, _prov, a, b, probability)
SELECT
    'r' || gs::TEXT,
    'r' || gs::TEXT,
    gs % GREATEST(5, :row_count / 10),
    gs % GREATEST(10, :row_count / 20),
    ((gs % 90) + 5) / 100.0
FROM generate_series(1, :row_count) AS gs;

INSERT INTO ra_s (tuple_id, _prov, b, c, probability)
SELECT
    's' || gs::TEXT,
    's' || gs::TEXT,
    gs % GREATEST(10, :row_count / 20),
    (gs * 7) % GREATEST(11, :row_count),
    ((gs % 80) + 10) / 100.0
FROM generate_series(1, :row_count) AS gs;

INSERT INTO ra_r_extra (tuple_id, _prov, a, b, probability)
SELECT
    'u' || gs::TEXT,
    'u' || gs::TEXT,
    (gs + 3) % GREATEST(5, :row_count / 10),
    gs % GREATEST(10, :row_count / 20),
    ((gs % 70) + 15) / 100.0
FROM generate_series(1, :row_count) AS gs;

ANALYZE ra_r;
ANALYZE ra_s;
ANALYZE ra_r_extra;
