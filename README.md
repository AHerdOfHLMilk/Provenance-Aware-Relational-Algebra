# Provenance-Aware SQL Rewriting Middleware

This repository implements a provenance-aware middleware for PostgreSQL.

The system takes a restricted SQL query, rewrites it to propagate provenance in a `_prov` column, executes the rewritten SQL on PostgreSQL, and optionally:

- simplifies the returned Boolean formulas in Python
- evaluates exact tuple probabilities under tuple-independent probabilistic database semantics

The supported query subset is intentionally small:

- selection
- projection
- inner equijoin
- cross product (`CROSS JOIN`)
- bag union (`UNION ALL`)
- deduplication (`SELECT DISTINCT`)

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
- `_prob`: the exact tuple probability when the probabilistic path is used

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

## 2A. Probabilistic Database Support

The middleware now supports tuple-independent probabilistic databases.

This means:

- every base tuple has a provenance variable in `_prov`
- every base tuple has an independent probability in the `probability` column
- the rewritten query produces a Boolean lineage formula
- Python evaluates the probability of that formula exactly

For example:

```text
(r1 AND s1) OR (r2 AND s1)
```

with:

- `P(r1) = 0.4`
- `P(r2) = 0.6`
- `P(s1) = 0.9`

produces:

```text
P((r1 AND s1) OR (r2 AND s1)) = 0.684
```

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

- [`src/provenance_ra/semiring.py`](src/provenance_ra/semiring.py)
- [`src/provenance_ra/evaluator.py`](src/provenance_ra/evaluator.py)

That part is useful for learning and for explaining the theory.

### Compiled semiring usage

The main middleware path does not call `Semiring.add()` and `Semiring.mul()` directly.

Instead, semiring semantics are compiled into SQL rewrite rules in:

- [`src/provenance_ra/sql_rewriter.py`](src/provenance_ra/sql_rewriter.py)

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
  -> optional exact probability evaluation
  -> final result rows
