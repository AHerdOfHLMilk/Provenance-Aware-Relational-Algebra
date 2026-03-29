"""End-to-end provenance middleware API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .lineage import analyze_result_rows, simplify_result_rows
from .postgres import PostgresExecutor
from .probability import (
    analyze_probability_rows,
    annotate_rows_with_probability,
    collect_row_event_variables,
)
from .sql_rewriter import ProvenanceSQLRewriter, RewrittenQuery


@dataclass(frozen=True)
class ProvenanceQueryResult:
    """Result bundle returned by the middleware."""

    original_sql: str
    rewritten_sql: str
    rows: list[dict[str, Any]]
    output_columns: tuple[str, ...]
    lineage_analysis: dict[str, float | int]


@dataclass(frozen=True)
class ProbabilisticQueryResult:
    """Result bundle returned by the probabilistic middleware path."""

    original_sql: str
    rewritten_sql: str
    rows: list[dict[str, Any]]
    output_columns: tuple[str, ...]
    event_probabilities: dict[str, float]
    lineage_analysis: dict[str, float | int]
    probability_analysis: dict[str, float | int]


class ProvenanceMiddleware:
    """Parse, rewrite, execute, and simplify provenance-aware SQL queries."""

    def __init__(
        self,
        executor: PostgresExecutor,
        *,
        rewriter: ProvenanceSQLRewriter | None = None,
    ) -> None:
        self.executor = executor
        self.rewriter = rewriter or ProvenanceSQLRewriter()

    @classmethod
    def from_env(cls) -> "ProvenanceMiddleware":
        return cls(PostgresExecutor.from_env())

    def rewrite_query(self, sql: str) -> RewrittenQuery:
        return self.rewriter.rewrite(sql)

    def run_provenance_query(
        self,
        sql: str,
        *,
        simplify: bool = True,
    ) -> ProvenanceQueryResult:
        rewritten = self.rewriter.rewrite(sql)
        rows = self.executor.fetch_all(rewritten.sql)
        if simplify:
            rows = simplify_result_rows(rows, prov_column=self.rewriter.prov_column)

        lineage_analysis = analyze_result_rows(rows, prov_column=self.rewriter.prov_column).to_dict()
        return ProvenanceQueryResult(
            original_sql=sql,
            rewritten_sql=rewritten.sql,
            rows=rows,
            output_columns=rewritten.output_columns,
            lineage_analysis=lineage_analysis,
        )

    def run_probabilistic_query(
        self,
        sql: str,
        *,
        simplify: bool = True,
        event_probabilities: Mapping[str, float] | None = None,
        prob_column: str = "_prob",
        schema: str = "public",
    ) -> ProbabilisticQueryResult:
        """Execute a probabilistic query under tuple-independent semantics.

        The middleware:

        1. rewrites the query to obtain lineage in `_prov`
        2. executes the rewritten SQL on PostgreSQL
        3. optionally simplifies the lineage formula
        4. resolves event probabilities from instrumented base tables
        5. computes an exact output probability per row
        """

        rewritten = self.rewriter.rewrite(sql)
        rows = self.executor.fetch_all(rewritten.sql)
        if simplify:
            rows = simplify_result_rows(rows, prov_column=self.rewriter.prov_column)

        resolved_probabilities = dict(event_probabilities or {})
        required_events = collect_row_event_variables(rows, prov_column=self.rewriter.prov_column)
        missing_events = [event_name for event_name in required_events if event_name not in resolved_probabilities]
        if missing_events:
            resolved_probabilities.update(
                self.executor.fetch_event_probabilities(missing_events, schema=schema)
            )

        probabilistic_rows = annotate_rows_with_probability(
            rows,
            resolved_probabilities,
            prov_column=self.rewriter.prov_column,
            prob_column=prob_column,
        )
        lineage_analysis = analyze_result_rows(probabilistic_rows, prov_column=self.rewriter.prov_column).to_dict()
        probability_analysis = analyze_probability_rows(probabilistic_rows, prob_column=prob_column).to_dict()

        return ProbabilisticQueryResult(
            original_sql=sql,
            rewritten_sql=rewritten.sql,
            rows=probabilistic_rows,
            output_columns=rewritten.output_columns,
            event_probabilities={event_name: resolved_probabilities[event_name] for event_name in required_events},
            lineage_analysis=lineage_analysis,
            probability_analysis=probability_analysis,
        )
