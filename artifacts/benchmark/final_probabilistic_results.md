# Benchmark Results

## Run Configuration

- Generated at (UTC): `2026-03-30T08:40:17+00:00`
- Label: `final_submission`
- Trials: `5`
- Prepare data: `True`
- Rows per base relation: `5000`
- Probabilistic mode: `True`
- Schema: `public`

## Metrics

| workload | plain_sql_ms | rewrite_ms | provenance_sql_ms | simplify_ms | end_to_end_ms | overhead_x | result_rows | avg_prov_chars | max_prov_chars | avg_event_vars | max_event_vars | probability_lookup_ms | probability_eval_ms | probabilistic_end_to_end_ms | probabilistic_overhead_x | avg_probability | min_probability | max_probability |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| selection_projection | 0.342 | 0.884 | 0.833 | 39.167 | 38.982 | 113.966 | 84 | 84.0 | 84 | 10.0 | 10 | 10.903 | 150.481 | 190.06 | 555.65 | 0.999727 | 0.998785 | 0.999994 |
| join_projection | 30.904 | 0.321 | 101.984 | 8603.45 | 9170.93 | 296.756 | 10000 | 181.572 | 185 | 11.0 | 11 | 101.484 | 67977.812 | 78895.435 | 2552.925 | 0.493343 | 0.099879 | 0.889995 |
| union_pipeline | 9.758 | 1.562 | 12.451 | 308.968 | 354.895 | 36.369 | 584 | 83.817 | 85 | 10.0 | 10 | 59.104 | 1157.121 | 1488.578 | 152.549 | 0.999345 | 0.996281 | 0.999994 |

## Notes

- `plain_sql_ms` uses grouped plain SQL baselines with comparable output granularity.
- `end_to_end_ms` measures rewrite, PostgreSQL execution, and lineage simplification together.
- `probabilistic_end_to_end_ms` additionally includes event lookup and exact probability evaluation.
- Provenance size metrics summarize the returned `_prov` expressions after simplification.