```

The most important modules are:

- [`src/provenance_ra/sql_rewriter.py`](src/provenance_ra/sql_rewriter.py)
- [`src/provenance_ra/middleware.py`](src/provenance_ra/middleware.py)
- [`src/provenance_ra/postgres.py`](src/provenance_ra/postgres.py)
- [`src/provenance_ra/lineage.py`](src/provenance_ra/lineage.py)

The benchmark for the real middleware architecture is:

- [`src/provenance_ra/pg_benchmark.py`](src/provenance_ra/pg_benchmark.py)

## 5. Repository Map

### Main middleware files

- [`src/provenance_ra/sql_rewriter.py`](src/provenance_ra/sql_rewriter.py)
  - parses SQL with `sqlglot`
  - rewrites supported queries to carry `_prov`
  - enforces scope restrictions

- [`src/provenance_ra/middleware.py`](src/provenance_ra/middleware.py)
  - end-to-end API
  - rewrite query
  - execute on PostgreSQL
  - simplify provenance

- [`src/provenance_ra/postgres.py`](src/provenance_ra/postgres.py)
  - reads `PG*` environment variables
  - opens database connections using `psycopg`
  - fetches result rows as dictionaries

- [`src/provenance_ra/lineage.py`](src/provenance_ra/lineage.py)
  - simplifies raw provenance strings using `sympy`
  - converts expressions like `((r1 AND s1) OR (r2 AND s1))`
  - into cleaner forms like `s1 AND (r1 OR r2)`

- [`src/provenance_ra/probability.py`](src/provenance_ra/probability.py)
  - converts textual lineage into an internal Boolean formula
  - computes exact tuple probabilities
  - summarizes probability statistics for experiments

- [`src/provenance_ra/pg_benchmark.py`](src/provenance_ra/pg_benchmark.py)
  - benchmarks the real PostgreSQL-backed middleware
  - compares plain SQL, rewrite time, provenance SQL, simplification time, probability evaluation, and full end-to-end time

### PostgreSQL files

- [`sql/schema.sql`](sql/schema.sql)
  - creates instrumented base tables
  - each base table has a `_prov` column

- [`sql/sample_data.sql`](sql/sample_data.sql)
  - inserts a tiny hand-written dataset
  - useful for debugging and demos

- [`sql/baseline_queries.sql`](sql/baseline_queries.sql)
  - plain SQL baselines
  - provenance-style rewritten examples

- [`sql/benchmark_data.sql`](sql/benchmark_data.sql)
  - generates larger synthetic benchmark data directly in PostgreSQL

### Tests

- [`tests/test_lineage.py`](tests/test_lineage.py)
  - verifies provenance parsing, simplification, and lineage-size metrics

- [`tests/test_probability.py`](tests/test_probability.py)
  - verifies exact probability computation on Boolean lineage formulas

- [`tests/test_middleware_probability.py`](tests/test_middleware_probability.py)
  - tests the probabilistic middleware path using a fake executor

- [`tests/test_sql_rewriter.py`](tests/test_sql_rewriter.py)
  - verifies rewrite rules
  - verifies rejected unsupported features

- [`tests/test_pg_benchmark.py`](tests/test_pg_benchmark.py)
  - verifies benchmark query generation

- [`tests/test_postgres_probabilistic_integration.py`](tests/test_postgres_probabilistic_integration.py)
  - optional live PostgreSQL integration tests for provenance and tuple probabilities

- [`tests/test_evaluator.py`](tests/test_evaluator.py)
  - tests the older in-memory reference evaluator

### Legacy / reference files

These are still useful, but they are not the main implementation:

- [`src/provenance_ra/semiring.py`](src/provenance_ra/semiring.py)
- [`src/provenance_ra/provenance.py`](src/provenance_ra/provenance.py)
- [`src/provenance_ra/relation.py`](src/provenance_ra/relation.py)
- [`src/provenance_ra/evaluator.py`](src/provenance_ra/evaluator.py)
- [`src/provenance_ra/benchmark.py`](src/provenance_ra/benchmark.py)

They are still valuable for:

- understanding semiring semantics directly
- small correctness examples
- explaining the theory in the paper

## 6. Supported SQL Subset

The middleware currently supports:

- `SELECT <columns> FROM <table>`
- `WHERE`
- inner `JOIN ... ON ...`
- `CROSS JOIN`
- `UNION ALL`
- `SELECT DISTINCT`
- subqueries in `FROM` / `JOIN` when aliased

The middleware currently rejects:

- `SELECT *`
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

### Cross product

`CROSS JOIN` pairs every tuple from the left relation with every tuple from the right relation.

Provenance is combined with `AND`, identical to equijoin — there is just no `ON` filter.

Example:

```sql
SELECT r.a, s.b
FROM ra_r AS r
CROSS JOIN ra_s AS s
```

produces lineage terms of the form:

```text
(r._prov AND s._prov)
```

for every pair. Multiple pairs producing the same `(a, b)` are merged with `OR`.

### Deduplication

`SELECT DISTINCT` maps every output tuple to the semiring one (`true`), collapsing all provenance.

Example:

```sql
SELECT DISTINCT a FROM ra_r
```

becomes:

```sql
SELECT a, 'true' AS _prov
FROM ra_r
GROUP BY a
```

This reflects the theoretical result that deduplication discards annotation structure — a tuple either exists in the set or it does not.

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

Use [`.env.example`](.env.example) as the template if you want to store the values somewhere.

## 10. First Commands Every Teammate Should Run

From the project root:

### 1. Run the tests

```bash
python -m pytest -q
```

To include the live PostgreSQL integration tests:

```bash
RUN_POSTGRES_INTEGRATION=1 python -m pytest -q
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

### 4. Run a probabilistic query end to end

```bash
PYTHONPATH=src python3 examples/probabilistic_demo.py
```

This prints:

- rewritten SQL
- resolved base-tuple probabilities
- output rows with `_prov`
- output rows with `_prob`
- lineage and probability summary statistics

### 5. Run the final presentation demo

```bash
PYTHONPATH=src python3 examples/final_demo.py
```

This prints three deterministic scenarios using the sample PostgreSQL dataset:

- projection with grouped provenance
- join with `AND`-composed provenance
- probabilistic output with `_prob`

### 6. Generate final benchmark artifacts

```bash
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark \
  --prepare-data \
  --rows 5000 \
  --trials 5 \
  --output-json artifacts/benchmark/final_results.json \
  --output-markdown artifacts/benchmark/final_results.md
```

To include tuple probabilities in the benchmark:

```bash
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark \
  --prepare-data \
  --rows 5000 \
  --trials 5 \
  --probabilistic \
  --output-json artifacts/benchmark/final_probabilistic_results.json \
  --output-markdown artifacts/benchmark/final_probabilistic_results.md
```

