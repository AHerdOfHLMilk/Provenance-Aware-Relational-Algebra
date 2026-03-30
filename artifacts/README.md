# Benchmark Artifacts

This directory stores reusable outputs generated during the final evaluation phase.

Recommended files:

- `benchmark/final_results.json`: machine-readable benchmark report
- `benchmark/final_results.md`: paper/slides friendly benchmark table

Generate them with:

```bash
python -m provenance_ra.pg_benchmark \
  --prepare-data \
  --rows 5000 \
  --trials 5 \
  --output-json artifacts/benchmark/final_results.json \
  --output-markdown artifacts/benchmark/final_results.md
```

Add `--probabilistic` to generate the probability-aware benchmark artifact.

Environment requirements:

- `PGDATABASE` must be set
- other `PG*` variables should match your local PostgreSQL setup
- the PostgreSQL schema from `sql/schema.sql` must already exist
