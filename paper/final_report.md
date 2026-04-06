# A Provenance-Aware SQL Rewriting Middleware for PostgreSQL under Bag Semantics

## Abstract

This project presents a provenance-aware middleware for a restricted SQL fragment on top of PostgreSQL. Instead of implementing a new database engine, the system rewrites user queries so that output tuples carry Boolean lineage in a reserved `_prov` column, delegates execution to PostgreSQL, and then optionally simplifies the returned formulas in Python. The core scope targets selection, projection, inner equijoin, and bag union through `UNION ALL`; the final implementation also includes tested extensions for `CROSS JOIN` and deduplication through `SELECT DISTINCT`. The middleware further supports tuple-independent probabilistic databases by resolving event probabilities from instrumented base tables and computing exact output tuple probabilities. Evaluation combines a layered validation framework, including a full 61-test suite and live PostgreSQL integration tests, with a benchmark that separates rewrite, database execution, provenance simplification, and probability-evaluation costs. The main result is that SQL rewriting itself is inexpensive, while Python-side symbolic post-processing dominates the overall overhead, especially for join-heavy probabilistic workloads.

## 1. Introduction

Data provenance explains why a query result appears. In relational settings, provenance can be represented as an expression over base tuple events: if a result tuple is derived by joining tuple `r1` from relation `R` with tuple `s1` from relation `S`, then its lineage is `r1 AND s1`. If the same visible tuple can be derived in multiple ways, the explanation becomes a disjunction such as `(r1 AND s1) OR (r2 AND s1)`. Provenance is therefore closely tied to relational algebra, duplicate handling, and the semantics of query evaluation.

The challenge in this project is to make provenance tracking mathematically sound while remaining implementable within the scope of a course project. Building a full provenance-aware DBMS would be unnecessarily heavy. Instead, this work adopts a middleware architecture: Python parses and rewrites a restricted SQL query, PostgreSQL executes the rewritten query, and Python performs post-processing on the returned lineage. This approach keeps the implementation small enough to finish in limited time while still grounding the system in formal provenance semantics.

The project is motivated by two goals. The first is semantic clarity: the system should reflect provenance semiring ideas directly, so that joins correspond to conjunction, projection collapse corresponds to disjunction, and bag union corresponds to alternative derivations. The second is empirical evaluation: the project should not stop at theory, but should quantify the runtime cost of provenance tracking and probabilistic evaluation relative to plain SQL execution.

The original assignment scope targeted selection, projection, join, and union. The final system keeps that core subset and extends it with `CROSS JOIN` and deduplication (`SELECT DISTINCT`) as tested additions. The resulting contributions are:

- a provenance-aware SQL rewriting middleware for PostgreSQL under bag semantics
- a tuple-independent probabilistic extension based on Boolean lineage
- a layered correctness and integration test framework
- a reproducible benchmark pipeline for provenance-only and probabilistic workloads

## 2. Background

The theoretical basis of the project is the provenance semiring framework [2]. Under this view, a relation does not map tuples only to “present” or “absent.” Instead, each tuple is associated with an annotation drawn from a semiring, and relational operators transform those annotations through semiring addition and multiplication.

For positive Boolean provenance, the interpretation is particularly intuitive:

- join corresponds to logical `AND`
- projection merge corresponds to logical `OR`
- bag union corresponds to logical `OR`
- filtering removes non-qualifying derivations

This perspective is useful because it unifies symbolic lineage, bag semantics, and probabilistic databases in one framework. In the repository, the older in-memory evaluator makes this explicit by calling semiring operations directly over annotated relations. The main middleware implementation uses the same semantics, but compiles them into SQL rewrite rules.

Bag semantics are important in this project because duplicate tuples are not discarded by default. Under projection, multiple input tuples may collapse into the same visible output tuple, and provenance must therefore preserve all alternative derivations rather than only a set-membership view. Positive Boolean formulas are a natural representation for that behavior [1], [2].

The probabilistic extension follows the tuple-independent model used in probabilistic database research [5], [6]. Each instrumented base tuple stores:

- an event variable in `_prov`
- an optional probability in `probability`

After a rewritten query returns lineage formulas, Python interprets each formula as a positive Boolean expression and computes the exact output tuple probability. This is appropriate for correctness-focused experiments and small to medium formulas, though it is not intended as a scalable industrial probabilistic inference engine.

## 3. Related Work

The project is connected to three main strands of prior work: data provenance, annotation-aware relational processing, and probabilistic databases.

