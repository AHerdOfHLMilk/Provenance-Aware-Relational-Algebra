"""Small end-to-end probabilistic query demo for the PostgreSQL middleware."""

from provenance_ra.middleware import ProvenanceMiddleware


def main() -> None:
    middleware = ProvenanceMiddleware.from_env()
    result = middleware.run_probabilistic_query(
        "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b"
    )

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


if __name__ == "__main__":
    main()
