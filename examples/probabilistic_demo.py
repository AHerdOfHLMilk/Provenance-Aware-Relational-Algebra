"""Small end-to-end probabilistic query demo for the PostgreSQL middleware."""

from provenance_ra.middleware import ProvenanceMiddleware


def _run_query(middleware: ProvenanceMiddleware, label: str, sql: str) -> None:
    result = middleware.run_probabilistic_query(sql)
    print(f"=== {label} ===")
    print("Rewritten SQL:")
    print(result.rewritten_sql)
    print()
    print("Resolved event probabilities:")
    for event_name, probability in sorted(result.event_probabilities.items()):
        print(f"  {event_name} -> {probability}")
    print()
    print("Rows:")
    for row in result.rows:
        print(row)
    print()
    print("Lineage analysis:", result.lineage_analysis)
    print("Probability analysis:", result.probability_analysis)
    print()


def main() -> None:
    middleware = ProvenanceMiddleware.from_env()

    _run_query(
        middleware,
        "Join (r.b = s.b)",
        "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b",
    )

    _run_query(
        middleware,
        "Cross product (Cartesian product — all pairs, AND provenance)",
        "SELECT r.a, s.c FROM ra_r AS r CROSS JOIN ra_s AS s",
    )

    _run_query(
        middleware,
        "Deduplication (SELECT DISTINCT — every output tuple gets annotation 'true')",
        "SELECT DISTINCT a FROM ra_r",
    )


if __name__ == "__main__":
    main()
