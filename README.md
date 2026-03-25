# Provenance-Aware SQL Rewriting Middleware

This repository implements a provenance-aware middleware for PostgreSQL.

The system takes a restricted SQL query, rewrites it to propagate provenance in a `_prov` column, executes the rewritten SQL on PostgreSQL, and optionally simplifies the returned Boolean formulas in Python.

The supported query subset is intentionally small:

- selection
- projection
- inner equijoin
- bag union (`UNION ALL`)

This is the architecture your team should treat as the main deliverable.

The repository also still contains an older in-memory relational algebra evaluator. Keep it as reference material and as a way to explain semiring semantics, but treat the PostgreSQL middleware as the primary system.

## 1. What This Project Is

This project is not a full database system.

It is a provenance-aware middleware layer:

1. A user writes a SQL query in a restricted subset.
2. Python parses the query into an AST using `sqlglot`.
3. Python rewrites the AST so the query carries provenance.
4. PostgreSQL executes the rewritten query.
5. Python optionally simplifies the returned provenance formulas for readability.

The output still contains the user-visible columns, but also includes:

- `_prov`: the provenance formula describing why the tuple appears

## 2. Why Provenance Matters

Provenance explains where a result tuple came from.

If a result was produced by joining tuple `r1` from relation `R` and tuple `s1` from relation `S`, then its provenance is:

```text
r1 AND s1
```

If the same result tuple can be produced in two different ways, provenance becomes:

```text
(r1 AND s1) OR (r2 AND s1)
```

That is why this project uses Boolean provenance:

- `AND` means two tuples are jointly required
- `OR` means multiple alternative derivations exist

## 3. How Semiring Fits In

The theory behind this project is the provenance semiring framework.

At a high level:

- join corresponds to multiplication
- projection merge corresponds to addition
- union corresponds to addition
- filtering removes tuples by mapping them to zero

For Boolean provenance:

- semiring addition is logical `OR`
- semiring multiplication is logical `AND`

In this repository, semiring appears in two ways:

### Explicit semiring usage

The older in-memory evaluator uses explicit semiring classes:

- [`src/provenance_ra/semiring.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/semiring.py)
- [`src/provenance_ra/evaluator.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/evaluator.py)

That part is useful for learning and for explaining the theory.

### Compiled semiring usage

The main middleware path does not call `Semiring.add()` and `Semiring.mul()` directly.

Instead, semiring semantics are compiled into SQL rewrite rules in:

- [`src/provenance_ra/sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/sql_rewriter.py)

Concretely:

- join becomes string concatenation with `AND`
- projection collapse becomes `string_agg(..., ' OR ')`
- `UNION ALL` merge becomes `string_agg(..., ' OR ')`

So semiring is still the mathematical foundation, but in the middleware it is realized as SQL rewriting.

## 4. Architecture Overview

The main execution path is:

```text
input SQL
  -> sqlglot parser
  -> provenance rewrite
  -> psycopg execution on PostgreSQL
  -> optional sympy simplification
  -> final result rows
```

The most important modules are:

- [`src/provenance_ra/sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/sql_rewriter.py)
- [`src/provenance_ra/middleware.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/middleware.py)
- [`src/provenance_ra/postgres.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/postgres.py)
- [`src/provenance_ra/lineage.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/lineage.py)

The benchmark for the real middleware architecture is:

- [`src/provenance_ra/pg_benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/pg_benchmark.py)

## 5. Repository Map

### Main middleware files

- [`src/provenance_ra/sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/sql_rewriter.py)
  - parses SQL with `sqlglot`
  - rewrites supported queries to carry `_prov`
  - enforces scope restrictions

- [`src/provenance_ra/middleware.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/middleware.py)
  - end-to-end API
  - rewrite query
  - execute on PostgreSQL
  - simplify provenance

