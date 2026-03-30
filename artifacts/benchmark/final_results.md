# Benchmark Results

## Run Configuration

- Generated at (UTC): `2026-03-30T08:24:51+00:00`
- Label: `final_submission`
- Trials: `5`
- Prepare data: `True`
- Rows per base relation: `5000`
- Probabilistic mode: `False`
- Schema: `public`

## Metrics

| workload | plain_sql_ms | rewrite_ms | provenance_sql_ms | simplify_ms | end_to_end_ms | overhead_x | result_rows | avg_prov_chars | max_prov_chars | avg_event_vars | max_event_vars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| selection_projection | 0.441 | 2.445 | 0.852 | 37.53 | 37.151 | 84.152 | 84 | 84.0 | 84 | 10.0 | 10 |
| join_projection | 31.357 | 0.343 | 102.151 | 8358.54 | 8380.904 | 267.275 | 10000 | 181.572 | 185 | 11.0 | 11 |
| union_pipeline | 6.449 | 0.754 | 7.252 | 260.35 | 280.805 | 43.541 | 584 | 83.817 | 85 | 10.0 | 10 |

## Notes

- `plain_sql_ms` uses grouped plain SQL baselines with comparable output granularity.
- `end_to_end_ms` measures rewrite, PostgreSQL execution, and lineage simplification together.
- Provenance size metrics summarize the returned `_prov` expressions after simplification.