The benchmark output records:

- grouped plain SQL baseline time
- rewrite time
- rewritten provenance SQL time
- lineage simplification time
- full end-to-end middleware time
- provenance complexity metrics
- probability lookup/evaluation metrics when `--probabilistic` is enabled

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

## 12. Submission Notes

The PostgreSQL middleware is the main deliverable for the assignment.

The in-memory relational algebra evaluator remains in the repository as:

- reference material for semiring semantics
- a correctness aid for small examples
- supporting material for the write-up

For final submission, keep the scope locked to the supported SQL subset described above. Do not claim support for:

- `SELECT *`
- `DISTINCT`
- user-defined aggregates
- outer joins
- `WITH` / CTEs
- `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, `OFFSET`

See [`paper/final_report.md`](paper/final_report.md) for a submission-ready report draft and [`artifacts/README.md`](artifacts/README.md) for the benchmark artifact workflow.

## 13. How To Read The Codebase

Read in this order:

1. [`README.md`](README.md)
2. [`sql/schema.sql`](sql/schema.sql)
3. [`src/provenance_ra/sql_rewriter.py`](src/provenance_ra/sql_rewriter.py)
4. [`src/provenance_ra/middleware.py`](src/provenance_ra/middleware.py)
5. [`src/provenance_ra/postgres.py`](src/provenance_ra/postgres.py)
6. [`src/provenance_ra/lineage.py`](src/provenance_ra/lineage.py)
7. [`tests/test_sql_rewriter.py`](tests/test_sql_rewriter.py)
8. [`src/provenance_ra/pg_benchmark.py`](src/provenance_ra/pg_benchmark.py)

If you want the semiring theory afterward, then read:

9. [`src/provenance_ra/semiring.py`](src/provenance_ra/semiring.py)
10. [`src/provenance_ra/evaluator.py`](src/provenance_ra/evaluator.py)

## 13. How Benchmarking Works

The primary benchmark for the current system is:

- [`src/provenance_ra/pg_benchmark.py`](src/provenance_ra/pg_benchmark.py)

Run the provenance benchmark like this:

```bash
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 5000 --trials 5
```

Run the probabilistic benchmark like this:

```bash
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 5000 --trials 5 --probabilistic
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

- `avg_prov_chars`, `max_prov_chars`
  - lineage formula length statistics

- `avg_event_vars`, `max_event_vars`
  - number of distinct provenance variables per result tuple

### Extra metrics in probabilistic mode

- `probability_lookup_ms`
  - time to resolve provenance event variables to base-tuple probabilities

- `probability_eval_ms`
  - time to compute exact tuple probabilities from the lineage formulas

- `probabilistic_end_to_end_ms`
  - total runtime for provenance generation plus probability evaluation

- `probabilistic_overhead_x`
  - ratio of probabilistic end-to-end time over plain SQL time

- `avg_probability`, `min_probability`, `max_probability`
  - descriptive statistics over output tuple probabilities

### Why simplification matters

PostgreSQL can generate correct provenance strings quickly enough for small workloads, but the Python simplification step can become expensive.

That is an important result, not a bug. It is a meaningful performance tradeoff for the paper.

## 14. Why There Are Two Benchmark Files

There are two benchmark modules:

- [`src/provenance_ra/pg_benchmark.py`](src/provenance_ra/pg_benchmark.py)
  - benchmark for the real middleware system
  - this is the one you should use in the paper

- [`src/provenance_ra/benchmark.py`](src/provenance_ra/benchmark.py)
  - benchmark for the older in-memory reference evaluator
  - useful for theory demos and internal comparison

If you need only one benchmark for the paper, use `pg_benchmark.py`.

## 15. Test Suite

Run everything:

```bash
pytest
```

Recommended commands:

```bash
pytest
pytest tests/test_sql_rewriter.py tests/test_probability.py
RUN_POSTGRES_INTEGRATION=1 pytest tests/test_postgres_probabilistic_integration.py
```

### Testing Matrix

