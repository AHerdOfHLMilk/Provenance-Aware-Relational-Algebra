-- Small hand-written dataset for debugging and demo purposes.
-- `_prov` is the Boolean provenance variable assigned to each base tuple.

TRUNCATE TABLE ra_r, ra_s, ra_r_extra;

INSERT INTO ra_r (tuple_id, _prov, a, b, probability) VALUES
    ('r1', 'r1', 1, 2, 0.40),
    ('r2', 'r2', 1, 2, 0.60),
    ('r3', 'r3', 2, 3, 0.70);

INSERT INTO ra_s (tuple_id, _prov, b, c, probability) VALUES
    ('s1', 's1', 2, 10, 0.90),
    ('s2', 's2', 2, 10, 0.80),
    ('s3', 's3', 3, 20, 0.50);

INSERT INTO ra_r_extra (tuple_id, _prov, a, b, probability) VALUES
    ('u1', 'u1', 1, 2, 0.30),
    ('u2', 'u2', 4, 5, 0.20);
