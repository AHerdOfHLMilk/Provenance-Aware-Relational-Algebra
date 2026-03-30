# Final Report Draft

## Title

A Provenance-Aware SQL Rewriting Middleware for PostgreSQL under Bag Semantics

## Abstract

This project implements a provenance-aware middleware for a restricted SQL subset on top of PostgreSQL. The system rewrites user queries so output tuples carry Boolean lineage in a reserved `_prov` column, executes the rewritten SQL in PostgreSQL, and optionally simplifies the resulting formulas in Python. The supported query fragment covers selection, projection, inner equijoin, bag union through `UNION ALL`, and aliased subqueries in `FROM` and `JOIN`. The middleware also supports tuple-independent probabilistic databases by resolving base tuple event probabilities from instrumented tables and computing exact output tuple probabilities. Evaluation combines automated tests, live PostgreSQL integration checks, and a benchmark that separates rewrite, execution, simplification, and probability-evaluation costs.

## 1. Introduction

Data provenance explains why a query result appears. In relational settings, provenance can be represented as a Boolean formula over base tuple events. If a tuple is produced by joining tuple `r1` from relation `R` with tuple `s1` from relation `S`, then the result depends on both inputs and has provenance `r1 AND s1`. If the same output tuple can be derived along several paths, the total explanation is the disjunction of those derivations.

This project studies provenance in a practical setting by implementing it as a middleware layer rather than as a custom database engine. The user writes a query in a small SQL subset, Python rewrites the query to propagate provenance, PostgreSQL executes the rewritten SQL, and Python optionally simplifies lineage and computes tuple probabilities. This architecture keeps the implementation compact while still demonstrating provenance semiring ideas on a real database backend.

The project deliberately restricts scope to the operators required for the assignment: selection, projection, inner equijoin, bag union, and aliased subqueries in `FROM` and `JOIN`. Unsupported features include `SELECT *`, `DISTINCT`, user aggregates, outer joins, `WITH` clauses, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, and `OFFSET`. This makes the implementation easier to explain and test while still supporting meaningful provenance examples.

## 2. Background

The theoretical foundation is the provenance semiring framework. Under this view, each tuple carries an annotation and relational operators manipulate annotations according to semiring addition and multiplication. For Boolean provenance:

- join corresponds to logical `AND`
- projection merge corresponds to logical `OR`
- bag union corresponds to logical `OR`
- filtering removes non-qualifying tuples

The repository contains an in-memory evaluator that uses explicit semiring classes to illustrate these rules directly. The main deliverable, however, compiles the same semantics into SQL rewrite rules so PostgreSQL can perform the heavy data processing.

The probabilistic extension assumes tuple-independent base events. Every instrumented tuple exposes an event variable in `_prov` and a probability value in `probability`. After a rewritten query returns lineage formulas, Python evaluates the exact probability of each output tuple by interpreting the lineage as a positive Boolean formula.

## 3. System Design and Methodology

### 3.1 Instrumented Tables

Each base relation stores:

- a tuple identifier such as `tuple_id`
- a provenance variable in `_prov`
- an optional `probability` column for probabilistic evaluation

For example, relation `ra_r` stores rows such as `('r1', 'r1', 1, 2, 0.40)`. The `_prov` value doubles as the event variable used in lineage formulas and in probabilistic lookup.

### 3.2 Query Rewrite Pipeline

The middleware follows this execution path:

```text
input SQL
  -> sqlglot parse
  -> provenance rewrite
  -> PostgreSQL execution
  -> optional lineage simplification
  -> optional exact probability evaluation
```

The main modules are:

- `sql_rewriter.py`: parses and rewrites the supported SQL subset
- `middleware.py`: orchestrates rewriting, execution, simplification, and probability evaluation
- `postgres.py`: handles connection management and probability lookup from instrumented tables
- `lineage.py`: parses, simplifies, and summarizes Boolean provenance
- `probability.py`: converts lineage text into formulas and computes exact tuple probabilities

### 3.3 Rewrite Rules

