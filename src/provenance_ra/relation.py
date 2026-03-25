"""Relation representation under semiring annotations.

The core representation is intentionally compact:

    relation = schema + {tuple_value -> annotation}

The dictionary stores one entry per distinct tuple. Bag semantics are expressed
through the annotation:

- under natural numbers: the annotation is a multiplicity
- under positive Boolean formulas: the annotation is a lineage formula
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import zip_longest
from typing import Any, Iterable, Mapping, Sequence

from .semiring import Semiring

TupleValue = tuple[Any, ...]
_MISSING = object()


@dataclass
class Relation:
    """A finite relation under annotated bag semantics."""

    schema: tuple[str, ...]
    annotations: dict[TupleValue, Any] = field(default_factory=dict)
    name: str | None = None

    def __post_init__(self) -> None:
        if len(set(self.schema)) != len(self.schema):
            raise ValueError(f"Schema contains duplicate attribute names: {self.schema}")

    @classmethod
    def from_tuples(
        cls,
        schema: Sequence[str],
        rows: Iterable[Sequence[Any]],
        semiring: Semiring[Any],
        *,
        annotations: Iterable[Any] | None = None,
        name: str | None = None,
    ) -> "Relation":
        """Build a relation and merge duplicate tuples using semiring addition."""

        relation = cls(tuple(schema), name=name)
        if annotations is None:
            for row in rows:
                relation.add_row(row, semiring.one, semiring)
            return relation

        for row, annotation in zip_longest(rows, annotations, fillvalue=_MISSING):
            if row is _MISSING or annotation is _MISSING:
                raise ValueError("Rows and annotations must have the same length.")
            relation.add_row(row, annotation, semiring)
        return relation

    @classmethod
    def from_dict_rows(
        cls,
        rows: Iterable[Mapping[str, Any]],
        semiring: Semiring[Any],
        *,
        annotations: Iterable[Any] | None = None,
        name: str | None = None,
    ) -> "Relation":
        """Build a relation from row dictionaries.

        The schema is inferred from the first row. All other rows must contain the
        same keys in the same logical sense.
        """

        materialized_rows = list(rows)
        if not materialized_rows:
            raise ValueError("Cannot infer a schema from an empty row collection.")

        schema = tuple(materialized_rows[0].keys())
        tuple_rows = [tuple(row[attribute] for attribute in schema) for row in materialized_rows]
        return cls.from_tuples(
            schema,
            tuple_rows,
            semiring,
            annotations=annotations,
            name=name,
        )

    def add_row(self, row: Sequence[Any], annotation: Any, semiring: Semiring[Any]) -> None:
        """Insert a row, merging with an existing tuple if necessary."""

        tuple_row = tuple(row)
        if len(tuple_row) != len(self.schema):
            raise ValueError(
                f"Row length {len(tuple_row)} does not match schema length {len(self.schema)}."
            )

        current = self.annotations.get(tuple_row, semiring.zero)
        updated = semiring.add(current, annotation)
        if semiring.is_zero(updated):
            self.annotations.pop(tuple_row, None)
        else:
            self.annotations[tuple_row] = updated

    def attribute_index(self, attribute: str) -> int:
        """Return the position of an attribute in the schema."""

        try:
            return self.schema.index(attribute)
        except ValueError as error:
            raise KeyError(f"Unknown attribute '{attribute}' in schema {self.schema}.") from error

    def iter_annotated_rows(self) -> Iterable[tuple[TupleValue, dict[str, Any], Any]]:
        """Yield rows in tuple form, dictionary form, and annotation form."""

        for values, annotation in self.annotations.items():
            yield values, dict(zip(self.schema, values)), annotation

    def copy(self) -> "Relation":
        """Return a shallow copy.

        Annotations are assumed to be immutable or treated immutably by callers.
        """

        return Relation(schema=self.schema, annotations=dict(self.annotations), name=self.name)

    def to_pretty_string(self) -> str:
        """Return a small printable table for demos and debugging."""

        title = self.name or "anonymous_relation"
        lines = [f"Relation<{title}> schema={self.schema}"]
        if not self.annotations:
            lines.append("  <empty>")
            return "\n".join(lines)

        for tuple_row, annotation in self.annotations.items():
            lines.append(f"  {tuple_row} :: {annotation}")
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.to_pretty_string()
