# Paper Outline

Use this outline to divide writing work and keep the paper consistent with the middleware implementation.

## 1. Title

Suggested direction:

`A Provenance-Aware SQL Rewriting Middleware for PostgreSQL under Bag Semantics`

## 2. Abstract

Cover these points in 5 to 7 sentences:

- the problem: provenance-aware evaluation for SQL queries
- the chosen scope: selection, projection, equijoin, cross product, bag union, and deduplication
- the key technique: Boolean provenance carried through SQL rewriting
- the implementation split: Python middleware with PostgreSQL backend
- the main result: correct lineage generation and measured overhead

## 3. Introduction

- motivate provenance and probabilistic databases
- explain why bag semantics matter in practice
- explain why a middleware design is attractive
- summarize contributions

## 4. Background

- relational algebra basics
- bag semantics vs set semantics
- positive Boolean provenance
- SQL rewriting as an implementation strategy

## 5. Related Work

Look for work on:

- provenance semirings
- lineage / why-provenance
- probabilistic databases
- provenance-aware SQL rewriting

## 6. Methodology

- define table instrumentation with `_prov`
- define rewrite rules for selection, projection, join, cross product (`CROSS JOIN`), `UNION ALL`, and deduplication (`SELECT DISTINCT`)
- explain the parser, rewriter, executor, and simplification pipeline
- explain the supported SQL subset and rejected cases
- add a short validation methodology subsection:
  - layered correctness validation
  - live PostgreSQL integration validation
  - benchmark procedure and trial configuration

## 7. Performance Evaluation

- machine setup
- PostgreSQL version
- dataset generation
- query workload
- metrics: runtime, result size, provenance expression size
- report both provenance-only and probabilistic modes
- separate rewrite, SQL execution, simplification, and probability-evaluation costs
- discuss threats to validity such as exact inference cost and synthetic workloads
- compare:
  - plain PostgreSQL SQL
  - provenance-rewritten SQL
  - optional simplification overhead in Python

## 8. Conclusion

- restate what was built: a middleware covering selection, projection, equijoin, cross product, bag union, and deduplication under Boolean provenance
- summarize correctness and performance tradeoffs
- note the theoretical significance of deduplication (semiring one collapses all annotation structure, distinguishing set from bag semantics)
- mention future work such as outer joins, aggregation, or custom PostgreSQL provenance types

## 9. References

Prefer primary sources for provenance semirings, lineage, and probabilistic databases.
