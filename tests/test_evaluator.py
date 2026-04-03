"""Correctness tests for the project evaluator."""

from provenance_ra import (
    CrossProduct,
    Deduplication,
    Evaluator,
    Join,
    NaturalSemiring,
    PositiveBooleanFormula,
    PositiveBooleanSemiring,
    Projection,
    Relation,
    Selection,
    UnionAll,
    equals,
    fresh_event_annotations,
    greater_than_or_equal,
    table,
)


def test_selection_and_projection_under_bag_semantics() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [
                (1, 10),
                (1, 10),
                (2, 20),
            ],
            semiring,
            name="R",
        )
    }

    query = Projection(Selection(table("R"), equals("a", 1)), ("a",))
    result = Evaluator(semiring, catalog).evaluate(query)

    assert result.schema == ("a",)
    assert result.annotations == {(1,): 2}


def test_join_multiplies_multiplicities() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [
                (1, 2),
                (1, 2),
            ],
            semiring,
            name="R",
        ),
        "S": Relation.from_tuples(
            ("b", "c"),
            [
                (2, 9),
                (2, 9),
                (2, 9),
            ],
            semiring,
            name="S",
        ),
    }

    query = Join(table("R"), table("S"), on=(("b", "b"),))
    result = Evaluator(semiring, catalog).evaluate(query)

    assert result.schema == ("a", "b", "c")
    assert result.annotations == {(1, 2, 9): 6}


def test_union_all_adds_multiplicities() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [
                (1, 2),
                (1, 2),
            ],
            semiring,
            name="R",
        ),
        "R2": Relation.from_tuples(
            ("a", "b"),
            [
                (1, 2),
                (3, 4),
            ],
            semiring,
            name="R2",
        ),
    }

    query = UnionAll(table("R"), table("R2"))
    result = Evaluator(semiring, catalog).evaluate(query)

    assert result.annotations == {
        (1, 2): 3,
        (3, 4): 1,
    }


def test_positive_boolean_provenance_for_join_and_projection() -> None:
    semiring = PositiveBooleanSemiring()
    r_rows = [
        (1, 2),
        (1, 2),
    ]
    s_rows = [
        (2, 3),
    ]

    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            r_rows,
            semiring,
            annotations=fresh_event_annotations(len(r_rows), prefix="x"),
            name="R",
        ),
        "S": Relation.from_tuples(
            ("b", "c"),
            s_rows,
            semiring,
            annotations=fresh_event_annotations(len(s_rows), prefix="y"),
            name="S",
        ),
    }

    query = Projection(Join(table("R"), table("S"), on=(("b", "b"),)), ("a", "c"))
    result = Evaluator(semiring, catalog).evaluate(query)

    expected = (
        PositiveBooleanFormula.variable("x1") & PositiveBooleanFormula.variable("y1")
    ) | (
        PositiveBooleanFormula.variable("x2") & PositiveBooleanFormula.variable("y1")
    )

    assert result.schema == ("a", "c")
    assert result.annotations == {(1, 3): expected}


def test_positive_boolean_probability_for_small_formula() -> None:
    formula = (
        PositiveBooleanFormula.variable("x1") & PositiveBooleanFormula.variable("y1")
    ) | PositiveBooleanFormula.variable("x2")

    probability = formula.probability({"x1": 0.5, "y1": 0.5, "x2": 0.2})

    # P((x1 and y1) or x2) = 1 - (1 - 0.25) * (1 - 0.2) = 0.4
    assert round(probability, 6) == 0.4


def test_greater_than_or_equal_predicate() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [
                (1, 2),
                (2, 3),
                (3, 4),
            ],
            semiring,
            name="R",
        )
    }

    query = Selection(table("R"), greater_than_or_equal("a", 2))
    result = Evaluator(semiring, catalog).evaluate(query)

    assert result.annotations == {
        (2, 3): 1,
        (3, 4): 1,
    }


# ---------------------------------------------------------------------------
# Cross product tests
# ---------------------------------------------------------------------------


def test_cross_product_produces_all_pairs_under_bag_semantics() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (2,)], semiring, name="R"),
        "S": Relation.from_tuples(("b",), [(10,), (20,), (30,)], semiring, name="S"),
    }

    result = Evaluator(semiring, catalog).evaluate(CrossProduct(table("R"), table("S")))

    assert result.schema == ("a", "b")
    assert len(result.annotations) == 6
    assert all(ann == 1 for ann in result.annotations.values())
    assert (1, 10) in result.annotations
    assert (2, 30) in result.annotations


def test_cross_product_multiplies_multiplicities() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (1,)], semiring, name="R"),
        "S": Relation.from_tuples(("b",), [(9,), (9,)], semiring, name="S"),
    }

    result = Evaluator(semiring, catalog).evaluate(CrossProduct(table("R"), table("S")))

    # R has (1,) with multiplicity 2, S has (9,) with multiplicity 2 → 2×2 = 4
    assert result.annotations == {(1, 9): 4}