- [`src/provenance_ra/postgres.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/postgres.py)
  - reads `PG*` environment variables
  - opens database connections using `psycopg`
  - fetches result rows as dictionaries

- [`src/provenance_ra/lineage.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/lineage.py)
  - simplifies raw provenance strings using `sympy`
  - converts expressions like `((r1 AND s1) OR (r2 AND s1))`
  - into cleaner forms like `s1 AND (r1 OR r2)`

- [`src/provenance_ra/pg_benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/pg_benchmark.py)
  - benchmarks the real PostgreSQL-backed middleware
  - compares plain SQL, rewrite time, provenance SQL, simplification time, and full end-to-end time

### PostgreSQL files

- [`sql/schema.sql`](/Users/jjtiong/Desktop/cs4221 gp/sql/schema.sql)
  - creates instrumented base tables
  - each base table has a `_prov` column

- [`sql/sample_data.sql`](/Users/jjtiong/Desktop/cs4221 gp/sql/sample_data.sql)
  - inserts a tiny hand-written dataset
  - useful for debugging and demos

- [`sql/baseline_queries.sql`](/Users/jjtiong/Desktop/cs4221 gp/sql/baseline_queries.sql)
  - plain SQL baselines
  - provenance-style rewritten examples

- [`sql/benchmark_data.sql`](/Users/jjtiong/Desktop/cs4221 gp/sql/benchmark_data.sql)
  - generates larger synthetic benchmark data directly in PostgreSQL

### Tests

- [`tests/test_sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/tests/test_sql_rewriter.py)
  - verifies rewrite rules
  - verifies rejected unsupported features

- [`tests/test_pg_benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/tests/test_pg_benchmark.py)
  - verifies benchmark query generation

- [`tests/test_evaluator.py`](/Users/jjtiong/Desktop/cs4221 gp/tests/test_evaluator.py)
  - tests the older in-memory reference evaluator

### Legacy / reference files

These are still useful, but they are not the main implementation:

- [`src/provenance_ra/semiring.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/semiring.py)
- [`src/provenance_ra/provenance.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/provenance.py)
- [`src/provenance_ra/relation.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/relation.py)
- [`src/provenance_ra/evaluator.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/evaluator.py)
- [`src/provenance_ra/benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/benchmark.py)

They are still valuable for:

- understanding semiring semantics directly
- small correctness examples
- explaining the theory in the paper

## 6. Supported SQL Subset

The middleware currently supports:

- `SELECT <columns> FROM <table>`
- `WHERE`
- inner `JOIN ... ON ...`
- `UNION ALL`
- subqueries in `FROM` / `JOIN` when aliased

The middleware currently rejects:

- `SELECT *`
- `DISTINCT`
- user-defined `GROUP BY`
- `HAVING`
- `ORDER BY`
- `LIMIT` / `OFFSET`
- outer joins
- user-written aggregate functions

That restriction is deliberate. It keeps the system aligned with the project scope.

## 7. Rewrite Rules

These rules are the core of the project.

### Base table scan

Every base relation is instrumented with a `_prov` column.

Example:

```sql
SELECT a, b FROM ra_r
```

becomes:

```sql
SELECT a, b, string_agg(DISTINCT ra_r._prov, ' OR ') AS _prov
FROM ra_r
GROUP BY a, b
```

### Selection

Selection does not change provenance.

The row either:

- survives the `WHERE` clause and keeps `_prov`
- or is filtered out entirely

### Join

Join combines provenance with `AND`.

Example:

```sql
SELECT r.a, s.c
FROM ra_r AS r
JOIN ra_s AS s ON r.b = s.b
```

becomes lineage terms of the form:

```text
(r._prov AND s._prov)
```

and if multiple derivations produce the same output tuple, they are merged with `OR`.

### Projection

Projection can collapse multiple source tuples into one output tuple.

Those derivations are merged with `OR`.

That is why projection rewrite always introduces grouping over projected columns.

### Union All

`UNION ALL` preserves bag semantics.

When the same output tuple appears from multiple branches, the middleware groups them and merges provenance with `OR`.

## 8. PostgreSQL Table Instrumentation

Each base table includes:

