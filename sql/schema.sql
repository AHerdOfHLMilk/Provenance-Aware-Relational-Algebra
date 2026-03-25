-- PostgreSQL schema for the provenance-aware SQL middleware project.
--
-- Each base table contains an instrumented `_prov` column.
-- This stores the Boolean event variable associated with the tuple.

DROP TABLE IF EXISTS ra_r CASCADE;
DROP TABLE IF EXISTS ra_s CASCADE;
DROP TABLE IF EXISTS ra_r_extra CASCADE;

CREATE TABLE ra_r (
    tuple_id TEXT PRIMARY KEY,
    _prov TEXT NOT NULL UNIQUE,
    a INTEGER NOT NULL,
    b INTEGER NOT NULL,
    probability DOUBLE PRECISION,
    CHECK (probability IS NULL OR (probability >= 0.0 AND probability <= 1.0)),
    CHECK (_prov <> '')
);

CREATE TABLE ra_s (
    tuple_id TEXT PRIMARY KEY,
    _prov TEXT NOT NULL UNIQUE,
    b INTEGER NOT NULL,
    c INTEGER NOT NULL,
    probability DOUBLE PRECISION,
    CHECK (probability IS NULL OR (probability >= 0.0 AND probability <= 1.0)),
    CHECK (_prov <> '')
);

CREATE TABLE ra_r_extra (
    tuple_id TEXT PRIMARY KEY,
    _prov TEXT NOT NULL UNIQUE,
    a INTEGER NOT NULL,
    b INTEGER NOT NULL,
    probability DOUBLE PRECISION,
    CHECK (probability IS NULL OR (probability >= 0.0 AND probability <= 1.0)),
    CHECK (_prov <> '')
);

-- Indexes that help the chosen workload:
-- - selection on a
-- - joins on b
CREATE INDEX idx_ra_r_a ON ra_r (a);
CREATE INDEX idx_ra_r_b ON ra_r (b);
CREATE INDEX idx_ra_s_b ON ra_s (b);
CREATE INDEX idx_ra_r_extra_a ON ra_r_extra (a);
CREATE INDEX idx_ra_r_extra_b ON ra_r_extra (b);