Early work by Buneman, Khanna, and Tan formalized why-provenance and where-provenance, establishing that database answers can carry meaningful explanations derived from source tuples [1]. That work clarified the provenance problem conceptually, but later research sought a more algebraic and general foundation. Green, Karvounarakis, and Tannen introduced provenance semirings, showing that one annotation framework can capture several relational semantics, including bags, lineage, and uncertainty [2]. Their work is the direct formal basis of the present system.

Annotation-aware database systems explored how provenance-like information can be propagated through relational processing. Bhagwat et al. presented an annotation management system for relational databases [3], while ORCHESTRA emphasized provenance and trust in collaborative data sharing [7], [8]. These systems support the design decision taken here: provenance can be layered over existing database infrastructure rather than requiring a new database kernel.

On the probabilistic side, Dalvi and Suciu studied efficient query evaluation on probabilistic databases and established important complexity boundaries [5]. More recent surveys, such as Van den Broeck and Suciu [6], summarize modern approaches including weighted model counting, lifted inference, and query compilation. Compared with those systems, the present work intentionally chooses a simpler route: exact probability evaluation over explicit Boolean lineage. This is less scalable than advanced probabilistic inference methods, but it is much easier to explain, verify, and benchmark in a course project context.

The chosen technique is therefore justified by scope and clarity. A SQL-rewriting middleware is much easier to prototype than a custom DBMS. Boolean lineage preserves derivation structure more faithfully than simple numeric multiplicities. Keeping simplification and probability evaluation in Python, rather than embedding them deeply into PostgreSQL, also makes the semantics easier to inspect and defend in the paper.

## 4. Methodology

### 4.1 System Architecture

The middleware implements the following pipeline:

```text
input SQL
  -> sqlglot parse
  -> provenance rewrite
  -> PostgreSQL execution
  -> optional lineage simplification
  -> optional exact probability evaluation
```

The main modules are:

- `sql_rewriter.py`: parses and rewrites the supported SQL fragment
- `middleware.py`: orchestrates rewrite, execution, simplification, and probabilistic evaluation
- `postgres.py`: handles PostgreSQL connectivity and event-probability lookup
- `lineage.py`: parses, simplifies, and summarizes Boolean lineage
- `probability.py`: converts lineage text into formulas and computes exact tuple probabilities

This architecture keeps PostgreSQL responsible for the relational workload while using Python for provenance-specific logic.

### 4.2 Instrumented Base Tables

Each tracked base table contains a tuple identifier, a provenance variable, and optionally a tuple probability. A representative schema is:

```sql
CREATE TABLE ra_r (
    tuple_id TEXT PRIMARY KEY,
    _prov TEXT NOT NULL UNIQUE,
    a INTEGER NOT NULL,
    b INTEGER NOT NULL,
    probability DOUBLE PRECISION
);
```

The `_prov` value stores the atomic event variable, such as `r1` or `s3`. This variable is reused in returned lineage formulas and in probabilistic lookup.

### 4.3 Rewrite Rules

The middleware encodes semiring semantics as SQL rewrite rules.

Base table scans:

- expose the existing `_prov` column

Selection:

- preserve `_prov`
- apply filtering in the `WHERE` clause

Projection:

- group by the visible projected columns
- merge alternative derivations using `string_agg(DISTINCT ..., ' OR ')`

Inner join:

- combine left and right provenance with `AND`

Bag union (`UNION ALL`):

- combine both branches
- regroup by visible output columns
- merge provenance with `OR`

Extended operators:

- `CROSS JOIN` combines provenance by `AND` over all left-right pairs
- `SELECT DISTINCT` implements deduplication by mapping each surviving output tuple to semiring one, represented as the constant Boolean annotation `true`

For example, the user query

```sql
SELECT r.a, s.c
FROM ra_r AS r
JOIN ra_s AS s ON r.b = s.b
```

is rewritten into a grouped SQL query whose provenance terms take the form

```text
('(' || r._prov || ' AND ' || s._prov || ')')
```

and are then merged with `OR` if multiple join pairs produce the same visible tuple.

### 4.4 Probabilistic Evaluation

The probabilistic path performs the following steps:

1. rewrite the user query so PostgreSQL returns `_prov`
2. execute the rewritten query
3. optionally simplify the resulting lineage
4. extract all event variables referenced in the result
5. fetch any missing event probabilities from PostgreSQL
6. compute exact tuple probabilities from the final Boolean lineage

This evaluation assumes tuple independence. For example, if a result tuple has lineage

```text
(r1 AND s1) OR (r2 AND s1)
```

and the base tuple probabilities are `P(r1)=0.4`, `P(r2)=0.6`, and `P(s1)=0.9`, then the exact result probability is `0.684`.

