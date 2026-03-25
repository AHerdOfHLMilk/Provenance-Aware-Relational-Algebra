"""Semiring abstractions used by the evaluator.

The evaluator itself never needs to know the meaning of an annotation.
It only requires the operations mandated by the semiring interface:

- zero
- one
- add
- multiply

That lets us reuse the same evaluator for:

- multiplicities over natural numbers
- symbolic provenance formulas
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, Iterable, TypeVar

from .provenance import PositiveBooleanFormula

AnnotationT = TypeVar("AnnotationT")


class Semiring(ABC, Generic[AnnotationT]):
    """Abstract semiring interface."""

    @property
    @abstractmethod
    def zero(self) -> AnnotationT:
        """Additive identity."""

    @property
    @abstractmethod
    def one(self) -> AnnotationT:
        """Multiplicative identity."""

    @abstractmethod
    def add(self, left: AnnotationT, right: AnnotationT) -> AnnotationT:
        """Semiring addition."""

    @abstractmethod
    def mul(self, left: AnnotationT, right: AnnotationT) -> AnnotationT:
        """Semiring multiplication."""

    def is_zero(self, value: AnnotationT) -> bool:
        """Convenience helper used by the evaluator."""

        return value == self.zero

    def sum(self, values: Iterable[AnnotationT]) -> AnnotationT:
        """Fold a collection using semiring addition."""

        result = self.zero
        for value in values:
            result = self.add(result, value)
        return result


class NaturalSemiring(Semiring[int]):
    """The semiring of natural numbers.

    This gives standard bag semantics:

    - addition combines multiplicities
    - multiplication multiplies multiplicities
    """

    @property
    def zero(self) -> int:
        return 0

    @property
    def one(self) -> int:
        return 1

    def add(self, left: int, right: int) -> int:
        return left + right

    def mul(self, left: int, right: int) -> int:
        return left * right


class PositiveBooleanSemiring(Semiring[PositiveBooleanFormula]):
    """Semiring of positive Boolean formulas for symbolic lineage."""

    @property
    def zero(self) -> PositiveBooleanFormula:
        return PositiveBooleanFormula.zero()

    @property
    def one(self) -> PositiveBooleanFormula:
        return PositiveBooleanFormula.one()

    def add(
        self,
        left: PositiveBooleanFormula,
        right: PositiveBooleanFormula,
    ) -> PositiveBooleanFormula:
        return left | right

    def mul(
        self,
        left: PositiveBooleanFormula,
        right: PositiveBooleanFormula,
    ) -> PositiveBooleanFormula:
        return left & right