- a logical tuple ID such as `tuple_id`
- an instrumented provenance column `_prov`

For example:

```sql
CREATE TABLE ra_r (
    tuple_id TEXT PRIMARY KEY,
    _prov TEXT NOT NULL UNIQUE,
    a INTEGER NOT NULL,
    b INTEGER NOT NULL,
    probability DOUBLE PRECISION
);
```

The `_prov` value is the tuple’s event variable:

- `r1`
- `r2`
- `s1`
- `u1`

These are the atomic provenance symbols used to build formulas.

## 9. First-Time Setup

### Prerequisites

You need:

- Python 3.9+
- PostgreSQL running locally
- `psql`

Install Python dependencies:

```bash
python3 -m pip install -r requirements.txt
```

### Start PostgreSQL

On Homebrew/macOS:

```bash
brew services start postgresql@14
```

### Create the database

```bash
createdb provenance_ra
```

### Load schema and sample data

```bash
psql -d provenance_ra -f sql/schema.sql
psql -d provenance_ra -f sql/sample_data.sql
```

### Export connection variables

Run this in your terminal shell and replace the placeholders with your own local PostgreSQL settings:

```bash
export PGHOST=127.0.0.1
export PGPORT=5432
export PGDATABASE=provenance_ra
export PGUSER=<your_postgres_username>
export PGPASSWORD=<your_postgres_password_if_needed>
```

If your local PostgreSQL setup uses socket or trust authentication and does not need a password, run:

```bash
unset PGPASSWORD
```

Use [`.env.example`](/Users/jjtiong/Desktop/cs4221 gp/.env.example) as the template if you want to store the values somewhere.

## 10. First Commands Every Teammate Should Run

From the project root:

### 1. Run the tests

```bash
pytest
```

### 2. See rewrite-only behavior

```bash
PYTHONPATH=src python3 examples/middleware_demo.py
```

This prints:

- the original SQL
- the rewritten provenance SQL

### 3. Run a real query through PostgreSQL

```bash
PYTHONPATH=src python3 - <<'PY'
from provenance_ra.middleware import ProvenanceMiddleware

mw = ProvenanceMiddleware.from_env()
result = mw.run_provenance_query(
    "SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b"
)

print("Rewritten SQL:")
print(result.rewritten_sql)
print()
print("Rows:")
for row in result.rows:
    print(row)
PY
```

This is the first real end-to-end success path.

## 11. Understanding One Query End To End

Take this query:

```sql
SELECT r.a, s.c
FROM ra_r AS r
JOIN ra_s AS s ON r.b = s.b
```

The middleware processes it like this:

1. `sqlglot` parses it into an AST.
2. The rewriter detects:
   - projected columns: `r.a`, `s.c`
   - join inputs: `ra_r AS r`, `ra_s AS s`
   - join condition: `r.b = s.b`
3. The rewriter injects provenance logic:
   - join provenance term becomes `('(' || r._prov || ' AND ' || s._prov || ')')`
4. Since multiple join pairs may produce the same `(a, c)`, the result is grouped:
   - `GROUP BY r.a, s.c`
5. All derivation paths for the same output tuple are merged:
   - `string_agg(DISTINCT ..., ' OR ') AS _prov`
6. PostgreSQL executes the rewritten SQL.
7. Python optionally simplifies the resulting `_prov` formulas using `sympy`.

## 12. How To Read The Codebase

Read in this order:

1. [`README.md`](/Users/jjtiong/Desktop/cs4221 gp/README.md)
2. [`sql/schema.sql`](/Users/jjtiong/Desktop/cs4221 gp/sql/schema.sql)
3. [`src/provenance_ra/sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/sql_rewriter.py)
4. [`src/provenance_ra/middleware.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/middleware.py)
5. [`src/provenance_ra/postgres.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/postgres.py)
6. [`src/provenance_ra/lineage.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/lineage.py)
7. [`tests/test_sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/tests/test_sql_rewriter.py)
8. [`src/provenance_ra/pg_benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/pg_benchmark.py)