### 4.5 Validation Strategy

Validation was built into the implementation process and follows four layers.

Unit tests validate:

- rewrite correctness
- lineage parsing and simplification
- exact probability evaluation
- the in-memory semiring reference evaluator

Middleware component tests validate:

- probabilistic orchestration with a fake executor
- event discovery and annotation behavior
- failure paths for missing metadata

Live PostgreSQL integration tests validate:

- end-to-end provenance execution
- end-to-end probabilistic execution
- aliased scalar projections
- self-joins
- `NULL` projection/grouping behavior
- missing or conflicting probability metadata

At the time of local verification, the complete suite passed with `61` tests when live PostgreSQL integration was enabled.

## 5. Performance Evaluation

### 5.1 Experimental Setup

Performance evaluation uses the PostgreSQL-backed benchmark harness in `pg_benchmark.py`. The benchmark compares grouped plain SQL baselines against provenance-aware execution and, in probabilistic mode, against the full lineage-plus-probability pipeline.

The recorded benchmark configuration used for the final artifacts was:

- label: `final_submission`
- rows per base relation: `5000`
- trials per workload: `5`
- schema: `public`
- separate provenance-only and probabilistic runs

The benchmark evaluates three workloads:

- `selection_projection`
- `join_projection`
- `union_pipeline`

### 5.2 Metrics

For provenance mode, the benchmark records:

- `plain_sql_ms`
- `rewrite_ms`
- `provenance_sql_ms`
- `simplify_ms`
- `end_to_end_ms`
- `overhead_x`
- `result_rows`
- `avg_prov_chars`, `max_prov_chars`
- `avg_event_vars`, `max_event_vars`

For probabilistic mode, it additionally records:

- `probability_lookup_ms`
- `probability_eval_ms`
- `probabilistic_end_to_end_ms`
- `probabilistic_overhead_x`
- `avg_probability`, `min_probability`, `max_probability`

These metrics allow the system cost to be separated into parser/rewrite cost, database cost, symbolic simplification cost, and probabilistic inference cost.

### 5.3 Correctness Evidence

Performance results are supported by correctness evidence from:

- the passing 61-test validation suite
- live PostgreSQL integration tests
- worked examples on the sample dataset

For the sample query

```sql
SELECT r.a, s.c
FROM ra_r AS r
JOIN ra_s AS s ON r.b = s.b
```

the output tuple `(1, 10)` has lineage equivalent to `(r1 OR r2) AND (s1 OR s2)` and exact probability `0.7448`, matching both the integration tests and the live demo output.

### 5.4 Provenance-Only Results

The recorded provenance benchmark results are:

| workload             | plain_sql_ms | rewrite_ms | provenance_sql_ms | simplify_ms | end_to_end_ms | overhead_x | result_rows | avg_prov_chars | avg_event_vars |
| -------------------- | -----------: | ---------: | ----------------: | ----------: | ------------: | ---------: | ----------: | -------------: | -------------: |
| selection_projection |        0.441 |      2.445 |             0.852 |       37.53 |        37.151 |     84.152 |          84 |         84.000 |           10.0 |
| join_projection      |       31.357 |      0.343 |           102.151 |     8358.54 |      8380.904 |    267.275 |       10000 |        181.572 |           11.0 |
| union_pipeline       |        6.449 |      0.754 |             7.252 |      260.35 |       280.805 |     43.541 |         584 |         83.817 |           10.0 |

Three observations are immediate.

First, rewrite cost is small. Even the largest recorded `rewrite_ms` remains low in absolute terms compared with the rest of the pipeline.

Second, PostgreSQL execution of the rewritten query is slower than the grouped plain SQL baseline, especially for joins, but SQL execution is not the dominant overhead. For `join_projection`, rewritten SQL takes `102.151 ms`, whereas Python-side simplification takes `8358.54 ms`.

Third, lineage complexity tracks performance. The `join_projection` workload returns `10000` rows with average simplified provenance length `181.572` characters and average event-variable count `11`, which aligns with the most expensive simplification behavior.

### 5.5 Probabilistic Results

The recorded probabilistic benchmark results are:

