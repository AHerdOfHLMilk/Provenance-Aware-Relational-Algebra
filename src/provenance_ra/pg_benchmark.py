"""PostgreSQL-backed benchmark for the provenance middleware.

This benchmark measures the system that now matters for the project:

- plain PostgreSQL execution without provenance
- SQL rewriting time in Python
- rewritten PostgreSQL execution with provenance
- optional provenance simplification time in Python
- full end-to-end middleware-style runtime on a persistent connection

The plain-SQL baseline is intentionally grouped to the same output granularity as
the provenance query. That makes the comparison fairer than benchmarking against
the raw bag-output query, because the provenance path always returns one row per
distinct output tuple with an annotation.
"""

from __future__ import annotations

import argparse
import statistics
import time
from dataclasses import dataclass
from typing import Any, Callable

import psycopg
from psycopg.rows import dict_row

from .lineage import analyze_result_rows, simplify_result_rows
from .postgres import PostgresConfig, discover_instrumented_probability_tables, fetch_event_probabilities
from .probability import analyze_probability_rows, annotate_rows_with_probability, collect_row_event_variables
from .sql_rewriter import ProvenanceSQLRewriter


@dataclass(frozen=True)
class QueryBenchmarkSpec:
    """One benchmark workload consisting of user SQL and a fair plain baseline."""

    name: str
    user_sql: str
    plain_sql: str


def build_default_query_specs(threshold: int) -> list[QueryBenchmarkSpec]:
    """Return representative workloads for the supported operator subset."""

    return [
        QueryBenchmarkSpec(
            name="selection_projection",
            user_sql=f"SELECT a, b FROM ra_r WHERE a >= {threshold}",
            plain_sql=(
                f"SELECT a, b, COUNT(*) AS multiplicity "
                f"FROM ra_r WHERE a >= {threshold} "
                f"GROUP BY a, b"
            ),
        ),
        QueryBenchmarkSpec(
            name="join_projection",
            user_sql="SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b",
            plain_sql=(
                "SELECT r.a, s.c, COUNT(*) AS multiplicity "
                "FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b "
                "GROUP BY r.a, s.c"
            ),
        ),
        QueryBenchmarkSpec(
            name="union_pipeline",
            user_sql=(
                f"SELECT a, b FROM ra_r WHERE a >= {threshold} "
                "UNION ALL "
                "SELECT a, b FROM ra_r_extra"
            ),
            plain_sql=(
                "SELECT a, b, COUNT(*) AS multiplicity "
                "FROM ("
                f"SELECT a, b FROM ra_r WHERE a >= {threshold} "
                "UNION ALL "
                "SELECT a, b FROM ra_r_extra"
                ") AS unioned_rows "
                "GROUP BY a, b"
            ),
        ),
    ]


