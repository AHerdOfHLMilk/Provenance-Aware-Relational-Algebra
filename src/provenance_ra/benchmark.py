"""Simple benchmark harness for the course project.

The benchmark intentionally compares only what the project can explain clearly:

- Python evaluator under natural-number annotations
- Python evaluator under positive-Boolean provenance annotations

PostgreSQL measurements are expected to be collected separately using the SQL
files in /sql and `EXPLAIN ANALYZE`.
"""

from __future__ import annotations

import argparse
import statistics
import time
from typing import Any

from .algebra import Join, Projection, Selection, UnionAll, greater_than_or_equal, table
from .evaluator import Evaluator
from .provenance import fresh_event_annotations
from .relation import Relation
from .semiring import NaturalSemiring, PositiveBooleanSemiring, Semiring


def _build_catalog(
    semiring: Semiring[Any],
    row_count: int,
    join_key_space: int,
) -> dict[str, Relation]:
    """Create synthetic relations with duplicates and moderate join overlap."""

    r_rows = []
    s_rows = []
    r_extra_rows = []

    for index in range(row_count):
        r_rows.append((index % max(5, row_count // 10), index % join_key_space))
        s_rows.append((index % join_key_space, (index * 7) % max(11, row_count)))
        r_extra_rows.append(((index + 3) % max(5, row_count // 10), index % join_key_space))

    if isinstance(semiring, NaturalSemiring):
        return {
            "R": Relation.from_tuples(("a", "b"), r_rows, semiring, name="R"),
            "S": Relation.from_tuples(("b", "c"), s_rows, semiring, name="S"),
            "R_EXTRA": Relation.from_tuples(("a", "b"), r_extra_rows, semiring, name="R_EXTRA"),
        }

    if isinstance(semiring, PositiveBooleanSemiring):
        return {
            "R": Relation.from_tuples(
                ("a", "b"),
                r_rows,
                semiring,
                annotations=fresh_event_annotations(len(r_rows), prefix="r"),
                name="R",
            ),
            "S": Relation.from_tuples(
                ("b", "c"),
                s_rows,
                semiring,
                annotations=fresh_event_annotations(len(s_rows), prefix="s"),
                name="S",
            ),
            "R_EXTRA": Relation.from_tuples(
                ("a", "b"),
                r_extra_rows,
                semiring,
                annotations=fresh_event_annotations(len(r_extra_rows), prefix="u"),
                name="R_EXTRA",
            ),
        }

    raise TypeError(f"Unsupported semiring for benchmark: {type(semiring)!r}")


def _query_bundle(threshold: int) -> dict[str, Any]:
    """Return representative queries for the supported operator subset."""

    selection_projection = Projection(
        Selection(table("R"), greater_than_or_equal("a", threshold)),
        ("a", "b"),
    )

    join_projection = Projection(
        Join(table("R"), table("S"), on=(("b", "b"),)),
        ("a", "c"),
    )

    union_query = UnionAll(
        selection_projection,
        Projection(table("R_EXTRA"), ("a", "b")),
    )

    return {
        "selection_projection": selection_projection,
        "join_projection": join_projection,
        "union_pipeline": union_query,
    }


def _time_query(semiring: Semiring[Any], query: Any, row_count: int, join_key_space: int, trials: int) -> float:
    """Measure average runtime in milliseconds."""

    timings_ms: list[float] = []
    for _ in range(trials):
        catalog = _build_catalog(semiring, row_count, join_key_space)
        evaluator = Evaluator(semiring, catalog)
        start = time.perf_counter()
        evaluator.evaluate(query)
        end = time.perf_counter()
        timings_ms.append((end - start) * 1000.0)
    return statistics.mean(timings_ms)


def run_benchmark(row_count: int = 200, join_key_space: int = 25, trials: int = 5) -> dict[str, dict[str, float]]:
    """Run the benchmark and return a nested dictionary of timings."""

    threshold = max(1, row_count // 12)
    queries = _query_bundle(threshold)
    natural = NaturalSemiring()
    provenance = PositiveBooleanSemiring()

    report: dict[str, dict[str, float]] = {}
    for query_name, query in queries.items():
        report[query_name] = {
            "natural_ms": round(_time_query(natural, query, row_count, join_key_space, trials), 3),
            "provenance_ms": round(
                _time_query(provenance, query, row_count, join_key_space, trials),
                3,
            ),
        }
    return report


def main() -> None:
    """CLI entry point used by `python -m provenance_ra.benchmark`."""

    parser = argparse.ArgumentParser(description="Run the provenance-aware RA benchmark.")
    parser.add_argument("--rows", type=int, default=200, help="Number of synthetic rows per base relation.")
    parser.add_argument("--join-keys", type=int, default=25, help="Number of distinct join keys.")
    parser.add_argument("--trials", type=int, default=5, help="Number of timing trials.")
    args = parser.parse_args()

    report = run_benchmark(row_count=args.rows, join_key_space=args.join_keys, trials=args.trials)

    print("Benchmark report (average milliseconds)")
    print(f"rows={args.rows}, join_keys={args.join_keys}, trials={args.trials}")
    for query_name, timings in report.items():
        print(
            f"- {query_name}: natural={timings['natural_ms']} ms, "
            f"provenance={timings['provenance_ms']} ms"
        )


if __name__ == "__main__":
    main()
