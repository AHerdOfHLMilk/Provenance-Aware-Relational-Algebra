"""Probability evaluation utilities for tuple-independent probabilistic databases."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Mapping

from sympy import Symbol
from sympy.logic.boolalg import And, BooleanFalse, BooleanTrue, Or

from .lineage import extract_provenance_variables, parse_provenance_expression
from .provenance import PositiveBooleanFormula


class ProbabilityEvaluationError(ValueError):
    """Raised when a provenance expression cannot be evaluated probabilistically."""


@dataclass(frozen=True)
class ProbabilityAnalysis:
    """Summary statistics over probabilistic query results."""

    row_count: int
    avg_probability: float
    min_probability: float
    max_probability: float

    def to_dict(self) -> dict[str, float | int]:
        """Return a JSON-friendly dictionary representation."""

        return {
            "row_count": self.row_count,
            "avg_probability": round(self.avg_probability, 6),
            "min_probability": round(self.min_probability, 6),
            "max_probability": round(self.max_probability, 6),
        }


def _sympy_to_positive_boolean_formula(expression: Any) -> PositiveBooleanFormula:
    """Convert a positive SymPy Boolean expression into the internal DNF formula type."""

    if expression in (True, 1) or expression == BooleanTrue():
        return PositiveBooleanFormula.one()
    if expression in (False, 0) or expression == BooleanFalse():
        return PositiveBooleanFormula.zero()
    if isinstance(expression, Symbol):
        return PositiveBooleanFormula.variable(str(expression))

    if isinstance(expression, Or):
        result = PositiveBooleanFormula.zero()
        for argument in expression.args:
            result = result | _sympy_to_positive_boolean_formula(argument)
        return result

    if isinstance(expression, And):
        result = PositiveBooleanFormula.one()
        for argument in expression.args:
            result = result & _sympy_to_positive_boolean_formula(argument)
        return result

    raise ProbabilityEvaluationError(
        f"Unsupported provenance operator in probabilistic evaluation: {type(expression).__name__}. "
        "Only positive Boolean formulas are supported."
    )


@lru_cache(maxsize=2048)
def provenance_text_to_formula(expression: str) -> PositiveBooleanFormula:
    """Parse a textual provenance expression into the internal DNF formula representation."""

    stripped = expression.strip()
    if not stripped:
        return PositiveBooleanFormula.zero()

    return _sympy_to_positive_boolean_formula(parse_provenance_expression(stripped))


def collect_row_event_variables(rows: list[dict[str, Any]], prov_column: str = "_prov") -> list[str]:
    """Collect the distinct provenance event variables referenced across a result set."""

    discovered: set[str] = set()
    for row in rows:
        value = row.get(prov_column)
        if value is None:
            continue
        discovered.update(extract_provenance_variables(str(value)))
    return sorted(discovered)


def evaluate_probability_text(expression: str, event_probabilities: Mapping[str, float]) -> float:
    """Compute the exact probability of a textual provenance formula."""

    formula = provenance_text_to_formula(expression)
    return formula.probability(event_probabilities)


def annotate_rows_with_probability(
    rows: list[dict[str, Any]],
    event_probabilities: Mapping[str, float],
    *,
    prov_column: str = "_prov",
    prob_column: str = "_prob",
) -> list[dict[str, Any]]:
    """Return a copy of result rows with an exact tuple probability column added."""

    annotated_rows: list[dict[str, Any]] = []
    for row in rows:
        updated_row = dict(row)
        value = updated_row.get(prov_column)
        if value is None:
            updated_row[prob_column] = None
        else:
            updated_row[prob_column] = evaluate_probability_text(str(value), event_probabilities)
        annotated_rows.append(updated_row)
    return annotated_rows


def analyze_probability_rows(
    rows: list[dict[str, Any]],
    *,
    prob_column: str = "_prob",
) -> ProbabilityAnalysis:
    """Compute paper-friendly summary statistics over tuple probabilities."""

    probabilities = [float(row[prob_column]) for row in rows if row.get(prob_column) is not None]
    if not probabilities:
        return ProbabilityAnalysis(row_count=len(rows), avg_probability=0.0, min_probability=0.0, max_probability=0.0)

    return ProbabilityAnalysis(
        row_count=len(rows),
        avg_probability=sum(probabilities) / len(probabilities),
        min_probability=min(probabilities),
        max_probability=max(probabilities),
    )
