"""Lightweight relational algebra expression classes.

The project intentionally avoids a full parser. Query trees are built directly in
Python so the semantics stay obvious and debuggable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Union


@dataclass(frozen=True)
class RowPredicate:
    """A named row predicate used by the selection operator."""

    description: str
    func: Callable[[Mapping[str, Any]], bool]

    def __call__(self, row: Mapping[str, Any]) -> bool:
        return self.func(row)


@dataclass(frozen=True)
class RelationRef:
    """Reference to a base relation stored in the evaluator catalog."""

    name: str


@dataclass(frozen=True)
class Selection:
    """Selection operator."""

    child: "Expression"
    predicate: RowPredicate


@dataclass(frozen=True)
class Projection:
    """Projection operator."""

    child: "Expression"
    attributes: tuple[str, ...]


@dataclass(frozen=True)
class Join:
    """Equijoin operator.

    `on` contains pairs of matching attributes:

        (left_attribute, right_attribute)
    """

    left: "Expression"
    right: "Expression"
    on: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class UnionAll:
    """Bag union operator, equivalent to SQL's UNION ALL."""

    left: "Expression"
    right: "Expression"


@dataclass(frozen=True)
class CrossProduct:
    """Cross product operator (Cartesian product of two relations).

    Every row from the left input is paired with every row from the right input.
    Annotations are multiplied: mul(ann(t1), ann(t2)).
    """

    left: "Expression"
    right: "Expression"


@dataclass(frozen=True)
class Deduplication:
    """Deduplication operator (δ): maps every non-zero annotation to semiring one.

    This is the relational DISTINCT operation lifted to semiring semantics.
    Under bag semantics it collapses multiplicities to 1.
    Under Boolean provenance it collapses any positive formula to true (one).
    """

    child: "Expression"


# Keep the alias compatible with Python 3.9, which does not support `A | B`
# unions outside postponed annotations.
Expression = Union[RelationRef, Selection, Projection, Join, UnionAll, CrossProduct, Deduplication]


def table(name: str) -> RelationRef:
    """Short helper used in demos, tests, and notebooks."""

    return RelationRef(name)


def equals(attribute: str, value: Any) -> RowPredicate:
    """Build a simple equality predicate."""

    return RowPredicate(f"{attribute} = {value!r}", lambda row: row[attribute] == value)


def greater_than_or_equal(attribute: str, value: Any) -> RowPredicate:
    """Build a simple >= predicate."""

    return RowPredicate(f"{attribute} >= {value!r}", lambda row: row[attribute] >= value)
