"""Small end-to-end demo for the provenance-aware relational algebra evaluator."""

from provenance_ra import (
    CrossProduct,
    Deduplication,
    Evaluator,
    Join,
    PositiveBooleanSemiring,
    Projection,
    Relation,
    UnionAll,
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


def run_cross_product_demo() -> None:
    """Show cross product (Cartesian product) under both semirings."""

    natural = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(("a",), [(1,), (2,)], natural, name="R"),
        "S": Relation.from_tuples(("b",), [(10,), (20,)], natural, name="S"),
    }

    query = CrossProduct(table("R"), table("S"))
    result = Evaluator(natural, catalog).evaluate(query)

    print("Cross product — natural semiring (2 × 2 = 4 pairs, each with multiplicity 1)")
    print(result)
    print()

    provenance = PositiveBooleanSemiring()
    r_rows = [(1,), (2,)]
    s_rows = [(10,), (20,)]
    prov_catalog = {
        "R": Relation.from_tuples(
            ("a",), r_rows, provenance,
            annotations=fresh_event_annotations(len(r_rows), prefix="r"),
            name="R",
        ),
        "S": Relation.from_tuples(
            ("b",), s_rows, provenance,
            annotations=fresh_event_annotations(len(s_rows), prefix="s"),
            name="S",
        ),
    }

    prov_result = Evaluator(provenance, prov_catalog).evaluate(CrossProduct(table("R"), table("S")))

    print("Cross product — positive Boolean semiring (each pair annotated r_i AND s_j)")
    print(prov_result)
    print()


def run_deduplication_demo() -> None:
    """Show deduplication (DISTINCT) collapsing annotations to semiring one."""

    natural = NaturalSemiring()
    catalog = {
        "R": Relation.from_tuples(
            ("a", "b"),
            [(1, 2), (1, 2), (3, 4)],
            natural,
            name="R",
        )
    }

    before = Evaluator(natural, catalog).evaluate(table("R"))
    print("Before deduplication — bag semantics")
    print(before)
    print()

    after = Evaluator(natural, catalog).evaluate(Deduplication(table("R")))
    print("After deduplication — all multiplicities collapsed to 1")
    print(after)
    print()

    catalog2 = {
        "R": Relation.from_tuples(("a",), [(1,), (1,)], natural, name="R"),
        "S": Relation.from_tuples(("a",), [(1,), (2,)], natural, name="S"),
    }

    composed = Evaluator(natural, catalog2).evaluate(
        Deduplication(UnionAll(table("R"), table("S")))
    )
    print("Deduplication(UnionAll(R, S)) — (1,) had multiplicity 3, now 1; (2,) stays 1")
    print(composed)
    print()


if __name__ == "__main__":
    run_natural_demo()
    run_provenance_demo()
    run_cross_product_demo()
    run_deduplication_demo()
