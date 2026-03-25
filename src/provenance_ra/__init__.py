"""Public package exports for the provenance-aware relational algebra project."""

from .algebra import (
    Join,
    Projection,
    RelationRef,
    RowPredicate,
    Selection,
    UnionAll,
    equals,
    greater_than_or_equal,
    table,
)
from .evaluator import Evaluator
from .lineage import simplify_provenance_text, simplify_result_rows
from .middleware import ProvenanceMiddleware, ProvenanceQueryResult
from .postgres import PostgresConfig, PostgresExecutor
from .provenance import PositiveBooleanFormula, fresh_event_annotations
from .relation import Relation
from .semiring import NaturalSemiring, PositiveBooleanSemiring
from .sql_rewriter import ProvenanceSQLRewriter, RewrittenQuery, SQLRewriteError

__all__ = [
    "Evaluator",
    "Join",
    "NaturalSemiring",
    "PositiveBooleanFormula",
    "PositiveBooleanSemiring",
    "Projection",
    "PostgresConfig",
    "PostgresExecutor",
    "ProvenanceMiddleware",
    "ProvenanceQueryResult",
    "ProvenanceSQLRewriter",
    "Relation",
    "RelationRef",
    "RewrittenQuery",
    "RowPredicate",
    "SQLRewriteError",
    "Selection",
    "UnionAll",
    "equals",
    "fresh_event_annotations",
    "greater_than_or_equal",
    "simplify_provenance_text",
    "simplify_result_rows",
    "table",
]