| workload             | plain_sql_ms | probability_lookup_ms | probability_eval_ms | probabilistic_end_to_end_ms | probabilistic_overhead_x | avg_probability | min_probability | max_probability |
| -------------------- | -----------: | --------------------: | ------------------: | --------------------------: | -----------------------: | --------------: | --------------: | --------------: |
| selection_projection |        0.342 |                10.903 |             150.481 |                     190.060 |                  555.650 |        0.999727 |        0.998785 |        0.999994 |
| join_projection      |       30.904 |               101.484 |           67977.812 |                   78895.435 |                 2552.925 |        0.493343 |        0.099879 |        0.889995 |
| union_pipeline       |        9.758 |                59.104 |            1157.121 |                    1488.578 |                  152.549 |        0.999345 |        0.996281 |        0.999994 |

These results show that exact probability evaluation is by far the dominant cost in probabilistic mode. In the `join_projection` workload, `probability_eval_ms` reaches `67977.812 ms`, far exceeding both SQL execution time and lineage simplification time. This is consistent with the known difficulty of exact evaluation over larger Boolean formulas.

### 5.6 Analysis

The experimental results support two main conclusions.

First, the middleware architecture is practical as a provenance-carrying prototype. SQL parsing and rewriting are cheap, and PostgreSQL correctly handles the data-centric part of execution.

Second, the main scalability bottleneck is Python-side symbolic post-processing. Simplification already dominates runtime in provenance-only mode for the largest join workload, and exact probabilistic evaluation makes this even more pronounced in probabilistic mode. This is an acceptable tradeoff for a correctness-oriented academic prototype, but it should be stated clearly as a limitation.

### 5.7 Threats to Validity

The evaluation has several limits:

- the benchmark datasets are synthetic rather than domain-specific real workloads
- probabilistic evaluation is exact and therefore exponential in the worst case
- provenance is stored as text rather than as a custom PostgreSQL type or compact internal symbolic representation
- the supported SQL fragment is intentionally restricted

These limits do not invalidate the conclusions, but they bound the scope of the claims.

## 6. Conclusion

This project demonstrates that provenance-aware query processing can be implemented as a compact middleware on top of PostgreSQL. The final system rewrites supported SQL queries into provenance-carrying SQL, executes them on PostgreSQL, simplifies returned Boolean lineage in Python, and optionally computes exact tuple probabilities under tuple-independent semantics.

The implementation is supported by a broad validation suite and reproducible benchmark artifacts. The measurements show that SQL rewriting itself is inexpensive, whereas Python-side lineage simplification and exact probability evaluation dominate runtime once lineage expressions grow, especially for join-heavy workloads. This is a useful final result: the middleware architecture is correct and demonstrable, but symbolic post-processing is the main source of scalability limits.

Future work includes broader SQL support, more scalable symbolic representation, approximate or lifted probabilistic inference, and tighter integration of provenance handling with the database backend.

## References

[1] P. Buneman, S. Khanna, and W.-C. Tan, “Why and Where: A Characterization of Data Provenance,” in _Proceedings of the 8th International Conference on Database Theory (ICDT)_, 2001.

[2] T. J. Green, G. Karvounarakis, and V. Tannen, “Provenance Semirings,” in _Proceedings of the 26th ACM SIGMOD-SIGACT-SIGART Symposium on Principles of Database Systems (PODS)_, 2007.

[3] D. Bhagwat, L. Chiticariu, W.-C. Tan, and G. Vijayvargiya, “An Annotation Management System for Relational Databases,” in _Proceedings of the Thirtieth International Conference on Very Large Data Bases (VLDB)_, 2004.

[4] O. Benjelloun, A. Das Sarma, A. Halevy, and J. Widom, “ULDBs: Databases with Uncertainty and Lineage,” in _Proceedings of the 32nd International Conference on Very Large Data Bases (VLDB)_, 2006.

[5] N. N. Dalvi and D. Suciu, “Efficient Query Evaluation on Probabilistic Databases,” in _Proceedings of the Thirtieth International Conference on Very Large Data Bases (VLDB)_, 2004.

[6] G. Van den Broeck and D. Suciu, “Query Processing on Probabilistic Data: A Survey,” _Foundations and Trends in Databases_, vol. 7, no. 3–4, pp. 197–341, 2017.

[7] T. J. Green, Z. G. Ives, G. Karvounarakis, and V. Tannen, “Provenance in ORCHESTRA,” _IEEE Data Engineering Bulletin_, vol. 32, no. 4, pp. 26–33, 2009.

[8] T. J. Green, G. Karvounarakis, N. E. Taylor, O. Biton, Z. G. Ives, and V. Tannen, “ORCHESTRA: Facilitating Collaborative Data Sharing,” in _Proceedings of the 2007 ACM SIGMOD International Conference on Management of Data_, 2007.

[9] sqlglot documentation, “sqlglot.parser API documentation.” Available: https://sqlglot.com/sqlglot/parser.html