| Layer | Goal | Main files | What it proves |
| --- | --- | --- | --- |
| Rewrite unit tests | Validate SQL rewriting and scope enforcement | [`tests/test_sql_rewriter.py`](tests/test_sql_rewriter.py) | Selection, projection, join, `CROSS JOIN`, `SELECT DISTINCT`, and `UNION ALL` rewrite rules are correct; unsupported features fail clearly. |
| Lineage unit tests | Validate provenance parsing and simplification | [`tests/test_lineage.py`](tests/test_lineage.py) | Boolean formulas are parsed, simplified, and analyzed consistently. |
| Probability unit tests | Validate exact probabilistic semantics | [`tests/test_probability.py`](tests/test_probability.py) | Tuple-independent probability evaluation is mathematically correct on hand-worked examples. |
| Middleware component tests | Validate orchestration logic without PostgreSQL | [`tests/test_middleware_probability.py`](tests/test_middleware_probability.py) | Rewrite, result annotation, event lookup behavior, and failure paths work even when the database is mocked. |
| Benchmark tests | Validate benchmark harness stability | [`tests/test_pg_benchmark.py`](tests/test_pg_benchmark.py) | Benchmark workloads and result formatting stay stable for the report pipeline. |
| Live PostgreSQL integration tests | Validate real execution on PostgreSQL | [`tests/test_postgres_probabilistic_integration.py`](tests/test_postgres_probabilistic_integration.py) | End-to-end provenance and probability behavior matches expectations on the actual backend. |
| Legacy evaluator tests | Preserve the semiring reference implementation | [`tests/test_evaluator.py`](tests/test_evaluator.py) | The older in-memory evaluator remains useful as a semantic reference and teaching tool, including cross product and deduplication semantics. |

### Edge Cases Covered

- aliased scalar expressions such as `SELECT a * 2 AS doubled`
- rejection of unaliased scalar expressions
- rejection of `WITH` clauses and aggregate functions outside scope
- provenance simplification with shared factors
- exact probability evaluation with missing-event failure checks
- self-joins with aliases
- `NULL` values collapsing under projection/grouping
- missing probability metadata
- `NULL` probabilities in instrumented tables
- conflicting provenance event names across tables

### What This Is Good Enough For

This testing setup is appropriate for a research-style course project because it gives you:

- semantic correctness checks on hand-worked examples
- implementation-level checks on rewrite and middleware behavior
- backend validation against real PostgreSQL execution
- benchmark support for the performance evaluation section

### What It Still Does Not Cover

- very large exact probability workloads, where Boolean inference becomes expensive
- unsupported SQL features outside the project scope such as CTE-heavy workloads, outer joins, and user-defined aggregation semantics

## 16. Validation Methodology

This section is the validation protocol you can reuse in the report.

The project should be validated along 3 axes:

- semantic correctness
- backend integration correctness
- performance overhead

### 16.1 Validation Goals

Your validation should answer these questions:

1. Does the middleware generate the correct provenance formula for supported queries?
2. Does the probabilistic path compute the correct tuple probability from that provenance?
3. Do the rewritten queries execute correctly on real PostgreSQL tables?
4. What runtime overhead comes from provenance tracking, simplification, and exact probability evaluation?

### 16.2 Correctness Validation

Use small hand-worked datasets first.

For each chosen query:

1. write down the expected output tuples manually
2. write down the expected lineage formula manually
3. if probabilistic, compute the expected probability manually
4. compare the expected result with the middleware output

Recommended correctness queries:

- simple projection with duplicate collapse
- filtered selection with unchanged lineage
- join with multiple derivation paths
- cross product with AND provenance on every pair
- `UNION ALL` with duplicate output tuples
- `SELECT DISTINCT` mapping all tuples to `'true'`
- self-join with aliases
- projection containing `NULL`

Recommended evidence to include in the paper:

- original SQL
- rewritten SQL
- result rows
- expected `_prov`
- expected `_prob` when applicable

### 16.3 Layered Validation Strategy

The validation is intentionally layered so bugs can be localized quickly.

#### Layer 1: Rewrite validation

Use [`tests/test_sql_rewriter.py`](tests/test_sql_rewriter.py) to prove:

- supported operators are rewritten correctly
- aliased scalar expressions are handled correctly
- unsupported features are rejected explicitly

This isolates parser and rewrite-rule correctness before PostgreSQL execution is involved.

#### Layer 2: Provenance and probability validation

Use:

- [`tests/test_lineage.py`](tests/test_lineage.py)
- [`tests/test_probability.py`](tests/test_probability.py)

These tests prove:

- provenance text is parsed correctly
- simplification preserves meaning
- exact probability evaluation matches hand-worked Boolean examples

#### Layer 3: Middleware orchestration validation

