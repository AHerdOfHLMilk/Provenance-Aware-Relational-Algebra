"""Show how the SQL-rewriting middleware transforms queries."""

from provenance_ra.sql_rewriter import ProvenanceSQLRewriter


def main() -> None:
    rewriter = ProvenanceSQLRewriter()
    queries = [
        "SELECT city FROM users",
        "SELECT u.name, d.dept FROM users AS u JOIN dept AS d ON u.dept_id = d.id WHERE u.active = 1",
        "SELECT city FROM users UNION ALL SELECT city FROM customers",
    ]

    for query in queries:
        rewritten = rewriter.rewrite(query)
        print("Original SQL:")
        print(query)
        print("Rewritten SQL:")
        print(rewritten.sql)
        print("-" * 80)


if __name__ == "__main__":
    main()
