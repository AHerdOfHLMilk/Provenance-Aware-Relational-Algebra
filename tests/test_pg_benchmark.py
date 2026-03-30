"""Tests for PostgreSQL benchmark query generation and artifact formatting."""

from provenance_ra.pg_benchmark import (
    BenchmarkRunConfig,
    build_benchmark_artifact,
    build_default_query_specs,
    format_benchmark_markdown,
)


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


def test_build_benchmark_artifact_records_config_and_report() -> None:
    config = BenchmarkRunConfig(
        trials=3,
        prepare_data=True,
        row_count=5000,
        probabilistic=False,
        label="course_submission",
    )
    artifact = build_benchmark_artifact(
        {
            "selection_projection": {
                "plain_sql_ms": 1.0,
                "rewrite_ms": 0.1,
                "provenance_sql_ms": 1.5,
                "simplify_ms": 0.2,
                "end_to_end_ms": 1.8,
                "overhead_x": 1.8,
                "result_rows": 12,
                "avg_prov_chars": 4.0,
                "max_prov_chars": 9,
                "avg_event_vars": 1.0,
                "max_event_vars": 2,
            }
        },
        config=config,
    )

    assert artifact["config"]["label"] == "course_submission"
    assert artifact["config"]["row_count"] == 5000
    assert "generated_at_utc" in artifact
    assert "selection_projection" in artifact["report"]


def test_format_benchmark_markdown_includes_probabilistic_columns_when_enabled() -> None:
    config = BenchmarkRunConfig(
        trials=5,
        prepare_data=False,
        row_count=2000,
        probabilistic=True,
    )
    artifact = build_benchmark_artifact(
        {
            "join_projection": {
                "plain_sql_ms": 2.0,
                "rewrite_ms": 0.2,
                "provenance_sql_ms": 3.5,
                "simplify_ms": 0.4,
                "end_to_end_ms": 4.0,
                "overhead_x": 2.0,
                "result_rows": 8,
                "avg_prov_chars": 12.0,
                "max_prov_chars": 24,
                "avg_event_vars": 2.0,
                "max_event_vars": 4,
                "probability_lookup_ms": 0.5,
                "probability_eval_ms": 0.7,
                "probabilistic_end_to_end_ms": 5.3,
                "probabilistic_overhead_x": 2.65,
                "avg_probability": 0.42,
                "min_probability": 0.1,
                "max_probability": 0.8,
            }
        },
        config=config,
    )

    markdown = format_benchmark_markdown(artifact)

    assert "# Benchmark Results" in markdown
    assert "probability_lookup_ms" in markdown
    assert "probabilistic_end_to_end_ms" in markdown
    assert "| join_projection | 2.0 | 0.2 | 3.5 |" in markdown