Use [`tests/test_middleware_probability.py`](tests/test_middleware_probability.py).

These tests prove:

- the middleware requests the right probabilities
- rewritten results are annotated correctly
- failure paths behave predictably when metadata is incomplete

#### Layer 4: Live PostgreSQL validation

Use [`tests/test_postgres_probabilistic_integration.py`](tests/test_postgres_probabilistic_integration.py).

These tests prove:

- the rewritten SQL actually runs on PostgreSQL
- end-to-end provenance results are correct
- end-to-end probabilistic results are correct
- edge cases such as self-joins, `NULL`s, and conflicting event metadata are handled correctly

### 16.4 Performance Validation

Use [`src/provenance_ra/pg_benchmark.py`](src/provenance_ra/pg_benchmark.py) as the primary evaluation harness.

The benchmark should be run in two modes:

- provenance-only mode
- probabilistic mode

Recommended procedure:

1. load synthetic benchmark data with `--prepare-data`
2. choose several dataset sizes, for example `100`, `1000`, `5000`, `10000`
3. run multiple trials per workload, for example `5`
4. report averages, not one-off timings
5. keep the same machine and PostgreSQL configuration across runs

Suggested benchmark command sequence:

```bash
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 1000 --trials 5
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 1000 --trials 5 --probabilistic
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 5000 --trials 5
PYTHONPATH=src python3 -m provenance_ra.pg_benchmark --prepare-data --rows 5000 --trials 5 --probabilistic
```

### 16.5 Metrics To Report

For provenance evaluation, report:

- `plain_sql_ms`
- `rewrite_ms`
- `provenance_sql_ms`
- `simplify_ms`
- `end_to_end_ms`
- `overhead_x`
- `result_rows`
- `avg_prov_chars`
- `max_prov_chars`
- `avg_event_vars`
- `max_event_vars`

For probabilistic evaluation, also report:

- `probability_lookup_ms`
- `probability_eval_ms`
- `probabilistic_end_to_end_ms`
- `probabilistic_overhead_x`
- `avg_probability`
- `min_probability`
- `max_probability`

These metrics support both implementation analysis and paper figures.

### 16.6 How To Interpret Results

Use the benchmark outputs to separate costs by stage:

- if `rewrite_ms` is small, SQL parsing and AST rewriting are not the main bottleneck
- if `provenance_sql_ms` grows, PostgreSQL-side lineage generation is becoming expensive
- if `simplify_ms` dominates, Python symbolic simplification is the main overhead
- if `probability_eval_ms` dominates, exact probabilistic inference is the main cost

That decomposition is valuable in the paper because it tells you where provenance overhead actually comes from.

### 16.7 Threats To Validity

Be explicit about these limits when discussing results:

- exact probability evaluation is exponential in the number of Boolean variables in the worst case
- workloads are synthetic unless you add a real dataset
- the supported SQL subset is intentionally restricted
- provenance is stored as text, which is simple but not optimal
- simplification is performed in Python rather than inside PostgreSQL

These are acceptable limitations for a scoped academic prototype, but they should be stated clearly.

### 16.8 Minimal Validation Checklist

Before writing the final report, make sure your team has all of the following:

- all tests passing with `pytest`
- live PostgreSQL integration tests passing
- at least 3 hand-worked correctness examples documented
- benchmark runs for multiple dataset sizes
- one table or figure showing provenance-only overhead
- one table or figure showing probabilistic overhead
- one short discussion identifying the dominant bottleneck

## 17. Recommended Team Workflow

Use [`TEAM_GUIDE.md`](TEAM_GUIDE.md) as the work split reference.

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

## 18. Current Limitations

Be explicit about these in the paper:

- provenance is represented as text formulas, not a custom PostgreSQL type
- simplification is done in Python, not in PostgreSQL
- only a restricted SQL subset is supported
- no aggregation semantics beyond projection-induced grouping
- large join results can make simplification expensive

These are acceptable limitations for a 3-week academic project.

## 19. Troubleshooting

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

## 20. Paper Positioning

A clean way to describe the project in the paper is:

“We implemented a provenance-aware middleware for PostgreSQL that rewrites a restricted SQL subset — covering selection, projection, equijoin, cross product, bag union, and deduplication — into provenance-carrying SQL under bag semantics, executes the rewritten query on PostgreSQL, and simplifies the resulting Boolean lineage formulas in Python.”

That sentence matches the actual codebase.
