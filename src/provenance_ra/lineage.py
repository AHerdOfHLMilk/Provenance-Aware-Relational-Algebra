"""Utilities for parsing, simplifying, and analyzing textual provenance formulas."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from sympy import Symbol, sympify
from sympy.logic.boolalg import And, BooleanFalse, BooleanTrue, Or, simplify_logic

KEYWORDS = {"AND", "OR", "NOT", "TRUE", "FALSE"}
VARIABLE_PATTERN = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")


@dataclass(frozen=True)
class ProvenanceAnalysis:
    """Summary statistics over a collection of provenance expressions."""

    row_count: int
    non_null_provenance_rows: int
    avg_expression_length: float
    max_expression_length: int
    avg_variable_count: float
    max_variable_count: int

    def to_dict(self) -> dict[str, float | int]:
        """Return a JSON-friendly dictionary representation."""

        return {
            "row_count": self.row_count,
            "non_null_provenance_rows": self.non_null_provenance_rows,
            "avg_expression_length": round(self.avg_expression_length, 3),
            "max_expression_length": self.max_expression_length,
            "avg_variable_count": round(self.avg_variable_count, 3),
            "max_variable_count": self.max_variable_count,
        }


def extract_provenance_variables(expression: str) -> list[str]:
    """Return all provenance event variables referenced by a textual formula."""

    if not expression or not expression.strip():
        return []

    variables = {
        token
        for token in VARIABLE_PATTERN.findall(expression)
        if token.upper() not in KEYWORDS
    }
    return sorted(variables)


def parse_provenance_expression(expression: str):
    """Parse a textual provenance formula into a SymPy Boolean expression."""

    variables = {
        token: Symbol(token)
        for token in extract_provenance_variables(expression)
    }

    normalized = expression
    normalized = re.sub(r"\bAND\b", "&", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bOR\b", "|", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bTRUE\b", "True", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"\bFALSE\b", "False", normalized, flags=re.IGNORECASE)
    return sympify(normalized, locals=variables)


def _format_sympy_boolean(expression: Any, parent_precedence: int = 0) -> str:
    if expression == BooleanTrue():
        return "1"
    if expression == BooleanFalse():
        return "0"
    if isinstance(expression, Symbol):
        return str(expression)

    if isinstance(expression, Or):
        parts = sorted(_format_sympy_boolean(argument, 1) for argument in expression.args)
        rendered = " OR ".join(parts)
        return f"({rendered})" if parent_precedence > 1 else rendered

    if isinstance(expression, And):
        parts = sorted(_format_sympy_boolean(argument, 2) for argument in expression.args)
        rendered = " AND ".join(parts)
        return f"({rendered})" if parent_precedence > 2 else rendered

    return str(expression)


def simplify_provenance_text(expression: str) -> str:
    """Simplify a provenance formula using SymPy's Boolean minimization."""

    stripped = expression.strip()
    if not stripped:
        return stripped

    try:
        simplified = simplify_logic(parse_provenance_expression(stripped))
        return _format_sympy_boolean(simplified)
    except Exception:
        return stripped


def simplify_result_rows(rows: list[dict[str, Any]], prov_column: str = "_prov") -> list[dict[str, Any]]:
    """Return a copy of result rows with simplified provenance strings."""

    simplified_rows: list[dict[str, Any]] = []
    for row in rows:
        updated_row = dict(row)
        if prov_column in updated_row and updated_row[prov_column] is not None:
            updated_row[prov_column] = simplify_provenance_text(str(updated_row[prov_column]))
        simplified_rows.append(updated_row)
    return simplified_rows


def analyze_result_rows(rows: list[dict[str, Any]], prov_column: str = "_prov") -> ProvenanceAnalysis:
    """Compute paper-friendly lineage complexity statistics over result rows."""

    expressions: list[str] = []
    variable_counts: list[int] = []
    for row in rows:
        value = row.get(prov_column)
        if value is None:
            continue

        expression = str(value)
        expressions.append(expression)
        variable_counts.append(len(extract_provenance_variables(expression)))

    if not expressions:
        return ProvenanceAnalysis(
            row_count=len(rows),
            non_null_provenance_rows=0,
            avg_expression_length=0.0,
            max_expression_length=0,
            avg_variable_count=0.0,
            max_variable_count=0,
        )

    expression_lengths = [len(expression) for expression in expressions]
    return ProvenanceAnalysis(
        row_count=len(rows),
        non_null_provenance_rows=len(expressions),
        avg_expression_length=sum(expression_lengths) / len(expression_lengths),
        max_expression_length=max(expression_lengths),
        avg_variable_count=sum(variable_counts) / len(variable_counts),
        max_variable_count=max(variable_counts),
    )