def test_cross_product_provenance_uses_and_on_formulas() -> None:
    semiring = PositiveBooleanSemiring()
    r_rows = [(1,)]
    s_rows = [(10,), (20,)]

    catalog = {
        "R": Relation.from_tuples(
            ("a",), r_rows, semiring,
            annotations=fresh_event_annotations(len(r_rows), prefix="r"),
            name="R",
        ),
        "S": Relation.from_tuples(
            ("b",), s_rows, semiring,
            annotations=fresh_event_annotations(len(s_rows), prefix="s"),
            name="S",
        ),
    }

    result = Evaluator(semiring, catalog).evaluate(CrossProduct(table("R"), table("S")))

    r1 = PositiveBooleanFormula.variable("r1")
    s1 = PositiveBooleanFormula.variable("s1")
    s2 = PositiveBooleanFormula.variable("s2")

    assert result.schema == ("a", "b")
    assert result.annotations == {
        (1, 10): r1 & s1,
        (1, 20): r1 & s2,
    }


# ---------------------------------------------------------------------------
# Deduplication tests
# ---------------------------------------------------------------------------


def test_deduplication_reduces_annotations_to_one_under_bag_semantics() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [(1, 2), (1, 2), (3, 4)],
            semiring,
            name="R",
        )
    }

    result = Evaluator(semiring, catalog).evaluate(Deduplication(table("R")))

    assert result.schema == ("a", "b")
    assert result.annotations == {(1, 2): 1, (3, 4): 1}


def test_deduplication_collapses_boolean_provenance_to_one() -> None:
    semiring = PositiveBooleanSemiring()
    # Two rows with identical data but distinct event annotations → OR-ed during from_tuples
    rows = [(1, 2), (1, 2)]
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"), rows, semiring,
            annotations=fresh_event_annotations(len(rows), prefix="x"),
            name="R",
        )
    }

    result = Evaluator(semiring, catalog).evaluate(Deduplication(table("R")))

    # After dedup the annotation must equal semiring.one (the constant true formula)
    assert result.annotations == {(1, 2): semiring.one}


def test_deduplication_after_union_all_collapses_to_one() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (1,)], semiring, name="R"),
        "S": Relation.from_tuples(("a",), [(1,), (2,)], semiring, name="S"),
    }

    # UnionAll gives (1,)→3, (2,)→1; Deduplication should map both to 1
    result = Evaluator(semiring, catalog).evaluate(
        Deduplication(UnionAll(table("R"), table("S")))
    )

    assert result.annotations == {(1,): 1, (2,): 1}


# ---------------------------------------------------------------------------
# Additional cross product edge case tests
# ---------------------------------------------------------------------------


def test_cross_product_with_overlapping_schemas_raises_error() -> None:
    import pytest

    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a", "b"), [(1, 2)], semiring, name="R"),
    }

    with pytest.raises(ValueError, match="disjoint schemas"):
        Evaluator(semiring, catalog).evaluate(CrossProduct(table("R"), table("R")))


def test_cross_product_with_empty_left_relation_produces_empty_result() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [], semiring, name="R"),
        "S": Relation.from_tuples(("b",), [(10,), (20,)], semiring, name="S"),
    }

    result = Evaluator(semiring, catalog).evaluate(CrossProduct(table("R"), table("S")))

    assert result.schema == ("a", "b")
    assert result.annotations == {}


def test_cross_product_with_empty_right_relation_produces_empty_result() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (2,)], semiring, name="R"),
        "S": Relation.from_tuples(("b",), [], semiring, name="S"),
    }

    result = Evaluator(semiring, catalog).evaluate(CrossProduct(table("R"), table("S")))

    assert result.schema == ("a", "b")
    assert result.annotations == {}


def test_selection_after_cross_product() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (2,)], semiring, name="R"),
        "S": Relation.from_tuples(("b",), [(10,), (20,)], semiring, name="S"),
    }

    result = Evaluator(semiring, catalog).evaluate(
        Selection(CrossProduct(table("R"), table("S")), equals("a", 1))
    )

    assert result.schema == ("a", "b")
    assert result.annotations == {(1, 10): 1, (1, 20): 1}


# ---------------------------------------------------------------------------
# Additional deduplication edge case tests
# ---------------------------------------------------------------------------


def test_deduplication_is_idempotent() -> None:
    semiring = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (1,), (2,)], semiring, name="R"),
    }

    once = Evaluator(semiring, catalog).evaluate(Deduplication(table("R")))
    twice = Evaluator(semiring, catalog).evaluate(Deduplication(Deduplication(table("R"))))

    assert once.annotations == twice.annotations


def test_deduplication_of_cross_product() -> None:
    semiring = NaturalSemiring()
    catalog = {
        # Both inputs have duplicate rows so cross product produces multiplicity 4
        "R": Relation.from_tuples(("a",), [(1,), (1,)], semiring, name="R"),
        "S": Relation.from_tuples(("b",), [(10,), (10,)], semiring, name="S"),
    }

    result = Evaluator(semiring, catalog).evaluate(
        Deduplication(CrossProduct(table("R"), table("S")))
    )

    # Cross product yields (1, 10) with multiplicity 4; dedup collapses to semiring.one
    assert result.annotations == {(1, 10): semiring.one}