Base table scans expose provenance through the `_prov` column. Projection and union can merge multiple derivations into one output tuple, so they introduce grouping over the visible output columns and use `string_agg(DISTINCT ..., ' OR ')` to form disjunctions. Joins combine input tuple provenance using string concatenation with `AND`.

For example, the user query

```sql
SELECT r.a, s.c
FROM ra_r AS r
JOIN ra_s AS s ON r.b = s.b
```

is rewritten into a query that groups by `r.a, s.c` and aggregates lineage terms of the form `('(' || r._prov || ' AND ' || s._prov || ')')`.

### 3.4 Probabilistic Evaluation

When probabilistic mode is enabled, the middleware collects all event variables referenced by the returned lineage, resolves missing event probabilities from instrumented PostgreSQL tables, and evaluates each output tuple probability exactly. This path is intended for correctness and small-scale experiments rather than large-scale probabilistic inference.

## 4. Validation

Validation is layered.

First, unit tests cover the SQL rewrite rules, lineage parsing and simplification, probability evaluation, benchmark workload generation, and the in-memory reference evaluator. These checks validate the semantics of the core project logic in isolation.

Second, middleware tests use a fake executor to confirm the probabilistic execution path combines rewriting, event discovery, and output annotation correctly even without a live database.

Third, live PostgreSQL integration tests validate the actual middleware against instrumented relations. These tests verify event probability lookup, end-to-end probabilistic query execution, aliased scalar projections, self-joins, handling of `NULL` projection values, and failure cases such as missing probabilities or conflicting event names.

For the final submission, the project should report the passing `python -m pytest -q` run together with the passing PostgreSQL integration path enabled through `RUN_POSTGRES_INTEGRATION=1`.

## 5. Performance Evaluation

Performance evaluation should use the PostgreSQL-backed benchmark harness in `pg_benchmark.py` as the single source of reported timing data. The harness compares:

- grouped plain SQL baselines
- provenance-aware rewritten SQL
- Python-side rewrite time
- lineage simplification time
- full end-to-end middleware runtime
- probability lookup and exact evaluation costs in probabilistic mode

The default workloads are:

- `selection_projection`
- `join_projection`
- `union_pipeline`

The benchmark also records lineage complexity metrics, including average and maximum provenance expression length and average and maximum event-variable count.

### 5.1 Reproducible Run Configuration

Recommended final benchmark command:

```bash
python -m provenance_ra.pg_benchmark \
  --prepare-data \
  --rows 5000 \
  --trials 5 \
  --output-json artifacts/benchmark/final_results.json \
  --output-markdown artifacts/benchmark/final_results.md
```

Recommended probabilistic benchmark command:

```bash
python -m provenance_ra.pg_benchmark \
  --prepare-data \
  --rows 5000 \
  --trials 5 \
  --probabilistic \
  --output-json artifacts/benchmark/final_probabilistic_results.json \
  --output-markdown artifacts/benchmark/final_probabilistic_results.md
```

### 5.2 Results Slot

The final timing tables are stored in:

- `artifacts/benchmark/final_results.md`
- `artifacts/benchmark/final_probabilistic_results.md`

The main observations from the recorded benchmark are:

- Provenance-aware execution is consistently slower than grouped plain SQL, but the largest cost is not SQL rewriting. Rewrite time remains small across all workloads, staying below three milliseconds in the recorded runs.
- PostgreSQL execution of the rewritten SQL is more expensive than the plain grouped baseline, especially for joins, but Python-side lineage simplification dominates total runtime. In the `join_projection` workload, provenance SQL execution averages about `102.151 ms`, while simplification averages about `8358.54 ms`.
- The measured end-to-end provenance overhead is about `84.152x` for `selection_projection`, `267.275x` for `join_projection`, and `43.541x` for `union_pipeline`.
- Probabilistic mode adds a second major Python-side cost. Exact probability evaluation is especially expensive on the larger lineage formulas: for `join_projection`, probability evaluation averages about `67977.812 ms`, pushing the probabilistic end-to-end runtime to about `78895.435 ms`, or `2552.925x` the plain SQL baseline.
- Lineage complexity tracks the expensive workloads. The `join_projection` workload returns `10000` rows with an average simplified provenance length of `181.572` characters and an average of `11` event variables per row, which is much larger than the other workloads and aligns with the highest simplification and probability-evaluation cost.

