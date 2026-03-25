"""Correctness tests for the project evaluator."""

from provenance_ra import (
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