If you want the semiring theory afterward, then read:

9. [`src/provenance_ra/semiring.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/semiring.py)
10. [`src/provenance_ra/evaluator.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/evaluator.py)

## 13. How Benchmarking Works

The primary benchmark for the current system is:

- [`src/provenance_ra/pg_benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/pg_benchmark.py)

Run it like this:

```bash
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 5000 --trials 5
```

### What it measures

- `plain_sql_ms`
  - plain PostgreSQL query time without provenance

- `rewrite_ms`
  - Python time to parse and rewrite the query

- `provenance_sql_ms`
  - PostgreSQL time to execute the rewritten provenance-aware SQL

- `simplify_ms`
  - Python time to simplify the provenance formulas

- `end_to_end_ms`
  - total middleware-style time for rewrite + execute + simplify

- `overhead_x`
  - ratio of `end_to_end_ms / plain_sql_ms`

- `result_rows`
  - number of output tuples returned

### Why simplification matters

PostgreSQL can generate correct provenance strings quickly enough for small workloads, but the Python simplification step can become expensive.

That is an important result, not a bug. It is a meaningful performance tradeoff for the paper.

## 14. Why There Are Two Benchmark Files

There are two benchmark modules:

- [`src/provenance_ra/pg_benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/pg_benchmark.py)
  - benchmark for the real middleware system
  - this is the one you should use in the paper

- [`src/provenance_ra/benchmark.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/benchmark.py)
  - benchmark for the older in-memory reference evaluator
  - useful for theory demos and internal comparison

If you need only one benchmark for the paper, use `pg_benchmark.py`.

## 15. Test Suite

Run everything:

```bash
pytest
```

What the tests cover:

- rewrite correctness
- benchmark query generation
- in-memory semiring evaluator correctness

What the tests do not yet cover:

- full end-to-end PostgreSQL integration assertions inside pytest

That would be a good next extension if your team wants stronger automated validation.

## 16. Recommended Team Workflow

Use [`TEAM_GUIDE.md`](/Users/jjtiong/Desktop/cs4221 gp/TEAM_GUIDE.md) as the work split reference.

Suggested focus:

- Person 1
  - SQL rewrite logic
  - unsupported-case handling

- Person 2
  - provenance simplification
  - correctness examples

- Person 3
  - PostgreSQL setup
  - benchmark runs
  - experiment tables

- Person 4
  - documentation
  - methodology section
  - performance evaluation section

## 17. Current Limitations

Be explicit about these in the paper:

- provenance is represented as text formulas, not a custom PostgreSQL type
- simplification is done in Python, not in PostgreSQL
- only a restricted SQL subset is supported
- no aggregation semantics beyond projection-induced grouping
- large join results can make simplification expensive

These are acceptable limitations for a 3-week academic project.

## 18. Troubleshooting

### PostgreSQL connection fails

Check that the server is running:

```bash
pg_isready
```

If needed:

```bash
brew services start postgresql@14
```

### `role "... does not exist"`

Your PostgreSQL username is wrong.

Check the correct user and export:

```bash
export PGUSER=<your_postgres_username>
```

### Database exists in pgAdmin but Python cannot connect

Make sure the same terminal running Python has:

```bash
export PGHOST=127.0.0.1
export PGPORT=5432
export PGDATABASE=provenance_ra
export PGUSER=<your_postgres_username>
```

### Benchmark overwrote my sample data

If you used:

```bash
--prepare-data
```

then the benchmark truncated and repopulated:

- `ra_r`
- `ra_s`
- `ra_r_extra`

Reload sample data if needed:

```bash
psql -d provenance_ra -f sql/sample_data.sql
```

## 19. Paper Positioning

A clean way to describe the project in the paper is:

“We implemented a provenance-aware middleware for PostgreSQL that rewrites a restricted SQL subset into provenance-carrying SQL under bag semantics, executes the rewritten query on PostgreSQL, and simplifies the resulting Boolean lineage formulas in Python.”

That sentence matches the actual codebase.
