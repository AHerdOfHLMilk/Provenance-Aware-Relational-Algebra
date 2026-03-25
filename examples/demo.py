"""Small end-to-end demo for the provenance-aware relational algebra evaluator."""

from provenance_ra import (
    Evaluator,
    Join,
    PositiveBooleanSemiring,
    Projection,
    Relation,
    table,
)
from provenance_ra.provenance import fresh_event_annotations
from provenance_ra.semiring import NaturalSemiring


def run_natural_demo() -> None:
    """Show standard bag semantics using natural-number annotations."""

    natural = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [
                (1, 2),
                (1, 2),
                (2, 3),
            ],
            natural,
            name="R",
        ),
        "S": Relation.from_tuples(
            ("b", "c"),
            [
                (2, 10),
                (2, 10),
                (3, 20),
            ],
            natural,
            name="S",
        ),
    }

    query = Projection(Join(table("R"), table("S"), on=(("b", "b"),)), ("a", "c"))
    result = Evaluator(natural, catalog).evaluate(query)
    print("Natural semiring result")
    print(result)
    print()


def run_provenance_demo() -> None:
    """Show symbolic lineage formulas using positive Boolean provenance."""

    provenance = PositiveBooleanSemiring()
    r_rows = [
        (1, 2),
        (1, 2),
    ]
    s_rows = [
        (2, 10),
    ]

    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            r_rows,
            provenance,
            annotations=fresh_event_annotations(len(r_rows), prefix="x"),
            name="R",
        ),
        "S": Relation.from_tuples(
            ("b", "c"),
            s_rows,
            provenance,
            annotations=fresh_event_annotations(len(s_rows), prefix="y"),
            name="S",
        ),
    }

    query = Projection(Join(table("R"), table("S"), on=(("b", "b"),)), ("a", "c"))
    result = Evaluator(provenance, catalog).evaluate(query)

    print("Positive Boolean semiring result")
    print(result)
    print()

    only_annotation = next(iter(result.annotations.values()))
    print("Example probability with independent tuple events")
    print("P(x1)=0.4, P(x2)=0.6, P(y1)=0.9")
    print(
        "Probability:",
        round(only_annotation.probability({"x1": 0.4, "x2": 0.6, "y1": 0.9}), 6),
    )


if __name__ == "__main__":
    run_natural_demo()
    run_provenance_demo()
