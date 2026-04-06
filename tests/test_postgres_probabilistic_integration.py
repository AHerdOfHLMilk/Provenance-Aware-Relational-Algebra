"""Optional live PostgreSQL integration tests for provenance and probability support."""

from __future__ import annotations

import os

import psycopg
import pytest

from provenance_ra import PostgresConfig, PostgresExecutor, ProvenanceMiddleware


def _integration_enabled() -> bool:
    return os.getenv("RUN_POSTGRES_INTEGRATION") == "1"


pytestmark = pytest.mark.postgres_integration


@pytest.fixture()
def postgres_connection():
    if not _integration_enabled():
        pytest.skip("Set RUN_POSTGRES_INTEGRATION=1 with valid PG* environment variables to run live PostgreSQL tests.")

    config = PostgresConfig.from_env()
    with psycopg.connect(**config.to_connection_kwargs()) as connection:
        with connection.cursor() as cursor:
            cursor.execute("TRUNCATE TABLE ra_r, ra_s, ra_r_extra")
            cursor.execute(
                """
                INSERT INTO ra_r (tuple_id, _prov, a, b, probability) VALUES
                    ('r1', 'r1', 1, 2, 0.40),
                    ('r2', 'r2', 1, 2, 0.60),
                    ('r3', 'r3', 2, 3, 0.70)
                """
            )
            cursor.execute(
                """
                INSERT INTO ra_s (tuple_id, _prov, b, c, probability) VALUES
                    ('s1', 's1', 2, 10, 0.90),
                    ('s2', 's2', 2, 10, 0.80),
                    ('s3', 's3', 3, 20, 0.50)
                """
            )
            cursor.execute(
                """
                INSERT INTO ra_r_extra (tuple_id, _prov, a, b, probability) VALUES
                    ('u1', 'u1', 1, 2, 0.30),
                    ('u2', 'u2', 4, 5, 0.20)
                """
            )
        connection.commit()
        yield connection


def test_postgres_executor_fetch_event_probabilities(postgres_connection) -> None:
    del postgres_connection
    executor = PostgresExecutor.from_env()
    probabilities = executor.fetch_event_probabilities(["r1", "s2", "u2"])

    assert probabilities == {"r1": 0.4, "s2": 0.8, "u2": 0.2}


def test_run_probabilistic_query_against_live_postgres(postgres_connection) -> None:
    del postgres_connection
    middleware = ProvenanceMiddleware.from_env()
    result = middleware.run_probabilistic_query(
        "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b"
    )

    keyed_rows = {(row["a"], row["c"]): row for row in result.rows}

    assert round(keyed_rows[(1, 10)]["_prob"], 6) == 0.7448
    assert round(keyed_rows[(2, 20)]["_prob"], 6) == 0.35
    assert result.lineage_analysis["row_count"] == 2
    assert result.probability_analysis["max_probability"] == 0.7448


def test_run_probabilistic_query_supports_aliased_scalar_projection(postgres_connection) -> None:
    del postgres_connection
    middleware = ProvenanceMiddleware.from_env()
    result = middleware.run_probabilistic_query(
        "SELECT a * 2 AS doubled FROM ra_r"
    )

    keyed_rows = {row["doubled"]: row for row in result.rows}

    assert round(keyed_rows[2]["_prob"], 6) == 0.76
    assert round(keyed_rows[4]["_prob"], 6) == 0.7
    assert result.output_columns == ("doubled",)


def test_run_probabilistic_query_handles_self_join_aliases(postgres_connection) -> None:
    del postgres_connection
    middleware = ProvenanceMiddleware.from_env()
    result = middleware.run_probabilistic_query(
        "SELECT l.a AS left_a, r.a AS right_a FROM ra_r AS l JOIN ra_r AS r ON l.b = r.b"
    )

    keyed_rows = {(row["left_a"], row["right_a"]): row for row in result.rows}

    assert round(keyed_rows[(1, 1)]["_prob"], 6) == 0.76
    assert round(keyed_rows[(2, 2)]["_prob"], 6) == 0.7
    assert result.lineage_analysis["row_count"] == 2


def test_run_probabilistic_query_groups_null_projection_values(postgres_connection) -> None:
    with postgres_connection.cursor() as cursor:
        cursor.execute("DROP TABLE IF EXISTS ra_nulls_integration")
        cursor.execute(
            """
            CREATE TABLE ra_nulls_integration (
                tuple_id TEXT PRIMARY KEY,
                _prov TEXT NOT NULL UNIQUE,
                city TEXT,
                probability DOUBLE PRECISION
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO ra_nulls_integration (tuple_id, _prov, city, probability) VALUES
                ('n1', 'n1', NULL, 0.30),
                ('n2', 'n2', NULL, 0.60),
                ('n3', 'n3', 'KL', 0.50)
            """
        )
    postgres_connection.commit()

    try:
        middleware = ProvenanceMiddleware.from_env()
        result = middleware.run_probabilistic_query(
            "SELECT city FROM ra_nulls_integration"
        )
    finally:
        with postgres_connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS ra_nulls_integration")
        postgres_connection.commit()

    keyed_rows = {row["city"]: row for row in result.rows}

    assert round(keyed_rows[None]["_prob"], 6) == 0.72
    assert round(keyed_rows["KL"]["_prob"], 6) == 0.5
    assert result.lineage_analysis["row_count"] == 2