### 5.3 Recorded Metrics

For provenance mode:

| workload | plain_sql_ms | provenance_sql_ms | simplify_ms | end_to_end_ms | overhead_x |
| --- | --- | --- | --- | --- | --- |
| selection_projection | 0.441 | 0.852 | 37.53 | 37.151 | 84.152 |
| join_projection | 31.357 | 102.151 | 8358.54 | 8380.904 | 267.275 |
| union_pipeline | 6.449 | 7.252 | 260.35 | 280.805 | 43.541 |

For probabilistic mode:

| workload | probability_lookup_ms | probability_eval_ms | probabilistic_end_to_end_ms | probabilistic_overhead_x |
| --- | --- | --- | --- | --- |
| selection_projection | 10.903 | 150.481 | 190.06 | 555.65 |
| join_projection | 101.484 | 67977.812 | 78895.435 | 2552.925 |
| union_pipeline | 59.104 | 1157.121 | 1488.578 | 152.549 |

These results support two conclusions. First, the middleware architecture is practical as a provenance-carrying prototype because rewriting itself is cheap and PostgreSQL handles the data-intensive part of the workload correctly. Second, the current Python-side symbolic post-processing is the main scalability bottleneck, especially on large join outputs. That tradeoff is acceptable for a course project focused on correctness and explainability, but it should be described clearly in the evaluation and limitations sections.

## 6. Worked Examples

### 6.1 Lineage Example

Using the sample dataset, the query

```sql
SELECT a FROM ra_r
```

produces one row for `a = 1` whose lineage is `r1 OR r2`, because two source tuples collapse to the same projected value. It also produces one row for `a = 2` with lineage `r3`.

### 6.2 Probability Example

Using the sample join query

```sql
SELECT r.a, s.c FROM ra_r AS r JOIN ra_s AS s ON r.b = s.b
```

the output tuple `(1, 10)` can be derived from four join pairs. After simplification, its lineage is equivalent to `(r1 OR r2) AND (s1 OR s2)`. With base tuple probabilities `P(r1)=0.4`, `P(r2)=0.6`, `P(s1)=0.9`, and `P(s2)=0.8`, the exact output probability is `0.7448`, which matches the integration test expectation.

## 7. Demo Plan

Use `examples/final_demo.py` with the sample PostgreSQL data loaded.

Recommended sequence:

1. projection query showing grouped provenance with `OR`
2. join query showing `AND` composition of lineage
3. probabilistic query showing event lookup plus `_prob`

Each step should show the original SQL, the rewritten SQL, and the returned rows.

## 8. Limitations and Future Work

The current implementation intentionally supports only a restricted SQL subset. It does not handle `SELECT *`, `DISTINCT`, outer joins, user aggregates, `WITH` clauses, or other advanced SQL operators. The benchmark results also show that while SQL rewriting is inexpensive, Python-side formula simplification and exact probabilistic evaluation become expensive quickly as lineage expressions grow. Probabilistic evaluation is exact and therefore exponential in the number of event variables in the worst case, which is acceptable for demonstrations and small experiments but not for large probabilistic workloads.

Natural future extensions include support for more SQL constructs, better symbolic formula management, and more scalable probability inference.

## 9. Conclusion

This project demonstrates that provenance-aware query processing can be implemented as a compact middleware on top of PostgreSQL. The system preserves a clear connection to provenance semiring theory while providing an end-to-end executable workflow: parse, rewrite, execute, simplify, and optionally evaluate tuple probabilities. With the current passing test suite, live PostgreSQL integration coverage, and reproducible benchmark workflow, the project is well positioned as a submission-ready prototype.
