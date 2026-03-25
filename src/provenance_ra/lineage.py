"""Utilities for simplifying textual provenance formulas returned by PostgreSQL."""

from __future__ import annotations

import re
from typing import Any

from sympy import Symbol, sympify
from sympy.logic.boolalg import And, BooleanFalse, BooleanTrue, Or, simplify_logic

KEYWORDS = {"AND", "OR", "NOT", "TRUE", "FALSE"}
VARIABLE_PATTERN = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")


def _to_sympy_boolean(expression: str):
    variables = {
        token: Symbol(token)
        for token in VARIABLE_PATTERN.findall(expression)
        if token.upper() not in KEYWORDS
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

    simplified = simplify_logic(_to_sympy_boolean(stripped))
    return _format_sympy_boolean(simplified)


def simplify_result_rows(rows: list[dict[str, Any]], prov_column: str = "_prov") -> list[dict[str, Any]]:
    """Return a copy of result rows with simplified provenance strings."""

    simplified_rows: list[dict[str, Any]] = []
    for row in rows:
        updated_row = dict(row)
        if prov_column in updated_row and updated_row[prov_column] is not None:
            updated_row[prov_column] = simplify_provenance_text(str(updated_row[prov_column]))
        simplified_rows.append(updated_row)
    return simplified_rows
