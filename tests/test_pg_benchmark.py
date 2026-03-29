"""Tests for PostgreSQL benchmark query generation."""

from provenance_ra.pg_benchmark import build_default_query_specs


def test_build_default_query_specs_contains_expected_workloads() -> None:
    specs = build_default_query_specs(threshold=3)
    names = [spec.name for spec in specs]

    assert names == [
        "selection_projection",
        "join_projection",
        "union_pipeline",
    ]


def test_plain_sql_baselines_are_grouped() -> None:
    specs = build_default_query_specs(threshold=2)
    plain_sql_by_name = {spec.name: spec.plain_sql for spec in specs}

    assert "COUNT(*) AS multiplicity" in plain_sql_by_name["selection_projection"]
    assert "GROUP BY r.a, s.c" in plain_sql_by_name["join_projection"]
    assert "GROUP BY a, b" in plain_sql_by_name["union_pipeline"]


def test_user_sql_workloads_target_instrumented_ra_tables() -> None:
    specs = build_default_query_specs(threshold=4)
    user_sql_by_name = {spec.name: spec.user_sql for spec in specs}

    assert "FROM ra_r" in user_sql_by_name["selection_projection"]
    assert "JOIN ra_s AS s" in user_sql_by_name["join_projection"]
    assert "SELECT a, b FROM ra_r_extra" in user_sql_by_name["union_pipeline"]