def test_postgres_executor_raises_on_missing_probability_event(postgres_connection) -> None:
    del postgres_connection
    executor = PostgresExecutor.from_env()

    with pytest.raises(KeyError, match="missing_event"):
        executor.fetch_event_probabilities(["missing_event"])


def test_postgres_executor_raises_on_null_probability(postgres_connection) -> None:
    with postgres_connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO ra_r_extra (tuple_id, _prov, a, b, probability) VALUES
                ('null_prob', 'null_prob', 7, 8, NULL)
            """
        )
    postgres_connection.commit()

    executor = PostgresExecutor.from_env()
    with pytest.raises(ValueError, match="NULL probability"):
        executor.fetch_event_probabilities(["null_prob"])


def test_postgres_executor_raises_on_conflicting_event_names(postgres_connection) -> None:
    with postgres_connection.cursor() as cursor:
        cursor.execute("DROP TABLE IF EXISTS ra_conflict_left")
        cursor.execute("DROP TABLE IF EXISTS ra_conflict_right")
        cursor.execute(
            """
            CREATE TABLE ra_conflict_left (
                tuple_id TEXT PRIMARY KEY,
                _prov TEXT NOT NULL UNIQUE,
                probability DOUBLE PRECISION
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE ra_conflict_right (
                tuple_id TEXT PRIMARY KEY,
                _prov TEXT NOT NULL UNIQUE,
                probability DOUBLE PRECISION
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO ra_conflict_left (tuple_id, _prov, probability) VALUES
                ('c1', 'dup_event', 0.10)
            """
        )
        cursor.execute(
            """
            INSERT INTO ra_conflict_right (tuple_id, _prov, probability) VALUES
                ('c2', 'dup_event', 0.20)
            """
        )
    postgres_connection.commit()

    executor = PostgresExecutor.from_env()
    try:
        with pytest.raises(ValueError, match="Duplicate provenance event 'dup_event'"):
            executor.fetch_event_probabilities(["dup_event"])
    finally:
        with postgres_connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS ra_conflict_left")
            cursor.execute("DROP TABLE IF EXISTS ra_conflict_right")
        postgres_connection.commit()


def test_run_probabilistic_query_union_all_merges_provenance(postgres_connection) -> None:
    del postgres_connection
    middleware = ProvenanceMiddleware.from_env()
    # ra_r contributes r1, r2 (both a=1, b=2); ra_r_extra contributes u1 (a=1, b=2)
    # After UNION ALL, tuple (1, 2) is derived from r1 OR r2 OR u1
    result = middleware.run_probabilistic_query(
        "SELECT a, b FROM ra_r UNION ALL SELECT a, b FROM ra_r_extra"
    )

    keyed_rows = {(row["a"], row["b"]): row for row in result.rows}

    # (1, 2) is derived from r1 (p=0.4), r2 (p=0.6), u1 (p=0.3)
    # P(r1 OR r2 OR u1) = 1 - (1-0.4)*(1-0.6)*(1-0.3) = 1 - 0.6*0.4*0.7 = 0.832
    assert round(keyed_rows[(1, 2)]["_prob"], 6) == 0.832
    # (2, 3) is derived only from r3 (p=0.7)
    assert round(keyed_rows[(2, 3)]["_prob"], 6) == 0.7
    # (4, 5) is derived only from u2 (p=0.2)
    assert round(keyed_rows[(4, 5)]["_prob"], 6) == 0.2


def test_run_provenance_query_union_all_produces_prov_column(postgres_connection) -> None:
    del postgres_connection
    middleware = ProvenanceMiddleware.from_env()
    result = middleware.run_provenance_query(
        "SELECT a, b FROM ra_r UNION ALL SELECT a, b FROM ra_r_extra",
        simplify=False,
    )

    # Every output row must carry a non-null _prov value
    assert all(row.get("_prov") is not None for row in result.rows)

    keyed_rows = {(row["a"], row["b"]): row for row in result.rows}

    # (4, 5) is derived solely from u2, so its provenance is exactly "u2"
    assert keyed_rows[(4, 5)]["_prov"] == "u2"
    # (1, 2) is derived from multiple tuples, so its provenance must contain OR
    assert "OR" in keyed_rows[(1, 2)]["_prov"] or "|" in keyed_rows[(1, 2)]["_prov"]

