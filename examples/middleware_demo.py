"""Show how the SQL-rewriting middleware transforms queries."""

from provenance_ra.sql_rewriter import ProvenanceSQLRewriter


def main() -> None:
    rewriter = ProvenanceSQLRewriter()
    queries = [
        # Projection — duplicates collapsed via OR
        (
            "Projection (collapses duplicates with OR)",
            "SELECT city FROM users",
        ),
        # Selection — filter passes through, provenance unchanged
        (
            "Selection (WHERE passes through, provenance unchanged)",
            "SELECT u.name, d.dept FROM users AS u JOIN dept AS d ON u.dept_id = d.id WHERE u.active = 1",
        ),
        # UNION ALL — branches merged with OR
        (
            "UNION ALL (branches merged with OR)",
            "SELECT city FROM users UNION ALL SELECT city FROM customers",
        ),
        # Cross product — Cartesian product, provenance joined with AND
        (
            "CROSS JOIN (Cartesian product — provenance joined with AND)",
            "SELECT r.a, s.b FROM ra_r AS r CROSS JOIN ra_s AS s",
        ),
        # Deduplication — SELECT DISTINCT maps every tuple to 'true'
        (
            "SELECT DISTINCT (deduplication — every tuple gets annotation 'true')",
            "SELECT DISTINCT a FROM ra_r",
        ),
    ]

    for label, query in queries:
        rewritten = rewriter.rewrite(query)
        print(f"=== {label} ===")
        print("Original SQL:")
        print(f"  {query}")
        print("Rewritten SQL:")
        print(f"  {rewritten.sql}")
        print()


if __name__ == "__main__":
    main()
