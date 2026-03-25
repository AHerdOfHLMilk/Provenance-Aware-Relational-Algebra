"""End-to-end provenance middleware API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .lineage import simplify_result_rows
from .postgres import PostgresExecutor
from .sql_rewriter import ProvenanceSQLRewriter, RewrittenQuery


@dataclass(frozen=True)
class ProvenanceQueryResult:
    """Result bundle returned by the middleware."""

    original_sql: str
    rewritten_sql: str
    rows: list[dict[str, Any]]
    output_columns: tuple[str, ...]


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

        return ProvenanceQueryResult(
            original_sql=sql,
            rewritten_sql=rewritten.sql,
            rows=rows,
            output_columns=rewritten.output_columns,
        )
