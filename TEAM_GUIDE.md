# Team Guide

This file gives your 4-person group a realistic division of work for a 3-week delivery around the middleware architecture.

## Recommended split

### Person 1: SQL rewrite lead

- own [`src/provenance_ra/sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/sql_rewriter.py)
- own [`src/provenance_ra/middleware.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/middleware.py)
- document the rewrite rules in the paper

### Person 2: provenance and simplification lead

- own [`src/provenance_ra/lineage.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/lineage.py)
- own [`src/provenance_ra/provenance.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/provenance.py)
- own [`tests/test_sql_rewriter.py`](/Users/jjtiong/Desktop/cs4221 gp/tests/test_sql_rewriter.py)

### Person 3: PostgreSQL lead

- own [`src/provenance_ra/postgres.py`](/Users/jjtiong/Desktop/cs4221 gp/src/provenance_ra/postgres.py)
- own files in [`sql/`](/Users/jjtiong/Desktop/cs4221 gp/sql)
- run PostgreSQL baselines and collect timings

### Person 4: integration and paper lead

- own [`README.md`](/Users/jjtiong/Desktop/cs4221 gp/README.md)
- own [`paper/paper_outline.md`](/Users/jjtiong/Desktop/cs4221 gp/paper/paper_outline.md)
- assemble experiment tables, charts, and final text

## 3-week milestone plan

### Week 1

- instrument PostgreSQL tables with `_prov`
- implement SQL parsing and rewrite rules
- validate rewritten SQL on simple selection/projection/join/union queries
- run sample queries in PostgreSQL manually

Deliverable:
- middleware rewrites valid queries into provenance-carrying SQL

### Week 2

- add Python PostgreSQL connection and end-to-end execution
- add provenance simplification
- generate larger benchmark data
- collect first timing results

Deliverable:
- working rewrite-execute-simplify pipeline

### Week 3

- refine unsupported-case handling
- run the final experiment set
- finish paper sections and slides
- prepare demo script

Deliverable:
- final reproducible middleware prototype and paper

## Minimal definition of done

Your project is in good shape if you can demonstrate all of the following:

- the rewriter correctly injects `_prov` into supported SQL queries
- PostgreSQL executes the rewritten SQL and returns lineage
- simplified provenance formulas match hand-worked examples
- provenance-aware execution is measurably slower than plain SQL
