"""Presentation-ready end-to-end demo for the final project deliverable."""

from __future__ import annotations

from provenance_ra.middleware import ProvenanceMiddleware


def _print_section(title: str) -> None:
    print("=" * 80)
    print(title)
    print("=" * 80)


def _print_rows(rows: list[dict[str, object]]) -> None:
    for row in rows:
        print(row)


def main() -> None:
    middleware = ProvenanceMiddleware.from_env()

    scenarios = [
        (
            "Projection Demo",
            "Shows how projection groups duplicate output tuples and merges lineage with OR.",
            "SELECT a FROM ra_r",
            False,
        ),
        (
            "Join Demo",
            "Shows how join combines base tuple provenance with AND before projection grouping.",
            "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b",
            False,
        ),
        (
            "Probabilistic Demo",
            "Shows exact tuple probabilities under tuple-independent semantics.",
            "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b",
            True,
        ),
    ]

    for title, description, sql, probabilistic in scenarios:
        _print_section(title)
        print(description)
        print()
        print("Original SQL:")
        print(sql)
        print()

        if probabilistic:
            result = middleware.run_probabilistic_query(sql)
            print("Rewritten SQL:")
            print(result.rewritten_sql)
            print()
            print("Resolved event probabilities:")
            for event_name, probability in sorted(result.event_probabilities.items()):
                print(f"  {event_name}: {probability}")
            print()
            print("Rows:")
            _print_rows(result.rows)
            print()
            print("Lineage analysis:", result.lineage_analysis)
            print("Probability analysis:", result.probability_analysis)
        else:
            result = middleware.run_provenance_query(sql)
            print("Rewritten SQL:")
            print(result.rewritten_sql)
            print()
            print("Rows:")
            _print_rows(result.rows)
            print()
            print("Lineage analysis:", result.lineage_analysis)

        print()


if __name__ == "__main__":
    main()
