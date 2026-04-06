"""Utilities for symbolic provenance annotations.

This module implements a very small positive-Boolean lineage representation.
It is intentionally simple:

- each base tuple gets a variable such as x1, x2, ...
- disjunction models alternative derivations
- conjunction models joint derivations

The internal representation is disjunctive normal form (DNF):

    formula = OR over terms
    term    = AND over variables

Example:

    (x1 AND y1) OR (x2 AND y1)

is represented as:

    {
        {"x1", "y1"},
        {"x2", "y1"},
    }

This is not intended to be a fully optimized symbolic logic engine. It is,
however, precise enough for a course project and easy to explain in a paper.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterable, Mapping

Clause = frozenset[str]


@dataclass(frozen=True)
class PositiveBooleanFormula:
    """A positive Boolean formula stored in normalized DNF form.

    `terms` is a frozenset of clauses. Each clause is a conjunction of variables.

    Special cases:

    - zero / false: no clauses
    - one / true: one empty clause
    """

    terms: frozenset[Clause]

    @staticmethod
    def zero() -> "PositiveBooleanFormula":
        """Return the additive identity (false / impossible derivation)."""

        return PositiveBooleanFormula(frozenset())

    @staticmethod
    def one() -> "PositiveBooleanFormula":
        """Return the multiplicative identity (true / empty derivation)."""

        return PositiveBooleanFormula(frozenset({frozenset()}))

    @staticmethod
    def variable(name: str) -> "PositiveBooleanFormula":
        """Return a formula containing exactly one provenance variable."""

        if not name:
            raise ValueError("Provenance variable names must be non-empty.")
        return PositiveBooleanFormula(frozenset({frozenset({name})}))

    @staticmethod
    def _normalize(terms: Iterable[Iterable[str]]) -> "PositiveBooleanFormula":
        """Normalize terms and apply a simple absorption rule.

        Absorption keeps formulas small in easy cases:

        - x OR (x AND y) == x

        We keep only minimal clauses under subset ordering.
        """

        unique_terms = {frozenset(term) for term in terms}
        if not unique_terms:
            return PositiveBooleanFormula.zero()

        minimal_terms: list[Clause] = []
        for term in sorted(unique_terms, key=lambda item: (len(item), tuple(sorted(item)))):
            if any(existing <= term for existing in minimal_terms):
                continue
            minimal_terms.append(term)
        return PositiveBooleanFormula(frozenset(minimal_terms))

    def __or__(self, other: "PositiveBooleanFormula") -> "PositiveBooleanFormula":
        """Logical OR, used as semiring addition."""

        return PositiveBooleanFormula._normalize(self.terms | other.terms)

    def __and__(self, other: "PositiveBooleanFormula") -> "PositiveBooleanFormula":
        """Logical AND, used as semiring multiplication."""

        if not self.terms or not other.terms:
            return PositiveBooleanFormula.zero()

        product_terms = {
            left_clause | right_clause
            for left_clause in self.terms
            for right_clause in other.terms
        }
        return PositiveBooleanFormula._normalize(product_terms)

    def variables(self) -> list[str]:
        """Return all event variables appearing in the formula."""

        discovered: set[str] = set()
        for clause in self.terms:
            discovered.update(clause)
        return sorted(discovered)

    def evaluate(self, assignment: Mapping[str, bool]) -> bool:
        """Evaluate the formula under a truth assignment."""

        return any(all(assignment.get(variable, False) for variable in clause) for clause in self.terms)

    def probability(self, event_probabilities: Mapping[str, float]) -> float:
        """Compute the exact probability under independent tuple events.

        This method is intentionally brute-force. For a small number of variables
        it is perfect for demos and correctness checks, and the implementation is
        easy to explain. It is not intended for large-scale probability inference.
        """

        variables = self.variables()
        for variable in variables:
            if variable not in event_probabilities:
                raise KeyError(f"Missing probability for event variable '{variable}'.")

        if not variables:
            return 1.0 if self.terms else 0.0

        for variable in variables:
            if not 0.0 <= event_probabilities[variable] <= 1.0:
                raise ValueError("Event probabilities must lie in [0, 1].")

        total_probability = 0.0
        for truth_values in product((False, True), repeat=len(variables)):
            assignment = dict(zip(variables, truth_values))
            world_probability = 1.0
            for variable, is_true in assignment.items():
                event_probability = event_probabilities[variable]
                world_probability *= event_probability if is_true else 1.0 - event_probability

            if self.evaluate(assignment):
                total_probability += world_probability

        return total_probability

    def __bool__(self) -> bool:
        """Allow `if formula:` to mean `formula != 0`."""

        return bool(self.terms)

    def __str__(self) -> str:
        """Render a readable formula for demos and debugging."""

        if not self.terms:
            return "0"

        rendered_terms: list[str] = []
        for clause in sorted(self.terms, key=lambda item: (len(item), tuple(sorted(item)))):
            if not clause:
                rendered_terms.append("1")
                continue
            atoms = sorted(clause)
            rendered_terms.append(" & ".join(atoms) if len(atoms) == 1 else f"({' & '.join(atoms)})")
        return " | ".join(rendered_terms)


def fresh_event_annotations(count: int, prefix: str = "x") -> list[PositiveBooleanFormula]:
    """Generate one symbolic provenance variable per base tuple."""

    if count < 0:
        raise ValueError("Count must be non-negative.")
    return [PositiveBooleanFormula.variable(f"{prefix}{index}") for index in range(1, count + 1)]