def prepare_benchmark_data(connection: psycopg.Connection[Any], row_count: int) -> None:
    """Populate PostgreSQL tables with synthetic benchmark data.

    This mirrors the formulas in `sql/benchmark_data.sql`, but runs through
    psycopg so the benchmark can be launched from Python directly.
    """

    a_space = max(5, row_count // 10)
    b_space = max(10, row_count // 20)
    c_space = max(11, row_count)

    with connection.cursor() as cursor:
        cursor.execute("TRUNCATE TABLE ra_r, ra_s, ra_r_extra")

        cursor.execute(
            """
            INSERT INTO ra_r (tuple_id, _prov, a, b, probability)
            SELECT
                'r' || gs::TEXT,
                'r' || gs::TEXT,
                gs %% %s,
                gs %% %s,
                ((gs %% 90) + 5) / 100.0
            FROM generate_series(1, %s) AS gs
            """,
            (a_space, b_space, row_count),
        )

        cursor.execute(
            """
            INSERT INTO ra_s (tuple_id, _prov, b, c, probability)
            SELECT
                's' || gs::TEXT,
                's' || gs::TEXT,
                gs %% %s,
                (gs * 7) %% %s,
                ((gs %% 80) + 10) / 100.0
            FROM generate_series(1, %s) AS gs
            """,
            (b_space, c_space, row_count),
        )

        cursor.execute(
            """
            INSERT INTO ra_r_extra (tuple_id, _prov, a, b, probability)
            SELECT
                'u' || gs::TEXT,
                'u' || gs::TEXT,
                (gs + 3) %% %s,
                gs %% %s,
                ((gs %% 70) + 15) / 100.0
            FROM generate_series(1, %s) AS gs
            """,
            (a_space, b_space, row_count),
        )

        cursor.execute("ANALYZE ra_r")
        cursor.execute("ANALYZE ra_s")
        cursor.execute("ANALYZE ra_r_extra")

    connection.commit()


def _measure_ms(trials: int, action: Callable[[], Any]) -> tuple[float, Any]:
    """Run an action repeatedly and return average milliseconds plus its last result."""

    timings: list[float] = []
    last_result: Any = None
    for _ in range(trials):
        start = time.perf_counter()
        last_result = action()
        end = time.perf_counter()
        timings.append((end - start) * 1000.0)
    return statistics.mean(timings), last_result


def _fetch_all(connection: psycopg.Connection[Any], sql: str) -> list[dict[str, Any]]:
    """Execute a read-only SQL query and return all rows as dictionaries."""

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(sql)
        return list(cursor.fetchall())


def run_pg_benchmark(
    *,
    trials: int = 5,
    prepare_data: bool = False,
    row_count: int = 5000,
    include_probability: bool = False,
) -> dict[str, dict[str, float | int]]:
    """Run the PostgreSQL-backed benchmark and return a structured report."""

    if trials <= 0:
        raise ValueError("trials must be positive.")
    if row_count <= 0:
        raise ValueError("row_count must be positive.")

    config = PostgresConfig.from_env()
    rewriter = ProvenanceSQLRewriter()

    with psycopg.connect(**config.to_connection_kwargs()) as connection:
        if prepare_data:
            prepare_benchmark_data(connection, row_count)

        threshold = max(1, row_count // 12)
        specs = build_default_query_specs(threshold)
        instrumented_tables = (
            discover_instrumented_probability_tables(connection)
            if include_probability
            else []
        )

        report: dict[str, dict[str, float | int]] = {}
        for spec in specs:
            rewrite_ms, rewritten = _measure_ms(trials, lambda: rewriter.rewrite(spec.user_sql))

            plain_sql_ms, plain_rows = _measure_ms(trials, lambda: _fetch_all(connection, spec.plain_sql))
            provenance_sql_ms, provenance_rows = _measure_ms(
                trials,
                lambda: _fetch_all(connection, rewritten.sql),
            )
            simplify_ms, simplified_rows = _measure_ms(
                trials,
                lambda: simplify_result_rows(provenance_rows, prov_column=rewriter.prov_column),
            )
            end_to_end_ms, _end_to_end_rows = _measure_ms(
                trials,
                lambda: simplify_result_rows(
                    _fetch_all(connection, rewriter.rewrite(spec.user_sql).sql),
                    prov_column=rewriter.prov_column,
                ),
            )
            lineage_analysis = analyze_result_rows(simplified_rows, prov_column=rewriter.prov_column).to_dict()

            if len(plain_rows) != len(simplified_rows):
                raise ValueError(
                    f"Row-count mismatch for benchmark '{spec.name}': "
                    f"plain={len(plain_rows)}, provenance={len(simplified_rows)}"
                )

            metrics: dict[str, float | int] = {
                "plain_sql_ms": round(plain_sql_ms, 3),
                "rewrite_ms": round(rewrite_ms, 3),
                "provenance_sql_ms": round(provenance_sql_ms, 3),
                "simplify_ms": round(simplify_ms, 3),
                "end_to_end_ms": round(end_to_end_ms, 3),
                "overhead_x": round(end_to_end_ms / plain_sql_ms, 3) if plain_sql_ms else 0.0,
                "result_rows": len(simplified_rows),
                "avg_prov_chars": lineage_analysis["avg_expression_length"],
                "max_prov_chars": lineage_analysis["max_expression_length"],
                "avg_event_vars": lineage_analysis["avg_variable_count"],
                "max_event_vars": lineage_analysis["max_variable_count"],
            }
            if include_probability:
                event_names = collect_row_event_variables(simplified_rows, prov_column=rewriter.prov_column)
                probability_lookup_ms, event_probabilities = _measure_ms(
                    trials,
                    lambda: fetch_event_probabilities(
                        connection,
                        event_names,
                        instrumented_tables=instrumented_tables,
                    ),
                )
                probability_eval_ms, probabilistic_rows = _measure_ms(
                    trials,
                    lambda: annotate_rows_with_probability(
                        simplified_rows,
                        event_probabilities,
                        prov_column=rewriter.prov_column,
                    ),
                )

                def _probabilistic_pipeline() -> list[dict[str, Any]]:
                    pipeline_rows = simplify_result_rows(
                        _fetch_all(connection, rewriter.rewrite(spec.user_sql).sql),
                        prov_column=rewriter.prov_column,
                    )
                    pipeline_probabilities = fetch_event_probabilities(
                        connection,
                        collect_row_event_variables(pipeline_rows, prov_column=rewriter.prov_column),
                        instrumented_tables=instrumented_tables,
                    )
                    return annotate_rows_with_probability(
                        pipeline_rows,
                        pipeline_probabilities,
                        prov_column=rewriter.prov_column,
                    )

                probabilistic_end_to_end_ms, end_to_end_probability_rows = _measure_ms(
                    trials,
                    _probabilistic_pipeline,
                )
                probability_analysis = analyze_probability_rows(end_to_end_probability_rows).to_dict()
                metrics.update(
                    {
                        "probability_lookup_ms": round(probability_lookup_ms, 3),
                        "probability_eval_ms": round(probability_eval_ms, 3),
                        "probabilistic_end_to_end_ms": round(probabilistic_end_to_end_ms, 3),
                        "probabilistic_overhead_x": round(probabilistic_end_to_end_ms / plain_sql_ms, 3)
                        if plain_sql_ms
                        else 0.0,
                        "avg_probability": probability_analysis["avg_probability"],
                        "min_probability": probability_analysis["min_probability"],
                        "max_probability": probability_analysis["max_probability"],
                    }
                )

            report[spec.name] = metrics

        return report


def main() -> None:
    """CLI entry point used by `python -m provenance_ra.pg_benchmark`."""

    parser = argparse.ArgumentParser(description="Run the PostgreSQL-backed provenance benchmark.")
    parser.add_argument("--trials", type=int, default=5, help="Number of timing trials.")
    parser.add_argument(
        "--prepare-data",
        action="store_true",
        help="Truncate and repopulate ra_r, ra_s, and ra_r_extra with synthetic benchmark data.",
    )
    parser.add_argument(
        "--rows",
        type=int,
        default=5000,
        help="Number of synthetic rows per base relation when --prepare-data is used.",
    )
    parser.add_argument(
        "--probabilistic",
        action="store_true",
        help="Also evaluate tuple probabilities from the generated lineage formulas.",
    )
    args = parser.parse_args()

    report = run_pg_benchmark(
        trials=args.trials,
        prepare_data=args.prepare_data,
        row_count=args.rows,
        include_probability=args.probabilistic,
    )

    print("PostgreSQL benchmark report (average milliseconds)")
    print(
        f"prepare_data={args.prepare_data}, rows={args.rows}, "
        f"trials={args.trials}, probabilistic={args.probabilistic}"
    )
    for query_name, metrics in report.items():
        parts = [
            f"plain={metrics['plain_sql_ms']} ms",
            f"rewrite={metrics['rewrite_ms']} ms",
            f"prov_sql={metrics['provenance_sql_ms']} ms",
            f"simplify={metrics['simplify_ms']} ms",
            f"end_to_end={metrics['end_to_end_ms']} ms",
            f"overhead={metrics['overhead_x']}x",
            f"rows={metrics['result_rows']}",
            f"avg_chars={metrics['avg_prov_chars']}",
            f"max_chars={metrics['max_prov_chars']}",
            f"avg_vars={metrics['avg_event_vars']}",
            f"max_vars={metrics['max_event_vars']}",
        ]
        if args.probabilistic:
            parts.extend(
                [
                    f"prob_lookup={metrics['probability_lookup_ms']} ms",
                    f"prob_eval={metrics['probability_eval_ms']} ms",
                    f"prob_end_to_end={metrics['probabilistic_end_to_end_ms']} ms",
                    f"prob_overhead={metrics['probabilistic_overhead_x']}x",
                    f"avg_prob={metrics['avg_probability']}",
                    f"min_prob={metrics['min_probability']}",
                    f"max_prob={metrics['max_probability']}",
                ]
            )
        print(f"- {query_name}: " + ", ".join(parts))


if __name__ == "__main__":
    main()
