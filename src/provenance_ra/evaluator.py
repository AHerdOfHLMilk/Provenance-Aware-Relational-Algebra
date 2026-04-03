"""Reference evaluator for the project query subset.

The evaluator is written for clarity first. The only non-trivial optimization is
that joins use a small hash index on the right input instead of a full nested loop.
That keeps the code readable while making benchmarks more realistic.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .algebra import CrossProduct, Deduplication, Expression, Join, Projection, RelationRef, Selection, UnionAll
from .relation import Relation
from .semiring import Semiring


class Evaluator:
    """Evaluate relational algebra expressions over a fixed catalog."""

    def __init__(self, semiring: Semiring[Any], catalog: dict[str, Relation]) -> None:
        self.semiring = semiring
        self.catalog = {name: relation.copy() for name, relation in catalog.items()}

    def evaluate(self, expression: Expression) -> Relation:
        """Evaluate an expression recursively."""

        if isinstance(expression, RelationRef):
            try:
                return self.catalog[expression.name].copy()
            except KeyError as error:
                raise KeyError(f"Unknown relation '{expression.name}'.") from error

        if isinstance(expression, Selection):
            return self._evaluate_selection(expression)

        if isinstance(expression, Projection):
            return self._evaluate_projection(expression)

        if isinstance(expression, Join):
            return self._evaluate_join(expression)

        if isinstance(expression, UnionAll):
            return self._evaluate_union_all(expression)

        if isinstance(expression, CrossProduct):
            return self._evaluate_cross_product(expression)

        if isinstance(expression, Deduplication):
            return self._evaluate_deduplication(expression)

        raise TypeError(f"Unsupported expression type: {type(expression)!r}")

    def _evaluate_selection(self, selection: Selection) -> Relation:
        source = self.evaluate(selection.child)
        result = Relation(schema=source.schema, name=f"selection({source.name or 'anon'})")

        for tuple_row, named_row, annotation in source.iter_annotated_rows():
            if selection.predicate(named_row):
                result.add_row(tuple_row, annotation, self.semiring)

        return result

    def _evaluate_projection(self, projection: Projection) -> Relation:
        source = self.evaluate(projection.child)
        indexes = [source.attribute_index(attribute) for attribute in projection.attributes]
        result = Relation(schema=projection.attributes, name=f"projection({source.name or 'anon'})")

        for tuple_row, _named_row, annotation in source.iter_annotated_rows():
            projected_tuple = tuple(tuple_row[index] for index in indexes)
            # Projection is where multiple derivations collapse to the same row,
            # so annotations must be added together.
            result.add_row(projected_tuple, annotation, self.semiring)

        return result

    def _evaluate_join(self, join: Join) -> Relation:
        left_relation = self.evaluate(join.left)
        right_relation = self.evaluate(join.right)

        if not join.on:
            raise ValueError("Equijoin requires at least one join condition.")

        left_indexes = [left_relation.attribute_index(left_attribute) for left_attribute, _ in join.on]
        right_indexes = [right_relation.attribute_index(right_attribute) for _, right_attribute in join.on]

        # If both sides use the same attribute name in the join key, we suppress
        # the duplicate right-hand attribute in the output schema.
        right_positions_to_skip = {
            right_relation.attribute_index(right_attribute)
            for left_attribute, right_attribute in join.on
            if left_attribute == right_attribute
        }

        result_schema = left_relation.schema + tuple(
            attribute
            for position, attribute in enumerate(right_relation.schema)
            if position not in right_positions_to_skip
        )
        result = Relation(schema=result_schema, name="join_result")

        right_index: dict[tuple[Any, ...], list[tuple[tuple[Any, ...], Any]]] = defaultdict(list)
        for right_tuple, _right_named_row, right_annotation in right_relation.iter_annotated_rows():
            key = tuple(right_tuple[index] for index in right_indexes)
            right_index[key].append((right_tuple, right_annotation))

        for left_tuple, _left_named_row, left_annotation in left_relation.iter_annotated_rows():
            key = tuple(left_tuple[index] for index in left_indexes)
            for right_tuple, right_annotation in right_index.get(key, []):
                combined_tuple = left_tuple + tuple(
                    value
                    for position, value in enumerate(right_tuple)
                    if position not in right_positions_to_skip
                )
                combined_annotation = self.semiring.mul(left_annotation, right_annotation)
                result.add_row(combined_tuple, combined_annotation, self.semiring)

        return result

    def _evaluate_union_all(self, union_all: UnionAll) -> Relation:
        left_relation = self.evaluate(union_all.left)
        right_relation = self.evaluate(union_all.right)

        if left_relation.schema != right_relation.schema:
            raise ValueError(
                f"Union schema mismatch: {left_relation.schema} != {right_relation.schema}"
            )

        result = Relation(schema=left_relation.schema, name="union_all_result")
        for tuple_row, _named_row, annotation in left_relation.iter_annotated_rows():
            result.add_row(tuple_row, annotation, self.semiring)
        for tuple_row, _named_row, annotation in right_relation.iter_annotated_rows():
            result.add_row(tuple_row, annotation, self.semiring)
        return result

    def _evaluate_cross_product(self, cross_product: CrossProduct) -> Relation:
        left_relation = self.evaluate(cross_product.left)
        right_relation = self.evaluate(cross_product.right)

        overlap = set(left_relation.schema) & set(right_relation.schema)
        if overlap:
            raise ValueError(
                f"Cross product requires disjoint schemas, but both inputs share "
                f"attribute(s) {sorted(overlap)!r}. Rename conflicting columns before "
                f"computing the cross product."
            )

        result_schema = left_relation.schema + right_relation.schema
        result = Relation(schema=result_schema, name="cross_product_result")

        # Every (left_tuple, right_tuple) pair is unique by construction — the same
        # combined tuple can only appear twice if the same value pair appears in both
        # inputs, in which case semiring.mul accumulates the annotation correctly via
        # add_row's semiring.add logic.
        for left_tuple, _left_named_row, left_annotation in left_relation.iter_annotated_rows():
            for right_tuple, _right_named_row, right_annotation in right_relation.iter_annotated_rows():
                combined_annotation = self.semiring.mul(left_annotation, right_annotation)
                result.add_row(left_tuple + right_tuple, combined_annotation, self.semiring)

        return result

    def _evaluate_deduplication(self, deduplication: Deduplication) -> Relation:
        source = self.evaluate(deduplication.child)
        result = Relation(schema=source.schema, name=f"deduplication({source.name or 'anon'})")

        # Each distinct tuple in source.annotations is non-zero (add_row prunes zeros).
        # We add semiring.one once per distinct tuple, collapsing any annotation to identity.
        for tuple_row in source.annotations:
            result.add_row(tuple_row, self.semiring.one, self.semiring)

        return result
