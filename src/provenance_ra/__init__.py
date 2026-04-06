"""Public package exports for the provenance-aware relational algebra project."""

from .algebra import (
    CrossProduct,
    Deduplication,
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
from .lineage import (
    ProvenanceAnalysis,
    analyze_result_rows,
    extract_provenance_variables,
    parse_provenance_expression,
    simplify_provenance_text,
    simplify_result_rows,
)
from .middleware import ProbabilisticQueryResult, ProvenanceMiddleware, ProvenanceQueryResult
from .pg_benchmark import BenchmarkRunConfig, build_benchmark_artifact, format_benchmark_markdown
from .postgres import (
    PostgresConfig,
    PostgresExecutor,
    discover_instrumented_probability_tables,
    fetch_event_probabilities,
)
from .probability import (
    ProbabilityAnalysis,
    ProbabilityEvaluationError,
    analyze_probability_rows,
    annotate_rows_with_probability,
    collect_row_event_variables,
    evaluate_probability_text,
    provenance_text_to_formula,
)
from .provenance import PositiveBooleanFormula, fresh_event_annotations
from .relation import Relation
from .semiring import NaturalSemiring, PositiveBooleanSemiring
from .sql_rewriter import ProvenanceSQLRewriter, RewrittenQuery, SQLRewriteError

__all__ = [
    "CrossProduct",
    "Deduplication",
    "Evaluator",
    "Join",
    "NaturalSemiring",
    "PostgresConfig",
    "PostgresExecutor",
    "PositiveBooleanFormula",
    "PositiveBooleanSemiring",
    "ProbabilisticQueryResult",
    "ProbabilityAnalysis",
    "ProbabilityEvaluationError",
    "Projection",
    "ProvenanceAnalysis",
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
    "analyze_probability_rows",
    "analyze_result_rows",
    "annotate_rows_with_probability",
    "BenchmarkRunConfig",
    "build_benchmark_artifact",
    "collect_row_event_variables",
    "discover_instrumented_probability_tables",
    "equals",
    "evaluate_probability_text",
    "extract_provenance_variables",
    "fetch_event_probabilities",
    "format_benchmark_markdown",
    "fresh_event_annotations",
    "greater_than_or_equal",
    "parse_provenance_expression",
    "provenance_text_to_formula",
    "simplify_provenance_text",
    "simplify_result_rows",
    "table",
]
